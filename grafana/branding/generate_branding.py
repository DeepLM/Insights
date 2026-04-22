"""
Generate all Grafana branding assets from the DeepLM source logo.
Run this script to create favicon, icons, and SVG variants.

Usage:
    python generate_branding.py [output_dir]

Output directory defaults to ./output/
The generated files should be placed in Grafana's public/img/ directory.
"""

import base64
import sys
from pathlib import Path

try:
    from PIL import Image
except ImportError:
    print("Pillow is required: pip install Pillow")
    sys.exit(1)

SCRIPT_DIR = Path(__file__).resolve().parent
SRC_LOGO = SCRIPT_DIR / "deeplm_logo_source.png"
OUT_DIR = Path(sys.argv[1]) if len(sys.argv) > 1 else SCRIPT_DIR / "output"


def generate():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    img = Image.open(SRC_LOGO)

    # ── Raster logos ─────────────────────────────────────────────────────
    sizes = {
        "fav32.png": (64, 64),
        "apple-touch-icon.png": (180, 180),
        "deeplm_logo.png": (512, 512),
        "logo_transparent_200x75.png": (200, 75),
        "logo_transparent_200x.png": (200, 200),
        "logo_transparent_400x.png": (400, 400),
    }

    for name, size in sizes.items():
        resized = img.copy()
        resized.thumbnail(size, Image.LANCZOS)
        canvas = Image.new("RGBA", size, (0, 0, 0, 0))
        offset = ((size[0] - resized.width) // 2, (size[1] - resized.height) // 2)
        canvas.paste(resized, offset)
        canvas.save(OUT_DIR / name)
        print(f"  Generated {name} ({size[0]}x{size[1]})")

    # ── SVG with embedded PNG ────────────────────────────────────────────
    icon_img = img.copy()
    icon_img.thumbnail((256, 256), Image.LANCZOS)
    import io
    buf = io.BytesIO()
    icon_img.save(buf, format="PNG")
    b64 = base64.b64encode(buf.getvalue()).decode()

    icon_svg = f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 256 256">
  <image width="256" height="256" href="data:image/png;base64,{b64}"/>
</svg>'''

    # Text logo SVG (wider)
    text_img = img.copy()
    text_img.thumbnail((400, 100), Image.LANCZOS)
    buf2 = io.BytesIO()
    text_img.save(buf2, format="PNG")
    b64_text = base64.b64encode(buf2.getvalue()).decode()

    text_svg = f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 400 100">
  <image width="400" height="100" href="data:image/png;base64,{b64_text}"/>
</svg>'''

    svg_files = {
        "grafana_icon.svg": icon_svg,
        "grafana_mask_icon.svg": icon_svg,
        "grafana_mask_icon_white.svg": icon_svg,
        "grafana_text_logo-light.svg": text_svg,
        "grafana_text_logo_light.svg": text_svg,
        "grafana_text_logo-dark.svg": text_svg,
        "grafana_text_logo_dark.svg": text_svg,
        "grafana_typelogo.svg": text_svg,
    }

    for name, content in svg_files.items():
        (OUT_DIR / name).write_text(content)
        print(f"  Generated {name}")

    print(f"\nAll branding assets generated in {OUT_DIR}/")
    print("Copy these files to your Grafana public/img/ directory.")


if __name__ == "__main__":
    generate()
