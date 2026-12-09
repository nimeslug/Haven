"""
overlay.py
----------
Pamuk'un göründüğü şeffaf pencere ve konuşma baloncuğu.
Tilki yakaladığında yara efektleri de burada çizilir:
kırmızı yanıp sönme + sarsılma + geri savrulma, kan damlaları,
sersemleme yıldızları ve bir süre kalan yara bandı.
"""
from __future__ import annotations

import math
import random
import sys
from typing import Dict, List, Optional

from PySide6.QtCore import Qt, QPoint, QRect, Signal, QTimer, QEasingCurve, QPropertyAnimation
from PySide6.QtGui import (
    QPixmap, QMouseEvent, QContextMenuEvent, QPainter, QColor, QTransform, QFont, QRegion
)
from PySide6.QtWidgets import QWidget, QLabel, QMenu, QGraphicsOpacityEffect


TRANSPARENT_COLOR = QColor(1, 2, 3)  # neredeyse siyah - hiçbir görselde olmaz


def _make_window_transparent_windows(hwnd: int) -> None:
    if sys.platform != "win32":
        return
    import ctypes
    GWL_EXSTYLE = -20
    WS_EX_LAYERED = 0x00080000
    LWA_COLORKEY = 0x00000001
    user32 = ctypes.windll.user32
    ex_style = user32.GetWindowLongW(hwnd, GWL_EXSTYLE)
    user32.SetWindowLongW(hwnd, GWL_EXSTYLE, ex_style | WS_EX_LAYERED)
    # COLORREF Windows'ta 0x00BBGGRR formatında.
    # RGB(1,2,3) → BGR(3,2,1) → 0x00030201
    user32.SetLayeredWindowAttributes(hwnd, 0x00030201, 0, LWA_COLORKEY)


CLICK_DRAG_THRESHOLD = 5

# Pencerenin üstünde boş pay: Pamuk zıplarken kulakları pencerenin dışına taşıp
# kesilmesin. Pamuk her zaman pencerenin alt kısmındaki kareye çizilir.
JUMP_HEADROOM_PX = 64

# ---------------- yara efektleri ----------------
EFFECT_TICK_MS = 40              # efekt animasyonu güncelleme aralığı
HURT_FLASH_MS = 700              # kırmızı yanıp sönme + sarsılma süresi
HURT_FLASH_BLINK_MS = 100        # kırmızı açık/kapalı değişme aralığı
HURT_SHAKE_PX = 4                # sarsılma genliği
HURT_TINT = QColor(230, 40, 40, 150)   # kırmızı boya (yalnızca Pamuk'un piksellerine)
KNOCKBACK_PX = 40                # geri savrulma mesafesi
KNOCKBACK_STEP_PX = 8            # her adımda savrulma
HURT_STUN_MS = 3500              # sersemleme yıldızları süresi (Pamuk bu sürede yürümez)
BANDAGE_MS = 5 * 60 * 1000       # yara bandı ne kadar kalsın (yem verince hemen gider)
DROP_COUNT = (6, 9)              # kaç kan damlası
DROP_GRAVITY = 0.7               # damla yerçekimi (tick başına hız artışı)
DROP_STAY_MS = 1500              # damla yere düştükten sonra ne kadar kalsın

# Piksel renkleri (tamamen opak: renk anahtarlı şeffaflıkta hale oluşmaz)
BLOOD_DARK = QColor(140, 12, 24)
BLOOD_LIGHT = QColor(205, 30, 40)
BANDAGE_OUTLINE = QColor(120, 80, 50)
BANDAGE_TAN = QColor(236, 190, 140)
BANDAGE_PAD = QColor(250, 232, 205)
BANDAGE_DOT = QColor(200, 150, 105)
STAR_CORE = QColor(255, 250, 200)
STAR_MID = QColor(255, 214, 60)
STAR_EDGE = QColor(230, 150, 20)


class BubbleWindow(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
            | Qt.WindowType.NoDropShadowWindowHint
            | Qt.WindowType.WindowTransparentForInput
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)

        self._label = QLabel(self)
        font = QFont()
        font.setPointSize(28)
        self._label.setFont(font)
        self._label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._label.setStyleSheet(
            "background: rgba(255, 255, 255, 220); "
            "border-radius: 22px; "
            "padding: 6px 10px;"
        )
        self._label.adjustSize()

        self._opacity_effect = QGraphicsOpacityEffect(self._label)
        self._label.setGraphicsEffect(self._opacity_effect)
        self._opacity_effect.setOpacity(1.0)

        self._fade_anim = QPropertyAnimation(self._opacity_effect, b"opacity")
        self._fade_anim.setDuration(500)
        self._fade_anim.setStartValue(1.0)
        self._fade_anim.setEndValue(0.0)
        self._fade_anim.setEasingCurve(QEasingCurve.Type.InQuad)
        self._fade_anim.finished.connect(self.hide)

        self._hide_timer = QTimer(self)
        self._hide_timer.setSingleShot(True)
        self._hide_timer.timeout.connect(self._start_fade_out)

    def show_emoji(self, emoji: str, near_widget: QWidget, duration_ms: int) -> None:
        self._fade_anim.stop()
        self._opacity_effect.setOpacity(1.0)
        self._label.setText(emoji)
        self._label.adjustSize()

        pad = 8
        w = self._label.width() + pad * 2
        h = self._label.height() + pad * 2
        self.resize(w, h)
        self._label.move(pad, pad)

        pet_geo = near_widget.frameGeometry()
        facing_left = getattr(near_widget, "_facing_left", False)
        if facing_left:
            x = pet_geo.left() - w // 2
        else:
            x = pet_geo.right() - w // 2
        # Pencerenin üstündeki zıplama payını atla (yoksa baloncuk havada kalır)
        top = pet_geo.top() + getattr(near_widget, "_headroom", 0)
        y = top - h + 10
        self.move(x, y)

        self.show()
        self._hide_timer.start(max(duration_ms - 500, 100))

    def _start_fade_out(self) -> None:
        self._fade_anim.start()


class OverlayWindow(QWidget):
    clicked = Signal()
    activity_detected = Signal()
    walk_blocked = Signal()

    def __init__(self, size: int):
        super().__init__()

        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
            | Qt.WindowType.NoDropShadowWindowHint
        )
        self._headroom = JUMP_HEADROOM_PX
        self.resize(size, size + self._headroom)
        self.setMouseTracking(True)

        self._size = size
        self._pixmap: Optional[QPixmap] = None
        self._facing_left: bool = False
        self._y_offset: int = 0

        self._press_pos: Optional[QPoint] = None
        self._press_window_pos: Optional[QPoint] = None
        self._is_dragging: bool = False
        # Fare hareketinden aktivite algılama için (spamı önlemek için throttle)
        self._last_mouse_pos: Optional[QPoint] = None

        self._menu_builder = None
        self._native_transparency_applied = False

        self._bubble = BubbleWindow()

        # ---- yara efektleri ----                                    ← YENİ (tilki)
        self._hurt_elapsed: Optional[int] = None     # None = kırmızı/sarsılma yok
        self._knock_dir: int = 0
        self._knock_remaining: int = 0
        self._stars_elapsed: Optional[int] = None    # None = yıldız yok
        self._drops: List[dict] = []                 # kan damlaları
        self._bandage_visible: bool = False
        self._opaque_rect_cache: Dict[int, QRect] = {}

        self._effect_timer = QTimer(self)
        self._effect_timer.timeout.connect(self._effect_tick)

        self._bandage_timer = QTimer(self)
        self._bandage_timer.setSingleShot(True)
        self._bandage_timer.timeout.connect(self.clear_bandage)

    def showEvent(self, event) -> None:
        super().showEvent(event)
        if not self._native_transparency_applied:
            hwnd = int(self.winId())
            _make_window_transparent_windows(hwnd)
            self._native_transparency_applied = True

    def set_pet_size(self, size: int) -> None:
        """Pamuk'un boyutu değişti: pencereyi üstteki zıplama payıyla birlikte boyutlandır."""
        self._size = size
        self.resize(size, size + self._headroom)
        self.update()

    def set_menu_builder(self, builder) -> None:
        self._menu_builder = builder

    def set_pixmap(self, pixmap: QPixmap, facing_left: bool = False) -> None:
        self._pixmap = pixmap
        self._facing_left = facing_left
        self.update()

    def set_y_offset(self, offset: int) -> None:
        if offset != self._y_offset:
            self._y_offset = offset
            self.update()

    def move_by(self, dx: int, dy: int) -> None:
        if dx == 0 and dy == 0:
            return
        from PySide6.QtGui import QGuiApplication
        screen = QGuiApplication.primaryScreen()
        cur_x, cur_y = self.x(), self.y()
        target_x = cur_x + dx
        target_y = cur_y + dy

        blocked = False
        if screen is not None:
            geo = screen.availableGeometry()
            clamped_x = max(geo.left(), min(target_x, geo.right() - self.width()))
            clamped_y = max(geo.top(), min(target_y, geo.bottom() - self.height()))
            if clamped_x != target_x or clamped_y != target_y:
                blocked = True
            target_x, target_y = clamped_x, clamped_y

        self.move(target_x, target_y)
        if blocked:
            self.walk_blocked.emit()

    def show_bubble(self, emoji: str, duration_ms: int = 2500) -> None:
        self._bubble.show_emoji(emoji, self, duration_ms)

    # ---------------- yara efektleri (dış API) ----------------    ← YENİ (tilki)

    def play_hurt(self, knock_dir: int) -> None:
        """Tilki yakaladı: kırmızı yanıp sönme, sarsılma, geri savrulma,
        kan damlaları, sersemleme yıldızları ve yara bandı.
        knock_dir: +1 sağa, -1 sola savrulsun (tilkinin tersi)."""
        self._hurt_elapsed = 0
        self._knock_dir = 1 if knock_dir >= 0 else -1
        self._knock_remaining = KNOCKBACK_PX
        self._stars_elapsed = 0
        self._spawn_drops()
        self._bandage_visible = True
        self._bandage_timer.start(BANDAGE_MS)
        self.raise_()                      # tilkinin önünde görünsün
        self._effect_timer.start(EFFECT_TICK_MS)
        self.update()

    def clear_bandage(self) -> None:
        """Yara bandını kaldır (yem verilince ya da süre dolunca)."""
        if not self._bandage_visible:
            return
        self._bandage_visible = False
        self._bandage_timer.stop()
        self.update()

    # ---------------- yara efektleri (iç) ----------------

    def _sprite_rect(self) -> QRect:
        """Pamuk'un görünen (opak) piksellerinin pencere içindeki dikdörtgeni."""
        pix = self._pixmap
        x = (self.width() - pix.width()) // 2
        y = self._headroom + (self._size - pix.height()) // 2 + self._y_offset

        key = pix.cacheKey()
        r = self._opaque_rect_cache.get(key)
        if r is None:
            if len(self._opaque_rect_cache) > 64:
                self._opaque_rect_cache.clear()
            mask = pix.mask()
            r = QRegion(mask).boundingRect() if not mask.isNull() else QRect()
            if r.isEmpty():
                r = QRect(0, 0, pix.width(), pix.height())
            self._opaque_rect_cache[key] = r

        rx = r.x()
        if self._facing_left:             # resim aynalanıyorsa dikdörtgen de aynalansın
            rx = pix.width() - r.x() - r.width()
        return QRect(x + rx, y + r.y(), r.width(), r.height())

    def _pixel_unit(self, sprite: QRect) -> int:
        """Efekt piksellerinin boyutu: Pamuk büyüdükçe büyüsün."""
        return max(2, round(sprite.width() / 28))

    def _spawn_drops(self) -> None:
        if self._pixmap is None:
            return
        sprite = self._sprite_rect()
        u = self._pixel_unit(sprite)
        cx = sprite.center().x()
        cy = sprite.top() + sprite.height() * 0.4
        self._drops = []
        for _ in range(random.randint(*DROP_COUNT)):
            self._drops.append({
                "x": cx + random.uniform(-sprite.width() * 0.15, sprite.width() * 0.15),
                "y": cy + random.uniform(-4, 4),
                "vx": random.uniform(-3.0, 3.0),
                "vy": random.uniform(-7.0, -3.0),
                "ground": sprite.bottom() - random.uniform(0, u * 2),
                "landed_ms": None,
                "size": random.choice([u, u, u + 1]),
                "dark": random.random() < 0.4,
            })

    def _effect_tick(self) -> None:
        active = False

        if self._hurt_elapsed is not None:
            self._hurt_elapsed += EFFECT_TICK_MS
            if self._hurt_elapsed >= HURT_FLASH_MS:
                self._hurt_elapsed = None
            else:
                active = True

        if self._knock_remaining > 0:
            step = min(KNOCKBACK_STEP_PX, self._knock_remaining)
            self._knock_remaining -= step
            self.move_by(self._knock_dir * step, 0)
            active = True

        if self._stars_elapsed is not None:
            self._stars_elapsed += EFFECT_TICK_MS
            if self._stars_elapsed >= HURT_STUN_MS:
                self._stars_elapsed = None
            else:
                active = True

        if self._drops:
            # Savrulurken damlalar yerde kalsın (pencereyle birlikte kaymasın)
            knock_shift = -self._knock_dir * KNOCKBACK_STEP_PX if self._knock_remaining > 0 else 0
            alive = []
            for d in self._drops:
                d["x"] += knock_shift
                if d["landed_ms"] is None:
                    d["vy"] += DROP_GRAVITY
                    d["x"] += d["vx"]
                    d["y"] += d["vy"]
                    if d["y"] >= d["ground"]:
                        d["y"] = d["ground"]
                        d["landed_ms"] = 0
                else:
                    d["landed_ms"] += EFFECT_TICK_MS
                if d["landed_ms"] is None or d["landed_ms"] < DROP_STAY_MS:
                    if -10 < d["x"] < self.width() + 10:
                        alive.append(d)
            self._drops = alive
            if self._drops:
                active = True

        self.update()
        if not active:
            self._effect_timer.stop()

    @staticmethod
    def _tinted(pix: QPixmap) -> QPixmap:
        """Pamuk'un yalnızca opak piksellerini kırmızıya boya (şeffaf yerler şeffaf kalır)."""
        tinted = QPixmap(pix)
        p = QPainter(tinted)
        p.setCompositionMode(QPainter.CompositionMode.CompositionMode_SourceAtop)
        p.fillRect(tinted.rect(), HURT_TINT)
        p.end()
        return tinted

    def _draw_drops(self, painter: QPainter) -> None:
        for d in self._drops:
            s = d["size"]
            color = BLOOD_DARK if d["dark"] else BLOOD_LIGHT
            x, y = int(d["x"]), int(d["y"])
            if d["landed_ms"] is None:
                # Düşen damla: üstte küçük uç, altta gövde
                painter.fillRect(x, y - s, max(1, s // 2), s, color)
                painter.fillRect(x - s // 2, y, s + s // 2, s, color)
            else:
                # Yere düşmüş küçük birikinti
                painter.fillRect(x - s, y, s * 3, max(1, s // 2 + 1), color)

    def _draw_bandage(self, painter: QPainter, sprite: QRect) -> None:
        """Pikselli, çapraz bir yara bandı (başın arka-yan tarafında)."""
        u = self._pixel_unit(sprite)
        # Pamuk sola bakıyorsa aynalanır
        fx = 0.40 if not self._facing_left else 0.60
        cx = sprite.left() + int(sprite.width() * fx)
        cy = sprite.top() + int(sprite.height() * 0.38)
        n = 9                                 # 9x9 hücrelik çapraz bant
        ox = cx - (n * u) // 2
        oy = cy - (n * u) // 2
        flip = self._facing_left
        # Ters köşegen boyunca bir şerit: d = köşegene uzaklık, a = boyunca konum
        for i in range(n):                    # i: satır
            for j in range(n):                # j: sütun
                jj = (n - 1 - j) if flip else j
                d = i + jj - (n - 1)
                a = i - jj
                if abs(d) > 2 or abs(a) > 7:
                    continue
                if abs(d) == 2 or abs(a) == 7:
                    color = BANDAGE_OUTLINE
                elif abs(a) <= 2:
                    color = BANDAGE_DOT if (d == 0 and abs(a) == 1) else BANDAGE_PAD
                else:
                    color = BANDAGE_TAN
                painter.fillRect(ox + j * u, oy + i * u, u, u, color)

    def _draw_stars(self, painter: QPainter, sprite: QRect) -> None:
        """Başın üstünde dönen üç pikselli yıldız."""
        u = self._pixel_unit(sprite)
        t = self._stars_elapsed / 1000.0
        cx = sprite.center().x()
        cy = max(3 * u, sprite.top() - u)
        rx = sprite.width() * 0.30
        ry = sprite.width() * 0.07
        for k in range(3):
            ang = t * 2 * math.pi * 1.1 + k * 2 * math.pi / 3
            sx = int(cx + math.cos(ang) * rx)
            sy = int(cy + math.sin(ang) * ry)
            # Artı şeklinde yıldız: ortası açık, uçları koyu
            painter.fillRect(sx - u // 2, sy - u // 2, u, u, STAR_CORE)
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                painter.fillRect(sx - u // 2 + dx * u, sy - u // 2 + dy * u, u, u, STAR_MID)
            for dx, dy in ((2, 0), (-2, 0), (0, 2), (0, -2)):
                painter.fillRect(sx - u // 2 + dx * u, sy - u // 2 + dy * u, u, u, STAR_EDGE)

    # ---------------- çizim ----------------

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.fillRect(self.rect(), TRANSPARENT_COLOR)

        if self._pixmap is None:
            return

        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
        pix = self._pixmap
        if self._facing_left:
            pix = pix.transformed(QTransform().scale(-1, 1))

        # Yara: kırmızı yanıp sönme + sağa sola sarsılma
        shake_x = 0
        if self._hurt_elapsed is not None:
            shake_x = HURT_SHAKE_PX if (self._hurt_elapsed // EFFECT_TICK_MS) % 2 == 0 else -HURT_SHAKE_PX
            if (self._hurt_elapsed // HURT_FLASH_BLINK_MS) % 2 == 0:
                pix = self._tinted(pix)

        # Pamuk alttaki kareye çizilir; üstteki pay zıplarken kulaklar için
        x = (self.width() - pix.width()) // 2 + shake_x
        y = self._headroom + (self._size - pix.height()) // 2 + self._y_offset
        painter.drawPixmap(x, y, pix)

        # Efektler (hepsi tamamen opak pikseller: renk anahtarında hale çıkmaz)
        if self._drops or self._bandage_visible or self._stars_elapsed is not None:
            painter.setRenderHint(QPainter.RenderHint.Antialiasing, False)
            sprite = self._sprite_rect().translated(shake_x, 0)
            if self._drops:
                self._draw_drops(painter)
            if self._bandage_visible:
                self._draw_bandage(painter, sprite)
            if self._stars_elapsed is not None:
                self._draw_stars(painter, sprite)

    def mousePressEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self._press_pos = event.globalPosition().toPoint()
            self._press_window_pos = self.frameGeometry().topLeft()
            self._is_dragging = False
            self.activity_detected.emit()
            event.accept()

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        global_pos = event.globalPosition().toPoint()

        # Sürükleme yoksa: gerçek fare hareketi mi kontrol et
        # (widget hareket edip cursor'un altına girdiğinde global pos değişmez → aktivite değil)
        if self._press_pos is None:
            if self._last_mouse_pos is None or self._last_mouse_pos != global_pos:
                self._last_mouse_pos = global_pos
                self.activity_detected.emit()
            return

        if not (event.buttons() & Qt.MouseButton.LeftButton):
            return

        delta = global_pos - self._press_pos
        if not self._is_dragging:
            if abs(delta.x()) > CLICK_DRAG_THRESHOLD or abs(delta.y()) > CLICK_DRAG_THRESHOLD:
                self._is_dragging = True
        if self._is_dragging:
            new_pos = self._press_window_pos + delta
            self.move(new_pos)
        event.accept()

    # enterEvent artık activity tetiklemiyor — widget cursor'ün altına
    # girdiğinde de tetikleniyordu, uyku bug'ının parçasıydı.

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            if not self._is_dragging:
                self.clicked.emit()
            self._press_pos = None
            self._press_window_pos = None
            self._is_dragging = False
            event.accept()

    def contextMenuEvent(self, event: QContextMenuEvent) -> None:
        if self._menu_builder is None:
            return
        menu: QMenu = self._menu_builder()
        menu.exec(event.globalPos())