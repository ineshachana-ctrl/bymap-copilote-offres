"""Garde-fous déterministes, appliqués APRÈS le modèle (on ne se fie pas au seul prompt).

1. Anti-invention : toute valeur de l'offre (prix, pourcentage, quantité, date, condition)
   doit pouvoir être retrouvée dans la demande du commerçant. Sinon elle est remise à
   « à compléter » et une alerte est levée.
2. Formulations trompeuses : règles sur la demande et sur les textes générés.
3. Cohérence : dates inversées, nombres inconnus dans les textes de publication.
"""
import re
from datetime import date, timedelta

from .schemas import Alerte, Offre, PrixOuRemise, Textes

# ---------------------------------------------------------------- normalisation

_AR_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹", "01234567890123456789")


def normalize(text: str) -> str:
    return (text or "").translate(_AR_DIGITS).lower()


def _find(patterns: list[str], text: str) -> str | None:
    for p in patterns:
        m = re.search(p, text, flags=re.IGNORECASE)
        if m:
            return m.group(0)
    return None


# ---------------------------------------------------------------- nombres

_NUM_RE = re.compile(r"\d+(?:[.,]\d+)?")

# « un / une » sont volontairement absents (articles) ; l'arabe est tolérant aux préfixes.
NUMBER_WORDS = {
    "deux": 2, "trois": 3, "quatre": 4, "cinq": 5, "six": 6, "sept": 7, "huit": 8, "neuf": 9,
    "dix": 10, "vingt": 20, "trente": 30, "quarante": 40, "cinquante": 50, "cent": 100,
    "deuxième": 2, "troisième": 3, "quatrième": 4, "cinquième": 5,
    "زوز": 2, "زوج": 2, "اثنين": 2, "إثنين": 2, "ثنين": 2, "ثلاثة": 3, "ثلاث": 3, "تلاتة": 3,
    "الثالثة": 3, "التالتة": 3, "الثانية": 2, "أربعة": 4, "اربعة": 4, "خمسة": 5, "عشرة": 10,
}
_PREFIXES = "وبلف"


def extract_numbers(text: str) -> set[float]:
    t = normalize(text)
    nums = {float(m.replace(",", ".")) for m in _NUM_RE.findall(t)}
    for tok in re.findall(r"\w+", t):
        for cand in (tok, tok[1:] if tok[:1] in _PREFIXES else ""):
            if cand in NUMBER_WORDS:
                nums.add(float(NUMBER_WORDS[cand]))
    return nums


# ---------------------------------------------------------------- dates

MONTHS = {
    "janvier": 1, "février": 2, "fevrier": 2, "mars": 3, "avril": 4, "mai": 5, "juin": 6,
    "juillet": 7, "août": 8, "aout": 8, "septembre": 9, "octobre": 10, "novembre": 11,
    "décembre": 12, "decembre": 12,
    "جانفي": 1, "يناير": 1, "فيفري": 2, "فبراير": 2, "مارس": 3, "أفريل": 4, "افريل": 4,
    "أبريل": 4, "ابريل": 4, "ماي": 5, "مايو": 5, "جوان": 6, "يونيو": 6, "جويلية": 7,
    "يوليو": 7, "أوت": 8, "اوت": 8, "أغسطس": 8, "سبتمبر": 9, "أكتوبر": 10, "اكتوبر": 10,
    "نوفمبر": 11, "ديسمبر": 12,
}
_MONTHS_RE = "|".join(sorted(MONTHS, key=len, reverse=True))
_ISO = re.compile(r"(?<!\d)(\d{4})-(\d{1,2})-(\d{1,2})(?!\d)")
_NUMERIC = re.compile(r"(?<!\d)(\d{1,2})[/\-](\d{1,2})(?:[/\-](\d{2,4}))?(?!\d)")
_RANGE = re.compile(
    rf"(?<!\d)(\d{{1,2}})(?:er)?\s*(?:au|à|a|-|إلى|الى|حتى|ل)\s*(\d{{1,2}})(?:er)?\s*({_MONTHS_RE})(?:\s+(\d{{4}}))?")
_SINGLE = re.compile(rf"(?<!\d)(\d{{1,2}})(?:er)?\s*({_MONTHS_RE})(?:\s+(\d{{4}}))?")

WEEKDAYS_FR = {"lundi": 0, "mardi": 1, "mercredi": 2, "jeudi": 3, "vendredi": 4, "samedi": 5, "dimanche": 6}
WEEKDAYS_AR = {
    "الاثنين": 0, "الإثنين": 0, "الاتنين": 0, "الثلاثاء": 1, "الثلاثاء": 1, "الأربعاء": 2, "الاربعاء": 2,
    "الخميس": 3, "الجمعة": 4, "السبت": 5, "الأحد": 6, "الاحد": 6,
}
_AFTER_TOMORROW = r"apr[èe]s[- ]demain|بعد غدوة|بعد غد\w*"
_TOMORROW = r"demain|غدوة|غدا|غدًا|ghodwa"
_TODAY = r"aujourd['’]hui|ce soir|اليوم|lyoum"


def _mk(day: int, month: int, today: date, year: int | None = None) -> date | None:
    try:
        if year is not None:
            return date(year + 2000 if year < 100 else year, month, day)
        d = date(today.year, month, day)
        return d if d >= today else date(today.year + 1, month, day)
    except ValueError:
        return None


def allowed_dates(texte: str, today: date) -> set[date]:
    """Dates que l'on peut légitimement déduire de la demande (explicites ou relatives sans ambiguïté).
    « ce week-end », « ce mois-ci », « bientôt »… ne sont PAS résolus : le champ reste à compléter."""
    t = normalize(texte)
    out: set[date] = set()

    for y, m, d in _ISO.findall(t):
        out.add(_mk(int(d), int(m), today, int(y)))
    for d, m, y in _NUMERIC.findall(t):
        out.add(_mk(int(d), int(m), today, int(y) if y else None))
    for d1, d2, mon, y in _RANGE.findall(t):
        m, yy = MONTHS[mon], int(y) if y else None
        out.add(_mk(int(d2), m, today, yy))
        out.add(_mk(int(d1), m, today, yy))
        out.add(_mk(int(d1), m - 1 if m > 1 else 12, today, yy))
    for d, mon, y in _SINGLE.findall(t):
        out.add(_mk(int(d), MONTHS[mon], today, int(y) if y else None))

    rest = t
    if re.search(_AFTER_TOMORROW, rest):
        out.add(today + timedelta(days=2))
        rest = re.sub(_AFTER_TOMORROW, " ", rest)
    if re.search(_TOMORROW, rest):
        out.add(today + timedelta(days=1))
    if re.search(_TODAY, rest):
        out.add(today)
    for names in (WEEKDAYS_FR, WEEKDAYS_AR):
        for name, wd in names.items():
            if re.search(rf"\b{name}\b", t) if names is WEEKDAYS_FR else name in t:
                delta = (wd - today.weekday()) % 7
                out.add(today + timedelta(days=delta))
                if delta == 0:
                    out.add(today + timedelta(days=7))
    out.discard(None)
    return out


# ---------------------------------------------------------------- formulations trompeuses

GRATUIT = [r"gratuit\w*", r"مجان\w*", r"بلاش", r"\bblech\b", r"\bfree\b"]
SUPERLATIFS = [
    r"le moins cher", r"la moins chère", r"les moins chers", r"moins cher (?:que|qu')",
    r"meilleur(?:e|s)? prix", r"prix (?:les? )?plus bas", r"imbattable", r"n\s?°\s?1", r"numéro\s?1",
    r"le meilleur", r"la meilleure", r"les meilleurs", r"unique en tunisie", r"jamais vu",
    r"الأرخص", r"ارخص", r"أرخص", r"الأفضل", r"الأحسن", r"أحسن", r"احسن", r"رقم 1", r"\bahsen\b",
]
ILLIMITE = [r"illimité\w*", r"sans limite", r"à vie", r"غير محدود\w*"]
SANS_CONDITION = [r"sans (?:aucune )?condition", r"بدون شروط", r"بلا شروط"]
CONDITION_ACHAT = [
    r"achet", r"achat", r"abonn", r"commande", r"شراء", r"اشتري", r"اشتروا", r"شري", r"اشري",
    r"\d\s*\+\s*\d", r"\d\s*pour\s*\d", r"\bprenez\b", r"si vous prenez", r"pour (?:chaque|tout|toute)",
    r"avec (?:chaque|tout|toute)", r"كل\s", r"خذ", r"إذا", r"اذا", r"مع كل",
]
MISLEADING_CODES = {"gratuit_avec_achat", "superlatif_non_prouvable", "promesse_illimitee", "sans_condition_trompeur"}


def detect_misleading(texte: str, offre: Offre | None = None) -> list[Alerte]:
    """Signale les formulations trompeuses d'un texte (demande ou texte généré)."""
    t = normalize(texte)
    alertes: list[Alerte] = []
    achat = bool(_find(CONDITION_ACHAT, t)) or (
        offre is not None and (
            offre.prix_ou_remise.type == "bogo"
            or any(_find(CONDITION_ACHAT, normalize(c)) for c in offre.conditions)))

    if (g := _find(GRATUIT, t)) and achat:
        alertes.append(Alerte(
            code="gratuit_avec_achat",
            message="« Gratuit » alors qu'un achat est exigé : reformulez (ex : « offert pour l'achat de… »).",
            extrait=g))
    if s := _find(SUPERLATIFS, t):
        alertes.append(Alerte(
            code="superlatif_non_prouvable",
            message="Superlatif difficile à prouver : retirez-le ou justifiez-le.", extrait=s))
    if i := _find(ILLIMITE, t):
        alertes.append(Alerte(
            code="promesse_illimitee",
            message="Promesse sans limite de durée ou de quantité : précisez les conditions.", extrait=i))
    if (c := _find(SANS_CONDITION, t)) and (achat or (offre is not None and offre.conditions)):
        alertes.append(Alerte(
            code="sans_condition_trompeur",
            message="« Sans condition » alors que l'offre comporte des conditions.", extrait=c))
    return alertes


# ---------------------------------------------------------------- anti-invention

_PCT = [r"%", r"٪", r"pour\s?cent", r"بالمائة", r"في المائة", r"بالمية"]
_BOGO = [r"offert", r"gratuit", r"هدية", r"مجان", r"بلاش", r"\bblech\b", r"\d\s*\+\s*\d",
         r"\d\s*pour\s*\d", r"\bfree\b", r"deuxième|2ème|2eme|seconde"]


def compute_a_completer(offre: Offre) -> list[str]:
    """Liste déterministe des champs absents (on ne croit pas la liste donnée par le modèle)."""
    todo = []
    if not offre.produits:
        todo.append("produits")
    pr = offre.prix_ou_remise
    if pr.type is None or (pr.type in ("prix", "pourcentage") and pr.valeur is None):
        todo.append("prix_ou_remise")
    if offre.date_debut is None:
        todo.append("date_debut")
    if offre.date_fin is None:
        todo.append("date_fin")
    return todo


def _tokens(text: str) -> set[str]:
    return {w[:4] for w in re.findall(r"\w+", normalize(text)) if len(w) >= 4}


def enforce_no_invention(offre: Offre, texte: str, today: date | None = None) -> tuple[Offre, list[Alerte]]:
    """Remet à « à compléter » toute valeur de l'offre absente de la demande du commerçant."""
    today = today or date.today()
    nums = extract_numbers(texte)
    t = normalize(texte)
    o = offre.model_copy(deep=True)
    alertes: list[Alerte] = []

    def alert(code: str, champ: str, message: str, extrait: str | None = None):
        alertes.append(Alerte(code=code, champ=champ, message=message, extrait=extrait))

    # --- prix / pourcentage
    pr = o.prix_ou_remise
    new_type, new_val = pr.type, pr.valeur
    if new_val is not None and new_val not in nums:
        alert("valeur_inventee", "prix_ou_remise",
              f"La valeur {new_val:g} n'apparaît pas dans votre demande : champ à compléter.", f"{new_val:g}")
        new_val = None
    if new_type == "pourcentage" and not _find(_PCT, t):
        alert("type_non_justifie", "prix_ou_remise", "Une remise en pourcentage n'est pas mentionnée dans votre demande.")
        new_type, new_val = None, None
    if new_type == "bogo" and not _find(_BOGO, t):
        alert("type_non_justifie", "prix_ou_remise", "Une offre « un produit offert » n'est pas mentionnée dans votre demande.")
        new_type, new_val = None, None
    o.prix_ou_remise = PrixOuRemise(type=new_type, valeur=new_val)

    # --- quantités des produits
    for p in o.produits:
        if p.quantite is not None and p.quantite not in nums:
            alert("valeur_inventee", "produits", f"La quantité {p.quantite:g} de « {p.nom} » n'apparaît pas dans votre demande.", f"{p.quantite:g}")
            p.quantite = None

    # --- titre : aucun nombre inconnu
    if o.titre:
        unknown = extract_numbers(o.titre) - nums - ({a + b for a in nums for b in nums} if o.prix_ou_remise.type == "bogo" else set())
        if unknown:
            alert("valeur_inventee", "titre", "Le titre contient un chiffre absent de votre demande : titre à compléter.", ", ".join(f"{u:g}" for u in sorted(unknown)))
            o.titre = None

    # --- dates
    ok_dates = allowed_dates(texte, today)
    for champ in ("date_debut", "date_fin"):
        d = getattr(o, champ)
        if d is not None and d not in ok_dates:
            alert("date_inventee", champ,
                  f"La date {d.isoformat()} ne peut pas être déduite de votre demande : champ à compléter.", d.isoformat())
            setattr(o, champ, None)
    if o.date_debut and o.date_fin and o.date_fin < o.date_debut:
        alert("dates_incoherentes", "date_fin", "La date de fin est avant la date de début.")

    # --- conditions : chiffres connus et au moins un mot présent dans la demande
    in_tokens = _tokens(texte)
    kept: list[str] = []
    for c in o.conditions:
        bad_num = extract_numbers(c) - nums
        if bad_num or not (_tokens(c) & in_tokens):
            alert("condition_inventee", "conditions", "Cette condition ne figure pas dans votre demande : supprimée.", c)
        else:
            kept.append(c)
    o.conditions = kept

    o.a_completer = compute_a_completer(o)
    return o, alertes


def check_texts(textes: Textes, offre: Offre, texte: str) -> list[Alerte]:
    """Contrôle des textes générés : valeurs inventées, formulations trompeuses, langues manquantes."""
    alertes: list[Alerte] = []
    allowed = set(extract_numbers(texte))
    pr = offre.prix_ou_remise
    if pr.valeur is not None:
        allowed.add(pr.valeur)
    allowed |= {p.quantite for p in offre.produits if p.quantite is not None}
    for d in (offre.date_debut, offre.date_fin):
        if d:
            allowed |= {float(d.day), float(d.month), float(d.year), float(d.year % 100)}
    if pr.type == "bogo":  # « 2 achetées 1 offerte » -> « la 3ème »
        allowed |= {a + b for a in list(allowed) for b in list(allowed) if a < 10 and b < 10}

    for lang, label in (("fr", "français"), ("ar", "arabe"), ("derja", "derja")):
        txt = getattr(textes, lang)
        if not txt.strip():
            alertes.append(Alerte(code="texte_manquant", champ=lang, message=f"Le texte en {label} est vide."))
            continue
        unknown = extract_numbers(txt) - allowed
        if unknown:
            alertes.append(Alerte(
                code="valeur_inventee_texte", champ=lang,
                message=f"Le texte en {label} contient un chiffre absent de votre demande.",
                extrait=", ".join(f"{u:g}" for u in sorted(unknown))))
        for a in detect_misleading(txt, offre):
            a.champ = lang
            alertes.append(a)
    return alertes


def dedupe(alertes: list[Alerte]) -> list[Alerte]:
    seen, out = set(), []
    for a in alertes:
        key = (a.code, a.champ, a.extrait)
        if key not in seen:
            seen.add(key)
            out.append(a)
    return out
