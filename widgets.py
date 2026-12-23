import json
import os
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

from PySide6.QtCore import QPoint, QRectF, Qt, QThread, QTimer, Signal
from PySide6.QtGui import (
    QColor,
    QFont,
    QFontDatabase,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
    QRadialGradient,
)
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QGraphicsDropShadowEffect,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMenu,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

BASE_DIR = Path(__file__).parent
STATE_FILE = BASE_DIR / "widget_states.json"
TODO_FILE = BASE_DIR / "todos.json"

LAT = 50.8606
LON = 4.3778


def pick_font_family() -> str:
    available = set(QFontDatabase.families())
    for name in ("Inter", "SF Pro Display", "Ubuntu", "Noto Sans", "DejaVu Sans"):
        if name in available:
            return name
    return "Sans Serif"


class GlassWidgetBase(QWidget):
    def __init__(self, widget_id: str, width: int, height: int, default_pos: tuple[int, int]):
        super().__init__()
        self.widget_id = widget_id
        self._drag_pos = None
        self._topmost = True
        self._glass_mode = "obsidian"
        self.font_family = pick_font_family()

        self.setWindowTitle(widget_id)
        self.resize(width, height)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)

        self.body_layout = QVBoxLayout(self)
        self.body_layout.setContentsMargins(22, 18, 22, 18)
        self.body_layout.setSpacing(8)

        shadow = QGraphicsDropShadowEffect(self)
        shadow.setBlurRadius(32)
        shadow.setOffset(0, 10)
        shadow.setColor(QColor(0, 0, 0, 120))
        self.setGraphicsEffect(shadow)

        self._load_state(default_pos)
        self._apply_window_flags()

    def _load_state(self, default_pos: tuple[int, int]):
        x, y = default_pos
        if STATE_FILE.exists():
            try:
                data = json.loads(STATE_FILE.read_text(encoding="utf-8"))
                entry = data.get(self.widget_id, {})
                self._glass_mode = entry.get("glass_mode", "obsidian")
                self._topmost = bool(entry.get("topmost", True))
                pos = entry.get("pos")
                if isinstance(pos, list) and len(pos) == 2:
                    x, y = int(pos[0]), int(pos[1])
            except (OSError, ValueError, TypeError, json.JSONDecodeError):
                pass
        self.move(QPoint(x, y))

    def _save_state(self):
        data = {}
        if STATE_FILE.exists():
            try:
                data = json.loads(STATE_FILE.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                data = {}
        data[self.widget_id] = {
            "glass_mode": self._glass_mode,
            "topmost": self._topmost,
            "pos": [self.x(), self.y()],
        }
        try:
            STATE_FILE.write_text(json.dumps(data, indent=2), encoding="utf-8")
        except OSError:
            pass

    def _apply_window_flags(self):
        flags = Qt.WindowType.FramelessWindowHint
        if self._topmost:
            flags |= Qt.WindowType.WindowStaysOnTopHint
        self.setWindowFlags(flags)
        if self.isVisible():
            self.show()

    def extra_menu_actions(self, menu: QMenu):
        pass

    def handle_extra_action(self, action):
        pass

    def _open_menu(self, global_pos: QPoint):
        menu = QMenu(self)
        menu.setStyleSheet(
            """
            QMenu {
                background: rgba(18, 24, 34, 245);
                color: #eef4fa;
                border: 1px solid rgba(255, 255, 255, 50);
                border-radius: 10px;
                padding: 4px;
            }
            QMenu::item:selected {
                background: rgba(110, 178, 255, 110);
                border-radius: 6px;
            }
            """
        )

        theme_menu = menu.addMenu("Thème verre")
        act_obs = theme_menu.addAction("Obsidian")
        act_frost = theme_menu.addAction("Frost")
        act_aurora = theme_menu.addAction("Aurora")

        topmost_action = menu.addAction("Toujours au premier plan")
        topmost_action.setCheckable(True)
        topmost_action.setChecked(self._topmost)

        self.extra_menu_actions(menu)

        menu.addSeparator()
        quit_action = menu.addAction("Fermer ce widget")

        chosen = menu.exec(global_pos)
        if chosen in (act_obs, act_frost, act_aurora):
            self._glass_mode = {act_obs: "obsidian", act_frost: "frost", act_aurora: "aurora"}[chosen]
            self.update()
            self._save_state()
        elif chosen == topmost_action:
            self._topmost = topmost_action.isChecked()
            self._apply_window_flags()
            self._save_state()
        elif chosen == quit_action:
            self.close()
        elif chosen is not None:
            self.handle_extra_action(chosen)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        rect = QRectF(self.rect()).adjusted(12.0, 12.0, -12.0, -12.0)
        radius = 24.0
        path = QPainterPath()
        path.addRoundedRect(rect, radius, radius)

        if self._glass_mode == "frost":
            c_top, c_mid, c_bot = QColor(235, 244, 255, 72), QColor(145, 175, 210, 88), QColor(50, 72, 102, 145)
            glow, border = QColor(190, 225, 255, 45), QColor(255, 255, 255, 145)
        elif self._glass_mode == "aurora":
            c_top, c_mid, c_bot = QColor(34, 197, 175, 62), QColor(36, 62, 118, 135), QColor(14, 18, 34, 195)
            glow, border = QColor(64, 224, 208, 52), QColor(140, 240, 228, 115)
        else:
            c_top, c_mid, c_bot = QColor(255, 255, 255, 42), QColor(22, 29, 41, 155), QColor(9, 13, 20, 212)
            glow, border = QColor(96, 165, 250, 48), QColor(255, 255, 255, 92)

        grad = QLinearGradient(rect.topLeft(), rect.bottomLeft())
        grad.setColorAt(0.0, c_top)
        grad.setColorAt(0.45, c_mid)
        grad.setColorAt(1.0, c_bot)

        painter.save()
        painter.setClipPath(path)
        painter.fillPath(path, grad)

        rad = QRadialGradient(rect.topLeft() + QPoint(80, 45), 180)
        rad.setColorAt(0.0, glow)
        rad.setColorAt(1.0, QColor(0, 0, 0, 0))
        painter.fillPath(path, rad)

        hl_rect = QRectF(rect.x() + 14, rect.y() + 2, rect.width() - 28, rect.height() * 0.22)
        hl_grad = QLinearGradient(hl_rect.topLeft(), hl_rect.bottomLeft())
        hl_grad.setColorAt(0.0, QColor(255, 255, 255, 65))
        hl_grad.setColorAt(1.0, QColor(255, 255, 255, 0))
        painter.fillRect(hl_rect, hl_grad)
        painter.restore()

        painter.setPen(QPen(border, 1.2))
        painter.drawPath(path)
        painter.end()
        super().paintEvent(event)

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            handle = self.windowHandle()
            if handle is not None and handle.startSystemMove():
                event.accept()
                return
            self._drag_pos = event.globalPosition().toPoint() - self.pos()
            event.accept()
        elif event.button() == Qt.MouseButton.RightButton:
            self._open_menu(event.globalPosition().toPoint())

    def mouseMoveEvent(self, event):
        if self._drag_pos is not None and (event.buttons() & Qt.MouseButton.LeftButton):
            self.move(event.globalPosition().toPoint() - self._drag_pos)
            event.accept()

    def mouseReleaseEvent(self, event):
        self._drag_pos = None
        self._save_state()

    def closeEvent(self, event):
        self._save_state()
        super().closeEvent(event)


class ClockWidget(GlassWidgetBase):
    def __init__(self, default_pos=(60, 60)):
        super().__init__("clock", 330, 150, default_pos)

        font = QFont(self.font_family, 44, QFont.Weight.Light)
        self.time_lbl = QLabel("--:--:--")
        self.time_lbl.setFont(font)
        self.time_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.time_lbl.setStyleSheet("color: rgba(248, 250, 253, 250); letter-spacing: 2px;")

        self.date_lbl = QLabel("")
        self.date_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.date_lbl.setStyleSheet("color: rgba(185, 200, 218, 210); font-size: 12px;")

        self.body_layout.addWidget(self.time_lbl)
        self.body_layout.addWidget(self.date_lbl)

        self.timer = QTimer(self)
        self.timer.timeout.connect(self.tick)
        self.timer.start(1000)
        self.tick()

    def tick(self):
        self.time_lbl.setText(time.strftime("%H:%M:%S"))
        self.date_lbl.setText(time.strftime("%A %d %B %Y").capitalize())


class WeatherFetcher(QThread):
    done = Signal(str, str)

    def run(self):
        url = (
            f"https://api.open-meteo.com/v1/forecast"
            f"?latitude={LAT}&longitude={LON}&current=temperature_2m,weather_code"
        )
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "GlassWeather/1.0"})
            with urllib.request.urlopen(req, timeout=5) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            cur = data.get("current", {})
            temp = cur.get("temperature_2m")
            code = cur.get("weather_code", -1)
            if temp is not None:
                self.done.emit(f"{temp:.0f}°C", self._label(code))
                return
        except (urllib.error.URLError, TimeoutError, ValueError, KeyError):
            pass
        self.done.emit("--°C", "Hors ligne")

    @staticmethod
    def _label(code: int) -> str:
        if code == 0:
            return "Ciel clair"
        if code in (1, 2, 3):
            return "Nuageux"
        if code in (45, 48):
            return "Brouillard"
        if code in range(51, 68) or code in range(80, 83):
            return "Pluie"
        if code in range(71, 78) or code in (85, 86):
            return "Neige"
        if code >= 95:
            return "Orage"
        return "Variable"


class WeatherWidget(GlassWidgetBase):
    def __init__(self, default_pos=(60, 225)):
        super().__init__("weather", 240, 125, default_pos)
        self._refresh_action = None

        self.temp_lbl = QLabel("--°C")
        self.temp_lbl.setFont(QFont(self.font_family, 28, QFont.Weight.DemiBold))
        self.temp_lbl.setStyleSheet("color: white;")

        self.desc_lbl = QLabel("Bruxelles · Chargement")
        self.desc_lbl.setStyleSheet("color: rgba(190, 208, 228, 215); font-size: 12px;")

        self.body_layout.addWidget(self.temp_lbl)
        self.body_layout.addWidget(self.desc_lbl)

        self.timer = QTimer(self)
        self.timer.timeout.connect(self.refresh)
        self.timer.start(15 * 60 * 1000)
        self.refresh()

    def refresh(self):
        self.worker = WeatherFetcher()
        self.worker.done.connect(self._on_done)
        self.worker.start()

    def _on_done(self, temp: str, desc: str):
        self.temp_lbl.setText(temp)
        self.desc_lbl.setText(f"Bruxelles · {desc}")

    def extra_menu_actions(self, menu: QMenu):
        self._refresh_action = menu.addAction("Rafraîchir la météo")

    def handle_extra_action(self, action):
        if action == self._refresh_action:
            self.refresh()


class SysWidget(GlassWidgetBase):
    def __init__(self, default_pos=(315, 225)):
        super().__init__("sys", 210, 125, default_pos)

        title = QLabel("SYSTÈME")
        title.setStyleSheet(
            "color: rgba(165, 214, 255, 210); font-size: 10px; font-weight: 700; letter-spacing: 1.2px;"
        )
        self.body_layout.addWidget(title)

        row = QHBoxLayout()
        self.cpu_lbl = self._metric_box("CPU --")
        self.ram_lbl = self._metric_box("RAM --")
        row.addWidget(self.cpu_lbl)
        row.addWidget(self.ram_lbl)
        self.body_layout.addLayout(row)

        self.timer = QTimer(self)
        self.timer.timeout.connect(self.refresh)
        self.timer.start(2000)
        self.refresh()

    def _metric_box(self, text: str) -> QLabel:
        lbl = QLabel(text)
        lbl.setFont(QFont(self.font_family, 13, QFont.Weight.DemiBold))
        lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lbl.setStyleSheet(
            """
            color: rgba(242, 248, 255, 240);
            background: rgba(255, 255, 255, 16);
            border: 1px solid rgba(255, 255, 255, 34);
            border-radius: 10px;
            padding: 10px 8px;
            """
        )
        return lbl

    def refresh(self):
        try:
            load1, _, _ = os.getloadavg()
        except OSError:
            load1 = 0.0
        self.cpu_lbl.setText(f"Load {load1:.1f}")

        mem_total = mem_avail = 0
        try:
            with open("/proc/meminfo", "r", encoding="utf-8") as f:
                for line in f:
                    if line.startswith("MemTotal:"):
                        mem_total = int(line.split()[1])
                    elif line.startswith("MemAvailable:"):
                        mem_avail = int(line.split()[1])
        except OSError:
            pass
        if mem_total > 0:
            pct = ((mem_total - mem_avail) / mem_total) * 100
            self.ram_lbl.setText(f"RAM {pct:.0f}%")


class TodoWidget(GlassWidgetBase):
    def __init__(self, default_pos=(60, 365)):
        super().__init__("todo", 340, 290, default_pos)

        header = QHBoxLayout()
        title = QLabel("TO-DO")
        title.setStyleSheet(
            "color: rgba(196, 208, 224, 210); font-size: 11px; font-weight: 700; letter-spacing: 1.3px;"
        )
        self.counter = QLabel("0/0")
        self.counter.setStyleSheet("color: rgba(155, 175, 200, 190); font-size: 11px;")
        header.addWidget(title)
        header.addStretch()
        header.addWidget(self.counter)
        self.body_layout.addLayout(header)

        inp_row = QHBoxLayout()
        self.input = QLineEdit()
        self.input.setPlaceholderText("Ajouter une tâche…")
        self.input.setStyleSheet(
            """
            QLineEdit {
                background: rgba(9, 13, 20, 140);
                color: white;
                border: 1px solid rgba(255, 255, 255, 45);
                border-radius: 10px;
                padding: 7px 10px;
            }
            """
        )
        self.input.returnPressed.connect(self.add_from_input)

        btn = QPushButton("+")
        btn.setFixedWidth(34)
        btn.setStyleSheet(
            """
            QPushButton {
                background: rgba(110, 178, 255, 180);
                color: white;
                border: none;
                border-radius: 10px;
                padding: 7px;
                font-weight: 700;
            }
            """
        )
        btn.clicked.connect(self.add_from_input)

        inp_row.addWidget(self.input)
        inp_row.addWidget(btn)
        self.body_layout.addLayout(inp_row)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setStyleSheet("QScrollArea { background: transparent; border: none; }")

        container = QWidget()
        container.setStyleSheet("background: transparent;")
        self.list_layout = QVBoxLayout(container)
        self.list_layout.setContentsMargins(0, 0, 0, 0)
        self.list_layout.setSpacing(6)
        self.list_layout.addStretch()

        scroll.setWidget(container)
        self.body_layout.addWidget(scroll, stretch=1)

        self._load_todos()

    def _load_todos(self):
        if TODO_FILE.exists():
            try:
                items = json.loads(TODO_FILE.read_text(encoding="utf-8"))
                for item in items:
                    self._add_row(item.get("text", ""), bool(item.get("done", False)), save=False)
                self._refresh_counter()
                return
            except (OSError, json.JSONDecodeError):
                pass
        self._add_row("Tester les widgets séparés", False, save=False)
        self._save_todos()

    def _save_todos(self):
        items = []
        for i in range(self.list_layout.count() - 1):
            row = self.list_layout.itemAt(i).widget()
            cb = row.findChild(QCheckBox) if row else None
            if cb:
                items.append({"text": cb.text(), "done": cb.isChecked()})
        try:
            TODO_FILE.write_text(json.dumps(items, ensure_ascii=False, indent=2), encoding="utf-8")
        except OSError:
            pass
        self._refresh_counter()

    def _refresh_counter(self):
        total = done = 0
        for i in range(self.list_layout.count() - 1):
            row = self.list_layout.itemAt(i).widget()
            cb = row.findChild(QCheckBox) if row else None
            if cb:
                total += 1
                done += int(cb.isChecked())
        self.counter.setText(f"{done}/{total}")

    def add_from_input(self):
        txt = self.input.text().strip()
        if txt:
            self._add_row(txt, False, save=True)
            self.input.clear()

    def _add_row(self, text: str, done: bool, save: bool):
        row = QWidget()
        row.setStyleSheet("background: rgba(255, 255, 255, 14); border-radius: 9px;")
        lay = QHBoxLayout(row)
        lay.setContentsMargins(8, 5, 6, 5)

        cb = QCheckBox(text)
        cb.setChecked(done)
        self._style_cb(cb, done)
        cb.stateChanged.connect(lambda _s, b=cb: (self._style_cb(b, b.isChecked()), self._save_todos()))

        rm = QPushButton("×")
        rm.setFixedSize(20, 20)
        rm.setStyleSheet(
            "background: transparent; border: none; color: rgba(240, 140, 140, 220); font-weight: 700;"
        )
        rm.clicked.connect(lambda _c, w=row: (w.setParent(None), w.deleteLater(), self._save_todos()))

        lay.addWidget(cb, stretch=1)
        lay.addWidget(rm)
        self.list_layout.insertWidget(max(0, self.list_layout.count() - 1), row)
        if save:
            self._save_todos()
        else:
            self._refresh_counter()

    @staticmethod
    def _style_cb(cb: QCheckBox, done: bool):
        if done:
            cb.setStyleSheet(
                "background: transparent; color: rgba(168, 182, 198, 130); text-decoration: line-through;"
            )
        else:
            cb.setStyleSheet("background: transparent; color: rgba(242, 247, 252, 240);")


def main():
    app = QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(True)

    widgets = [
        ClockWidget(),
        WeatherWidget(),
        SysWidget(),
        TodoWidget(),
    ]
    for w in widgets:
        w.show()

    sys.exit(app.exec())


if __name__ == "__main__":
    main()
