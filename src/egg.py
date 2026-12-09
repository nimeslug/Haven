"""
egg.py
------
Yumurta aşaması: Pamuk'un penceresinde bir yumurta durur ve zamanla ısınır.

- Kendi kendine yaklaşık EGG_HATCH_SECONDS saniyede ısınır (yalnızca uygulama açıkken)
- Üstüne tıklamak biraz ısıtır (çok tıklanırsa belirgin hızlanır, ama anında çatlamaz)
- Isındıkça daha sık sallanır; %60'tan sonra çatlaklar belirir
- %100'de hızlı titrer, kabuk kırılır, 'hatched' sinyali gelir (main.py yavruyu çıkarır)

Isınma yüzdesi PetState.egg_warmth'ta tutulur; main.py düzenli kaydeder.
"""
from __future__ import annotations

from pathlib import Path
from typing import Dict, List, Optional

from PySide6.QtCore import Qt, QObject, QTimer, QElapsedTimer, Signal
from PySide6.QtGui import QPixmap


EGG_FRAMES = ["egg_idle", "egg_wobble_l", "egg_wobble_r",
              "egg_crack_1", "egg_crack_2", "egg_crack_3", "egg_hatched"]

EGG_HATCH_SECONDS = 40               # TEST: 40 saniyede çatlar
CLICK_WARMTH = 0.5                   # her tık yüzde kaç ısıtır (200 tık = tamamı)
CLICK_MIN_INTERVAL_MS = 250          # bundan hızlı tıklar sayılmaz (spam koruması)
CLICK_BUBBLE_EVERY = 6               # her kaç tıkta bir 💛 baloncuğu

# Isınma yüzdesine göre çatlak karesi (büyükten küçüğe)
CRACK_STAGES = [(95.0, "egg_crack_3"), (80.0, "egg_crack_2"), (60.0, "egg_crack_1")]

WOBBLE_SLOWEST_MS = 7000             # soğukken iki sallanma arası
WOBBLE_FASTEST_MS = 900              # çatlamak üzereyken iki sallanma arası
WOBBLE_STEP_MS = 120                 # sallanma karelerinin süresi

HATCH_SHAKE_MS = 1400                # çatlamadan önce hızlı titreme süresi
HATCH_SHELL_MS = 1400                # kırık kabuğun ekranda kalma süresi

EGG_HEIGHT_RATIO = 0.85              # yumurtanın boyu = Pamuk karesi × bu oran


class EggController(QObject):
    hatched = Signal()               # kabuk kırıldı: yavru çıksın

    def __init__(self, egg_dir: Path, window, state):
        super().__init__()
        self._window = window        # OverlayWindow (Pamuk'un penceresi)
        self._state = state          # PetState (egg_warmth burada)
        self._raw = self._load(egg_dir)
        self.enabled = self._raw is not None

        self._frames: Dict[str, QPixmap] = {}
        self._active = False
        self._hatching = False
        self._click_count = 0
        self._click_clock = QElapsedTimer()
        self._click_clock.start()
        self._last_click_ms = -10_000

        self._tick_timer = QTimer(self)
        self._tick_timer.timeout.connect(self._tick)

        self._wobble_timer = QTimer(self)
        self._wobble_timer.setSingleShot(True)
        self._wobble_timer.timeout.connect(self._start_wobble)

        self._step_timer = QTimer(self)
        self._step_timer.timeout.connect(self._wobble_step)
        self._wobble_steps: List[tuple] = []

    # ---------------- dış API ----------------

    def set_state(self, state) -> None:
        self._state = state

    def is_active(self) -> bool:
        return self._active

    def warmth(self) -> float:
        return float(self._state.egg_warmth)

    def start(self) -> None:
        """Yumurtayı göster ve ısınmaya başla."""
        if not self.enabled:
            # Resimler yoksa yumurtayı atla, hemen çatlasın
            self.hatched.emit()
            return
        self._active = True
        self._hatching = False
        self._scale_frames()
        self._window.set_y_offset(0)
        self._show(self._base_frame())
        self._tick_timer.start(1000)
        self._schedule_wobble()
        if self.warmth() >= 100.0:
            self._begin_hatch()

    def stop(self) -> None:
        self._active = False
        self._hatching = False
        for timer in (self._tick_timer, self._wobble_timer, self._step_timer):
            timer.stop()
        self._window.set_y_offset(0)

    def on_click(self) -> None:
        """Yumurtaya tıklandı: biraz ısıt, küçük bir sallanma."""
        if not self._active or self._hatching:
            return
        now = self._click_clock.elapsed()
        if now - self._last_click_ms < CLICK_MIN_INTERVAL_MS:
            return
        self._last_click_ms = now
        self._click_count += 1
        self._add_warmth(CLICK_WARMTH)
        if self._click_count % CLICK_BUBBLE_EVERY == 0:
            self._window.show_bubble("💛", duration_ms=1200)
        if not self._step_timer.isActive():
            self._start_wobble(reschedule=False)

    # ---------------- iç ----------------

    @staticmethod
    def _load(egg_dir: Path) -> Optional[Dict[str, QPixmap]]:
        frames = {}
        for name in EGG_FRAMES:
            path = egg_dir / f"{name}.png"
            if not path.exists():
                print(f"UYARI: {path} bulunamadı, yumurta aşaması atlanıyor.")
                return None
            frames[name] = QPixmap(str(path))
        return frames

    def _scale_frames(self) -> None:
        """Kareleri Pamuk'un karesine sığdır (en yakın piksel: hale çıkmaz)."""
        square = self._window.width()
        raw = self._raw["egg_idle"]
        scale = min(square * 0.95 / raw.width(), square * EGG_HEIGHT_RATIO / raw.height())
        w = max(16, int(raw.width() * scale))
        h = max(16, int(raw.height() * scale))
        self._frames = {
            name: pix.scaled(w, h, Qt.AspectRatioMode.KeepAspectRatio,
                             Qt.TransformationMode.FastTransformation)
            for name, pix in self._raw.items()
        }

    def _show(self, name: str) -> None:
        self._window.set_pixmap(self._frames[name], False)

    def _base_frame(self) -> str:
        w = self.warmth()
        for threshold, name in CRACK_STAGES:
            if w >= threshold:
                return name
        return "egg_idle"

    def _add_warmth(self, amount: float) -> None:
        before = self._base_frame()
        self._state.egg_warmth = min(100.0, self.warmth() + amount)
        after = self._base_frame()
        if after != before and not self._step_timer.isActive():
            self._show(after)
            self._window.show_bubble("✨", duration_ms=1200)   # yeni çatlak
        if self.warmth() >= 100.0:
            self._begin_hatch()

    def _tick(self) -> None:
        if self._active and not self._hatching:
            self._add_warmth(100.0 / EGG_HATCH_SECONDS)

    # ---- sallanma ----

    def _schedule_wobble(self) -> None:
        t = self.warmth() / 100.0
        interval = int(WOBBLE_SLOWEST_MS + (WOBBLE_FASTEST_MS - WOBBLE_SLOWEST_MS) * t)
        self._wobble_timer.start(max(WOBBLE_FASTEST_MS, interval))

    def _start_wobble(self, reschedule: bool = True) -> None:
        if not self._active or self._hatching:
            return
        base = self._base_frame()
        if base == "egg_idle":
            # Çatlak yokken yana yatan kareler
            self._wobble_steps = [("egg_wobble_l", 0), ("egg_wobble_r", 0),
                                  ("egg_wobble_l", 0), ("egg_wobble_r", 0), (base, 0)]
        else:
            # Çatlaklıyken kare değişmesin (çatlak kaybolmasın), küçük zıplamalar
            self._wobble_steps = [(base, -3), (base, 0), (base, -3), (base, 0)]
        self._step_timer.start(WOBBLE_STEP_MS)
        self._wobble_step()
        if reschedule:
            self._schedule_wobble()

    def _wobble_step(self) -> None:
        if not self._wobble_steps:
            self._step_timer.stop()
            self._window.set_y_offset(0)
            if self._active and not self._hatching:
                self._show(self._base_frame())
            return
        name, dy = self._wobble_steps.pop(0)
        self._show(name)
        self._window.set_y_offset(dy)

    # ---- çatlama ----

    def _begin_hatch(self) -> None:
        if self._hatching:
            return
        self._hatching = True
        self._tick_timer.stop()
        self._wobble_timer.stop()
        # Hızlı titreme: çatlaklı kare, aşağı yukarı
        steps = []
        for i in range(HATCH_SHAKE_MS // 70):
            steps.append(("egg_crack_3", -4 if i % 2 == 0 else 0))
        self._wobble_steps = steps
        self._step_timer.start(70)
        QTimer.singleShot(HATCH_SHAKE_MS + 80, self._break_shell)

    def _break_shell(self) -> None:
        self._step_timer.stop()
        self._window.set_y_offset(0)
        self._show("egg_hatched")
        self._window.show_bubble("🐣", duration_ms=HATCH_SHELL_MS + 800)
        QTimer.singleShot(HATCH_SHELL_MS, self._finish_hatch)

    def _finish_hatch(self) -> None:
        self.stop()
        self.hatched.emit()