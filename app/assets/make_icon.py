"""Ritar VYRE-ikonen med samma former som mark() i src/paint.blood."""
from PIL import Image, ImageDraw
import os
here = os.path.dirname(os.path.abspath(__file__)); images = []
for n in (16, 20, 24, 32, 40, 48, 64, 128, 256):
    k = 8; s = n * k; im = Image.new('RGBA', (s, s), (0, 0, 0, 0)); d = ImageDraw.Draw(im); m = 0 if n < 32 else s * 3 // 100; w = s - 2 * m; y = m + w * 6 // 100
    p = lambda *q: [(m + w * a / 100, y + w * b / 100) for a, b in q]
    d.polygon(p((0, 0), (32, 0), (59, 65), (50, 88), (38, 88)), fill=(0xb2, 0x38, 0x39, 255)); d.polygon(p((67, 0), (100, 0), (60, 88), (38, 88)), fill=(0xe6, 0x56, 0x44, 255))
    images.append(im.resize((n, n), Image.LANCZOS))
images[-1].save(os.path.join(here, 'vyre.ico'), sizes=[i.size for i in images], append_images=images[:-1])
