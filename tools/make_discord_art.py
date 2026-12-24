"""Баннер и заставка для Discord-сервера BeamHub.

Выход:
  docs/promo/beamhub-discord-banner.png   960×540  (Server Banner)
  docs/promo/beamhub-discord-splash.png  1920×1080 (Invite Splash)
  docs/promo/beamhub-discord-icon.png     512×512   (Server Icon)
"""
from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "docs" / "promo"
SHOT = ROOT / "docs" / "images-108.png"
ICON = ROOT / "beamhub-icon.png"
FONT_DIR = ROOT / "assets" / "fonts"
ACCENT = (255, 122, 26)
WHITE = (240, 242, 247)
MUTED = (154, 163, 180)
DIM = (110, 118, 134)
BG = (9, 10, 14)


def font(name: str, size: int) -> ImageFont.FreeTypeFont:
    try:
        return ImageFont.truetype(str(FONT_DIR / name), size)
    except Exception:  # noqa: BLE001
        return ImageFont.load_default()


def background(w: int, h: int) -> Image.Image:
    image = Image.new("RGB", (w, h), BG)
    d = ImageDraw.Draw(image)
    for y in range(h):
        k = y / max(1, h - 1)
        d.line([(0, y), (w, y)], fill=(int(8 + 7 * k), int(9 + 7 * k), int(13 + 11 * k)))
    glow = Image.new("RGB", (w, h), (0, 0, 0))
    g = ImageDraw.Draw(glow)
    g.ellipse([-w * 0.25, -h * 0.55, w * 0.75, h * 0.55], fill=(120, 58, 12))
    g.ellipse([w * 0.55, h * 0.5, w * 1.25, h * 1.35], fill=(52, 26, 8))
    glow = glow.filter(ImageFilter.GaussianBlur(max(w, h) * 0.14))
    return Image.blend(image, glow, 0.55)


def rounded_shot(width: int, radius: int = 22, border: int = 2) -> Image.Image:
    shot = Image.open(SHOT).convert("RGB")
    height = int(width * shot.height / shot.width)
    shot = shot.resize((width, height), Image.LANCZOS)
    mask = Image.new("L", (width, height), 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, width - 1, height - 1], radius, fill=255)
    card = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    card.paste(shot, (0, 0), mask)
    ImageDraw.Draw(card).rounded_rectangle([border, border, width - 1 - border, height - 1 - border],
                                           radius, outline=(56, 62, 78, 255), width=border)
    return card


def shadowed(canvas: Image.Image, card: Image.Image, x: int, y: int, blur: int) -> None:
    shadow = Image.new("RGBA", card.size, (0, 0, 0, 0))
    shadow.putalpha(card.getchannel("A").point(lambda a: int(a * 0.55)))
    pad = blur * 2
    sh = Image.new("RGBA", (card.width + pad * 2, card.height + pad * 2), (0, 0, 0, 0))
    sh.paste(shadow, (pad, pad))
    sh = sh.filter(ImageFilter.GaussianBlur(blur))
    canvas.alpha_composite(sh, (x - pad, y - pad + blur))
    canvas.alpha_composite(card, (x, y))


def make_banner() -> None:
    W, H = 960, 540
    canvas = background(W, H).convert("RGBA")
    d = ImageDraw.Draw(canvas)
    icon = Image.open(ICON).convert("RGBA").resize((96, 96), Image.LANCZOS)
    canvas.alpha_composite(icon, (54, 46))
    d.text((166, 52), "BeamHub", font=font("Inter-Bold.ttf", 58), fill=WHITE)
    d.text((168, 118), "каталог модов BeamNG.drive", font=font("Inter-Regular.ttf", 22), fill=MUTED)

    d.text((58, 178), "МОДЫ", font=font("Inter-Bold.ttf", 92), fill=WHITE)
    d.text((58, 274), "БЕЗ ТОРРЕНТОВ", font=font("Inter-Bold.ttf", 46), fill=ACCENT)
    d.text((60, 336), "2 500+ модов · готовые сборки", font=font("Inter-Regular.ttf", 22),
           fill=(200, 205, 215))
    d.text((60, 366), "автоустановка из «Загрузок»", font=font("Inter-Regular.ttf", 22),
           fill=(200, 205, 215))
    d.rounded_rectangle([58, 404, 450, 452], 14, fill=(28, 31, 40), outline=(52, 58, 72), width=2)
    d.text((78, 415), "github.com/Owiom/beamhub", font=font("Inter-Bold.ttf", 23), fill=WHITE)

    card = rounded_shot(490, 18, 2)
    # мягко уводим левый край скриншота в тень, чтобы не спорил с текстом
    shadowed(canvas, card, 466, 150, 16)
    grad = Image.new("RGBA", (150, card.height), (0, 0, 0, 0))
    gd = ImageDraw.Draw(grad)
    for x in range(150):
        alpha = int(235 * (1 - x / 150) ** 1.6)
        gd.line([(x, 0), (x, card.height)], fill=(9, 10, 14, alpha))
    canvas.alpha_composite(grad, (466, 150))
    canvas.convert("RGB").save(OUT / "beamhub-discord-banner.png")
    print("banner 960×540")


def make_splash() -> None:
    W, H = 1920, 1080
    canvas = background(W, H).convert("RGBA")
    card = rounded_shot(980, 26, 3)
    shadowed(canvas, card, 880, 226, 30)
    d = ImageDraw.Draw(canvas)
    icon = Image.open(ICON).convert("RGBA").resize((132, 132), Image.LANCZOS)
    canvas.alpha_composite(icon, (108, 150))
    d.text((264, 156), "BeamHub", font=font("Inter-Bold.ttf", 96), fill=WHITE)
    d.text((268, 266), "моды BeamNG.drive", font=font("Inter-Regular.ttf", 38), fill=MUTED)

    d.text((106, 396), "БЕЗ", font=font("Inter-Bold.ttf", 120), fill=WHITE)
    d.text((106, 536), "ТОРРЕНТОВ", font=font("Inter-Bold.ttf", 100), fill=ACCENT)
    d.text((110, 700), "2 500+ модов · готовые сборки", font=font("Inter-Regular.ttf", 30),
           fill=(205, 210, 220))
    d.text((110, 742), "автоустановка из «Загрузок»", font=font("Inter-Regular.ttf", 30),
           fill=(205, 210, 220))
    d.rounded_rectangle([108, 810, 744, 886], 22, fill=ACCENT)
    d.text((140, 826), "github.com/Owiom/beamhub", font=font("Inter-Bold.ttf", 40), fill=(17, 19, 24))
    d.text((112, 944), "Windows 10/11 · бесплатно · портативно · открытый код",
           font=font("Inter-Regular.ttf", 30), fill=DIM)
    canvas.convert("RGB").save(OUT / "beamhub-discord-splash.png")
    print("splash 1920×1080")


def make_icon() -> None:
    icon = Image.open(ICON).convert("RGBA")
    # лёгкий тёмный кант, чтобы оранжевый квадрат читался на светлой теме Discord
    canvas = Image.new("RGBA", (560, 560), (0, 0, 0, 0))
    canvas.alpha_composite(icon.resize((512, 512), Image.LANCZOS), (24, 24))
    canvas.save(OUT / "beamhub-discord-icon.png")
    print("icon 512×512")


if __name__ == "__main__":
    make_banner()
    make_splash()
    make_icon()
