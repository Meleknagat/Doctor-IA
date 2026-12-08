"""Convert Rocketbox TGA textures to web-friendly WebP (run with any Python that has Pillow).
Usage: python scripts/convert-textures.py
"""
from pathlib import Path
from PIL import Image

ROOT = Path("assets-src/rocketbox")
OUT = Path("public/avatars")
AVATARS = [("nour", "Medical_Female_02", "f153"), ("adam", "Medical_Male_01", "m152"), ("lina", "Medical_Female_01", "f152")]
SIZES = {"head_color": 2048, "head_normal": 1024, "body_color": 1024, "body_normal": 1024, "opacity_color": 1024, "stetoskop_color": 512}

for aid, src, code in AVATARS:
    (OUT / aid).mkdir(parents=True, exist_ok=True)
    for name, size in SIZES.items():
        f = ROOT / src / f"{code}_{name}.tga"
        if not f.exists():
            continue
        im = Image.open(f)
        keep_alpha = name == "opacity_color" and im.mode == "RGBA"
        im = im.convert("RGBA" if keep_alpha else "RGB")
        if im.width > size:
            im = im.resize((size, size), Image.LANCZOS)
        out = OUT / aid / f"{name}.webp"
        im.save(out, "WEBP", quality=90 if "normal" in name else 84, method=6)
        print(f"{aid}/{name}: {im.mode} {im.size} {out.stat().st_size // 1024} KB")
