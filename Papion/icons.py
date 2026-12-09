import os
from PySide6.QtCore import Qt
from PySide6.QtGui import QIcon, QPixmap, QPainter, QColor
from PySide6.QtSvg import QSvgRenderer
from .core import base_dir

_cache = {}


def _tinted(path, color, size):
    pm = QPixmap(size, size)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    QSvgRenderer(path).render(p)
    p.setCompositionMode(QPainter.CompositionMode_SourceIn)
    p.fillRect(pm.rect(), QColor(color))
    p.end()
    return pm


def icon(name, color="#e9e1ff", on_color=None, size=64):
    key = (name, color, on_color, size)
    if key in _cache:
        return _cache[key]
    ic = QIcon()
    path = os.path.join(base_dir(), "assets", "icons", name + ".svg")
    if os.path.exists(path):
        ic.addPixmap(_tinted(path, color, size), QIcon.Normal, QIcon.Off)
        ic.addPixmap(_tinted(path, on_color or color, size), QIcon.Normal, QIcon.On)
    _cache[key] = ic
    return ic
