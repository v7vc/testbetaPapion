from PySide6.QtCore import QByteArray, QRectF, Qt
from PySide6.QtGui import QImage, QPainter, QColor, QPen
from PySide6.QtSvg import QSvgRenderer

LOGO_SVG = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 128 64">
<g>
<path d="M58 32 L58 31 C44 24 28 10 12 9 C6 9 4 13 5 19 C7 25 8 29 8 32 Z" fill="#c084fc"/>
<path d="M58 32 L58 33 C44 40 28 54 12 55 C6 55 4 51 5 45 C7 39 8 35 8 32 Z" fill="#9333ea"/>
<path d="M54 29 C42 23 30 15 18 12" stroke="#f3e8ff" stroke-opacity=".7" stroke-width="2" fill="none" stroke-linecap="round"/>
<path d="M56 32 L9 32" stroke="#6d28d9" stroke-opacity=".5" stroke-width="1.5" fill="none"/>
</g>
<g transform="translate(128,0) scale(-1,1)">
<g>
<path d="M58 32 L58 31 C44 24 28 10 12 9 C6 9 4 13 5 19 C7 25 8 29 8 32 Z" fill="#c084fc"/>
<path d="M58 32 L58 33 C44 40 28 54 12 55 C6 55 4 51 5 45 C7 39 8 35 8 32 Z" fill="#9333ea"/>
<path d="M54 29 C42 23 30 15 18 12" stroke="#f3e8ff" stroke-opacity=".7" stroke-width="2" fill="none" stroke-linecap="round"/>
<path d="M56 32 L9 32" stroke="#6d28d9" stroke-opacity=".5" stroke-width="1.5" fill="none"/>
</g>
</g>
<rect x="52" y="18" width="24" height="28" rx="9" fill="#6d28d9"/>
<rect x="56" y="22" width="5" height="20" rx="2.5" fill="#a855f7"/>
<rect x="68" y="22" width="4" height="20" rx="2" fill="#4c1d95" fill-opacity=".5"/>
</svg>"""


def _render(painter, rect):
    QSvgRenderer(QByteArray(LOGO_SVG.encode())).render(painter, rect)


def logo_image(w):
    h = w // 2
    img = QImage(w, h, QImage.Format_ARGB32)
    img.fill(Qt.transparent)
    p = QPainter(img)
    p.setRenderHint(QPainter.Antialiasing)
    _render(p, QRectF(0, 0, w, h))
    p.end()
    return img


def icon_image(size=256):
    img = QImage(size, size, QImage.Format_ARGB32)
    img.fill(Qt.transparent)
    p = QPainter(img)
    p.setRenderHint(QPainter.Antialiasing)
    p.setBrush(QColor("#1a1230"))
    p.setPen(QPen(QColor("#7c3aed"), size * 0.02))
    p.drawRoundedRect(QRectF(size*0.01, size*0.01, size*0.98, size*0.98), size * 0.22, size * 0.22)
    m = size * 0.12
    w = size - 2 * m
    _render(p, QRectF(m, (size - w / 2) / 2, w, w / 2))
    p.end()
    return img
