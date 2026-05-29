# 桌面暹罗猫 🐱

一只住在你桌面上的暹罗猫宠物，基于 Python Tkinter 构建。

## 功能

- **桌面宠物** — 猫咪在桌面自由活动，有呼吸、眨眼、摇尾巴等动画
- **待机动作** — 伸懒腰、左右张望
- **拖拽互动** — 点击拖拽猫咪到任意位置，点击会喵喵叫
- **任务面板** — Ctrl+T 打开，添加/完成/删除每日任务，支持优先级
- **番茄钟** — Ctrl+P 打开，25 分钟专注 + 5 分钟休息
- **透明无边框** — 完美融入桌面背景

## 运行

```
pip install -r requirements.txt
python run.py
```

## 打包为 exe

```
pip install pyinstaller
pyinstaller --onefile --windowed --name "桌面暹罗猫" --add-data "assets;assets" run.py
```

exe 文件生成在 `dist/` 目录下，可直接发给他人双击运行，无需安装 Python。

## 快捷键

| 按键 | 功能 |
|------|------|
| Ctrl+T | 打开任务面板 |
| Ctrl+P | 打开番茄钟 |
| Esc | 关闭所有面板 |
| 双击猫咪 | 打开任务面板 |
