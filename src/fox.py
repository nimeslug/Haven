"""
fox.py
------
Tilki: ara sıra ekranın kenarından gelip Pamuk'a sinsice yaklaşan avcı.

Akış:
- Ekranın kenarından girer, Pamuk'a doğru sinsice yürür
- Pamuk'a yaklaşınca durur, etrafına bakar
- Sonra Pamuk'u kovalar; yeterince yaklaşınca üstüne atılır (sıçrar)
- Pamuk uyanıksa hemen kaçar; uyuyorsa tilki iyice yaklaşınca fark eder
- Pamuk köşeye sıkışırsa yukarı/aşağı kaçar
- Atlayış tutarsa: pet_caught sinyali (main.py yem çalar, açlığı düşürür)
- Atlayış boşa giderse kovalamaya devam eder
- Yuva varsa Pamuk oraya koşar; girerse pet_hid sinyali, tilki yuvayı koklayıp gider
- Yetişemezse ya da tilkiye tıklanırsa: pet_escaped sinyali, tilki gider
- Tilki ekrandan çıkınca fox_left sinyali (Pamuk yuvadan çıkar)
"""
from __future__ import annotations

import math
import random
from enum import Enum
from pathlib import Path
from typing import Callable, Dict, Optional, Tuple

from PySide6.QtCore import Qt, QObject, QTimer, Signal
from PySide6.QtGui import QGuiApplication, QMouseEvent, QPainter, QPixmap, QTransform
from PySide6.QtWidgets import QWidget

from overlay import TRANSPARENT_COLOR, BubbleWindow, _make_window_transparent_windows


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

FOX_WIDTH_RATIO = 2.0             # tilkinin genişliği = Pamuk boyutu × bu oran (Pamuk'tan büyük)
STOP_DISTANCE_RATIO = 2.6         # Pamuk'a (Pamuk boyutu × bu oran) kadar yaklaşınca dur
MIN_START_DISTANCE = 450          # tilkinin girdiği kenar Pamuk'a en az bu kadar uzak olsun
MAX_SNEAK_MS = 20000              # sinsice yürüme en fazla bu kadar sürsün

# Kovalama ve saldırı
CHASE_CHANCE = 1.0                # durduktan sonra saldırma olasılığı (1.0 = her zaman)
CHASE_SPEED_MIN_PX = 8            # kovalarken tick başına piksel (her gelişte rastgele seçilir)
CHASE_SPEED_MAX_PX = 10           # (8 → ~200 px/sn, 10 → ~250 px/sn; kaçan Pamuk ~160 px/sn)
CHASE_MAX_MS = 8000               # bu kadar sürede yakalayamazsa vazgeçer
POUNCE_RANGE_RATIO = 1.5          # Pamuk'a (Pamuk boyutu × bu oran) kadar yaklaşınca üstüne atılır
POUNCE_MS = 380                   # atlayış süresi
POUNCE_HEIGHT_RATIO = 0.5         # atlayış yüksekliği (Pamuk boyutu × bu oran)
POUNCE_HIT_RATIO = 0.9            # indiğinde Pamuk bu kadar yakındaysa yakaladı
SLEEP_NOTICE_RATIO = 1.0          # uyuyan Pamuk tilkiyi ancak bu kadar yaklaşınca fark eder
ESCAPE_EDGE_ROOM_RATIO = 0.6      # Pamuk'un önünde bundan az yer kaldıysa yukarı/aşağı kaçar
CAUGHT_PAUSE_MS = 2500            # yakaladıktan sonra ne kadar dursun (çaldığını gösterir)

# Yuva
HIDE_DISTANCE_RATIO = 0.4         # Pamuk yuva girişine bu kadar yaklaşınca içeri girer
SNIFF_MS = 2500                   # tilki yuvayı ne kadar koklasın


class FoxState(Enum):
    GONE = "gone"            # ekranda yok, bir sonraki gelişi bekliyor
    SNEAKING = "sneaking"    # Pamuk'a sinsice yaklaşıyor
    PAUSING = "pausing"      # Pamuk'un yanında durup bakıyor
    CHASING = "chasing"      # Pamuk'u kovalıyor
    POUNCING = "pouncing"    # Pamuk'un üstüne atılıyor (havada)
    CAUGHT = "caught"        # Pamuk'u yakaladı, kısa süre duruyor
    SNIFFING = "sniffing"    # Pamuk yuvaya saklandı, tilki yuvayı kokluyor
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

    pet_caught = Signal()     # tilki Pamuk'u yakaladı
    pet_escaped = Signal(str) # Pamuk kurtuldu; sebep: "rescued" (tıklandı), "outran" (yetişemedi), "gone" (Pamuk gizlendi)
    pet_hid = Signal()        # Pamuk yuvaya girdi
    fox_left = Signal()       # tilki ekrandan çıktı

    def __init__(
        self,
        fox_dir: Path,
        pet_window: QWidget,
        pet_size_provider: Callable[[], int],
        animator,
        burrow=None,
    ):
        super().__init__()
        self._pet_window = pet_window
        self._pet_size_provider = pet_size_provider
        self._animator = animator
        self._burrow = burrow     # BurrowWindow ya da None

        self._raw_frames = self._load_frames(fox_dir)
        self._enabled = self._raw_frames is not None

        # (kare adı, aynalı mı) → ölçeklenmiş pixmap
        self._frames: Dict[Tuple[str, bool], QPixmap] = {}
        self._frames_for_size = 0

        self.window = FoxWindow()
        self.window.clicked.connect(self._on_clicked)
        self._bubble = BubbleWindow()

        self._state = FoxState.GONE
        self._x = 0.0
        self._y = 0.0
        self._dir = 1             # +1 sağa, -1 sola gidiyor
        self._home_x = 0.0        # geldiği kenar (ekran dışı x)
        self._anim_index = 0
        self._sneak_elapsed = 0
        self._chase_elapsed = 0
        self._chase_speed = CHASE_SPEED_MIN_PX
        self._pet_noticed = False
        self._escape_vy = 0.0         # köşede kaçış yönü (-1 yukarı, +1 aşağı, 0 seçilmedi)
        # Atlayış: başlangıç ve hedef konum, geçen süre
        self._pounce_from = (0.0, 0.0)
        self._pounce_to = (0.0, 0.0)
        self._pounce_elapsed = 0
        self._sniff_arrived = False   # tilki yuvanın yanına vardı mı

        self._spawn_timer = QTimer(self)
        self._spawn_timer.setSingleShot(True)
        self._spawn_timer.timeout.connect(self._spawn)

        self._tick_timer = QTimer(self)
        self._tick_timer.timeout.connect(self._tick)

        self._frame_timer = QTimer(self)
        self._frame_timer.timeout.connect(self._next_frame)

        self._pause_timer = QTimer(self)
        self._pause_timer.setSingleShot(True)
        self._pause_timer.timeout.connect(self._after_pause)

        self._caught_timer = QTimer(self)
        self._caught_timer.setSingleShot(True)
        self._caught_timer.timeout.connect(self._start_leaving)

        self._sniff_timer = QTimer(self)
        self._sniff_timer.setSingleShot(True)
        self._sniff_timer.timeout.connect(self._give_up_sniffing)

    # ---------------- dış API ----------------

    def start(self) -> None:
        """Uygulama açılınca çağrılır: ilk gelişi zamanla."""
        if self._enabled:
            self._schedule_next()

    def stop(self) -> None:
        """Uygulama kapanırken çağrılır."""
        for timer in (self._spawn_timer, self._tick_timer, self._frame_timer,
                      self._pause_timer, self._caught_timer, self._sniff_timer):
            timer.stop()
        self._animator.stop_escape()
        self.window.hide()
        self._bubble.hide()
        self._state = FoxState.GONE

    def summon_now(self) -> None:
        """Test için: tilkiyi hemen çağır (sağ tık menüsünden)."""
        if not self._enabled or self._state != FoxState.GONE:
            return
        self._spawn_timer.stop()
        self._spawn()

    def is_active(self) -> bool:
        return self._state != FoxState.GONE

    def show_loot(self, loot: str) -> None:
        """Yakaladıktan sonra main.py çağırır: tilkinin üstünde çaldığı yemleri göster."""
        self._bubble.show_emoji(f"😼{loot}", self.window, CAUGHT_PAUSE_MS)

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
        elif self._state in (FoxState.CHASING, FoxState.LEAVING) or (
                self._state == FoxState.SNIFFING and not self._sniff_arrived):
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

    # ---------------- yuva yardımcıları ----------------

    def _burrow_usable(self) -> bool:
        b = self._burrow
        return b is not None and b.enabled and b.isVisible() and not b.is_occupied()

    def _vector_to_burrow(self) -> Tuple[float, float]:
        """Pamuk'un penceresinden yuva girişine olan yer değiştirme (alt-orta noktaya göre)."""
        pet = self._pet_window.frameGeometry()
        entrance = self._burrow.entrance_center()
        bottom = self._burrow.frameGeometry().bottom()
        return float(entrance.x() - pet.center().x()), float(bottom - pet.bottom())

    def _burrow_blocked_by_fox(self) -> bool:
        """Tilki, Pamuk ile yuva arasında mı? (Öyleyse yuvaya koşmak tilkinin ağzına koşmak olur.)"""
        fw, _ = self._fox_size()
        pet_cx = self._pet_window.frameGeometry().center().x()
        fox_cx = self._x + fw / 2
        to_burrow, _ = self._vector_to_burrow()
        to_fox = fox_cx - pet_cx
        same_side = (to_burrow > 0) == (to_fox > 0)
        return same_side and abs(to_fox) < abs(to_burrow)

    def _pet_reached_burrow(self) -> bool:
        if not self._burrow_usable():
            return False
        dx, dy = self._vector_to_burrow()
        return math.hypot(dx, dy) <= self._pet_size_provider() * HIDE_DISTANCE_RATIO

    def _escape_vector(self) -> Tuple[float, float]:
        """Pamuk hangi yöne kaçsın. Yuva varsa ve yolu açıksa yuvaya;
        yoksa tilkinin tersine. Önünde yer kalmadıysa (ekran kenarı)
        yukarı ya da aşağı, hangisinde daha çok yer varsa."""
        if self._burrow_usable() and not self._burrow_blocked_by_fox():
            return self._vector_to_burrow()

        away = self._dir     # tilki Pamuk'a doğru bu yönde koşuyor; Pamuk da aynı yöne kaçar
        pet = self._pet_window.frameGeometry()
        screen = QGuiApplication.primaryScreen()
        if screen is None:
            return float(away), 0.0
        geo = screen.availableGeometry()
        room = (geo.right() - pet.right()) if away > 0 else (pet.left() - geo.left())
        size = self._pet_size_provider()
        if room >= size * ESCAPE_EDGE_ROOM_RATIO:
            return float(away), 0.0

        # Köşeye sıkıştı: dümdüz yukarı ya da aşağı kaç. Yön bir kez seçilir
        # (aşağı-yukarı titremesin).
        up_room = pet.top() - geo.top()
        down_room = geo.bottom() - pet.bottom()
        if self._escape_vy == 0.0:
            self._escape_vy = -1.0 if up_room >= down_room else 1.0
        vertical_room = up_room if self._escape_vy < 0 else down_room
        if vertical_room >= size * 0.2:
            return 0.0, self._escape_vy

        # O tarafta da yer bitti: tilkinin üstünden/altından geçip yana kaç
        left_room = pet.left() - geo.left()
        right_room = geo.right() - pet.right()
        return (1.0 if right_room >= left_room else -1.0), 0.0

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

        elif self._state in (FoxState.CHASING, FoxState.POUNCING):
            # Pamuk yuvaya vardıysa içeri girer (atlayışın ortasında bile)
            if self._pet_noticed and self._pet_reached_burrow():
                self._start_sniff()
                return
            if self._state == FoxState.CHASING:
                if self._chase_tick():
                    return
            elif self._pounce_tick():
                return

        elif self._state == FoxState.SNIFFING:
            self._sniff_tick()

        elif self._state == FoxState.LEAVING:
            self._x += self._dir * RUN_SPEED_PX
            if self._is_offscreen():
                self._finish()
                return

        self._apply_position()

    def _chase_tick(self) -> bool:
        """Kovalama adımı. Durum değiştiyse (yakaladı / vazgeçti) True döner."""
        self._chase_elapsed += TICK_MS

        # Pamuk gizlendiyse kovalamanın anlamı yok
        if not self._pet_window.isVisible():
            self._end_chase("gone")
            return True

        fw, fh = self._fox_size()
        pet = self._pet_window.frameGeometry()
        size = self._pet_size_provider()

        # Pamuk'a doğru dön (tam hizadayken sağa-sola titremesin diye küçük bir pay)
        fox_cx = self._x + fw / 2
        gap_x = pet.center().x() - fox_cx
        if abs(gap_x) > 6:
            new_dir = 1 if gap_x > 0 else -1
            if new_dir != self._dir:
                self._dir = new_dir
                self._show_frame("fox_run_1" if self._anim_index == 0 else "fox_run_2")

        # Yatayda tam hız (Pamuk'u geçip gitmesin), dikeyde biraz daha yavaş
        self._x += self._dir * min(float(self._chase_speed), abs(gap_x))
        target_y = self._target_y()
        step_y = self._chase_speed * 0.6
        if abs(target_y - self._y) <= step_y:
            self._y = target_y
        else:
            self._y += step_y if target_y > self._y else -step_y

        # Aradaki mesafe: yatayda merkezler, dikeyde alt kenarlar
        fox_cx = self._x + fw / 2
        dist = math.hypot(pet.center().x() - fox_cx, pet.bottom() - (self._y + fh))

        # Pamuk fark etti mi? Uyanıksa hemen, uyuyorsa tilki iyice yaklaşınca
        if not self._pet_noticed:
            if not self._animator.is_sleeping() or dist <= size * SLEEP_NOTICE_RATIO:
                self._pet_noticed = True
        if self._pet_noticed:
            self._animator.flee_toward(*self._escape_vector())

        if dist <= size * POUNCE_RANGE_RATIO:
            self._apply_position()
            self._start_pounce()
            return True

        if self._chase_elapsed >= CHASE_MAX_MS:
            self._apply_position()
            self._end_chase("outran")
            return True

        return False

    def _start_pause(self) -> None:
        self._state = FoxState.PAUSING
        self._tick_timer.stop()
        self._frame_timer.stop()
        self._show_frame("fox_idle")
        self._pause_timer.start(PAUSE_MS)

    def _after_pause(self) -> None:
        """Pamuk'un yanında durdu: ya kovalar ya vazgeçip gider."""
        if random.random() < CHASE_CHANCE:
            self._start_chase()
        else:
            self._start_leaving()

    def _start_chase(self) -> None:
        self._state = FoxState.CHASING
        self._chase_elapsed = 0
        self._chase_speed = random.randint(CHASE_SPEED_MIN_PX, CHASE_SPEED_MAX_PX)
        self._pet_noticed = False
        self._escape_vy = 0.0
        self._anim_index = 0
        self._show_frame("fox_run_1")
        self._frame_timer.start(RUN_FRAME_MS)
        self._tick_timer.start(TICK_MS)

    def _start_pounce(self) -> None:
        """Pamuk'un üstüne atıl: Pamuk'un şu anki yerine doğru kavisli bir sıçrayış."""
        self._state = FoxState.POUNCING
        self._frame_timer.stop()
        fw, _ = self._fox_size()
        pet = self._pet_window.frameGeometry()
        # İnince tilkinin ön yarısı Pamuk'un üstüne gelsin
        land_cx = pet.center().x() - self._dir * self._pet_size_provider() * 0.25
        self._pounce_from = (self._x, self._y)
        self._pounce_to = (land_cx - fw / 2, self._target_y())
        self._pounce_elapsed = 0
        self._show_frame("fox_run_2")      # gerilmiş, uçan poz
        self.window.raise_()

    def _pounce_tick(self) -> bool:
        """Atlayış adımı. Bittiyse True döner."""
        self._pounce_elapsed += TICK_MS
        t = min(1.0, self._pounce_elapsed / POUNCE_MS)
        (x0, y0), (x1, y1) = self._pounce_from, self._pounce_to
        arc = 4 * t * (1 - t) * self._pet_size_provider() * POUNCE_HEIGHT_RATIO
        self._x = x0 + (x1 - x0) * t
        self._y = y0 + (y1 - y0) * t - arc
        self._apply_position()
        if t < 1.0:
            return True

        # İndi: Pamuk hâlâ altında mı?
        fw, fh = self._fox_size()
        pet = self._pet_window.frameGeometry()
        fox_cx = self._x + fw / 2
        dist = math.hypot(pet.center().x() - fox_cx, pet.bottom() - (self._y + fh))
        if dist <= self._pet_size_provider() * POUNCE_HIT_RATIO:
            self._start_caught()
        else:
            # Iskaladı: kovalamaya devam
            self._state = FoxState.CHASING
            self._show_frame("fox_run_1")
            self._frame_timer.start(RUN_FRAME_MS)
        return True

    def _start_caught(self) -> None:
        """Yakaladı: dur, sonra git. Yem çalma ve açlık main.py'de (pet_caught)."""
        self._state = FoxState.CAUGHT
        self._tick_timer.stop()
        self._frame_timer.stop()
        self._animator.stop_escape()
        if self._animator.is_sleeping():       # uyurken yakalandıysa uyansın
            self._animator.toggle_sleep()
        self._show_frame("fox_idle")
        self._bubble.show_emoji("😼", self.window, CAUGHT_PAUSE_MS)
        self.pet_caught.emit()          # main.py burada show_loot() ile baloncuğu günceller
        self._caught_timer.start(CAUGHT_PAUSE_MS)

    def _start_sniff(self) -> None:
        """Pamuk yuvaya girdi: tilki yuvanın yanına koşup koklar, sonra vazgeçer."""
        self._state = FoxState.SNIFFING
        self._sniff_arrived = False
        self._animator.stop_escape()
        self.pet_hid.emit()                 # main.py Pamuk'u gizler, yuvada kulaklar görünür
        self._show_frame("fox_run_1")
        self._frame_timer.start(RUN_FRAME_MS)

    def _sniff_tick(self) -> None:
        """Yuvanın yanına kadar koş, varınca dur ve kokla."""
        if self._sniff_arrived:
            return
        fw, fh = self._fox_size()
        b = self._burrow.frameGeometry()
        fox_cx = self._x + fw / 2
        # Yuvanın, tilkinin geldiği tarafındaki kenarında dursun
        side = -1 if fox_cx < b.center().x() else 1
        target_cx = b.center().x() + side * (b.width() * 0.5 + fw * 0.25)
        gap = target_cx - fox_cx
        speed = float(self._chase_speed)
        if abs(gap) > speed:
            self._dir = 1 if gap > 0 else -1
            self._x += self._dir * speed
        else:
            self._x += gap
        # Alt kenarı yuvanın alt kenarıyla hizala
        target_y = float(b.bottom() - fh)
        self._y += max(-speed, min(speed, target_y - self._y))

        if abs(gap) <= speed and abs(target_y - self._y) < 1:
            self._sniff_arrived = True
            self._frame_timer.stop()
            # Yuvaya bakacak şekilde dön
            self._dir = 1 if b.center().x() > self._x + fw / 2 else -1
            self._show_frame("fox_idle")
            self._bubble.show_emoji("❓", self.window, SNIFF_MS)
            self._sniff_timer.start(SNIFF_MS)

    def _give_up_sniffing(self) -> None:
        self._bubble.show_emoji("😾", self.window, 1500)
        self._start_leaving()

    def _end_chase(self, reason: str) -> None:
        """Pamuk kurtuldu: tilki gider. reason: "rescued" / "outran" / "gone"."""
        self._animator.stop_escape()
        self.pet_escaped.emit(reason)
        self._start_leaving()

    def _start_leaving(self) -> None:
        self._state = FoxState.LEAVING
        self._pause_timer.stop()
        self._caught_timer.stop()
        self._sniff_timer.stop()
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
        self.fox_left.emit()                # Pamuk yuvadaysa dışarı çıkabilir

    # ---------------- olaylar ----------------

    def _on_clicked(self) -> None:
        """Tilkiye tıklandı: hemen kaçar."""
        if self._state in (FoxState.SNEAKING, FoxState.PAUSING):
            self.pet_escaped.emit("rescued")    # saldırmadan kovaladın
            self._start_leaving()
        elif self._state == FoxState.SNIFFING:
            self._start_leaving()               # Pamuk zaten yuvada, ayrıca sayılmaz
        elif self._state in (FoxState.CHASING, FoxState.POUNCING):
            self._end_chase("rescued")          # Pamuk'u kurtardın