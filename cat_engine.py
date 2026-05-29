"""
猫引擎 — 支持 PNG 精灵图 + Canvas 绘制降级
"""

import math
import os
import random
import sys
import time
import tkinter as tk

# PNG 支持（需要 Pillow）
try:
    from PIL import Image, ImageOps, ImageTk
    HAS_PIL = True
except ImportError:
    HAS_PIL = False


# ── 猫的调色盘（Canvas 绘制降级时使用）────────────────────
CAT_SKIN   = '#F5C6A0'
CAT_FUR    = '#FAD4B5'
CAT_BELLY  = '#FDE8D5'
CAT_STRIPE = '#E8B88A'
CAT_NOSE   = '#F0A8A8'
CAT_EAR_IN = '#FAD4D4'
CAT_EYE    = '#5A3A1A'
CAT_PAW    = '#FFFFFF'


class CatEngine:
    def __init__(self, canvas, win_w, win_h, transparent_color, dpi_scale=1.0):
        self.canvas = canvas
        self.win_w = win_w
        self.win_h = win_h
        self.transparent = transparent_color
        self.dpi_scale = dpi_scale

        # 位置
        self.x = win_w - int(220 * dpi_scale)
        self.y = win_h - int(150 * dpi_scale)
        self.direction = 1  # 1=右, -1=左

        # 状态
        self.state = 'idle'
        self.mood = 'neutral'
        self.anim_frame = 0
        self.anim_timer = 0
        self.frame_interval = 300  # ms per frame for sprites

        # 尾巴
        self.tail_phase = 0
        self._tail_speed = 0.04

        # 呼吸
        self.breath_phase = 0

        # 眨眼
        self.blink_timer = 0
        self.blink_interval = 3000 + random.randint(0, 4000)
        self.is_blinking = False

        # 耳朵
        self.ear_wiggle = 0

        # 待机
        self.idle_timer = 0
        self.idle_action_interval = 5000 + random.randint(0, 8000)

        # Zzz
        self._zzz_items = []

        # 工作帽弹跳
        self._hat_bounce = 0

        # 图片精灵
        self._sprite_renderer = None
        # 兼容 PyInstaller 打包后的资源路径
        if getattr(sys, 'frozen', False):
            base = sys._MEIPASS
        else:
            base = os.path.dirname(os.path.abspath(__file__))
        assets_dir = os.path.join(base, 'assets', 'cat')

        if HAS_PIL:
            self._sprite_renderer = SpriteLoader.load(assets_dir, dpi_scale)
            if self._sprite_renderer:
                # 有图片就用图片模式
                self._render = self._render_sprite
                self._img_id = None
            else:
                self._render = self._render_canvas
        else:
            self._render = self._render_canvas

    # ── 动画循环 ───────────────────────────────────────────
    def start(self):
        self._animate()

    def _animate(self):
        self.update(16)
        self._render()
        self.canvas.after(16, self._animate)

    def update(self, dt):
        self._update_idle(dt)
        self._update_blink(dt)
        self._update_tail()
        self._update_breath()
        self._update_emotion_timeout()

        self.anim_timer += dt
        interval = self.frame_interval if self._sprite_renderer else 180
        if self.anim_timer > interval:
            self.anim_timer = 0
            self.anim_frame = (self.anim_frame + 1) % 4

    # ── 图片渲染 ───────────────────────────────────────────
    def _render_sprite(self):
        """使用 PNG 精灵图渲染"""
        self.canvas.delete('cat')

        # 获取当前状态帧
        frame_count = self._sprite_renderer.frame_count(self.state)
        f = self.anim_frame % max(frame_count, 1)
        img = self._sprite_renderer.get_frame(self.state, f, self.direction)

        if img:
            cx, cy = self.x, self.y

            # 呼吸动画：轻微上下浮动
            breath_y = math.sin(self.breath_phase) * 2

            # 开心时跳一跳
            bounce = 0
            if self.state == 'happy':
                bounce = abs(math.sin(time.time() * 8)) * 8

            self._img_id = self.canvas.create_image(
                cx, cy - 20 + breath_y - bounce,
                image=img, anchor='s', tags='cat',
            )

        # Zzz（睡觉时）
        if self.state == 'sleep':
            self._draw_zzz_sprite()

        # 帽子（工作时）
        if self.state == 'working':
            self._hat_bounce = math.sin(time.time() * 4) * 2
            hat_img = self._sprite_renderer.get_frame('working', 0, self.direction)
            if hat_img is None:
                self._draw_hat_sprite()

        self.canvas.tag_raise('bubble')

    def _draw_zzz_sprite(self):
        if random.random() < 0.03:
            self._zzz_items.append({
                'x': self.x + 20, 'y': self.y - 55,
                'vy': -0.5, 'life': 1.0,
            })
        for z in self._zzz_items:
            z['y'] += z['vy']
            z['life'] -= 0.006
            if z['life'] > 0:
                font_size = int(10 + (1 - z['life']) * 6)
                color = f'#{int(0x7e * z["life"]):02x}{int(0xb8 * z["life"]):02x}{int(0xda * z["life"]):02x}'
                self.canvas.create_text(
                    z['x'], z['y'], text='Z',
                    fill=color, font=('Segoe UI', font_size), tags='cat',
                )
        self._zzz_items = [z for z in self._zzz_items if z['life'] > 0]

    def _draw_hat_sprite(self):
        """没有帽子图片时的 Canvas 降级帽子"""
        bob = self._hat_bounce
        hx, hy = self.x + 18 * self.direction, self.y - 80 + bob
        self.canvas.create_polygon(
            hx - 7, hy + 2, hx - 2, hy - 12,
            hx + 4, hy - 14, hx + 8, hy - 12,
            hx + 7, hy + 2,
            fill='#e74c3c', tags='cat',
        )

    # ── Canvas 绘制渲染（降级方案）─────────────────────────
    def _render_canvas(self):
        self.canvas.delete('cat')
        cx, cy = self.x, self.y

        if self.state == 'sleep':
            self._draw_sleeping(cx, cy)
            self._draw_zzz_canvas(cx, cy)
            self.canvas.tag_raise('bubble')
            return

        self._draw_shadow(cx, cy)
        self._draw_tail(cx, cy)
        self._draw_body(cx, cy)
        self._draw_legs(cx, cy)
        self._draw_head(cx, cy)
        self._draw_ears(cx, cy)
        self._draw_face(cx, cy)

        if self.state == 'working':
            self._hat_bounce = math.sin(time.time() * 4) * 2
            self._draw_hat(cx, cy)

        self.canvas.tag_raise('bubble')

    # ── 待机 / 眨眼 / 尾巴 / 呼吸 ──────────────────────────
    def _update_idle(self, dt):
        if self.state != 'idle':
            return
        self.idle_timer += dt
        if self.idle_timer > self.idle_action_interval:
            self.idle_timer = 0
            self.idle_action_interval = 5000 + random.randint(0, 10000)
            actions = ['stretch', 'look', 'nothing', 'nothing']
            action = random.choice(actions)
            if action == 'stretch':
                self.ear_wiggle = 8
                self.canvas.after(1200, lambda: setattr(self, 'ear_wiggle', 0))
            elif action == 'look':
                self.direction *= -1
                self.canvas.after(800, lambda: setattr(self, 'direction', self.direction * -1))

    def _update_blink(self, dt):
        self.blink_timer += dt
        if not self.is_blinking and self.blink_timer > self.blink_interval:
            self.is_blinking = True
            self.blink_timer = 0
            self.blink_interval = 2500 + random.randint(0, 5000)
        if self.is_blinking and self.blink_timer > 150:
            self.is_blinking = False
            self.blink_timer = 0

    def _update_tail(self):
        if self.state == 'happy':   self._tail_speed = 0.1
        elif self.state == 'sleep': self._tail_speed = 0.015
        else:                       self._tail_speed = 0.04
        self.tail_phase += self._tail_speed

    def _update_breath(self):
        self.breath_phase += 0.03

    def _update_emotion_timeout(self):
        if self.state == 'happy':
            if not hasattr(self, '_happy_start'):
                self._happy_start = time.time()
            elif time.time() - self._happy_start > 2:
                self.state = 'idle'
                del self._happy_start
        if self.state == 'surprised':
            if not hasattr(self, '_surprised_start'):
                self._surprised_start = time.time()
            elif time.time() - self._surprised_start > 1.5:
                self.state = 'idle'
                del self._surprised_start

    # ── 状态控制 ───────────────────────────────────────────
    def set_position(self, x, y):
        self.x = x
        self.y = y

    def set_emotion(self, emotion):
        if emotion == 'happy':      self.state = 'happy'
        elif emotion == 'surprised': self.state = 'surprised'
        elif emotion == 'tired':    self.state = 'sleep'

    def go_to_sleep(self):
        self.state = 'sleep'
        self._zzz_items = []

    def wake_up(self):
        self.state = 'idle'
        self._zzz_items = []

    def on_hover(self, mx, my):
        if mx > self.x: self.direction = 1
        else:           self.direction = -1
        dist = math.sqrt((mx - self.x) ** 2 + (my - self.y) ** 2)
        if dist < 80:
            self.ear_wiggle = min(self.ear_wiggle + 0.5, 6)

    def get_random_meow(self):
        return random.choice([
            '喵~ 有什么需要帮忙的吗？',
            '喵！今天天气不错哦~',
            '喵~ 记得休息一下呀',
            '喵喵！你的任务完成了吗？',
            '呼噜呼噜... 好舒服~',
            '喵？你在干嘛呢？',
            '喵~ 我有点饿了...',
        ])

    def contains_point(self, mx, my):
        """判定点击是否在猫的图片区域内"""
        if self._sprite_renderer:
            scale = self.dpi_scale
            # 图片渲染在 (self.x, self.y - 20) 处，anchor='s'
            half_w = int(105 * scale)
            cat_top = self.y - int(225 * scale)
            cat_bottom = self.y - int(15 * scale)
            return abs(mx - self.x) < half_w and cat_top < my < cat_bottom
        else:
            return abs(mx - self.x) < 35 and abs(my - self.y) < 50

    # ═══════════════════════════════════════════════════════
    # Canvas 绘制方法（降级方案）
    # ═══════════════════════════════════════════════════════

    def _draw_shadow(self, cx, cy):
        self.canvas.create_oval(
            cx - 22, cy + 8, cx + 22, cy + 14,
            fill='#e8e8e8', outline='', tags='cat',
        )

    def _draw_tail(self, cx, cy):
        sway = math.sin(self.tail_phase) * 10
        base_x = cx - 22
        bx, by = base_x, cy - 38
        pts = [bx, by, bx - 8 + sway * 0.5, by - 12, bx + sway, by - 22]
        self.canvas.create_line(*pts, fill=CAT_SKIN, width=6,
                                capstyle='round', smooth=True, tags='cat')
        self.canvas.create_line(*pts, fill=CAT_STRIPE, width=2,
                                capstyle='round', smooth=True, tags='cat')
        self.canvas.create_oval(pts[-2] - 3, pts[-1] - 3, pts[-2] + 3, pts[-1] + 3,
                                fill='#fff', outline='', tags='cat')

    def _draw_body(self, cx, cy):
        breath = 1 + math.sin(self.breath_phase) * 0.03
        bw, bh = 24 * breath, 16 * breath
        self.canvas.create_oval(cx - bw, cy - 46 - bh / 2, cx + bw, cy - 46 + bh / 2,
                                fill=CAT_SKIN, outline='', tags='cat')
        self.canvas.create_oval(cx - 14, cy - 42, cx + 14, cy - 30,
                                fill=CAT_BELLY, outline='', tags='cat')
        for i in range(-1, 2):
            sx = cx + i * 8
            self.canvas.create_arc(sx - 5, cy - 50, sx + 5, cy - 38,
                                   start=0, extent=180, style='arc',
                                   outline=CAT_STRIPE, width=1.5, tags='cat')

    def _draw_legs(self, cx, cy):
        for lx, ly in [(12, -24), (20, -24), (-20, -24), (-12, -24)]:
            x, y = cx + lx, cy + ly
            self.canvas.create_rectangle(x - 3, y, x + 3, y + 14,
                                         fill=CAT_SKIN, outline='', tags='cat')
            self.canvas.create_oval(x - 3.5, y + 11, x + 3.5, y + 17,
                                    fill=CAT_PAW, outline='', tags='cat')

    def _draw_head(self, cx, cy):
        self.canvas.create_oval(cx + 4, cy - 78, cx + 36, cy - 46,
                                fill=CAT_FUR, outline='', tags='cat')
        self.canvas.create_oval(cx - 6, cy - 58, cx + 14, cy - 46,
                                fill=CAT_SKIN, outline='', tags='cat')
        self.canvas.create_oval(cx + 22, cy - 58, cx + 42, cy - 46,
                                fill=CAT_SKIN, outline='', tags='cat')

    def _draw_ears(self, cx, cy):
        w = self.ear_wiggle or 0
        for ex, ebx in [(8, 1), (22, 15)]:
            self.canvas.create_polygon(
                cx + ex, cy - 80, cx + ebx, cy - 68 + w * 0.3, cx + ex + 5, cy - 68,
                fill=CAT_SKIN, tags='cat',
            )
            self.canvas.create_polygon(
                cx + ex - 1, cy - 77, cx + ebx + 2, cy - 70, cx + ex + 3, cy - 70,
                fill=CAT_EAR_IN, tags='cat',
            )

    def _draw_face(self, cx, cy):
        if self.state == 'surprised':
            self._draw_surprised_eyes(cx, cy)
        elif self.state == 'happy':
            self._draw_happy_eyes(cx, cy)
        else:
            self._draw_normal_eyes(cx, cy)

        # nose
        self.canvas.create_polygon(
            cx + 20, cy - 58, cx + 17, cy - 55, cx + 23, cy - 55,
            fill=CAT_NOSE, tags='cat',
        )
        # mouth
        self.canvas.create_line(cx + 20, cy - 55, cx + 13, cy - 53,
                                fill=CAT_EYE, width=1, smooth=True, tags='cat')
        self.canvas.create_line(cx + 20, cy - 55, cx + 27, cy - 53,
                                fill=CAT_EYE, width=1, smooth=True, tags='cat')
        # whiskers
        for i in range(-1, 2):
            wy = cy - 57 + i * 3
            self.canvas.create_line(cx + 6, wy, cx - 10, wy - 3 + i * 2,
                                    fill='#ddd', width=0.8, tags='cat')
            self.canvas.create_line(cx + 22, wy, cx + 38, wy - 3 + i * 2,
                                    fill='#ddd', width=0.8, tags='cat')

    def _draw_normal_eyes(self, cx, cy):
        eye_h = 1 if self.is_blinking else 6
        for ex in [cx + 11, cx + 27]:
            self.canvas.create_oval(ex - 4, cy - 66, ex + 4, cy - 66 + eye_h * 2,
                                    fill='#fff', outline='#ddd', tags='cat')
            if not self.is_blinking:
                self.canvas.create_oval(ex - 2, cy - 64, ex + 2, cy - 60,
                                        fill='#333', outline='', tags='cat')
                self.canvas.create_oval(ex, cy - 65, ex + 2, cy - 63,
                                        fill='#fff', outline='', tags='cat')

    def _draw_happy_eyes(self, cx, cy):
        for ex in [cx + 11, cx + 27]:
            self.canvas.create_arc(ex - 5, cy - 66, ex + 5, cy - 58,
                                   start=200, extent=140, style='arc',
                                   outline=CAT_EYE, width=2, tags='cat')

    def _draw_surprised_eyes(self, cx, cy):
        for ex in [cx + 11, cx + 27]:
            self.canvas.create_oval(ex - 6, cy - 68, ex + 6, cy - 56,
                                    fill='#fff', outline='#333', tags='cat')
            self.canvas.create_oval(ex - 3, cy - 64, ex + 3, cy - 58,
                                    fill='#333', outline='', tags='cat')
            self.canvas.create_oval(ex + 1, cy - 66, ex + 3, cy - 63,
                                    fill='#fff', outline='', tags='cat')

    def _draw_sleeping(self, cx, cy):
        self.canvas.create_oval(cx - 28, cy - 16, cx + 28, cy + 16,
                                fill=CAT_SKIN, outline='', tags='cat')
        for i in range(-1, 2):
            sx = cx + i * 7
            self.canvas.create_arc(sx - 4, cy - 12, sx + 4, cy,
                                   start=0, extent=180, style='arc',
                                   outline=CAT_STRIPE, width=1.5, tags='cat')
        self.canvas.create_oval(cx + 12, cy - 20, cx + 36, cy + 4,
                                fill=CAT_FUR, outline='', tags='cat')
        for ex in [cx + 18, cx + 26]:
            self.canvas.create_polygon(ex, cy - 18, ex - 6, cy - 10, ex + 6, cy - 10,
                                       fill=CAT_SKIN, tags='cat')
        for ex in [cx + 23, cx + 31]:
            self.canvas.create_arc(ex - 3, cy - 8, ex + 3, cy,
                                   start=0, extent=180, style='arc',
                                   outline=CAT_EYE, width=1, tags='cat')
        self.canvas.create_polygon(cx + 27, cy - 3, cx + 25, cy, cx + 29, cy,
                                   fill=CAT_NOSE, tags='cat')
        self.canvas.create_arc(cx - 22, cy - 6, cx + 30, cy + 30,
                               start=120, extent=120, style='arc',
                               outline=CAT_SKIN, width=6, tags='cat')
        self.canvas.create_oval(cx + 2, cy + 8, cx + 12, cy + 18,
                                fill=CAT_STRIPE, outline='', tags='cat')

    def _draw_zzz_canvas(self, cx, cy):
        if random.random() < 0.03:
            self._zzz_items.append({'x': cx + 20, 'y': cy - 22, 'vy': -0.5, 'life': 1.0})
        for z in self._zzz_items:
            z['y'] += z['vy']; z['life'] -= 0.006
            if z['life'] > 0:
                font_size = int(10 + (1 - z['life']) * 6)
                a = int(0x7e * z['life']); b = int(0xb8 * z['life'])
                c = int(0xda * z['life'])
                self.canvas.create_text(
                    z['x'], z['y'], text='Z',
                    fill=f'#{a:02x}{b:02x}{c:02x}',
                    font=('Segoe UI', font_size), tags='cat',
                )
        self._zzz_items = [z for z in self._zzz_items if z['life'] > 0]

    def _draw_hat(self, cx, cy):
        bob = self._hat_bounce
        hx, hy = cx + 18, cy - 80 + bob
        self.canvas.create_polygon(
            hx - 7, hy + 2, hx - 2, hy - 12,
            hx + 4, hy - 14, hx + 8, hy - 12, hx + 7, hy + 2,
            fill='#e74c3c', tags='cat',
        )
        self.canvas.create_oval(hx - 8, hy, hx + 8, hy + 4,
                                fill='#fff', outline='', tags='cat')
        self.canvas.create_oval(hx + 1, hy - 16, hx + 7, hy - 10,
                                fill='#fff', outline='', tags='cat')


# ═══════════════════════════════════════════════════════════
# 图片精灵加载器
# ═══════════════════════════════════════════════════════════

class SpriteLoader:
    """加载并缓存 PNG 精灵图"""

    STATES = ['idle', 'sleep', 'happy', 'surprised', 'working']

    @classmethod
    def load(cls, folder, dpi_scale=1.0):
        """从文件夹加载精灵，返回 SpriteRenderer 或 None"""
        if not os.path.isdir(folder):
            return None

        frames = {s: [] for s in cls.STATES}
        found_any = False

        for state in cls.STATES:
            i = 0
            while True:
                path = os.path.join(folder, f'{state}_{i}.png')
                if os.path.exists(path):
                    frames[state].append(path)
                    found_any = True
                    i += 1
                else:
                    break

        if not found_any:
            return None

        return SpriteRenderer(frames, dpi_scale)

    @classmethod
    def print_guide(cls):
        """打印素材命名指南"""
        print("""
猫咪精灵图素材命名规范：
  assets/cat/
    idle_0.png      ← 待机帧1
    idle_1.png      ← 待机帧2（可选）
    sleep_0.png     ← 睡觉
    happy_0.png     ← 开心
    surprised_0.png ← 受惊
    working_0.png   ← 戴帽工作

  所有图片面朝右侧，程序会自动翻转。
  推荐尺寸：80×100px，透明背景 PNG。
        """)


class SpriteRenderer:
    """渲染图片精灵"""

    BASE_WIDTH = 200   # 猫的基础宽度（96 DPI 下）

    def __init__(self, frames, dpi_scale=1.0):
        """frames: {state: [path, ...]}"""
        self._cache = {}  # key: (state, frame_idx, direction) → PhotoImage
        self._frame_counts = {s: len(paths) for s, paths in frames.items()}
        self._raw = {}  # key: (state, frame_idx) → PIL Image
        max_width = int(self.BASE_WIDTH * dpi_scale)

        # 预加载所有帧的 PIL Image，自动缩放到合适大小
        for state, paths in frames.items():
            for idx, path in enumerate(paths):
                img = Image.open(path).convert('RGBA')
                # 等比缩放
                w, h = img.size
                if w > max_width:
                    ratio = max_width / w
                    new_size = (max_width, int(h * ratio))
                    img = img.resize(new_size, Image.LANCZOS)
                # 清除半透明边缘：alpha<128 的像素设为全透明，其余保持
                alpha = img.getchannel('A')
                alpha = alpha.point(lambda a: 0 if a < 128 else 255)
                img.putalpha(alpha)
                self._raw[(state, idx)] = img

    def frame_count(self, state):
        return self._frame_counts.get(state, 1)

    def get_frame(self, state, frame_idx, direction):
        """返回 tkinter PhotoImage，自动缓存 + 翻转。
        如果某状态没有图片，自动降级到 idle 的第一帧。"""
        key = (state, frame_idx, direction)
        if key in self._cache:
            return self._cache[key]

        # 尝试目标状态 → 降级到 idle_0
        raw_key = (state, frame_idx)
        if raw_key not in self._raw:
            raw_key = (state, 0)
        if raw_key not in self._raw:
            raw_key = ('idle', 0)
        if raw_key not in self._raw:
            return None

        img = self._raw[raw_key].copy()
        if direction == -1:
            img = ImageOps.mirror(img)

        # 根据状态做简单视觉区分（只在降级到 idle 图时）
        if state == 'sleep' and raw_key[0] != 'sleep':
            overlay = Image.new('RGBA', img.size, (0, 0, 30, 80))
            img = Image.alpha_composite(img, overlay)
        elif state == 'happy' and raw_key[0] != 'happy':
            overlay = Image.new('RGBA', img.size, (255, 255, 200, 30))
            img = Image.alpha_composite(img, overlay)

        photo = ImageTk.PhotoImage(img)
        self._cache[key] = photo
        return photo
