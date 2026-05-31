"""
桌面暹罗猫 — Tkinter 轻量版
透明无边框窗口 / Canvas 绘制 + PNG 精灵图 / 任务面板 / 番茄钟
"""
import atexit
import ctypes
import os
import subprocess
import sys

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
    """杀掉所有旧猫进程并清空 PID 文件"""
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
    # 追加当前 PID
    with open(PID_FILE, 'a') as f:
        f.write(current + '\n')
    # 退出时从文件中移除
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


class DesktopCatApp:
    def __init__(self):
        self.root = tk.Tk()
        self.root.title('Desktop Cat')

        self.screen_w = self.root.winfo_screenwidth()
        self.screen_h = self.root.winfo_screenheight()

        # 全屏透明窗口
        self.root.geometry(f'{self.screen_w}x{self.screen_h}+0+0')
        self.root.overrideredirect(True)
        self.root.attributes('-topmost', True)

        # ★ 透明色（必须是画布和窗口的背景色）
        self.transparent_color = '#010101'
        self.root.configure(bg=self.transparent_color)
        self.root.attributes('-transparentcolor', self.transparent_color)

        # 画布（全屏）
        self.canvas = tk.Canvas(
            self.root, width=self.screen_w, height=self.screen_h,
            bg=self.transparent_color, highlightthickness=0, bd=0,
        )
        self.canvas.pack()

        # ── 猫引擎 ──
        self.cat = CatEngine(self.canvas, self.screen_w, self.screen_h,
                             self.transparent_color, dpi_scale=DPI_SCALE)
        self.cat.start()

        # ── 番茄钟 + 任务面板（顺序重要：task_panel 需要 pomodoro 引用）──
        self.pomodoro = PomodoroTimer(self.root, self.cat, dpi_scale=DPI_SCALE, data_dir=DATA_DIR)
        self.task_panel = TaskPanel(self.root, self.cat, pomodoro=self.pomodoro, dpi_scale=DPI_SCALE, data_dir=DATA_DIR)
        self.pomodoro.set_task_panel(self.task_panel)

        # ── 事件绑定 ──
        self._drag_info = None
        self._click_info = None
        self._bubble_text = None   # 当前气泡文字（None=无气泡）
        self._bubble_timer = None  # 气泡自动消失定时器
        self._bind_events()

        # ── 快捷键 ──
        self.root.bind('<Control-t>', lambda e: self.task_panel.show())
        self.root.bind('<Control-p>', lambda e: self.pomodoro.show())
        self.root.bind('<Escape>', lambda e: self._hide_all())
        self.root.bind('<Control-q>', lambda e: self.root.destroy())

        if sys.stdout is not None:
            print(f'Tkinter Desktop Cat ready ({self.screen_w}x{self.screen_h})')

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

    def _show_bubble(self, text):
        """在猫头顶显示气泡，拖动时跟随"""
        self._bubble_text = text
        self._redraw_bubble()
        # 重置自动消失定时器
        if self._bubble_timer is not None:
            self.root.after_cancel(self._bubble_timer)
        self._bubble_timer = self.root.after(2500, self._clear_bubble)

    def _redraw_bubble(self):
        """根据猫当前位置重绘气泡"""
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
        # 三角边框
        t = border
        tw = int(9 * s)
        tw_inner = int(7 * s)
        th = int(11 * s)
        th_inner = int(9 * s)
        self.canvas.create_polygon(
            cx - tw, bottom, cx + tw, bottom, cx, bottom + th,
            fill='#000', outline='', tags='bubble',
        )
        # 三角白底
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
        """清除气泡"""
        self._bubble_text = None
        self._bubble_timer = None
        self.canvas.delete('bubble')

    def _hide_all(self):
        self.task_panel.hide()
        self.pomodoro.hide()

    def run(self):
        self.root.mainloop()


if __name__ == '__main__':
    _kill_all_old_cats()
    _register_pid()
    app = DesktopCatApp()
    app.run()
