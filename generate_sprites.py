"""
精灵图生成器 — 从一张猫图自动生成所有状态的多帧精灵

用法：
    python generate_sprites.py 你的猫图.png

会在 assets/cat/ 下生成所有需要的帧。
"""

import sys
import os
from PIL import Image, ImageOps, ImageEnhance, ImageDraw

OUT_DIR = 'assets/cat'


def generate_all(source_path):
    os.makedirs(OUT_DIR, exist_ok=True)

    base = Image.open(source_path).convert('RGBA')

    # 等比缩放到 100px 宽
    w, h = base.size
    if w > 100:
        ratio = 100 / w
        base = base.resize((100, int(h * ratio)), Image.LANCZOS)
        w, h = base.size

    print(f'原始尺寸 → 缩放后: {w}×{h}px')

    # ── idle: 2帧，轻微呼吸 ──
    print('生成 idle...')
    base.save(f'{OUT_DIR}/idle_0.png')
    # idle_1: 轻微压扁（模拟呼吸）
    idle1 = base.resize((w, int(h * 0.96)), Image.LANCZOS)
    canvas = Image.new('RGBA', (w, h), (0, 0, 0, 0))
    canvas.paste(idle1, (0, int(h * 0.04)))
    canvas.save(f'{OUT_DIR}/idle_1.png')

    # ── sleep: 2帧，变暗 + 微旋转 ──
    print('生成 sleep...')
    enhancer = ImageEnhance.Brightness(base)
    dark = enhancer.enhance(0.55)
    dark.save(f'{OUT_DIR}/sleep_0.png')
    # sleep_1: 再暗一点
    darker = enhancer.enhance(0.45)
    darker.save(f'{OUT_DIR}/sleep_1.png')

    # ── happy: 2帧，变亮 ──
    print('生成 happy...')
    bright = enhancer.enhance(1.25)
    bright.save(f'{OUT_DIR}/happy_0.png')
    # happy_1: 偏暖
    warm = Image.new('RGBA', (w, h), (255, 240, 200, 0))
    happy1 = Image.alpha_composite(bright, warm)
    overlay = Image.new('RGBA', (w, h), (255, 220, 150, 40))
    happy1 = Image.alpha_composite(happy1, overlay)
    happy1.save(f'{OUT_DIR}/happy_1.png')

    # ── surprised: 1帧，放大 ──
    print('生成 surprised...')
    big_w, big_h = int(w * 1.1), int(h * 1.1)
    surprised = base.resize((big_w, big_h), Image.LANCZOS)
    canvas = Image.new('RGBA', (big_w, big_h), (0, 0, 0, 0))
    canvas.paste(surprised, (0, 0))
    canvas.save(f'{OUT_DIR}/surprised_0.png')

    # ── working: 1帧，画一顶小红帽 ──
    print('生成 working...')
    working = base.copy()
    draw = ImageDraw.Draw(working)
    # 简单画个三角形帽子在顶部
    hat_x = w // 2
    hat_y = 5
    hat_w = 16
    hat_h = 22
    # 帽身（红色三角形）
    draw.polygon([
        (hat_x - hat_w, hat_y + hat_h),
        (hat_x, hat_y),
        (hat_x + hat_w, hat_y + hat_h),
    ], fill=(220, 50, 50, 255))
    # 帽顶小球
    draw.ellipse([
        hat_x - 4, hat_y - 6,
        hat_x + 4, hat_y + 2,
    ], fill=(255, 255, 255, 255))
    working.save(f'{OUT_DIR}/working_0.png')

    print(f'\n✅ 完成！已生成到 {OUT_DIR}/ 目录：')
    for f in sorted(os.listdir(OUT_DIR)):
        print(f'   {f}')


if __name__ == '__main__':
    if len(sys.argv) < 2:
        print('用法: python generate_sprites.py <你的猫图.png>')
        print('示例: python generate_sprites.py my_cat.png')
        sys.exit(1)

    source = sys.argv[1]
    if not os.path.exists(source):
        print(f'找不到文件: {source}')
        sys.exit(1)

    generate_all(source)
