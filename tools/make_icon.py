"""Generate the PocketPad app icon (PNG + multi-size ICO)."""

from pathlib import Path

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent.parent
ASSETS = ROOT / "assets"
ASSETS.mkdir(parents=True, exist_ok=True)

SIZE = 1024
image = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))
draw = ImageDraw.Draw(image)

# Dark rounded tile with a faint rim.
draw.rounded_rectangle(
    (32, 32, SIZE - 32, SIZE - 32),
    radius=230,
    fill=(5, 6, 10, 255),
    outline=(255, 255, 255, 36),
    width=10,
)

# Cyan + violet pads, matching the PocketPad palette.
draw.ellipse((188, 330, 508, 650), fill=(34, 211, 238, 255))
draw.ellipse((516, 330, 836, 650), fill=(192, 132, 252, 255))

# Small highlight dots so the icon reads at 16px.
draw.ellipse((276, 406, 348, 478), fill=(255, 255, 255, 70))
draw.ellipse((604, 406, 676, 478), fill=(255, 255, 255, 70))

icon = image.resize((256, 256), Image.Resampling.LANCZOS)
icon.save(ASSETS / "pocketpad.png")
icon.save(
    ASSETS / "pocketpad.ico",
    sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)],
)
print(f"Wrote {ASSETS / 'pocketpad.ico'}")
