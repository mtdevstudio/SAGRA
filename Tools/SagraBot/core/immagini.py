"""Immagini generate al volo con Pillow: card di benvenuto e card del livello (stile sagra)."""
import io
import math
import os

from PIL import Image, ImageDraw, ImageFilter, ImageFont

FONT = os.path.join(os.path.dirname(os.path.dirname(__file__)), "assets", "LilitaOne-Regular.ttf")
CREMA = (255, 237, 199)
ORO = (220, 165, 76)
SCURO = (28, 16, 8)
COLORI = [(242, 64, 51), (255, 199, 56), (74, 143, 216), (115, 217, 89), (255, 237, 199)]


def _font(sz):
    try:
        return ImageFont.truetype(FONT, sz)
    except OSError:
        return ImageFont.load_default()


def _sfondo(w, h):
    img = Image.new("RGB", (w, h), (40, 24, 14))
    px = ImageDraw.Draw(img)
    for y in range(h):          # sfumatura calda dall'alto
        t = y / h
        c = tuple(int(a * (1 - t) + b * t) for a, b in zip((92, 48, 22), (34, 19, 10)))
        px.line([(0, y), (w, y)], fill=c)
    glow = Image.new("L", (w, h), 0)
    ImageDraw.Draw(glow).ellipse([w * 0.15, -h * 0.6, w * 0.85, h * 0.9], fill=110)
    glow = glow.filter(ImageFilter.GaussianBlur(80))
    arancio = Image.new("RGB", (w, h), (232, 133, 58))
    img = Image.composite(arancio, img, glow)
    return img


def _festone(d: ImageDraw.ImageDraw, w, y0=18, sag=26, n=14):
    pts = [(w * i / 100, y0 + sag * math.sin(math.pi * i / 100)) for i in range(101)]
    d.line(pts, fill=SCURO, width=5)
    for i in range(n):
        t = (i + 0.5) / n
        x, y = w * t, y0 + sag * math.sin(math.pi * t)
        d.polygon([(x - 17, y), (x + 17, y), (x, y + 30)], fill=SCURO)
        d.polygon([(x - 13, y + 2), (x + 13, y + 2), (x, y + 25)], fill=COLORI[i % len(COLORI)])


def _avatar_tondo(dati: bytes, lato: int):
    av = Image.open(io.BytesIO(dati)).convert("RGBA").resize((lato, lato))
    mask = Image.new("L", (lato, lato), 0)
    ImageDraw.Draw(mask).ellipse([0, 0, lato, lato], fill=255)
    av.putalpha(mask)
    return av


def _testo_contornato(d, xy, testo, font, fill=CREMA, contorno=SCURO, sw=4, anchor="la"):
    d.text(xy, testo, font=font, fill=fill, stroke_width=sw, stroke_fill=contorno, anchor=anchor)


def _taglia(d, testo, font, maxw):
    while d.textlength(testo, font=font) > maxw and len(testo) > 3:
        testo = testo[:-2]
    return testo


def card_benvenuto(avatar: bytes, nome: str, numero: int, titolo: str = "BENVENUTO ALLA SAGRA!") -> io.BytesIO:
    w, h = 1100, 380
    img = _sfondo(w, h).convert("RGBA")
    d = ImageDraw.Draw(img)
    _festone(d, w)
    # avatar con cornice dorata
    lato = 210
    cx, cy = 190, 215
    d.ellipse([cx - lato / 2 - 10, cy - lato / 2 - 10, cx + lato / 2 + 10, cy + lato / 2 + 10], fill=SCURO)
    d.ellipse([cx - lato / 2 - 6, cy - lato / 2 - 6, cx + lato / 2 + 6, cy + lato / 2 + 6], fill=ORO)
    try:
        img.alpha_composite(_avatar_tondo(avatar, lato), (int(cx - lato / 2), int(cy - lato / 2)))
    except Exception:
        pass
    _testo_contornato(d, (340, 120), titolo, _font(58), fill=ORO, sw=5)
    _testo_contornato(d, (340, 195), _taglia(d, nome, _font(72), 720), _font(72), sw=5)
    _testo_contornato(d, (342, 290), f"Sei il paesano numero {numero} 🍲".replace(" 🍲", ""), _font(36), fill=CREMA, sw=3)
    out = io.BytesIO()
    img.convert("RGB").save(out, "PNG")
    out.seek(0)
    return out


def card_livello(avatar: bytes, nome: str, livello: int, xp: int, xp_liv: int, xp_prossimo: int, posizione: int,
                 monete: int) -> io.BytesIO:
    w, h = 1000, 300
    img = _sfondo(w, h).convert("RGBA")
    d = ImageDraw.Draw(img)
    _festone(d, w, y0=8, sag=16, n=12)
    lato = 170
    cx, cy = 140, 160
    d.ellipse([cx - lato / 2 - 7, cy - lato / 2 - 7, cx + lato / 2 + 7, cy + lato / 2 + 7], fill=ORO)
    try:
        img.alpha_composite(_avatar_tondo(avatar, lato), (int(cx - lato / 2), int(cy - lato / 2)))
    except Exception:
        pass
    _testo_contornato(d, (260, 70), _taglia(d, nome, _font(52), 470), _font(52), sw=4)
    _testo_contornato(d, (960, 70), f"LV {livello}", _font(64), fill=ORO, sw=5, anchor="ra")
    _testo_contornato(d, (262, 140), f"#{posizione} in classifica   ·   {monete} monete", _font(30), fill=CREMA, sw=3)
    # barra xp
    x0, y0, x1, y1 = 260, 200, 960, 245
    tot = max(1, xp_prossimo - xp_liv)
    k = max(0.0, min(1.0, (xp - xp_liv) / tot))
    d.rounded_rectangle([x0 - 4, y0 - 4, x1 + 4, y1 + 4], radius=26, fill=SCURO)
    d.rounded_rectangle([x0, y0, x1, y1], radius=22, fill=(70, 45, 28))
    if k > 0.02:
        d.rounded_rectangle([x0, y0, x0 + (x1 - x0) * k, y1], radius=22, fill=ORO)
    _testo_contornato(d, ((x0 + x1) / 2, (y0 + y1) / 2), f"{xp - xp_liv} / {tot} XP", _font(28), sw=3, anchor="mm")
    out = io.BytesIO()
    img.convert("RGB").save(out, "PNG")
    out.seek(0)
    return out
