# wd7-widgets

Floating liquid glass desktop widgets for Ubuntu built with **Python** and **PySide6**.

## Widgets included
- **Clock**: live time and date.
- **Weather**: current temperature and conditions via Open-Meteo (with offline fallback).
- **System**: CPU load average and RAM usage from `/proc/meminfo`.
- **To-Do**: persistent task list saved in `todos.json`.

## Features
- Frameless, translucent `QPainter` glass panels with **Obsidian**, **Frost**, and **Aurora** themes.
- Drag-to-move support (with compositor `startSystemMove()` fallback) and right-click context menu.
- Persistent positions, themes, and topmost state in `widget_states.json`.

## Install & Run (Ubuntu)
```bash
# Option 1: distro packages (helpful if PEP 668 / Python 3.14 venv blocks pip)
sudo apt update
sudo apt install -y python3-pyside6.qtcore python3-pyside6.qtgui python3-pyside6.qtwidgets

python3 widgets.py
