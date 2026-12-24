"""Широкий баннер 1200×630 для соцсетей."""
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
SHOT = ROOT / "docs" / "images-108.png"
OUT = ROOT / "docs" / "promo" / "banner-wide.png"
FONT_DIR = ROOT / "assets" / "fonts"

W, H = 1200, 630
bg = Image.new("RGB", (W, H), (9, 10, 14))
d = ImageDraw.Draw(bg)
for y in range(H):
    k = y / H
    d.line([(0, y), (W, y)], fill=(int(8 + 8 * k), int(9 + 8 * k), int(13 + 12 * k)))


def font(name: str, size: int) -> ImageFont.FreeTypeFont:
    try:
        return ImageFont.truetype(str(FONT_DIR / name), size)
    except Exception:  # noqa: BLE001
        return ImageFont.load_default()


shot = Image.open(SHOT).convert("RGB")
shot_w = 700
shot_h = int(shot_w * shot.height / shot.width)
shot = shot.resize((shot_w, shot_h), Image.LANCZOS)
mask = Image.new("L", (shot_w, shot_h), 0)
ImageDraw.Draw(mask).rounded_rectangle([0, 0, shot_w - 1, shot_h - 1], 18, fill=255)
bg.paste(shot, (W - shot_w - 30, (H - shot_h) // 2), mask)
d = ImageDraw.Draw(bg)
d.rounded_rectangle([W - shot_w - 30, (H - shot_h) // 2, W - 30, (H + shot_h) // 2],
                    18, outline=(50, 56, 70), width=2)

d.text((48, 96), "BeamHub", font=font("Inter-Bold.ttf", 74), fill=(240, 242, 247))
d.text((50, 186), "моды BeamNG.drive", font=font("Inter-Regular.ttf", 38), fill=(154, 163, 180))
d.text((50, 268), "БЕЗ ТОРРЕНТОВ", font=font("Inter-Bold.ttf", 52), fill=(255, 122, 26))
d.text((50, 356), "2 500+ модов · сборки · автоустановка", font=font("Inter-Regular.ttf", 26),
       fill=(200, 205, 215))
d.rounded_rectangle([48, 428, 520, 500], 20, fill=(255, 122, 26))
d.text((78, 444), "github.com/Owiom/beamhub", font=font("Inter-Bold.ttf", 30), fill=(17, 19, 24))
d.text((50, 530), "Windows 10/11 · бесплатно · портативный", font=font("Inter-Regular.ttf", 24),
       fill=(120, 128, 146))

bg.save(OUT)
print("баннер:", OUT)
