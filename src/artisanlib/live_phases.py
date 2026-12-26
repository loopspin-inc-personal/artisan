"""Read-only phase display for Artisan's existing roast clock."""

from __future__ import annotations

from math import isfinite
from typing import TYPE_CHECKING

from PyQt6.QtCore import QRect, Qt
from PyQt6.QtGui import QColor, QPainter
from PyQt6.QtWidgets import QApplication, QWidget

if TYPE_CHECKING:
    from collections.abc import Sequence
    from PyQt6.QtGui import QPaintEvent
    from artisanlib.canvas import tgraphcanvas


def phase_intervals(times:Sequence[float], marks:Sequence[int], now:float
                    ) -> list[tuple[int, float, float]]:
    """Return (phase number, start, end) in the foreground clock's seconds."""
    if len(marks) < 7 or marks[6] or not 0 <= marks[0] < len(times):
        return []
    start = times[marks[0]]  # zero is a valid CHARGE index
    if not isfinite(now) or not isfinite(start) or now <= start:
        return []
    dry, crack = marks[1], marks[2]
    if any(i < 0 or i >= len(times) for i in (dry, crack)):
        return []
    if not dry:
        if crack:
            # No reliable drying/Maillard split. Show only known development.
            return [(2, times[crack], now)] if start <= times[crack] <= now else []
        return [(0, start, now)]
    middle = times[dry]
    if not start <= middle <= now:
        return []
    if not crack:
        return [(0, start, middle), (1, middle, now)]
    finish = times[crack]
    if not middle <= finish <= now:
        return []
    return [(0, start, middle), (1, middle, finish), (2, finish, now)]


def label_position(segment:int, remaining:int, full:int, compact:int, *, active:bool) -> tuple[str,bool]:
    """Choose placement and whether to omit the phase name, in logical pixels."""
    if segment >= full:
        return 'inside', False
    if active and remaining >= full:
        return 'outside', False
    if segment >= compact:
        return 'inside', True
    if not active:
        return 'hidden', True
    return ('outside' if remaining >= compact else 'edge'), True


class LivePhaseBar(QWidget):
    """A single row above the canvas, aligned with its time axis."""

    def __init__(self, parent:QWidget|None = None) -> None:
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        font = self.font()
        font.setBold(True)
        self.setFont(font)
        self._items:list[tuple[float,float,str,str,QColor]] = []
        self.hide()

    def refresh(self, graph:tgraphcanvas, now:float) -> None:
        from artisanlib.util import stringfromseconds
        spans = phase_intervals(graph.timex, graph.timeindex, now)
        ax = graph.ax
        if not spans or ax is None:
            self.hide()
            return
        x0, x1 = ax.get_xlim()
        if x1 <= x0:
            self.hide()
            return
        # Use normalized figure coordinates so Qt handles display scaling.
        box = ax.get_position()
        scale = box.width / (x1-x0)
        total = now - graph.timex[graph.timeindex[0]]
        names = (QApplication.translate('Label', 'Drying'),
                 QApplication.translate('Label', 'Maillard'),
                 QApplication.translate('Label', 'Development'))
        colors = ('#267451', '#f1bc42', '#88482e')
        self._items.clear()
        for phase, start, end in spans:
            dt = end - start
            value = f'{stringfromseconds(dt, False)} \u00b7 {100*dt/total:.{graph.aw.percent_decimals}f}%'
            self._items.append((box.x0 + (start-x0)*scale, box.x0 + (end-x0)*scale,
                                names[phase], value, QColor(colors[phase])))
        self.setFixedHeight(self.fontMetrics().height()+6)
        self.show()
        self.update()

    def paintEvent(self, _event:QPaintEvent|None) -> None:
        p = QPainter(self)
        try:
            w, h = self.width(), self.height()
            fm = p.fontMetrics()
            labels = []
            for i, (start,end,name,value,color) in enumerate(self._items):
                left, right = max(0,round(w*start)), min(w,round(w*end))
                if right < left:
                    continue
                rect = QRect(left,0,right-left,h)
                p.fillRect(rect,color)
                labels.append((rect,name,value,color,i == len(self._items)-1))
            # Position newest first so a right-edge label can reserve space.
            available = w
            for segment,name,value,color,active in reversed(labels):
                right = segment.right()+1
                rect = QRect(segment)
                label = f'{name}  {value}'
                full = fm.horizontalAdvance(label)+12
                compact = fm.horizontalAdvance(value)+12
                rect.setRight(min(right,available)-1)
                position, short = label_position(rect.width(), w-right, full, compact, active=active)
                if position == 'hidden':
                    continue
                if short:
                    label = value
                if position == 'outside':
                    rect = QRect(right,0,compact if short else full,h)
                    paper = self.palette().window().color()
                    p.setPen(color.lighter(220) if paper.lightness() < 128 else color.darker(150))
                elif position == 'edge':
                    # Preserve the actual phase boundary in a thin strip below the text.
                    available = w-compact
                    rect = QRect(available,0,compact,h-3)
                    p.fillRect(rect,self.palette().window())
                    p.setPen(self.palette().windowText().color())
                else:
                    p.setPen(Qt.GlobalColor.black if color.lightness() > 128 else Qt.GlobalColor.white)
                p.drawText(rect,Qt.AlignmentFlag.AlignCenter,label)
        finally:
            p.end()
