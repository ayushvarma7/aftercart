"""Assemble docs/img/slides/*.png into the README carousel (docs/img/carousel.gif).

Each slide gets a caption bar; the loop advances on its own. Run via `make screenshots`.
"""

from __future__ import annotations

import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[2]
SLIDES = ROOT / "docs" / "img" / "slides"
OUT = ROOT / "docs" / "img" / "carousel.gif"
W, H, BAR = 960, 600, 56
SECONDS = 3.2

CAPTIONS = {
    "01-store": "1. A fictional store (light theme): browse and add to cart",
    "02-cart": "2. Cart with quantity steppers, promo codes and an inline Cart Boost add-on",
    "03-checkout": "3. Multi-step checkout: contact, address, delivery, payment",
    "04-payment": "4. Payment step with a Pay Perk that lowers this order's total",
    "05-processing": "5. The decision is made in milliseconds while the payment completes",
    "06-confirmation": '6. Confirmation: one offer, plus "Why this offer?"',
    "07-learn": "7. Watch it learn: one answer moves the model",
    "08-insights": "8. Insights: lift, calibration and model health",
}
FONTS = [
    "/System/Library/Fonts/Helvetica.ttc",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "/usr/share/fonts/dejavu/DejaVuSans-Bold.ttf",
]


def font(size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    for f in FONTS:
        if Path(f).exists():
            return ImageFont.truetype(f, size)
    return ImageFont.load_default()


def frame(path: Path) -> Image.Image:
    img = Image.open(path).convert("RGB")
    # cover the area above the caption bar, anchored at the top
    area_h = H - BAR
    scale = max(W / img.width, area_h / img.height)
    img = img.resize(
        (round(img.width * scale), round(img.height * scale)), Image.Resampling.LANCZOS
    )
    img = img.crop((0, 0, W, area_h))
    canvas = Image.new("RGB", (W, H), (15, 23, 42))
    canvas.paste(img, (0, 0))
    d = ImageDraw.Draw(canvas)
    d.text(
        (20, area_h + BAR // 2),
        CAPTIONS.get(path.stem, path.stem),
        fill="white",
        font=font(20),
        anchor="lm",
    )
    return canvas


def main() -> int:
    files = sorted(SLIDES.glob("*.png"))
    if not files:
        print(f"no slides in {SLIDES}", file=sys.stderr)
        return 1
    frames = [frame(f) for f in files]
    pal = [
        f.quantize(colors=128, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE)
        for f in frames
    ]
    pal[0].save(
        OUT,
        save_all=True,
        append_images=pal[1:],
        duration=int(SECONDS * 1000),
        loop=0,
        optimize=True,
    )
    print(f"{OUT.relative_to(ROOT)}: {len(frames)} slides, {OUT.stat().st_size / 1e6:.2f} MB")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
