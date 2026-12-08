"""
fox.py
------
Tilki: ara sıra ekranın kenarından gelip Pamuk'a sinsice yaklaşan avcı.

Şu anki adım (Adım 2):
- Ekranın kenarından girer, Pamuk'a doğru sinsice yürür
- Pamuk'a yaklaşınca durur, etrafına bakar
- Sonra koşarak geldiği kenara geri döner ve kaybolur
- Tilkiye tıklanırsa hemen kaçar

Kovalama, Pamuk'un kaçması ve yem çalma sonraki adımlarda eklenecek.
"""
from __future__ import annotations

import random
from enum import Enum
from pathlib import Path
from typing import Callable, Dict, Optional, Tuple

from PySide6.QtCore import Qt, QObject, QTimer, Signal
from PySide6.QtGui import QGuiApplication, QMouseEvent, QPainter, QPixmap, QTransform
from PySide6.QtWidgets import QWidget

from overlay import TRANSPARENT_COLOR, _make_window_transparent_windows


FRAME_NAMES = ["fox_idle", "fox_sneak_1", "fox_sneak_2", "fox_run_1", "fox_run_2"]

# ---------------- ayarlar ----------------
SPAWN_MIN_MS = 3 * 60 * 1000      # tilki en erken kaç ms sonra gelsin (3 dk)
SPAWN_MAX_MS = 5 * 60 * 1000      # en geç (5 dk). Adım 5'te ayarlardan seçilecek.

TICK_MS = 40                      # hareket güncelleme aralığı
SNEAK_SPEED_PX = 3                # sinsice yürürken tick başına piksel (~75 px/sn)
RUN_SPEED_PX = 14                 # koşarken tick başına piksel (~350 px/sn)
SNEAK_FRAME_MS = 240              # sinsice yürüme karelerinin değişme hızı
RUN_FRAME_MS = 110                # koşma karelerinin değişme hızı
PAUSE_MS = 2500                   # Pamuk'un yanında ne kadar dursun

FOX_WIDTH_RATIO = 1.2             # tilkinin genişliği = Pamuk boyutu × bu oran
STOP_DISTANCE_RATIO = 1.6         # Pamuk'a (Pamuk boyutu × bu oran) kadar yaklaşınca dur
MIN_START_DISTANCE = 450          # tilkinin girdiği kenar Pamuk'a en az bu kadar uzak olsun
MAX_SNEAK_MS = 20000              # sinsice yürüme en fazla bu kadar sürsün


class FoxState(Enum):
    GONE = "gone"            # ekranda yok, bir sonraki gelişi bekliyor
    SNEAKING = "sneaking"    # Pamuk'a sinsice yaklaşıyor
    PAUSING = "pausing"      # Pamuk'un yanında durup bakıyor
    LEAVING = "leaving"      # koşarak gidiyor


class FoxWindow(QWidget):
    """Tilkinin göründüğü şeffaf pencere. Pamuk'un penceresiyle aynı şeffaflık yöntemi."""

    clicked = Signal()

    def __init__(self):
        super().__init__()
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
            | Qt.WindowType.NoDropShadowWindowHint
        )
        # Tilki göründüğünde odağı çalmasın (yazı yazarken klavye kaybolmasın)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, True)

        self._pixmap: Optional[QPixmap] = None
        self._native_transparency_applied = False

    def showEvent(self, event) -> None:
        super().showEvent(event)
        if not self._native_transparency_applied:
            _make_window_transparent_windows(int(self.winId()))
            self._native_transparency_applied = True

    def set_pixmap(self, pixmap: QPixmap) -> None:
        self._pixmap = pixmap
        if self.size() != pixmap.size():
            self.resize(pixmap.size())
        self.update()

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.fillRect(self.rect(), TRANSPARENT_COLOR)
        if self._pixmap is not None:
            painter.drawPixmap(0, 0, self._pixmap)

    def mousePressEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            event.accept()

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit()
            event.accept()


class FoxController(QObject):
    """Tilkinin ne zaman geleceğini ve nasıl hareket edeceğini yöneten durum makinesi."""

    def __init__(
        self,
        fox_dir: Path,
        pet_window: QWidget,
        pet_size_provider: Callable[[], int],
    ):
        super().__init__()
        self._pet_window = pet_window
        self._pet_size_provider = pet_size_provider

        self._raw_frames = self._load_frames(fox_dir)
        self._enabled = self._raw_frames is not None

        # (kare adı, aynalı mı) → ölçeklenmiş pixmap
        self._frames: Dict[Tuple[str, bool], QPixmap] = {}
        self._frames_for_size = 0

        self.window = FoxWindow()
        self.window.clicked.connect(self._on_clicked)

        self._state = FoxState.GONE
        self._x = 0.0
        self._y = 0.0
        self._dir = 1             # +1 sağa, -1 sola gidiyor
        self._home_x = 0.0        # geldiği kenar (ekran dışı x)
        self._anim_index = 0
        self._sneak_elapsed = 0

        self._spawn_timer = QTimer(self)
        self._spawn_timer.setSingleShot(True)
        self._spawn_timer.timeout.connect(self._spawn)

        self._tick_timer = QTimer(self)
        self._tick_timer.timeout.connect(self._tick)

        self._frame_timer = QTimer(self)
        self._frame_timer.timeout.connect(self._next_frame)

        self._pause_timer = QTimer(self)
        self._pause_timer.setSingleShot(True)
        self._pause_timer.timeout.connect(self._start_leaving)

    # ---------------- dış API ----------------

    def start(self) -> None:
        """Uygulama açılınca çağrılır: ilk gelişi zamanla."""
        if self._enabled:
            self._schedule_next()

    def stop(self) -> None:
        """Uygulama kapanırken çağrılır."""
        for timer in (self._spawn_timer, self._tick_timer, self._frame_timer, self._pause_timer):
            timer.stop()
        self.window.hide()
        self._state = FoxState.GONE

    def summon_now(self) -> None:
        """Test için: tilkiyi hemen çağır (sağ tık menüsünden)."""
        if not self._enabled or self._state != FoxState.GONE:
            return
        self._spawn_timer.stop()
        self._spawn()

    def is_active(self) -> bool:
        return self._state != FoxState.GONE

    # ---------------- kareler ----------------

    @staticmethod
    def _load_frames(fox_dir: Path) -> Optional[Dict[str, QPixmap]]:
        frames: Dict[str, QPixmap] = {}
        for name in FRAME_NAMES:
            path = fox_dir / f"{name}.png"
            if not path.exists():
                print(f"UYARI: {path} bulunamadı, tilki kapalı.")
                return None
            frames[name] = QPixmap(str(path))
        return frames

    def _ensure_scaled(self) -> None:
        """Kareleri Pamuk'un şu anki boyutuna göre ölçekle (boyut değişmediyse tekrar yapma)."""
        size = self._pet_size_provider()
        if size == self._frames_for_size:
            return
        target_w = max(32, int(size * FOX_WIDTH_RATIO))
        self._frames.clear()
        for name, pix in self._raw_frames.items():
            # FastTransformation = en yakın piksel: piksel sanatı bulanıklaşmaz,
            # kenarlarda yarı saydam piksel oluşmaz (magenta/siyah hale çıkmaz)
            scaled = pix.scaledToWidth(target_w, Qt.TransformationMode.FastTransformation)
            flipped = scaled.transformed(QTransform().scale(-1, 1))
            self._frames[(name, False)] = scaled
            self._frames[(name, True)] = flipped
        self._frames_for_size = size

    def _show_frame(self, name: str) -> None:
        # Kareler sola bakıyor: sağa giderken aynala
        flip = self._dir > 0
        self.window.set_pixmap(self._frames[(name, flip)])

    def _next_frame(self) -> None:
        self._anim_index = 1 - self._anim_index
        if self._state == FoxState.SNEAKING:
            self._show_frame("fox_sneak_1" if self._anim_index == 0 else "fox_sneak_2")
        elif self._state == FoxState.LEAVING:
            self._show_frame("fox_run_1" if self._anim_index == 0 else "fox_run_2")

    # ---------------- yardımcılar ----------------

    def _fox_size(self) -> Tuple[int, int]:
        pix = self._frames[("fox_idle", False)]
        return pix.width(), pix.height()

    def _target_y(self) -> float:
        """Tilkinin alt kenarı Pamuk'un penceresinin alt kenarıyla hizalı olsun."""
        _, fh = self._fox_size()
        pet = self._pet_window.frameGeometry()
        y = pet.bottom() - fh
        screen = QGuiApplication.primaryScreen()
        if screen is not None:
            geo = screen.availableGeometry()
            y = max(geo.top(), min(y, geo.bottom() - fh))
        return float(y)

    def _distance_ahead_to_pet(self) -> float:
        """Pamuk tilkinin önünde ne kadar uzakta (geçtiyse eksi değer)."""
        fw, _ = self._fox_size()
        fox_cx = self._x + fw / 2
        pet_cx = self._pet_window.frameGeometry().center().x()
        return (pet_cx - fox_cx) * self._dir

    def _apply_position(self) -> None:
        self.window.move(int(self._x), int(self._y))

    def _schedule_next(self) -> None:
        self._spawn_timer.start(random.randint(SPAWN_MIN_MS, SPAWN_MAX_MS))

    # ---------------- durumlar ----------------

    def _spawn(self) -> None:
        if not self._enabled:
            return
        # Pamuk gizliyse tilki de gelmesin, sonraya ertele
        if not self._pet_window.isVisible():
            self._schedule_next()
            return
        screen = QGuiApplication.primaryScreen()
        if screen is None:
            self._schedule_next()
            return

        geo = screen.availableGeometry()
        self._ensure_scaled()
        fw, _ = self._fox_size()

        pet_cx = self._pet_window.frameGeometry().center().x()
        left_room = pet_cx - geo.left()
        right_room = geo.right() - pet_cx

        # Pamuk'a yeterince uzak kenarlardan birini seç; ikisi de uygunsa
        # daha yakın olanı (tilki ekranı boydan boya yürümesin)
        candidates = []
        if left_room >= MIN_START_DISTANCE:
            candidates.append("left")
        if right_room >= MIN_START_DISTANCE:
            candidates.append("right")
        if not candidates:
            side = "left" if left_room > right_room else "right"
        elif len(candidates) == 1:
            side = candidates[0]
        else:
            side = "left" if left_room < right_room else "right"

        if side == "left":
            self._x = float(geo.left() - fw)     # ekranın hemen solunda, görünmez
            self._dir = 1
        else:
            self._x = float(geo.right() + 1)     # ekranın hemen sağında, görünmez
            self._dir = -1
        self._home_x = self._x
        self._y = self._target_y()

        self._state = FoxState.SNEAKING
        self._sneak_elapsed = 0
        self._anim_index = 0
        self._show_frame("fox_sneak_1")
        self._apply_position()
        self.window.show()
        self.window.raise_()

        self._frame_timer.start(SNEAK_FRAME_MS)
        self._tick_timer.start(TICK_MS)

    def _tick(self) -> None:
        if self._state == FoxState.SNEAKING:
            self._sneak_elapsed += TICK_MS
            self._x += self._dir * SNEAK_SPEED_PX

            # Pamuk yukarı/aşağı yürüdüyse tilki de yavaşça hizasını takip etsin
            target_y = self._target_y()
            if abs(target_y - self._y) > 2:
                self._y += 2 if target_y > self._y else -2

            stop_distance = self._pet_size_provider() * STOP_DISTANCE_RATIO
            if (self._distance_ahead_to_pet() <= stop_distance
                    or self._sneak_elapsed >= MAX_SNEAK_MS):
                self._apply_position()
                self._start_pause()
                return

        elif self._state == FoxState.LEAVING:
            self._x += self._dir * RUN_SPEED_PX
            if self._is_offscreen():
                self._finish()
                return

        self._apply_position()

    def _start_pause(self) -> None:
        self._state = FoxState.PAUSING
        self._tick_timer.stop()
        self._frame_timer.stop()
        self._show_frame("fox_idle")
        self._pause_timer.start(PAUSE_MS)

    def _start_leaving(self) -> None:
        self._state = FoxState.LEAVING
        self._pause_timer.stop()
        # Geldiği kenara geri dön
        self._dir = 1 if self._home_x > self._x else -1
        self._anim_index = 0
        self._show_frame("fox_run_1")
        self._frame_timer.start(RUN_FRAME_MS)
        self._tick_timer.start(TICK_MS)

    def _is_offscreen(self) -> bool:
        screen = QGuiApplication.primaryScreen()
        if screen is None:
            return True
        geo = screen.availableGeometry()
        fw, _ = self._fox_size()
        if self._dir > 0:
            return self._x > geo.right()
        return self._x + fw < geo.left()

    def _finish(self) -> None:
        self._tick_timer.stop()
        self._frame_timer.stop()
        self._pause_timer.stop()
        self.window.hide()
        self._state = FoxState.GONE
        self._schedule_next()

    # ---------------- olaylar ----------------

    def _on_clicked(self) -> None:
        """Tilkiye tıklandı: hemen kaçar."""
        if self._state in (FoxState.SNEAKING, FoxState.PAUSING):
            self._start_leaving()