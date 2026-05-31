"""
桌面暹罗猫 — Tkinter 轻量版
透明无边框窗口 / Canvas 绘制 + PNG 精灵图 / 任务面板 / 番茄钟
v2: 任务栏图标 + 系统托盘
"""
import atexit
import ctypes
import os
import subprocess
import sys
import threading

# PyInstaller --windowed 模式下 sys.stdout 为 None，需要保护
if sys.stdout is not None:
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')

# ── 高 DPI 感知：必须在 tkinter 创建窗口前调用 ──
try:
    ctypes.windll.shcore.SetProcessDpiAwareness(2)
except Exception:
    try:
        ctypes.windll.user32.SetProcessDPIAware()
    except Exception:
        pass

# ── 获取实际 DPI 缩放比例 ──
def _get_dpi_scale():
    try:
        hdc = ctypes.windll.user32.GetDC(0)
        dpi = ctypes.windll.gdi32.GetDeviceCaps(hdc, 88)
        ctypes.windll.user32.ReleaseDC(0, hdc)
        return dpi / 96.0
    except Exception:
        return 1.0

DPI_SCALE = _get_dpi_scale()

import tkinter as tk
from PIL import Image, ImageDraw
from cat_engine import CatEngine
from task_panel import TaskPanel
from pomodoro_timer import PomodoroTimer

# ── 数据目录（兼容 PyInstaller 打包） ────────────────────────
def _data_dir():
    if getattr(sys, 'frozen', False):
        return os.path.dirname(sys.executable)
    return os.path.dirname(os.path.abspath(__file__))

DATA_DIR = _data_dir()

# ── 单实例：启动前关闭所有旧猫进程 ──────────────────────────
PID_FILE = os.path.join(DATA_DIR, '.cat_pids')


def _kill_all_old_cats():
    if not os.path.exists(PID_FILE):
        return
    try:
        with open(PID_FILE, 'r') as f:
            pids = [line.strip() for line in f if line.strip()]
        for pid in pids:
            if pid == str(os.getpid()):
                continue
            try:
                subprocess.run(['taskkill', '/F', '/PID', pid],
                               capture_output=True, timeout=5)
            except (subprocess.TimeoutExpired, OSError):
                pass
    except Exception:
        pass
    try:
        os.remove(PID_FILE)
    except OSError:
        pass


def _register_pid():
    current = str(os.getpid())
    with open(PID_FILE, 'a') as f:
        f.write(current + '\n')
    def cleanup():
        if not os.path.exists(PID_FILE):
            return
        try:
            with open(PID_FILE, 'r') as f:
                lines = f.readlines()
            with open(PID_FILE, 'w') as f:
                for line in lines:
                    if line.strip() != current:
                        f.write(line)
        except Exception:
            pass
    atexit.register(cleanup)


# ── 托盘图标生成 ────────────────────────────────────────────
def _create_tray_image(size=64):
    """用 Pillow 画一只暹罗猫脸作为托盘图标"""
    img = Image.new('RGBA', (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    s = size
    cx, cy = s // 2, s // 2 + 2
    r = s // 2 - 3

    # 脸
    draw.ellipse([cx - r, cy - r + 4, cx + r, cy + r + 4], fill='#F5C6A0')
    # 耳朵
    ear_h, ear_w = s // 5, s // 7
    draw.polygon([cx - r + 4, cy - r + 4, cx - r, cy - r - ear_h, cx - r + 10, cy - r + 4], fill='#F5C6A0')
    draw.polygon([cx + r - 4, cy - r + 4, cx + r, cy - r - ear_h, cx + r - 10, cy - r + 4], fill='#F5C6A0')
    draw.polygon([cx - r + 5, cy - r + 5, cx - r + 2, cy - r - ear_h + 4, cx - r + 8, cy - r + 4], fill='#FAD4D4')
    draw.polygon([cx + r - 5, cy - r + 5, cx + r - 2, cy - r - ear_h + 4, cx + r - 8, cy - r + 4], fill='#FAD4D4')
    # 眼睛
    eye_r = max(3, s // 14)
    eye_offset = s // 5
    for ex in [cx - eye_offset, cx + eye_offset]:
        draw.ellipse([ex - eye_r, cy - 4, ex + eye_r, cy + 2], fill='#5A3A1A')
    # 鼻子
    draw.polygon([cx, cy + 6, cx - 3, cy + 9, cx + 3, cy + 9], fill='#F0A8A8')
    # 嘴
    draw.line([cx, cy + 9, cx - 4, cy + 12], fill='#D4A0A0', width=1)
    draw.line([cx, cy + 9, cx + 4, cy + 12], fill='#D4A0A0', width=1)
    return img


class DesktopCatApp:
    def __init__(self):
        # ═══════════════════════════════════════════════════════
        # 控制窗口（任务栏可见，可最小化到托盘）
        # ═══════════════════════════════════════════════════════
        self.root = tk.Tk()
        self.root.title('桌面暹罗猫')
        self.root.resizable(False, False)
        self.root.configure(bg='#F2F2F7')
        self.root.protocol('WM_DELETE_WINDOW', self._hide_to_tray)

        ctrl_w, ctrl_h = 240, 42
        ctrl_frame = tk.Frame(self.root, bg='#F2F2F7', padx=12, pady=6)
        ctrl_frame.pack(fill='both', expand=True)

        tk.Label(ctrl_frame, text='暹罗猫', font=('Segoe UI', 11, 'bold'),
                 bg='#F2F2F7', fg='#333').pack(side='left')

        hide_btn = tk.Label(ctrl_frame, text='━ 隐藏', font=('Segoe UI', 10),
                            bg='#E8E8ED', fg='#666', padx=10, pady=2, cursor='hand2')
        hide_btn.pack(side='right', padx=(4, 0))
        hide_btn.bind('<Button-1>', lambda e: self._hide_to_tray())
        hide_btn.bind('<Enter>', lambda e: hide_btn.config(bg='#D9D9E2'))
        hide_btn.bind('<Leave>', lambda e: hide_btn.config(bg='#E8E8ED'))

        quit_btn = tk.Label(ctrl_frame, text='✕', font=('Segoe UI', 11),
                            bg='#E8E8ED', fg='#888', padx=10, pady=2, cursor='hand2')
        quit_btn.pack(side='right')
        quit_btn.bind('<Button-1>', lambda e: self._quit())
        quit_btn.bind('<Enter>', lambda e: quit_btn.config(bg='#FFD4D4', fg='#D32F2F'))
        quit_btn.bind('<Leave>', lambda e: quit_btn.config(bg='#E8E8ED', fg='#888'))

        # ═══════════════════════════════════════════════════════
        # 猫咪窗口（全屏透明，桌面宠物本体）
        # ═══════════════════════════════════════════════════════
        self.screen_w = self.root.winfo_screenwidth()
        self.screen_h = self.root.winfo_screenheight()

        self.transparent_color = '#010101'

        self.cat_win = tk.Toplevel(self.root)
        self.cat_win.title('')
        self.cat_win.geometry(f'{self.screen_w}x{self.screen_h}+0+0')
        self.cat_win.overrideredirect(True)
        self.cat_win.attributes('-topmost', True)
        self.cat_win.configure(bg=self.transparent_color)
        self.cat_win.attributes('-transparentcolor', self.transparent_color)

        self.canvas = tk.Canvas(
            self.cat_win, width=self.screen_w, height=self.screen_h,
            bg=self.transparent_color, highlightthickness=0, bd=0,
        )
        self.canvas.pack()

        # ═══════════════════════════════════════════════════════
        # 猫引擎 + 面板
        # ═══════════════════════════════════════════════════════
        self.cat = CatEngine(self.canvas, self.screen_w, self.screen_h,
                             self.transparent_color, dpi_scale=DPI_SCALE)
        self.cat.start()

        self.pomodoro = PomodoroTimer(self.cat_win, self.cat, dpi_scale=DPI_SCALE, data_dir=DATA_DIR)
        self.task_panel = TaskPanel(self.cat_win, self.cat, pomodoro=self.pomodoro, dpi_scale=DPI_SCALE, data_dir=DATA_DIR)
        self.pomodoro.set_task_panel(self.task_panel)

        # ═══════════════════════════════════════════════════════
        # 事件绑定
        # ═══════════════════════════════════════════════════════
        self._drag_info = None
        self._click_info = None
        self._bubble_text = None
        self._bubble_timer = None
        self._bind_events()

        # ═══════════════════════════════════════════════════════
        # 快捷键（同时绑定控制窗口和猫咪窗口）
        # ═══════════════════════════════════════════════════════
        for win in (self.root, self.cat_win):
            win.bind('<Control-t>', lambda e: self.task_panel.show())
            win.bind('<Control-p>', lambda e: self.pomodoro.show())
            win.bind('<Escape>', lambda e: self._hide_all())
            win.bind('<Control-q>', lambda e: self._quit())

        # ═══════════════════════════════════════════════════════
        # 控制窗口定位 + 系统托盘
        # ═══════════════════════════════════════════════════════
        self.root.geometry(f'{ctrl_w}x{ctrl_h}+{self.screen_w - ctrl_w - 20}+{self.screen_h - ctrl_h - 50}')
        self.root.attributes('-topmost', True)
        self._tray_visible = True
        self._tray = None
        self._create_tray()

        if sys.stdout is not None:
            print(f'Desktop Cat ready ({self.screen_w}x{self.screen_h})')

    # ── 事件 ─────────────────────────────────────────────────
    def _bind_events(self):
        self.canvas.bind('<Button-1>', self._on_mouse_down)
        self.canvas.bind('<B1-Motion>', self._on_mouse_drag)
        self.canvas.bind('<ButtonRelease-1>', self._on_mouse_up)
        self.canvas.bind('<Double-1>', self._on_double_click)
        self.canvas.bind('<Motion>', self._on_mouse_move)

    def _on_mouse_down(self, event):
        if self.task_panel.visible:
            self.task_panel.hide()
        if self.pomodoro.visible:
            self.pomodoro.hide()

        if self.cat.contains_point(event.x, event.y):
            self._drag_info = {
                'start_x': event.x, 'start_y': event.y,
                'cat_x': self.cat.x, 'cat_y': self.cat.y,
                'moved': False,
            }
            self._click_info = {'x': event.x, 'y': event.y}
            self.cat.wake_up()
            self.cat.set_emotion('happy')
            self._show_bubble(self.cat.get_random_meow())

    def _on_mouse_drag(self, event):
        if not self._drag_info:
            return
        dx = event.x - self._drag_info['start_x']
        dy = event.y - self._drag_info['start_y']
        if abs(dx) > 2 or abs(dy) > 2:
            self._drag_info['moved'] = True
            new_x = self._drag_info['cat_x'] + dx
            new_y = self._drag_info['cat_y'] + dy
            margin = 60
            new_x = max(margin, min(new_x, self.screen_w - margin))
            new_y = max(margin, min(new_y, self.screen_h - margin))
            self.cat.set_position(new_x, new_y)
            if self._bubble_text is not None:
                self._redraw_bubble()

    def _on_mouse_up(self, event):
        if not self._drag_info:
            return
        if not self._drag_info['moved'] and self._click_info:
            self.cat.set_emotion('happy')
        self._drag_info = None
        self._click_info = None

    def _on_double_click(self, event):
        if self.cat.contains_point(event.x, event.y):
            self.cat.set_emotion('happy')
            self.task_panel.show()

    def _on_mouse_move(self, event):
        if self.cat.contains_point(event.x, event.y):
            self.cat.on_hover(event.x, event.y)

    # ── 气泡 ─────────────────────────────────────────────────
    def _show_bubble(self, text):
        self._bubble_text = text
        self._redraw_bubble()
        if self._bubble_timer is not None:
            self.root.after_cancel(self._bubble_timer)
        self._bubble_timer = self.root.after(2500, self._clear_bubble)

    def _redraw_bubble(self):
        if self._bubble_text is None:
            return
        self.canvas.delete('bubble')

        s = self.cat.dpi_scale
        cx = self.cat.x
        head_top = self.cat.y - int(235 * s)

        font = ('Segoe UI', 13, 'bold')
        text_id = self.canvas.create_text(0, 0, text=self._bubble_text, font=font, anchor='nw')
        x1, y1, x2, y2 = self.canvas.bbox(text_id)
        self.canvas.delete(text_id)

        pad_x, pad_y = int(14 * s), int(8 * s)
        w = x2 - x1 + pad_x * 2
        h = y2 - y1 + pad_y * 2
        gap = int(6 * s)

        left = cx - w / 2
        right = cx + w / 2
        bottom = head_top - gap
        top = bottom - h

        border = max(2, int(2 * s))
        self.canvas.create_rectangle(
            left - border, top - border, right + border, bottom + border,
            fill='#000', outline='', tags='bubble',
        )
        self.canvas.create_rectangle(
            left, top, right, bottom,
            fill='#ffffff', outline='', tags='bubble',
        )
        tw = int(9 * s)
        tw_inner = int(7 * s)
        th = int(11 * s)
        th_inner = int(9 * s)
        self.canvas.create_polygon(
            cx - tw, bottom, cx + tw, bottom, cx, bottom + th,
            fill='#000', outline='', tags='bubble',
        )
        self.canvas.create_polygon(
            cx - tw_inner, bottom, cx + tw_inner, bottom, cx, bottom + th_inner,
            fill='#ffffff', outline='', tags='bubble',
        )
        self.canvas.create_text(
            cx, top + h / 2, text=self._bubble_text,
            fill='#333', font=font, anchor='center', tags='bubble',
        )
        self.canvas.tag_raise('bubble')

    def _clear_bubble(self):
        self._bubble_text = None
        self._bubble_timer = None
        self.canvas.delete('bubble')

    def _hide_all(self):
        self.task_panel.hide()
        self.pomodoro.hide()

    # ── 系统托盘 ─────────────────────────────────────────────
    def _create_tray(self):
        try:
            import pystray
        except ImportError:
            return

        icon_img = _create_tray_image(64)
        menu = pystray.Menu(
            pystray.MenuItem('显示/隐藏', self._tray_toggle, default=True),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem('退出', self._tray_quit),
        )
        self._tray = pystray.Icon('siamese_cat', icon_img, '桌面暹罗猫', menu)
        t = threading.Thread(target=self._tray.run, daemon=True)
        t.start()

    def _tray_toggle(self):
        self.root.after(0, self._toggle_visibility)

    def _tray_quit(self):
        self.root.after(0, self._quit)

    def _toggle_visibility(self):
        if self._tray_visible:
            self._hide_to_tray()
        else:
            self._show_from_tray()

    def _hide_to_tray(self, *args):
        self._tray_visible = False
        self.cat_win.withdraw()
        self.root.withdraw()
        self._hide_all()

    def _show_from_tray(self):
        self._tray_visible = True
        self.root.deiconify()
        self.cat_win.deiconify()

    def _quit(self, *args):
        self._hide_all()
        if self._tray:
            self._tray.stop()
        self.root.destroy()

    def run(self):
        self.root.mainloop()


if __name__ == '__main__':
    _kill_all_old_cats()
    _register_pid()
    app = DesktopCatApp()
    app.run()
