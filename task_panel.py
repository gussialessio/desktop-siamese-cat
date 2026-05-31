
"""
任务面板 — Apple/Google 风格 + 圆角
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
C_SECONDARY = '#666666'
C_TERTIARY  = '#999999'
C_PRIMARY   = '#007AFF'
C_PRIMARY_H = '#0066D6'
C_BORDER    = '#E0E0E5'
C_HIGH      = '#FF3B30'
C_MEDIUM    = '#FF9500'
C_LOW       = '#34C759'
C_INPUT_BG  = '#E8E8ED'
C_DANGER    = '#FF3B30'
C_GHOST     = '#F1F2F6'  # 接近卡片色，圆角抗锯齿过渡不可见

R = 24  # corner radius
M = 8

FONT_TITLE   = ('Segoe UI', 16, 'bold')
FONT_BODY    = ('Segoe UI', 13)
FONT_SMALL   = ('Segoe UI', 11)
FONT_BTN     = ('Segoe UI', 13, 'bold')
FONT_ICON    = ('Segoe UI', 14)
FONT_PLUS    = ('Segoe UI', 18, 'bold')
FONT_TASK_DONE = ('Segoe UI', 13, 'overstrike')


class TaskPanel:
    def __init__(self, root, cat, pomodoro=None, dpi_scale=1.0, data_dir='.'):
        self.root = root
        self.cat = cat
        self.pomodoro = pomodoro
        self.visible = False
        self.s = dpi_scale
        self.data_dir = data_dir

        self.body_w = int(280 * self.s)
        self.body_h = int(420 * self.s)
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

        # Canvas for rounded background
        self.canvas = tk.Canvas(
            self.window, width=self.win_w, height=self.win_h,
            bg=C_GHOST, highlightthickness=0, bd=0,
        )
        self.canvas.pack()
        self._draw_bg()

        # Single content frame, centered with margin = R for corners
        self.body = tk.Frame(self.window, bg=C_CARD)
        self.canvas.create_window(m, m, window=self.body, anchor='nw',
                                  width=self.body_w, height=self.body_h)

        self._build_ui()
        self.tasks = self._load_tasks()
        self._render()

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
        bw = max(1, int(1 * self.s))
        if not hasattr(self, '_bg_img'):
            self._bg_img = self._aa_rounded_rect(
                self.win_w, self.win_h, r, C_CARD,
                border_hex='#FFFFFF', border_w=bw)
        self.canvas.create_image(0, 0, image=self._bg_img, anchor='nw', tags='bg')

    def _build_ui(self):
        # ── Header ──
        header = tk.Frame(self.body, bg=C_CARD, padx=int(20 * self.s), pady=int(16 * self.s))
        header.pack(fill='x')

        inner = tk.Frame(header, bg=C_CARD)
        inner.pack(fill='x')
        tk.Label(inner, text='Tasks', font=FONT_TITLE, bg=C_CARD, fg='#1F2937').pack(side='left')

        actions = tk.Frame(inner, bg=C_CARD)
        actions.pack(side='right')
        if self.pomodoro:
            self._header_icon(actions, '◷', lambda e: self._switch_to_pomodoro()
                              ).pack(side='left', padx=int(2 * self.s))
        self._header_icon(actions, '✕', lambda e: self.hide()
                          ).pack(side='left', padx=(int(8 * self.s), 0))

        # ── Input capsule ──
        capsule_frame = tk.Frame(self.body, bg=C_CARD, padx=int(16 * self.s), pady=int(12 * self.s))
        capsule_frame.pack(fill='x')

        self.capsule_w = self.body_w - int(32 * self.s)
        self.capsule_h = int(50 * self.s)
        self.capsule_r = int(25 * self.s)  # 半圆头 → 大胶囊 border-radius 50px

        self.capsule_canvas = tk.Canvas(
            capsule_frame, width=self.capsule_w, height=self.capsule_h,
            bg=C_CARD, highlightthickness=0, bd=0,
        )
        self.capsule_canvas.pack()
        self._draw_capsule_bg()

        # Priority dot — left side of capsule (抗锯齿)
        self.priority_var = tk.StringVar(value='medium')
        self._prio_colors = {'high': C_HIGH, 'medium': C_MEDIUM, 'low': C_LOW}
        self._prio_imgs = {}
        self._make_prio_images()
        dot_size = int(18 * self.s)
        self.prio_canvas = tk.Canvas(
            self.capsule_canvas, width=dot_size, height=dot_size,
            bg='#E9E9EE', highlightthickness=0, bd=0, cursor='hand2',
        )
        self.prio_canvas.bind('<Button-1>', self._cycle_priority)
        self._draw_prio_circle()
        self.capsule_canvas.create_window(int(16 * self.s), self.capsule_h // 2,
                                           window=self.prio_canvas, anchor='w')

        # Text entry — middle of capsule
        self.task_input = tk.Entry(
            self.capsule_canvas, font=FONT_BODY, fg=C_TEXT,
            bg='#E9E9EE', relief='flat', bd=0, highlightthickness=0,
            insertbackground=C_PRIMARY,
        )
        self.task_input.bind('<Return>', lambda e: self._add_task())
        self.task_input.insert(0, 'Add a task…')
        self.task_input.config(fg=C_TERTIARY)
        self.task_input.bind('<FocusIn>', self._on_focus_in)
        self.task_input.bind('<FocusOut>', self._on_focus_out)
        btn_r = int(15 * self.s)
        entry_x = int(40 * self.s)
        entry_height = int(28 * self.s)
        self.capsule_canvas.create_window(entry_x, self.capsule_h // 2,
                                           window=self.task_input, anchor='w',
                                           width=self.capsule_w - entry_x - btn_r * 2 - int(16 * self.s),
                                           height=entry_height)

        # Circular "+" button — right side of capsule
        self._draw_add_btn()

        self.capsule_canvas.bind('<Button-1>', self._on_capsule_click)

        # ── Task list ──
        self.list_frame = tk.Frame(self.body, bg=C_CARD)
        self.list_frame.pack(fill='both', expand=True)
        self.list_frame.config(height=int(240 * self.s))

        # ── Footer ──
        footer = tk.Frame(self.body, bg=C_CARD, padx=int(16 * self.s), pady=int(10 * self.s))
        footer.pack(fill='x', side='bottom')
        tk.Frame(footer, bg=C_BORDER, height=1).pack(side='top', fill='x', pady=(0, int(10 * self.s)))

        self.stats_label = tk.Label(
            footer, text='', font=FONT_SMALL, bg=C_CARD, fg=C_SECONDARY,
        )
        self.stats_label.pack(side='left')
        self._text_btn(footer, 'Clear completed',
                       lambda e: self._clear_done()).pack(side='right')

    # ── Components ─────────────────────────────────────────
    def _header_icon(self, parent, text, cmd):
        btn = tk.Label(parent, text=text, font=FONT_ICON,
                       bg=C_CARD, fg='#888888', padx=int(6 * self.s), cursor='hand2')
        btn.bind('<Button-1>', cmd)
        btn.bind('<Enter>', lambda e: btn.config(fg='#333333'))
        btn.bind('<Leave>', lambda e: btn.config(fg='#888888'))
        return btn

    def _text_btn(self, parent, text, cmd):
        btn = tk.Label(parent, text=text, font=FONT_SMALL, bg=C_CARD,
                       fg=C_PRIMARY, cursor='hand2')
        btn.bind('<Button-1>', cmd)
        btn.bind('<Enter>', lambda e: btn.config(fg=C_PRIMARY_H))
        btn.bind('<Leave>', lambda e: btn.config(fg=C_PRIMARY))
        return btn

    def _draw_capsule_bg(self):
        """绘制胶囊形输入区背景 — 抗锯齿版本"""
        self.capsule_canvas.delete('capsule')
        if not hasattr(self, '_capsule_bg_img'):
            self._capsule_bg_img = self._aa_rounded_rect(
                self.capsule_w, self.capsule_h, self.capsule_r, '#E9E9EE', bg_hex=C_CARD)
        self.capsule_canvas.create_image(0, 0, image=self._capsule_bg_img, anchor='nw', tags='capsule')

    def _draw_add_btn(self):
        """胶囊内右侧纯圆形 + 按钮 — 抗锯齿圆形底"""
        self.capsule_canvas.delete('addbtn')
        w, h, r = self.capsule_w, self.capsule_h, self.capsule_r
        btn_r = int(15 * self.s)
        cx = w - r + int(5 * self.s)
        cy = h // 2
        self._btn_cx = cx
        self._btn_cy = cy
        self._btn_r = btn_r

        # 抗锯齿圆形 — 4x 超采样
        d = btn_r * 2 + 2
        scale = 4
        sd = d * scale
        bg_c = C_INPUT_BG.lstrip('#')
        bg_rgb = tuple(int(bg_c[i:i+2], 16) for i in (0, 2, 4))
        circ = Image.new('RGB', (sd, sd), bg_rgb)
        draw = ImageDraw.Draw(circ)
        hex_c = C_PRIMARY.lstrip('#')
        rgb = tuple(int(hex_c[i:i+2], 16) for i in (0, 2, 4))
        draw.ellipse([(1 * scale, 1 * scale), (sd - 1 * scale, sd - 1 * scale)], fill=rgb)
        circ = circ.resize((d, d), Image.LANCZOS)
        self._add_btn_img = ImageTk.PhotoImage(circ)

        self.capsule_canvas.create_image(cx, cy, image=self._add_btn_img, tags='addbtn')
        self.capsule_canvas.create_text(cx, cy, text='+',
                                         fill='white', font=FONT_PLUS,
                                         tags='addbtn')

    def _on_capsule_click(self, event):
        """胶囊 Canvas 点击：检查是否命中 + 按钮"""
        dx = event.x - self._btn_cx
        dy = event.y - self._btn_cy
        if dx * dx + dy * dy <= self._btn_r * self._btn_r:
            self._add_task()

    def _on_focus_in(self, e):
        if self.task_input.get() == 'Add a task…':
            self.task_input.delete(0, 'end')
            self.task_input.config(fg=C_TEXT)

    def _on_focus_out(self, e):
        if not self.task_input.get():
            self.task_input.insert(0, 'Add a task…')
            self.task_input.config(fg=C_TERTIARY)

    def _make_prio_images(self):
        """预渲染三个优先级的抗锯齿圆点"""
        for key, color in self._prio_colors.items():
            size = int(16 * self.s)
            scale = 4
            ss = size * scale
            bg_c = C_INPUT_BG.lstrip('#')
            bg_rgb = tuple(int(bg_c[i:i+2], 16) for i in (0, 2, 4))
            img = Image.new('RGB', (ss, ss), bg_rgb)
            draw = ImageDraw.Draw(img)
            hex_c = color.lstrip('#')
            rgb = tuple(int(hex_c[i:i+2], 16) for i in (0, 2, 4))
            draw.ellipse([(1 * scale, 1 * scale), (ss - 1 * scale, ss - 1 * scale)], fill=rgb)
            img = img.resize((size, size), Image.LANCZOS)
            self._prio_imgs[key] = ImageTk.PhotoImage(img)

    def _draw_prio_circle(self):
        color_key = self.priority_var.get()
        self.prio_canvas.delete('dot')
        c = int(9 * self.s)
        self.prio_canvas.create_image(c, c, image=self._prio_imgs[color_key], tags='dot')

    def _cycle_priority(self, event):
        order = ['low', 'medium', 'high']
        cur = self.priority_var.get()
        nxt = order[(order.index(cur) + 1) % 3]
        self.priority_var.set(nxt)
        self._draw_prio_circle()

    # ── Show / Hide ────────────────────────────────────────
    def toggle(self):
        if self.visible: self.hide()
        else: self.show()

    def show(self):
        self._position()
        self.window.deiconify()
        self.window.lift()
        self.visible = True
        self.task_input.focus_set()

    def hide(self):
        self.window.withdraw()
        self.visible = False

    def _position(self):
        rx = self.root.winfo_x()
        ry = self.root.winfo_y()
        x = rx + int(self.cat.x) - self.win_w // 2
        y = ry + int(self.cat.y) - self.win_h - 20
        self.window.geometry(f'+{x}+{y}')

    def _switch_to_pomodoro(self):
        self.hide()
        if self.pomodoro:
            self.pomodoro.show()

    # ── Task CRUD ──────────────────────────────────────────
    def _add_task(self):
        text = self.task_input.get().strip()
        if not text or text == 'Add a task…': return
        task = {
            'id': int(datetime.now().timestamp() * 1000),
            'text': text, 'priority': self.priority_var.get(), 'done': False,
        }
        self.tasks.insert(0, task)
        self._save(); self._render()
        self.task_input.delete(0, 'end')
        self.task_input.config(fg=C_TEXT)

    def _toggle_task(self, task_id):
        for t in self.tasks:
            if t['id'] == task_id:
                t['done'] = not t['done']
                if t['done']: self.cat.set_emotion('happy')
                break
        self._save(); self._render()

    def _delete_task(self, task_id):
        self.tasks = [t for t in self.tasks if t['id'] != task_id]
        self._save(); self._render()

    def _clear_done(self):
        before = len(self.tasks)
        self.tasks = [t for t in self.tasks if not t['done']]
        if len(self.tasks) < before: self._save(); self._render()

    # ── Persistence ────────────────────────────────────────
    def _today_key(self):
        return datetime.now().strftime('%Y-%m-%d')

    def _load_tasks(self):
        try:
            with open(os.path.join(self.data_dir, 'tasks.json'), 'r', encoding='utf-8') as f:
                return json.load(f).get(self._today_key(), [])
        except: return []

    def save(self): self._save()

    def _save(self):
        try:
            with open(os.path.join(self.data_dir, 'tasks.json'), 'r', encoding='utf-8') as f: data = json.load(f)
        except: data = {}
        data[self._today_key()] = self.tasks
        from datetime import timedelta
        cutoff = (datetime.now() - timedelta(days=7)).strftime('%Y-%m-%d')
        data = {k: v for k, v in data.items() if k >= cutoff}
        with open(os.path.join(self.data_dir, 'tasks.json'), 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False, indent=2)

    # ── Render ─────────────────────────────────────────────
    def _render(self):
        for w in self.list_frame.winfo_children():
            w.destroy()

        if not self.tasks:
            empty = tk.Frame(self.list_frame, bg=C_CARD)
            empty.pack(fill='both', expand=True)
            tk.Label(empty, text='No tasks yet', font=FONT_BODY, bg=C_CARD,
                     fg=C_TERTIARY).pack(expand=True)
            tk.Label(empty, text='Type a task above and press Enter',
                     font=FONT_SMALL, bg=C_CARD, fg=C_TERTIARY).pack(pady=(4, 0))
        else:
            for task in self.tasks:
                self._render_task(task)

        done = sum(1 for t in self.tasks if t['done'])
        total = len(self.tasks)
        self.stats_label.config(
            text=f'{done} of {total} completed' if total else 'No tasks'
        )

    def _render_task(self, task):
        row = tk.Frame(self.list_frame, bg=C_CARD, padx=int(16 * self.s), pady=int(10 * self.s))
        row.pack(fill='x')
        tk.Frame(row, bg=C_BORDER, height=1).pack(side='bottom', fill='x')

        # checkbox
        cb_fg = C_PRIMARY if task['done'] else C_TERTIARY
        cb = tk.Label(row, text='◉' if task['done'] else '○',
                      font=FONT_ICON, fg=cb_fg, bg=C_CARD, cursor='hand2')
        cb.pack(side='left', padx=(0, int(10 * self.s)))
        cb.bind('<Button-1>', lambda e, tid=task['id']: self._toggle_task(tid))
        cb.bind('<Enter>', lambda e, c=cb, d=task['done']: c.config(
            fg=C_PRIMARY_H if d else C_PRIMARY))
        cb.bind('<Leave>', lambda e, c=cb, d=task['done']: c.config(
            fg=C_PRIMARY if d else C_TERTIARY))

        # priority dot — colored circle
        colors = {'high': C_HIGH, 'medium': C_MEDIUM, 'low': C_LOW}
        dot_color = colors.get(task['priority'], C_TERTIARY)
        ds = int(12 * self.s)
        dot_canvas = tk.Canvas(
            row, width=ds, height=ds,
            bg=C_CARD, highlightthickness=0, bd=0,
        )
        dp = int(1 * self.s)
        dot_canvas.create_oval(dp, dp, ds - dp, ds - dp, fill=dot_color, outline='', tags='tdot')
        dot_canvas.pack(side='left', padx=(0, int(8 * self.s)))

        # text
        txt = task['text'][:28]
        font = FONT_TASK_DONE if task['done'] else FONT_BODY
        tk.Label(row, text=txt, font=font,
                 fg=C_TERTIARY if task['done'] else C_TEXT,
                 bg=C_CARD, anchor='w').pack(side='left', fill='x', expand=True)

        # delete
        if task['done']:
            d = tk.Label(row, text='✕', font=FONT_SMALL,
                         fg=C_TERTIARY, bg=C_CARD, cursor='hand2', padx=4)
            d.pack(side='right')
            d.bind('<Button-1>', lambda e, tid=task['id']: self._delete_task(tid))
            d.bind('<Enter>', lambda e, lbl=d: lbl.config(fg=C_DANGER))
            d.bind('<Leave>', lambda e, lbl=d: lbl.config(fg=C_TERTIARY))
