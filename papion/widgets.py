import math, collections
from PySide6.QtCore import (Qt, QTimer, QRectF, QPointF, QSize, Signal, QVariantAnimation, QEasingCurve,
                            QPropertyAnimation, QParallelAnimationGroup)
from PySide6.QtGui import (QPainter, QColor, QPen, QBrush, QPainterPath, QLinearGradient, QRadialGradient,
                           QConicalGradient, QFont, QFontMetrics)
from PySide6.QtWidgets import (QWidget, QFrame, QHBoxLayout, QVBoxLayout, QLabel, QStackedWidget,
                               QGraphicsOpacityEffect, QSizePolicy, QGraphicsDropShadowEffect)
from . import theme
from .icons import icon


def C(name, alpha=None):
    c = QColor(theme.cur[name] if name in theme.cur else name)
    if alpha is not None:
        c.setAlphaF(alpha)
    return c


def anim(start, end, ms, cb, curve=QEasingCurve.OutCubic, parent=None):
    a = QVariantAnimation(parent)
    a.setStartValue(start)
    a.setEndValue(end)
    a.setDuration(ms)
    a.setEasingCurve(curve)
    a.valueChanged.connect(cb)
    a.start()
    return a


class Ticker(QWidget):
    """Base for widgets that animate continuously only while visible."""
    def __init__(self, parent=None, fps=60):
        super().__init__(parent)
        self.phase = 0.0
        self._t = QTimer(self)
        self._t.setInterval(int(1000 / fps))
        self._t.timeout.connect(self._tick)

    def _tick(self):
        self.phase += 0.016
        self.update()

    def showEvent(self, e):
        self._t.start()

    def hideEvent(self, e):
        self._t.stop()


class PowerButton(Ticker):
    clicked = Signal()

    def __init__(self, size=250, parent=None):
        super().__init__(parent)
        self.setFixedSize(size, size)
        self.state = "off"
        self.hov = 0.0
        self.press = 0.0
        self.on_t = 0.0          # 0..1 eased "connected" amount
        self.setCursor(Qt.PointingHandCursor)
        self.setMouseTracking(True)
        self._ha = None

    def set_state(self, st):
        self.state = st

    def _hover(self, to):
        self._ha = anim(self.hov, to, 180, lambda v: setattr(self, "hov", v), parent=self)

    def enterEvent(self, e):
        self._hover(1.0)

    def leaveEvent(self, e):
        self._hover(0.0)
        self.press = 0

    def mousePressEvent(self, e):
        self.press = 1.0

    def mouseReleaseEvent(self, e):
        self.press = 0.0
        if self.rect().contains(e.position().toPoint()):
            self.clicked.emit()

    def paintEvent(self, e):
        target = 1.0 if self.state == "on" else 0.0
        self.on_t += (target - self.on_t) * 0.08
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        cx, cy = self.width() / 2, self.height() / 2
        acc = C("accent")
        R = self.width() / 2
        k = 1 + 0.035 * self.hov - 0.04 * self.press
        # soft glow while connected (pulsing)
        if self.on_t > 0.01:
            pulse = 0.55 + 0.25 * math.sin(self.phase * 2.2)
            g = QRadialGradient(cx, cy, R)
            c0 = C("accent", 0.55 * pulse * self.on_t)
            g.setColorAt(0.55, c0)
            g.setColorAt(1.0, C("accent", 0))
            p.setBrush(g)
            p.setPen(Qt.NoPen)
            p.drawEllipse(QPointF(cx, cy), R, R)
            # expanding ripple rings
            for i in range(2):
                ph = (self.phase * 0.5 + i * 0.5) % 1.0
                rr = R * (0.62 + 0.36 * ph)
                p.setBrush(Qt.NoBrush)
                p.setPen(QPen(C("accent", 0.35 * (1 - ph) * self.on_t), 2))
                p.drawEllipse(QPointF(cx, cy), rr, rr)
        # outer ring
        r_ring = R * 0.62 * k
        ring = QPen(C("line"), 3)
        p.setBrush(Qt.NoBrush)
        p.setPen(ring)
        p.drawEllipse(QPointF(cx, cy), r_ring, r_ring)
        rect = QRectF(cx - r_ring, cy - r_ring, 2 * r_ring, 2 * r_ring)
        if self.state == "busy":     # rotating comet arc
            g = QConicalGradient(cx, cy, -self.phase * 280)
            g.setColorAt(0.0, C("accent", 1))
            g.setColorAt(0.45, C("accent", 0))
            g.setColorAt(1.0, C("accent", 0))
            pen = QPen(QBrush(g), 5, Qt.SolidLine, Qt.RoundCap)
            p.setPen(pen)
            p.drawEllipse(rect)
        else:                        # breathing accent arc when idle, full ring when connected
            span = 90 + 270 * self.on_t
            breath = 0.5 + 0.5 * math.sin(self.phase * 1.6)
            a = (0.35 + 0.35 * breath) if self.on_t < 0.5 else 1.0
            p.setPen(QPen(C("accent", a), 4, Qt.SolidLine, Qt.RoundCap))
            p.drawArc(rect, int((-60 - self.phase * 20 * (1 - self.on_t)) * 16), int(-span * 16))
        # inner disc
        r_in = R * 0.50 * k
        grad = QLinearGradient(cx, cy - r_in, cx, cy + r_in)
        base = QColor(theme.cur["accent"])
        top = QColor(base)
        top.setHsl(top.hslHue(), top.hslSaturation(), min(255, top.lightness() + 18))
        grad.setColorAt(0, top)
        grad.setColorAt(1, base)
        p.setPen(Qt.NoPen)
        p.setBrush(grad)
        if self.state == "busy":
            p.setOpacity(0.78 + 0.22 * math.sin(self.phase * 5))
        p.drawEllipse(QPointF(cx, cy), r_in, r_in)
        p.setOpacity(1)
        # power glyph
        gl = QColor(theme.cur["bg"]) if theme.cur["dark"] else QColor("#ffffff")
        pen = QPen(gl, r_in * 0.12, Qt.SolidLine, Qt.RoundCap)
        p.setPen(pen)
        p.setBrush(Qt.NoBrush)
        gr = r_in * 0.40
        p.drawArc(QRectF(cx - gr, cy - gr + r_in * 0.04, 2 * gr, 2 * gr), 120 * 16, 300 * 16)
        p.drawLine(QPointF(cx, cy - gr * 1.15), QPointF(cx, cy - gr * 0.1))


class Spinner(Ticker):
    def __init__(self, size=18, parent=None):
        super().__init__(parent)
        self.setFixedSize(size, size)

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        m = 3
        r = QRectF(m, m, self.width() - 2 * m, self.height() - 2 * m)
        p.setPen(QPen(C("line"), 2.2))
        p.drawEllipse(r)
        p.setPen(QPen(C("accent"), 2.2, Qt.SolidLine, Qt.RoundCap))
        p.drawArc(r, int(-self.phase * 360 * 2 * 16), 100 * 16)


class IndeterminateBar(Ticker):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedHeight(3)
        self.active = False

    def paintEvent(self, e):
        if not self.active:
            return
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w = self.width()
        t = (self.phase * 0.9) % 1.0
        seg = w * 0.38
        x = -seg + (w + seg) * t
        p.setPen(Qt.NoPen)
        g = QLinearGradient(x, 0, x + seg, 0)
        g.setColorAt(0, C("accent", 0))
        g.setColorAt(0.5, C("accent"))
        g.setColorAt(1, C("accent", 0))
        p.setBrush(g)
        p.drawRoundedRect(QRectF(x, 0, seg, 3), 1.5, 1.5)


class Toggle(QWidget):
    toggled = Signal(bool)

    def __init__(self, checked=False, parent=None):
        super().__init__(parent)
        self.setFixedSize(54, 32)
        self.checked = checked
        self.t = 1.0 if checked else 0.0
        self.setCursor(Qt.PointingHandCursor)
        self._a = None

    def set_checked(self, v, animate=True):
        self.checked = v
        if animate:
            self._a = anim(self.t, 1.0 if v else 0.0, 220, self._set, QEasingCurve.OutBack, self)
        else:
            self._set(1.0 if v else 0.0)

    def _set(self, v):
        self.t = float(v)
        self.update()

    def mouseReleaseEvent(self, e):
        self.set_checked(not self.checked)
        self.toggled.emit(self.checked)

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        t = max(0.0, min(1.0, self.t))
        off = QColor(theme.cur["card2"])
        off = QColor(theme.mix(theme.cur["line"], theme.cur["card2"], 0.6))
        bg = QColor(theme.mix(theme.cur["accent"], theme.mix(theme.cur["line"], theme.cur["card2"], 0.6), t))
        p.setPen(Qt.NoPen)
        p.setBrush(bg)
        p.drawRoundedRect(self.rect(), 16, 16)
        rad = 9 + 4 * t + (0 if t > 0.01 else 0)
        x = 16 + (54 - 32) * self.t
        p.setBrush(QColor(theme.cur["on_accent"]) if t > 0.5 else QColor(theme.cur["muted"]))
        p.drawEllipse(QPointF(x, 16), rad, rad)


class Chip(QWidget):
    clicked = Signal()

    def __init__(self, text, ic=None, selected=False, parent=None):
        super().__init__(parent)
        self.text, self.ic, self.sel = text, ic, selected
        self.t = 1.0 if selected else 0.0
        self.hov = 0.0
        self.setCursor(Qt.PointingHandCursor)
        self.setFixedHeight(46)
        f = QFont(self.font())
        f.setPointSizeF(10.5)
        f.setWeight(QFont.DemiBold)
        self.setFont(f)
        w = QFontMetrics(f).horizontalAdvance(text) + 40 + (26 if ic else 0)
        self.setFixedWidth(max(w, 64))
        self._a = None

    def set_selected(self, v):
        if v == self.sel:
            return
        self.sel = v
        self._a = anim(self.t, 1.0 if v else 0.0, 220, self._set, parent=self)

    def _set(self, v):
        self.t = float(v)
        self.update()

    def enterEvent(self, e):
        self.hov = 1
        self.update()

    def leaveEvent(self, e):
        self.hov = 0
        self.update()

    def mouseReleaseEvent(self, e):
        self.clicked.emit()

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(self.rect()).adjusted(1, 1, -1, -1)
        bg = QColor(theme.mix(theme.cur["sel"], theme.cur["bg"], self.t))
        if self.t < 0.5 and self.hov:
            bg = QColor(theme.cur["card"])
        p.setPen(QPen(C("line", 1 - self.t), 1.4))
        p.setBrush(bg if self.t > 0.02 or self.hov else Qt.NoBrush)
        p.drawRoundedRect(r, r.height() / 2, r.height() / 2)
        x = 20
        if self.ic:
            pm = self.ic.pixmap(QSize(20, 20))
            p.drawPixmap(14, int((self.height() - 20) / 2), pm)
            x = 40
        p.setPen(C("text") if self.t > 0.5 else C("muted"))
        p.drawText(QRectF(x, 0, self.width() - x - 8, self.height()), Qt.AlignVCenter | Qt.AlignLeft, self.text)


class NavButton(Chip):
    def __init__(self, text, name, selected=False, parent=None):
        self.name = name
        super().__init__(text, icon(name, theme.cur["muted"], theme.cur["text"], 64), selected, parent)
        self.setFixedHeight(48)
        self.setMinimumWidth(170)
        self.setMaximumWidth(16777215)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.setFixedWidth(16777215) if False else None

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(self.rect()).adjusted(2, 2, -2, -2)
        bg = QColor(theme.mix(theme.cur["accent"], theme.cur["side"], 0.22 * self.t + (0.07 if self.hov else 0)))
        p.setPen(Qt.NoPen)
        p.setBrush(bg)
        p.drawRoundedRect(r, 14, 14)
        # accent indicator bar slides in
        p.setBrush(C("accent"))
        p.drawRoundedRect(QRectF(4, self.height() / 2 - 9 * self.t, 3.5, 18 * self.t), 2, 2)
        ic = icon(self.name, theme.cur["accent"] if self.sel else theme.cur["muted"], theme.cur["accent"], 64)
        p.drawPixmap(20, int((self.height() - 22) / 2), ic.pixmap(QSize(22, 22)))
        p.setPen(C("text") if self.sel else C("muted"))
        p.drawText(QRectF(54, 0, self.width() - 60, self.height()), Qt.AlignVCenter | Qt.AlignLeft, self.text)


class Card(QFrame):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("card")
        self.v = QVBoxLayout(self)
        self.v.setContentsMargins(0, 6, 0, 6)
        self.v.setSpacing(0)

    def add(self, w):
        if self.v.count():
            sep = QFrame()
            sep.setFixedHeight(1)
            sep.setStyleSheet(f"background:{theme.cur['line']};margin-left:64px;")
            self.v.addWidget(sep)
        self.v.addWidget(w)
        return w


class SettingRow(QWidget):
    clicked = Signal()

    def __init__(self, icon_name, title, desc="", trailing=None, value="", chevron=False, parent=None):
        super().__init__(parent)
        self.hov = 0.0
        self.clickable = trailing is None
        self.setCursor(Qt.PointingHandCursor if self.clickable else Qt.ArrowCursor)
        h = QHBoxLayout(self)
        h.setContentsMargins(18, 12, 18, 12)
        h.setSpacing(14)
        ic = QLabel()
        ic.setPixmap(icon(icon_name, theme.cur["accent"], size=64).pixmap(QSize(22, 22)))
        ic.setFixedWidth(26)
        h.addWidget(ic)
        col = QVBoxLayout()
        col.setSpacing(2)
        self.title = QLabel(title)
        self.title.setStyleSheet("font-size:15px;font-weight:500;")
        col.addWidget(self.title)
        self.desc = QLabel(desc)
        self.desc.setObjectName("muted")
        self.desc.setWordWrap(True)
        self.desc.setVisible(bool(desc))
        col.addWidget(self.desc)
        h.addLayout(col, 1)
        self.val = QLabel(value)
        self.val.setObjectName("muted")
        self.val.setVisible(bool(value))
        h.addWidget(self.val)
        if chevron:
            ch = QLabel()
            ch.setPixmap(icon("chevron-right", theme.cur["muted"], size=64).pixmap(QSize(18, 18)))
            h.addWidget(ch)
        self.trailing = trailing
        if trailing is not None:
            h.addWidget(trailing)
        self._a = None

    def set_value(self, v):
        self.val.setText(v)
        self.val.setVisible(bool(v))

    def enterEvent(self, e):
        if self.clickable:
            self._a = anim(self.hov, 1.0, 140, self._h, parent=self)

    def leaveEvent(self, e):
        if self.clickable:
            self._a = anim(self.hov, 0.0, 200, self._h, parent=self)

    def _h(self, v):
        self.hov = v
        self.update()

    def mouseReleaseEvent(self, e):
        if self.clickable:
            self.clicked.emit()
        elif self.trailing is not None and isinstance(self.trailing, Toggle):
            self.trailing.mouseReleaseEvent(e)

    def paintEvent(self, e):
        if self.hov > 0.01:
            p = QPainter(self)
            p.setRenderHint(QPainter.Antialiasing)
            p.setPen(Qt.NoPen)
            p.setBrush(C("accent", 0.08 * self.hov))
            p.drawRoundedRect(self.rect().adjusted(6, 2, -6, -2), 12, 12)


class ServerRow(QWidget):
    clicked = Signal(object)

    def __init__(self, node, selected, ping, pinging, parent=None):
        super().__init__(parent)
        self.node = node
        self.sel = selected
        self.t = 1.0 if selected else 0.0
        self.hov = 0.0
        self.setFixedHeight(70)
        self.setCursor(Qt.PointingHandCursor)
        self.proto = node["protocol"].upper()
        self.ping = ping
        self.pinging = pinging
        self.spin = Spinner(20, self)
        self.spin.setVisible(pinging)
        self._a = None
        self._fade = 0.0
        self._fa = anim(0.0, 1.0, 380, lambda v: (setattr(self, "_fade", v), self.update()), parent=self)

    def set_ping(self, ping, pinging):
        self.ping, self.pinging = ping, pinging
        self.spin.setVisible(pinging)
        self.update()

    def set_selected(self, v):
        if v != self.sel:
            self.sel = v
            self._a = anim(self.t, 1.0 if v else 0.0, 220, lambda x: (setattr(self, "t", x), self.update()), parent=self)

    def resizeEvent(self, e):
        self.spin.move(self.width() - 40, (self.height() - 20) // 2)

    def enterEvent(self, e):
        self.hov = 1
        self.update()

    def leaveEvent(self, e):
        self.hov = 0
        self.update()

    def mouseReleaseEvent(self, e):
        self.clicked.emit(self.node)

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setOpacity(self._fade)
        r = QRectF(self.rect()).adjusted(4, 2, -4, -2)
        bg = QColor(theme.mix(theme.cur["sel"], theme.cur["card"], self.t))
        if not self.sel and self.hov:
            bg = QColor(theme.mix(theme.cur["accent"], theme.cur["card"], 0.07))
        if self.t > 0.01 or self.hov:
            p.setPen(Qt.NoPen)
            p.setBrush(bg)
            p.drawRoundedRect(r, 16, 16)
        # protocol badge
        f = QFont(self.font())
        f.setPointSizeF(9)
        f.setBold(True)
        p.setFont(f)
        bw = QFontMetrics(f).horizontalAdvance(self.proto) + 38
        br = QRectF(18, 20, bw, 30)
        p.setPen(Qt.NoPen)
        p.setBrush(C("accent", 0.18))
        p.drawRoundedRect(br, 10, 10)
        p.setPen(C("accent"))
        p.drawText(br.adjusted(26, 0, 0, 0), Qt.AlignVCenter | Qt.AlignLeft, self.proto)
        shield = icon("shield-check", theme.cur["accent"], size=64).pixmap(QSize(16, 16))
        p.drawPixmap(int(br.x() + 8), int(br.y() + 7), shield)
        # texts
        x = br.right() + 16
        w = self.width() - x - 70
        f2 = QFont(self.font())
        f2.setPointSizeF(11)
        f2.setWeight(QFont.DemiBold if self.sel else QFont.Medium)
        p.setFont(f2)
        p.setPen(C("text"))
        fm = QFontMetrics(f2)
        p.drawText(QPointF(x, 31), fm.elidedText(self.node["name"], Qt.ElideRight, int(w)))
        f3 = QFont(self.font())
        f3.setPointSizeF(9.5)
        p.setFont(f3)
        p.setPen(C("muted"))
        host = self.node["server"]
        if len(host) > 18 and "." in host:
            host = host[:host.index(".") + 1] + "****" + host[host.rfind("."):]
        p.drawText(QPointF(x, 53), QFontMetrics(f3).elidedText(host + ":" + str(self.node["port"]), Qt.ElideRight, int(w)))
        # ping
        if not self.pinging and self.ping is not None:
            ms = self.ping
            col = C("bad") if ms < 0 else C("good") if ms < 400 else C("warn")
            p.setFont(f2)
            p.setPen(col)
            p.drawText(QRectF(self.width() - 90, 0, 76, self.height()), Qt.AlignVCenter | Qt.AlignRight,
                       "—" if ms < 0 else f"{ms} ms")


class FadeStack(QStackedWidget):
    def setCurrentIndex(self, i):
        if i == self.currentIndex():
            return
        super().setCurrentIndex(i)
        w = self.currentWidget()
        fx = QGraphicsOpacityEffect(w)
        w.setGraphicsEffect(fx)
        a = QPropertyAnimation(fx, b"opacity", w)
        a.setStartValue(0.0)
        a.setEndValue(1.0)
        a.setDuration(240)
        a.setEasingCurve(QEasingCurve.OutCubic)
        a.finished.connect(lambda: w.setGraphicsEffect(None))
        a.start()
        self._anim = a


class SpeedGraph(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumHeight(180)
        self.down = collections.deque([0.0] * 60, maxlen=60)
        self.up = collections.deque([0.0] * 60, maxlen=60)
        self.top = 1.0

    def push(self, up, down):
        self.up.append(float(up))
        self.down.append(float(down))
        self.update()

    def _path(self, data, r, top):
        pts = [QPointF(r.left() + i * r.width() / (len(data) - 1), r.bottom() - (v / top) * r.height() * 0.9)
               for i, v in enumerate(data)]
        path = QPainterPath(pts[0])
        for a, b in zip(pts, pts[1:]):
            mx = (a.x() + b.x()) / 2
            path.cubicTo(mx, a.y(), mx, b.y(), b.x(), b.y())
        return path

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(self.rect()).adjusted(4, 8, -4, -8)
        top = max(max(self.down), max(self.up), 50_000.0) * 1.15
        self.top += (top - self.top) * 0.15
        p.setPen(QPen(C("line"), 1, Qt.DashLine))
        for i in range(1, 4):
            y = r.top() + r.height() * i / 4
            p.drawLine(QPointF(r.left(), y), QPointF(r.right(), y))
        for data, col in ((self.up, C("muted")), (self.down, C("accent"))):
            path = self._path(data, r, self.top)
            fill = QPainterPath(path)
            fill.lineTo(r.right(), r.bottom())
            fill.lineTo(r.left(), r.bottom())
            fill.closeSubpath()
            g = QLinearGradient(0, r.top(), 0, r.bottom())
            c1 = QColor(col)
            c1.setAlphaF(0.30)
            c2 = QColor(col)
            c2.setAlphaF(0)
            g.setColorAt(0, c1)
            g.setColorAt(1, c2)
            p.fillPath(fill, g)
            p.setPen(QPen(col, 2.2))
            p.drawPath(path)


class Gauge(Ticker):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedSize(260, 260)
        self.value = 0.0
        self.shown = 0.0
        self.label = "Mbps"

    def paintEvent(self, e):
        self.shown += (self.value - self.shown) * 0.12
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(self.rect()).adjusted(16, 16, -16, -16)
        p.setPen(QPen(C("line"), 14, Qt.SolidLine, Qt.RoundCap))
        p.drawArc(r, 225 * 16, -270 * 16)
        frac = min(1.0, math.log10(1 + self.shown) / math.log10(1 + 500))
        g = QConicalGradient(r.center(), 225)
        g.setColorAt(0, C("accent", 0.5))
        g.setColorAt(0.75, C("accent"))
        p.setPen(QPen(QBrush(C("accent")), 14, Qt.SolidLine, Qt.RoundCap))
        p.drawArc(r, 225 * 16, int(-270 * 16 * frac))
        p.setPen(C("text"))
        f = QFont(self.font())
        f.setPointSize(34)
        f.setWeight(QFont.DemiBold)
        p.setFont(f)
        p.drawText(self.rect().adjusted(0, -8, 0, 0), Qt.AlignCenter, f"{self.shown:.1f}")
        f.setPointSize(11)
        f.setWeight(QFont.Normal)
        p.setFont(f)
        p.setPen(C("muted"))
        p.drawText(self.rect().adjusted(0, 70, 0, 0), Qt.AlignHCenter | Qt.AlignVCenter, self.label)
