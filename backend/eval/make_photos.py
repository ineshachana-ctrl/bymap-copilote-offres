"""Crée les 10 images fictives de l'évaluation photo (affiches, menu, étiquettes de prix).
    python -m eval.make_photos
Toutes les images sont dessinées ici : aucune n'est copiée d'ailleurs. Les valeurs attendues
sont dans eval/photos.json. Polices : Arial si présente, sinon DejaVu, sinon police par défaut."""
import os
import random

from PIL import Image, ImageDraw, ImageFilter, ImageFont

OUT = os.path.join(os.path.dirname(__file__), "photos")
W, H = 900, 600
FONTS = ["arialbd.ttf", "Arial Bold.ttf", "DejaVuSans-Bold.ttf", "LiberationSans-Bold.ttf"]


def font(size):
    for name in FONTS:
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    return ImageFont.load_default(size)


def poster(name, bg, ink, lines, tweak=None):
    img = Image.new("RGB", (W, H), bg)
    d = ImageDraw.Draw(img)
    d.rectangle([20, 20, W - 20, H - 20], outline=ink, width=6)
    y = 60
    for text, size in lines:
        f = font(size)
        w = d.textlength(text, font=f)
        d.text(((W - w) / 2, y), text, font=f, fill=ink)
        y += int(size * 1.45)
    if tweak:
        img = tweak(img)
    img.save(os.path.join(OUT, name))


def photo_like(img):  # étiquette photographiée de travers, légèrement floue
    img = img.rotate(4, expand=True, fillcolor=(235, 235, 235)).filter(ImageFilter.GaussianBlur(1.1))
    return img.resize((W, int(img.height * W / img.width)))


def noisy(img):  # faible contraste + bruit de capteur
    px = img.load()
    rnd = random.Random(7)
    for x in range(img.width):
        for y in range(img.height):
            r, g, b = px[x, y]
            n = rnd.randint(-28, 28)
            px[x, y] = (max(0, min(255, r + n)), max(0, min(255, g + n)), max(0, min(255, b + n)))
    return img.filter(ImageFilter.GaussianBlur(0.6))


IMAGES = [
    ("p01.png", (255, 240, 200), (150, 30, 20),
     [("PIZZERIA SIDI BOU", 44), ("2 PIZZAS THON ACHETÉES", 54), ("= 1 OFFERTE", 70), ("Du 24 au 31 décembre 2026", 40)], None),
    ("p02.png", (250, 250, 245), (40, 40, 40), [("Café crème", 80), ("2,500 DT", 120)], None),
    ("p03.png", (230, 240, 255), (20, 40, 110),
     [("LIBRAIRIE EL KITAB", 40), ("-30%", 130), ("sur tous les livres de poche", 44), ("jusqu'au 15 janvier 2027", 40)], None),
    ("p04.png", (255, 225, 150), (90, 20, 10),
     [("MENU BURGER", 80), ("burger + frites + boisson", 44), ("12 DT", 130)], None),
    ("p05.png", (255, 215, 215), (140, 0, 0),
     [("BURGER GRATUIT", 90), ("pour tout menu acheté", 50)], None),
    ("p06.png", (235, 235, 235), (0, 90, 60),
     [("LE MOINS CHER DE TUNISIE !", 52), ("Jean slim", 80), ("49 DT", 120)], None),
    ("p07.png", (220, 235, 245), (10, 50, 90),
     [("SOLDES D'HIVER", 90), ("sur toute la collection", 48)], None),
    ("p08.png", (245, 245, 245), (30, 30, 30), [("Croissant", 90), ("1,200 DT", 120)], photo_like),
    ("p09.png", (225, 245, 225), (20, 80, 30),
     [("ABONNEMENT MENSUEL", 60), ("60 DT", 130), ("Inscription jusqu'au 31/01/2027", 40)], None),
    ("p10.png", (200, 200, 205), (120, 120, 130), [("LUNETTES", 90), ("2e paire à -50%", 70)], noisy),
]

if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    for name, bg, ink, lines, tweak in IMAGES:
        poster(name, bg, ink, lines, tweak)
    print(f"{len(IMAGES)} images écrites dans {OUT}")