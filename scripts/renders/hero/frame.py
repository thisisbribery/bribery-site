#!/usr/bin/env python3
"""Put a Companion screenshot (from shot.py, 2880x1920) into the tablet frame the hero renders use.

  python3 frame.py <screen.png> <name>    writes ~/dev/bribery-site/assets/companion/hero-<name>.webp and -sm.webp
"""
import io, os, sys, pathlib
from PIL import Image
from playwright.sync_api import sync_playwright

HERE = pathlib.Path(__file__).resolve().parent
DST = HERE.parents[2] / "assets" / "companion"
screen, name = os.path.abspath(sys.argv[1]), sys.argv[2]
with sync_playwright() as p:
    b = p.chromium.launch()
    pg = b.new_page(viewport={"width": 1600, "height": 1148}, device_scale_factor=2)
    pg.goto((HERE / "frame.html").as_uri() + "#" + pathlib.Path(screen).as_uri())
    pg.wait_for_function("document.getElementById('s').complete && document.getElementById('s').naturalWidth > 0")
    png = pg.screenshot(omit_background=True)
    b.close()
im = Image.open(io.BytesIO(png)).convert("RGBA")
im.resize((1600, 1148), Image.LANCZOS).save(DST / f"hero-{name}.webp", "WEBP", quality=86, method=6)
im.resize((900, 646), Image.LANCZOS).save(DST / f"hero-{name}-sm.webp", "WEBP", quality=84, method=6)
print("wrote", DST / f"hero-{name}.webp")
