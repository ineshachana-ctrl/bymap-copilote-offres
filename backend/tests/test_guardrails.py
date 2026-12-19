from datetime import date

from app.guardrails import (allowed_dates, check_texts, compute_a_completer, detect_misleading,
                            enforce_no_invention, extract_numbers)
from app.schemas import Offre, PrixOuRemise, Produit, Textes

TODAY = date(2026, 12, 21)  # lundi


def codes(alertes):
    return {a.code for a in alertes}


# ------------------------------------------------------------ formulations trompeuses
def test_gratuit_avec_achat_detecte():
    assert "gratuit_avec_achat" in codes(detect_misleading("2 pizzas achetées, la 3ème gratuite"))


def test_gratuit_derja_avec_achat():
    assert "gratuit_avec_achat" in codes(detect_misleading("اشتري بيتزا و التانية بلاش"))


def test_gratuit_sans_achat_pas_d_alerte():
    assert "gratuit_avec_achat" not in codes(detect_misleading("examen de la vue gratuit"))


def test_superlatifs():
    assert "superlatif_non_prouvable" in codes(detect_misleading("le moins cher de Tunisie"))
    assert "superlatif_non_prouvable" in codes(detect_misleading("الأرخص في تونس"))


def test_promesse_illimitee():
    assert "promesse_illimitee" in codes(detect_misleading("offre illimitée"))


def test_texte_neutre_sans_alerte():
    assert detect_misleading("café -20% jeudi 24/12") == []


# ------------------------------------------------------------ nombres et dates
def test_extract_numbers_chiffres_mots_et_arabe():
    assert {2.0, 1.0} <= extract_numbers("2 achetées 1 offerte")
    assert 9.5 in extract_numbers("9,5 dt")
    assert 15.0 in extract_numbers("تخفيض ١٥ بالمائة")
    assert 3.0 in extract_numbers("trois pizzas")


def test_dates_explicites_et_relatives():
    assert date(2026, 12, 24) in allowed_dates("du 24 au 31 décembre", TODAY)
    assert date(2026, 12, 31) in allowed_dates("du 24 au 31 décembre", TODAY)
    assert date(2026, 12, 22) in allowed_dates("à partir de demain", TODAY)
    assert date(2026, 12, 24) in allowed_dates("24/12", TODAY)
    assert date(2027, 1, 15) in allowed_dates("jusqu'au 15 janvier", TODAY)
    assert date(2026, 12, 27) in allowed_dates("jusqu'à dimanche", TODAY)
    assert date(2026, 12, 23) in allowed_dates("après-demain", TODAY)
    assert date(2026, 12, 22) not in allowed_dates("après-demain", TODAY)


def test_ce_weekend_nest_pas_une_date():
    assert allowed_dates("pizza thon ce week-end", TODAY) == set()


# ------------------------------------------------------------ anti-invention
def _offre(**kw):
    base = dict(titre=None, produits=[Produit(nom="pizza thon")], prix_ou_remise=PrixOuRemise(type="bogo"))
    base.update(kw)
    return Offre(**base)


def test_prix_invente_remis_a_completer():
    o, al = enforce_no_invention(_offre(prix_ou_remise=PrixOuRemise(type="prix", valeur=12.0)), "promo sur les pizzas", TODAY)
    assert o.prix_ou_remise.valeur is None
    assert "valeur_inventee" in codes(al)
    assert "prix_ou_remise" in o.a_completer


def test_prix_present_dans_la_demande_conserve():
    o, al = enforce_no_invention(_offre(prix_ou_remise=PrixOuRemise(type="prix", valeur=9.5)), "huile 9,5 dt", TODAY)
    assert o.prix_ou_remise.valeur == 9.5 and not al


def test_date_inventee_pour_ce_weekend():
    o, al = enforce_no_invention(_offre(date_debut=date(2026, 12, 26), date_fin=date(2026, 12, 27)),
                                 "pizza thon 2 achetées 1 offerte ce week-end", TODAY)
    assert o.date_debut is None and o.date_fin is None
    assert codes(al) == {"date_inventee"}
    assert {"date_debut", "date_fin"} <= set(o.a_completer)


def test_date_deduite_conservee():
    o, al = enforce_no_invention(_offre(date_fin=date(2026, 12, 27)), "pizza 12 dinars jusqu'à dimanche", TODAY)
    assert o.date_fin == date(2026, 12, 27)
    assert "date_inventee" not in codes(al)


def test_pourcentage_non_justifie():
    o, al = enforce_no_invention(_offre(prix_ou_remise=PrixOuRemise(type="pourcentage", valeur=20)), "promo sur les cafés 20 dt", TODAY)
    assert o.prix_ou_remise.type is None
    assert "type_non_justifie" in codes(al)


def test_condition_inventee_supprimee_condition_reelle_gardee():
    o, al = enforce_no_invention(_offre(conditions=["achat de 2 pizzas", "valable uniquement sur place"]),
                                 "pizza thon 2 achetées 1 offerte", TODAY)
    assert o.conditions == ["achat de 2 pizzas"]
    assert codes(al) == {"condition_inventee"}


def test_titre_avec_chiffre_inconnu():
    o, al = enforce_no_invention(_offre(titre="Pizza thon à 15 dinars"), "pizza thon 2 achetées 1 offerte", TODAY)
    assert o.titre is None and "valeur_inventee" in codes(al)


def test_dates_incoherentes():
    o, al = enforce_no_invention(_offre(date_debut=date(2026, 12, 31), date_fin=date(2026, 12, 24)),
                                 "du 31 décembre au 24 décembre", TODAY)
    assert "dates_incoherentes" in codes(al)


def test_a_completer_est_recalcule_par_le_code():
    assert compute_a_completer(Offre()) == ["produits", "prix_ou_remise", "date_debut", "date_fin"]


# ------------------------------------------------------------ textes générés
def test_texte_avec_chiffre_invente():
    o = _offre()
    al = check_texts(Textes(fr="Pizza à 8 dinars", ar="عرض", derja="عرض"), o, "pizza thon 2 achetées 1 offerte")
    assert "valeur_inventee_texte" in codes(al)


def test_texte_bogo_3eme_autorise():
    o = _offre()
    al = check_texts(Textes(fr="2 achetées, la 3ème offerte", ar="ا", derja="ب"), o, "pizza thon 2 achetées 1 offerte")
    assert "valeur_inventee_texte" not in codes(al)


def test_texte_gratuit_avec_bogo_signale():
    o = _offre()
    al = check_texts(Textes(fr="La 3ème est gratuite", ar="ا", derja="ب"), o, "pizza thon 2 achetées 1 offerte")
    assert "gratuit_avec_achat" in codes(al)


def test_gratuit_conditionnel_formulations_variees():
    assert "gratuit_avec_achat" in codes(detect_misleading("burger gratuit si vous prenez un menu"))
    assert "gratuit_avec_achat" in codes(detect_misleading("كل جوج قهاوي و التالتة مجانا"))
