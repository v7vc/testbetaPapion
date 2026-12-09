THEMES = {
    "night_violet": {"bg": "#100e19", "side": "#14111f", "card": "#1b1829", "card2": "#221e33", "line": "#2b2740",
                     "text": "#ece8ff", "muted": "#9a93b8", "good": "#4ade80", "bad": "#f87171", "warn": "#fbbf24", "dark": True},
    "amoled": {"bg": "#000000", "side": "#07070a", "card": "#101014", "card2": "#17171d", "line": "#23232b",
               "text": "#f2f2f7", "muted": "#8e8ea0", "good": "#4ade80", "bad": "#f87171", "warn": "#fbbf24", "dark": True},
    "midnight": {"bg": "#0b111c", "side": "#0e1524", "card": "#141d30", "card2": "#1a2540", "line": "#243152",
                 "text": "#e6edff", "muted": "#8fa0c4", "good": "#4ade80", "bad": "#f87171", "warn": "#fbbf24", "dark": True},
    "daylight": {"bg": "#f6f4fc", "side": "#ffffff", "card": "#ffffff", "card2": "#efeaff", "line": "#e1daf3",
                 "text": "#1d1633", "muted": "#6d6488", "good": "#16a34a", "bad": "#dc2626", "warn": "#d97706", "dark": False},
}
ACCENTS = ["#8b6cf6", "#93c5fd", "#f9a8d4", "#fbbf24", "#67e8f9"]

cur = dict(THEMES["night_violet"])
cur["accent"] = ACCENTS[0]


def apply(theme, accent_idx):
    cur.clear()
    cur.update(THEMES.get(theme, THEMES["night_violet"]))
    cur["accent"] = ACCENTS[accent_idx % len(ACCENTS)]
    a = cur["accent"]
    # soft tinted surface for selected rows / chips
    cur["sel"] = mix(a, cur["card"], 0.22)
    cur["on_accent"] = "#14101f" if lum(a) > 0.55 else "#ffffff"


def lum(h):
    r, g, b = (int(h[i:i + 2], 16) / 255 for i in (1, 3, 5))
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def mix(a, b, t):
    ca = [int(a[i:i + 2], 16) for i in (1, 3, 5)]
    cb = [int(b[i:i + 2], 16) for i in (1, 3, 5)]
    return "#%02x%02x%02x" % tuple(int(x * t + y * (1 - t)) for x, y in zip(ca, cb))


def qss():
    c = cur
    return f"""
* {{ font-family: 'Segoe UI', Tahoma; font-size: 13px; color: {c['text']}; outline: 0; }}
QWidget#root, QWidget#page {{ background: {c['bg']}; }}
QScrollArea, QScrollArea > QWidget > QWidget {{ background: transparent; border: none; }}
QFrame#side {{ background: {c['side']}; border-right: 1px solid {c['line']}; }}
QFrame#card {{ background: {c['card']}; border: 1px solid {c['line']}; border-radius: 18px; }}
QLabel {{ background: transparent; }}
QLabel#h1 {{ font-size: 22px; font-weight: 600; }}
QLabel#h2 {{ font-size: 15px; font-weight: 600; }}
QLabel#sec {{ font-size: 13px; font-weight: 600; color: {c['muted']}; padding: 6px 4px 0 4px; }}
QLabel#muted {{ color: {c['muted']}; }}
QPushButton#btn {{ background: {c['card2']}; border: 1px solid {c['line']}; border-radius: 12px; padding: 9px 16px; }}
QPushButton#btn:hover {{ background: {c['sel']}; border-color: {c['accent']}; }}
QPushButton#ghost {{ background: transparent; border: none; border-radius: 10px; padding: 6px 10px; }}
QPushButton#ghost:hover {{ background: {c['card2']}; }}
QPushButton#primary {{ background: {c['accent']}; color: {c['on_accent']}; border: none; border-radius: 12px; padding: 9px 18px; font-weight: 600; }}
QPushButton#primary:hover {{ background: {mix(c['accent'], '#ffffff', 0.82)}; }}
QPushButton#danger {{ background: transparent; border: 1px solid {c['bad']}; color: {c['bad']}; border-radius: 12px; padding: 9px 16px; }}
QPlainTextEdit, QTextEdit, QLineEdit {{ background: {c['bg']}; border: 1px solid {c['line']}; border-radius: 10px; padding: 8px; selection-background-color: {c['accent']}; }}
QPlainTextEdit#log {{ font-family: Consolas, monospace; font-size: 12px; }}
QLineEdit:focus, QPlainTextEdit:focus {{ border-color: {c['accent']}; }}
QDialog, QMessageBox, QInputDialog {{ background: {c['card']}; }}
QComboBox {{ background: {c['card2']}; border: 1px solid {c['line']}; border-radius: 10px; padding: 7px 12px; }}
QComboBox QAbstractItemView {{ background: {c['card']}; border: 1px solid {c['line']}; selection-background-color: {c['sel']}; }}
QComboBox::drop-down {{ border: none; width: 22px; }}
QSlider::groove:horizontal {{ height: 4px; background: {c['line']}; border-radius: 2px; }}
QSlider::sub-page:horizontal {{ background: {c['accent']}; border-radius: 2px; }}
QSlider::handle:horizontal {{ background: {c['accent']}; width: 18px; height: 18px; margin: -7px 0; border-radius: 9px; }}
QScrollBar:vertical {{ background: transparent; width: 10px; margin: 2px; }}
QScrollBar::handle:vertical {{ background: {c['line']}; border-radius: 4px; min-height: 30px; }}
QScrollBar::add-line, QScrollBar::sub-line {{ height: 0; }}
QToolTip {{ background: {c['card2']}; color: {c['text']}; border: 1px solid {c['line']}; padding: 4px 8px; }}
"""
