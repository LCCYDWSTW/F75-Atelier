# -*- coding: utf-8 -*-
"""生成 F75 Atelier 图标（多尺寸 .ico）。"""
from PIL import Image, ImageDraw
import os

def draw(size):
    S = size * 4
    im = Image.new('RGBA', (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    # 圆角深色底
    r = int(S * 0.22)
    d.rounded_rectangle([0, 0, S - 1, S - 1], radius=r, fill=(36, 37, 38, 255))
    # 键帽网格
    mint = (133, 201, 196, 255)
    pad = int(S * 0.18)
    gap = int(S * 0.055)
    cw = (S - pad * 2 - gap * 4) / 5
    ch = cw * 0.8
    top = int(S * 0.26)
    for row in range(3):
        for col in range(5):
            x = pad + col * (cw + gap)
            y = top + row * (ch + gap * 0.8)
            fill = mint if (row + col) % 3 == 0 else (70, 78, 80, 255)
            d.rounded_rectangle([x, y, x + cw, y + ch], radius=int(cw * 0.22), fill=fill)
    # 底部亮条
    d.rounded_rectangle([pad, S - int(S * 0.2), S - pad, S - int(S * 0.14)],
                        radius=int(S * 0.03), fill=mint)
    return im.resize((size, size), Image.LANCZOS)

sizes = [16, 24, 32, 48, 64, 128, 256]
imgs = [draw(s) for s in sizes]
out = r'<repo>\src\F75.Tray\app.ico'
imgs[-1].save(out, format='ICO', sizes=[(s, s) for s in sizes])
print('saved', out, os.path.getsize(out))
imgs[-1].save(r'<repo>\evidence\app-icon-256.png')
