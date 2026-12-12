"""Widgets auf einem vorhandenen Bildschirm halten (reine Rechenlogik, testbar)."""
from __future__ import annotations

Rect = tuple[int, int, int, int]  # x, y, Breite, Höhe

#: so viel vom Widget muss mindestens sichtbar sein, damit es als erreichbar gilt
MIN_VISIBLE = 40


def _overlap(a: Rect, b: Rect) -> int:
    ax, ay, aw, ah = a
    bx, by, bw, bh = b
    w = min(ax + aw, bx + bw) - max(ax, bx)
    h = min(ay + ah, by + bh) - max(ay, by)
    return w * h if w > 0 and h > 0 else 0


def is_reachable(widget: Rect, screens: list[Rect], min_visible: int = MIN_VISIBLE) -> bool:
    """True, wenn auf irgendeinem Bildschirm ein ausreichend großes Stück liegt."""
    need = min(min_visible, widget[2]) * min(min_visible, widget[3])
    return any(_overlap(widget, s) >= need for s in screens)


def clamp_to_screens(widget: Rect, screens: list[Rect]) -> tuple[int, int]:
    """Neue linke obere Ecke: unverändert, wenn erreichbar, sonst vollständig
    auf den nächstgelegenen Bildschirm geschoben."""
    x, y, w, h = widget
    if not screens or is_reachable(widget, screens):
        return x, y
    cx, cy = x + w / 2, y + h / 2

    def distance(s: Rect) -> float:
        sx, sy, sw, sh = s
        dx = max(sx - cx, 0, cx - (sx + sw))
        dy = max(sy - cy, 0, cy - (sy + sh))
        return dx * dx + dy * dy

    sx, sy, sw, sh = min(screens, key=distance)
    nx = min(max(x, sx), sx + max(sw - w, 0))
    ny = min(max(y, sy), sy + max(sh - h, 0))
    return int(nx), int(ny)
