"""
burrow.py
---------
Pamuk'un yuvası: ekranda duran, sürüklenebilen küçük bir toprak yuva.
Tilki kovaladığında Pamuk buraya kaçıp saklanabilir (sonraki adım).

- Pamuk'la aynı şeffaflık yöntemi (renk anahtarı)
- Sol tıkla sürüklenir; bırakınca 'moved' sinyali gelir (main.py yeri kaydeder)
- set_occupied(True): Pamuk içeride, delikten kulakları görünür
"""
from __future__ import annotations

from pathlib import Path
from typing import Optional

from PySide6.QtCore import Qt, QPoint, Signal
from PySide6.QtGui import QMouseEvent, QPainter, QPixmap
from PySide6.QtWidgets import QWidget

from overlay import TRANSPARENT_COLOR, _make_window_transparent_windows


BURROW_WIDTH_RATIO = 1.1        # yuvanın genişliği = Pamuk boyutu × bu oran
DRAG_THRESHOLD = 5


class BurrowWindow(QWidget):
    moved = Signal()            # kullanıcı yuvayı sürükleyip bıraktı

    def __init__(self, burrow_dir: Path, pet_size: int):
        super().__init__()
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
            | Qt.WindowType.NoDropShadowWindowHint
            | Qt.WindowType.WindowDoesNotAcceptFocus
        )
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, True)

        self._raw_empty = self._load(burrow_dir / "burrow.png")
        self._raw_peek = self._load(burrow_dir / "burrow_peek.png")
        self.enabled = self._raw_empty is not None

        self._empty: Optional[QPixmap] = None
        self._peek: Optional[QPixmap] = None
        self._occupied = False

        self._press_pos: Optional[QPoint] = None
        self._press_window_pos: Optional[QPoint] = None
        self._is_dragging = False
        self._native_transparency_applied = False

        self.set_pet_size(pet_size)

    # ---------------- dış API ----------------

    def set_pet_size(self, pet_size: int) -> None:
        """Pamuk'un boyutu değişince yuvayı da ölçekle."""
        if not self.enabled:
            return
        width = max(48, int(pet_size * BURROW_WIDTH_RATIO))
        # FastTransformation = en yakın piksel: kenarlarda hale çıkmaz
        self._empty = self._raw_empty.scaledToWidth(width, Qt.TransformationMode.FastTransformation)
        if self._raw_peek is not None:
            self._peek = self._raw_peek.scaledToWidth(width, Qt.TransformationMode.FastTransformation)
        self.resize(self._empty.size())
        self.update()

    def set_occupied(self, occupied: bool) -> None:
        """Pamuk içerideyse kulakları görünen resmi göster."""
        if occupied != self._occupied:
            self._occupied = occupied
            self.update()

    def is_occupied(self) -> bool:
        return self._occupied

    def entrance_center(self) -> QPoint:
        """Deliğin ekran üzerindeki orta noktası (Pamuk buraya koşacak)."""
        geo = self.frameGeometry()
        return QPoint(geo.center().x(), geo.top() + int(geo.height() * 0.65))

    # ---------------- iç ----------------

    @staticmethod
    def _load(path: Path) -> Optional[QPixmap]:
        if not path.exists():
            print(f"UYARI: {path} bulunamadı, yuva kapalı.")
            return None
        return QPixmap(str(path))

    def showEvent(self, event) -> None:
        super().showEvent(event)
        if not self._native_transparency_applied:
            _make_window_transparent_windows(int(self.winId()))
            self._native_transparency_applied = True

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.fillRect(self.rect(), TRANSPARENT_COLOR)
        pix = self._peek if (self._occupied and self._peek is not None) else self._empty
        if pix is not None:
            painter.drawPixmap(0, 0, pix)

    def mousePressEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self._press_pos = event.globalPosition().toPoint()
            self._press_window_pos = self.frameGeometry().topLeft()
            self._is_dragging = False
            event.accept()

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        if self._press_pos is None or not (event.buttons() & Qt.MouseButton.LeftButton):
            return
        delta = event.globalPosition().toPoint() - self._press_pos
        if not self._is_dragging:
            if abs(delta.x()) > DRAG_THRESHOLD or abs(delta.y()) > DRAG_THRESHOLD:
                self._is_dragging = True
        if self._is_dragging:
            self.move(self._press_window_pos + delta)
        event.accept()

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            if self._is_dragging:
                self.moved.emit()
            self._press_pos = None
            self._press_window_pos = None
            self._is_dragging = False
            event.accept()