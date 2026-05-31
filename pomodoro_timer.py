"""
番茄钟 — Apple/Google 风格 + 圆角
"""

import json
import math
import os
import tkinter as tk
from datetime import datetime
from PIL import Image, ImageDraw, ImageTk


# ── Design Tokens (Glassmorphism) ────────────────────────────
C_CARD      = '#F2F2F7'
C_TEXT      = '#333333'
C_TIME      = '#1A1A1A'
C_SECONDARY = '#666666'
C_TERTIARY  = '#999999'
C_PRIMARY   = '#007AFF'
C_PRIMARY_H = '#0066D6'
C_BORDER    = '#E0E0E5'
C_DANGER    = '#FF3B30'
C_GHOST     = '#F1F2F6'  # 接近卡片色，圆角抗锯齿过渡不可见
C_BTN_RESET = '#E8E8ED'

R = 24
M = 8

FONT_TITLE   = ('Segoe UI', 16, 'bold')
FONT_BODY    = ('Segoe UI', 13)
FONT_SMALL   = ('Segoe UI', 11)
FONT_BTN     = ('Segoe UI', 13, 'bold')
FONT_ICON    = ('Segoe UI', 14)
FONT_TIME    = ('Segoe UI', 48, 'bold')


class PomodoroTimer:
    def __init__(self, root, cat, dpi_scale=1.0, data_dir='.'):
        self.root = root
        self.cat = cat
        self.task_panel = None
        self.s = dpi_scale
        self.data_dir = data_dir

        self.work_minutes = 25
        self.break_minutes = 5
        self.time_left = self.work_minutes * 60
        self.is_running = False
        self.is_break = False
        self.timer_id = None
        self.daily_count = self._load_count()
        self.visible = False

        self.body_w = int(244 * self.s)
        self.body_h = int(460 * self.s)
        m = int(M * self.s)
        self.win_w = self.body_w + m * 2
        self.win_h = self.body_h + m * 2

        self.window = tk.Toplevel(root)
        self.window.withdraw()
        self.window.overrideredirect(True)
        self.window.attributes('-topmost', True)
        self.window.attributes('-transparentcolor', C_GHOST)
        self.window.configure(bg=C_GHOST)
        self.window.geometry(f'{self.win_w}x{self.win_h}')

        self.canvas = tk.Canvas(
            self.window, width=self.win_w, height=self.win_h,
            bg=C_GHOST, highlightthickness=0, bd=0,
        )
        self.canvas.pack()
        self._draw_bg()

        self.body = tk.Frame(self.window, bg=C_CARD)
        self.canvas.create_window(m, m, window=self.body, anchor='nw',
                                  width=self.body_w, height=self.body_h)
        self._build_ui()

    def _aa_rounded_rect(self, w, h, r, fill_hex, scale=3, bg_hex=None,
                          border_hex=None, border_w=0):
        """抗锯齿圆角矩形 — 3x 超采样 + RGB 直混，可选细边框"""
        if bg_hex is None:
            bg_hex = C_GHOST
        sw, sh = w * scale, h * scale
        sr = r * scale
        ghost_c = bg_hex.lstrip('#')
        ghost_rgb = tuple(int(ghost_c[i:i+2], 16) for i in (0, 2, 4))
        img = Image.new('RGB', (sw, sh), ghost_rgb)
        draw = ImageDraw.Draw(img)
        if border_hex and border_w > 0:
            sb = int(border_w * scale)
            bc = border_hex.lstrip('#')
            brgb = tuple(int(bc[i:i+2], 16) for i in (0, 2, 4))
            draw.rounded_rectangle([(0, 0), (sw - 1, sh - 1)], radius=sr, fill=brgb)
            fc = fill_hex.lstrip('#')
            frgb = tuple(int(fc[i:i+2], 16) for i in (0, 2, 4))
            draw.rounded_rectangle(
                [(sb, sb), (sw - 1 - sb, sh - 1 - sb)],
                radius=max(sr - sb, 0), fill=frgb)
        else:
            hex_c = fill_hex.lstrip('#')
            rgb = tuple(int(hex_c[i:i+2], 16) for i in (0, 2, 4))
            draw.rounded_rectangle([(0, 0), (sw - 1, sh - 1)], radius=sr, fill=rgb)
        img = img.resize((w, h), Image.LANCZOS)
        return ImageTk.PhotoImage(img)

    def _draw_bg(self):
        self.canvas.delete('bg')
        r = int(R * self.s)
        if not hasattr(self, '_bg_img'):
            self._bg_img = self._aa_rounded_rect(
                self.win_w, self.win_h, r, C_CARD,
                border_hex='#FFFFFF', border_w=int(1 * self.s))
        self.canvas.create_image(0, 0, image=self._bg_img, anchor='nw', tags='bg')

    def _build_ui(self):
        s = self.s
        # ── Header ──
        header = tk.Frame(self.body, bg=C_CARD, padx=int(20 * s), pady=int(16 * s))
        header.pack(fill='x')

        inner = tk.Frame(header, bg=C_CARD)
        inner.pack(fill='x')
        tk.Label(inner, text='Focus', font=FONT_TITLE, bg=C_CARD, fg='#1F2937').pack(side='left')

        close = tk.Label(inner, text='✕', font=FONT_ICON,
                         bg=C_CARD, fg='#888888', padx=int(6 * s), cursor='hand2')
        close.pack(side='right')
        close.bind('<Button-1>', lambda e: self.hide())
        close.bind('<Enter>', lambda e: close.config(fg=C_TEXT))
        close.bind('<Leave>', lambda e: close.config(fg='#888888'))

        # ── Timer display ──
        body = tk.Frame(self.body, bg=C_CARD, padx=int(24 * s), pady=int(24 * s))
        body.pack(fill='both', expand=True)

        self.phase_label = tk.Label(body, text='Focus', font=FONT_SMALL,
                                    bg=C_CARD, fg=C_SECONDARY)
        self.phase_label.pack()
        self.time_label = tk.Label(body, text='25:00', font=FONT_TIME,
                                   fg=C_TIME, bg=C_CARD)
        self.time_label.pack(pady=(int(6 * s), int(20 * s)))

        # ── Progress bar (Canvas pill) ──
        self.progress_w = int(196 * s)
        self.progress_h = int(6 * s)
        self.progress_r = int(3 * s)

        self.progress_canvas = tk.Canvas(
            body, width=self.progress_w, height=self.progress_h + int(4 * s),
            bg=C_CARD, highlightthickness=0, bd=0,
        )
        self.progress_canvas.pack(fill='x')
        self._draw_progress_bg()

        # ── Buttons ──
        btn_row = tk.Frame(body, bg=C_CARD)
        btn_row.pack(pady=(int(20 * s), 0))

        btn_w = int(90 * s)
        btn_h = int(36 * s)
        self.start_btn = self._capsule_btn(
            btn_row, 'Start', C_PRIMARY, 'white', C_PRIMARY_H,
            lambda e: self._toggle(), btn_w, btn_h, 'start_btn')
        self.start_btn['canvas'].pack(side='left', padx=(0, int(8 * s)))

        self.reset_btn = self._capsule_btn(
            btn_row, 'Reset', C_BTN_RESET, C_TEXT, '#D9D9E2',
            lambda e: self._reset(), btn_w, btn_h, 'reset_btn')
        self.reset_btn['canvas'].pack(side='left')

        tk.Frame(body, bg=C_BORDER, height=1).pack(fill='x', pady=(int(20 * s), int(10 * s)))
        self.stats_label = tk.Label(body, text='', font=FONT_SMALL,
                                    bg=C_CARD, fg=C_SECONDARY)
        self.stats_label.pack()
        self._update_stats()

        # ── Switch to tasks ──
        switch = tk.Frame(self.body, bg=C_CARD, padx=int(16 * s), pady=int(10 * s))
        switch.pack(fill='x', side='bottom')
        tk.Frame(switch, bg=C_BORDER, height=1).pack(side='top', fill='x', pady=(0, int(10 * s)))

        self._switch_label = tk.Label(
            switch, text='← Tasks', font=FONT_SMALL, bg=C_CARD,
            fg=C_PRIMARY, cursor='hand2',
        )
        self._switch_label.pack(side='left')
        self._switch_label.bind('<Enter>', lambda e: self._switch_label.config(fg=C_PRIMARY_H))
        self._switch_label.bind('<Leave>', lambda e: self._switch_label.config(fg=C_PRIMARY))

    def _capsule_btn(self, parent, text, bg, fg, hover_bg, cmd, width, height, tag):
        """胶囊形按钮 — 抗锯齿 + hover + 点击缩放"""
        canvas = tk.Canvas(parent, width=width, height=height,
                           bg=C_CARD, highlightthickness=0, bd=0, cursor='hand2')
        r = height // 2
        cx, cy = width // 2, height // 2

        # 预渲染按钮的两种状态图像
        normal_img = self._aa_rounded_rect(width, height, r, bg, bg_hex=C_CARD)
        hover_img = self._aa_rounded_rect(width, height, r, hover_bg, bg_hex=C_CARD)

        bg_id = canvas.create_image(cx, cy, image=normal_img, tags=tag)
        text_id = canvas.create_text(cx, cy, text=text,
                                     fill=fg, font=FONT_BTN, tags=tag)

        data = {'bg': bg, 'hover_bg': hover_bg, 'normal_img': normal_img, 'hover_img': hover_img}

        def on_enter(e, d=data):
            canvas.itemconfig(bg_id, image=d['hover_img'])
        def on_leave(e, d=data):
            canvas.itemconfig(bg_id, image=d['normal_img'])

        canvas.tag_bind(tag, '<Button-1>', cmd)
        canvas.tag_bind(tag, '<Enter>', on_enter)
        canvas.tag_bind(tag, '<Leave>', on_leave)

        return {'canvas': canvas, 'bg_id': bg_id, 'text_id': text_id, 'data': data, 'tag': tag}

    def _set_btn(self, btn, text, bg):
        """更新胶囊按钮的文字和背景色"""
        btn['data']['bg'] = bg
        w, h, r = int(90 * self.s), int(36 * self.s), int(18 * self.s)
        new_img = self._aa_rounded_rect(w, h, r, bg, bg_hex=C_CARD)
        btn['data']['normal_img'] = new_img
        btn['canvas'].itemconfig(btn['bg_id'], image=new_img)
        btn['canvas'].itemconfig(btn['text_id'], text=text)

    def _draw_progress_bg(self):
        """进度条背景 — 浅灰胶囊，抗锯齿"""
        self.progress_canvas.delete('progress_bg')
        if not hasattr(self, '_prog_bg_img'):
            self._prog_bg_img = self._aa_rounded_rect(
                self.progress_w, self.progress_h + int(2 * self.s), self.progress_r, '#E8E8ED', bg_hex=C_CARD)
        self.progress_canvas.create_image(0, 0, image=self._prog_bg_img, anchor='nw', tags='progress_bg')

    def set_task_panel(self, task_panel):
        self.task_panel = task_panel
        self._switch_label.bind('<Button-1>', lambda e: self._switch_to_tasks())

    def _switch_to_tasks(self):
        self.hide()
        if self.task_panel:
            self.task_panel.show()

    # ── Show / Hide ────────────────────────────────────────
    def toggle_panel(self):
        if self.visible: self.hide()
        else: self.show()

    def show(self):
        self._position()
        self.window.deiconify()
        self.window.lift()
        self.visible = True

    def hide(self):
        self.window.withdraw()
        self.visible = False

    def _position(self):
        rx = self.root.winfo_x()
        ry = self.root.winfo_y()
        self.window.geometry(f'+{rx + int(self.cat.x) - self.win_w // 2}'
                             f'+{ry + int(self.cat.y) - self.win_h - 20}')

    # ── Timer logic ────────────────────────────────────────
    def _toggle(self):
        if self.is_running: self._pause()
        else: self._start()

    def _start(self):
        self.is_running = True
        self._set_btn(self.start_btn, 'Pause', C_PRIMARY_H)
        self.cat.state = 'working'
        self._tick()

    def _pause(self):
        self.is_running = False
        self._set_btn(self.start_btn, 'Resume', C_PRIMARY)
        if self.timer_id: self.root.after_cancel(self.timer_id); self.timer_id = None

    def _reset(self):
        self._pause()
        self.is_break = False
        self.time_left = self.work_minutes * 60
        self._set_btn(self.start_btn, 'Start', C_PRIMARY)
        self.phase_label.config(text='Focus')
        self._update_display(); self._update_progress()

    def _tick(self):
        if not self.is_running: return
        self.time_left -= 1
        self._update_display(); self._update_progress()
        if self.time_left <= 0: self._complete(); return
        self.timer_id = self.root.after(1000, self._tick)

    def _complete(self):
        self.is_running = False
        if self.timer_id: self.root.after_cancel(self.timer_id); self.timer_id = None
        if not self.is_break:
            self.daily_count += 1
            self._save_count(); self._update_stats()
            self.cat.set_emotion('happy')
            self.is_break = True
            self.time_left = self.break_minutes * 60
            self.phase_label.config(text='Break')
            self._set_btn(self.start_btn, 'Start Break', C_PRIMARY)
        else:
            self.is_break = False
            self.time_left = self.work_minutes * 60
            self.phase_label.config(text='Focus')
            self._set_btn(self.start_btn, 'Start', C_PRIMARY)
        self._update_display(); self._update_progress()

    def _update_display(self):
        m, s = divmod(self.time_left, 60)
        self.time_label.config(text=f'{m:02d}:{s:02d}')
        self.time_label.config(
            fg=C_DANGER if (self.time_left <= 60 and self.is_running) else C_TIME
        )

    def _update_progress(self):
        total = self.break_minutes * 60 if self.is_break else self.work_minutes * 60
        pct = 1 - self.time_left / total
        min_h = self.progress_h + int(2 * self.s)
        fill_w = max(int(self.progress_w * pct), min_h)
        self.progress_canvas.delete('progress_fill')
        img = self._aa_rounded_rect(fill_w, min_h, self.progress_r, C_PRIMARY, bg_hex='#E8E8ED')
        self.progress_canvas.create_image(0, 0, image=img, anchor='nw', tags='progress_fill')
        if not hasattr(self, '_prog_fill_imgs'):
            self._prog_fill_imgs = []
        self._prog_fill_imgs.append(img)  # keep ref to prevent GC

    def _update_stats(self):
        self.stats_label.config(text=f'{self.daily_count} sessions today')

    # ── Persistence ────────────────────────────────────────
    def _today_key(self): return datetime.now().strftime('%Y-%m-%d')

    def _load_count(self):
        try:
            with open(os.path.join(self.data_dir, 'pomodoro.json'), 'r', encoding='utf-8') as f:
                return json.load(f).get(self._today_key(), 0)
        except: return 0

    def _save_count(self):
        try:
            with open(os.path.join(self.data_dir, 'pomodoro.json'), 'r', encoding='utf-8') as f: data = json.load(f)
        except: data = {}
        data[self._today_key()] = self.daily_count
        with open(os.path.join(self.data_dir, 'pomodoro.json'), 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False)
