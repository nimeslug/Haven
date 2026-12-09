"""
fox_tab.py
----------
Kontrol panelinde "🦊 Tilki" sekmesi: tilki istatistikleri, kurtulma serisi ve ipuçları.
Sayılar main.py'deki get_fox_stats() üzerinden okunur ve her saniye yenilenir.
"""
from __future__ import annotations

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QGridLayout, QLabel, QFrame, QScrollArea
)

from i18n import t


# İstatistik kartları: (sözlük anahtarı, emoji, metin anahtarı, sayı rengi)
STAT_CARDS = [
    ("caught", "😿", "fox.stat.caught", "#c0392b"),
    ("rescued", "🖱️", "fox.stat.rescued", "#2e7d32"),
    ("hid", "🕳️", "fox.stat.hid", "#6d4c2f"),
    ("outran", "💨", "fox.stat.outran", "#1565c0"),
]


def _frame(object_name: str, bg: str, border: str) -> QFrame:
    """objectName ile stillenen çerçeve (içindeki QLabel'lar etkilenmesin)."""
    frame = QFrame()
    frame.setObjectName(object_name)
    frame.setStyleSheet(
        f"QFrame#{object_name} {{ background: {bg}; border: 1px solid {border}; border-radius: 12px; }}"
    )
    return frame


class FoxTab(QWidget):
    def __init__(self, haven_app):
        super().__init__()
        self.haven_app = haven_app
        self._value_labels = {}

        scroll = QScrollArea(self)
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.addWidget(scroll)

        content = QWidget()
        scroll.setWidget(content)
        layout = QVBoxLayout(content)
        layout.setContentsMargins(28, 24, 28, 24)
        layout.setSpacing(16)

        # ---- başlık ----
        title = QLabel(t("fox.title"))
        title.setStyleSheet("font-size: 22px; font-weight: 700; color: #222;")
        layout.addWidget(title)

        subtitle = QLabel(t("fox.subtitle"))
        subtitle.setWordWrap(True)
        subtitle.setStyleSheet("font-size: 13px; color: #666;")
        layout.addWidget(subtitle)

        # ---- istatistik kartları ----
        stats_title = QLabel(t("fox.stats.title"))
        stats_title.setStyleSheet("font-size: 15px; font-weight: 600; color: #333; margin-top: 6px;")
        layout.addWidget(stats_title)

        grid = QGridLayout()
        grid.setHorizontalSpacing(12)
        grid.setVerticalSpacing(12)
        for i, (key, emoji, label_key, color) in enumerate(STAT_CARDS):
            grid.addWidget(self._make_stat_card(key, emoji, t(label_key), color), i // 2, i % 2)
        layout.addLayout(grid)

        # ---- seri ----
        streak_box = _frame("foxStreakBox", "#fff7e6", "#f3d9a4")
        streak_layout = QVBoxLayout(streak_box)
        streak_layout.setContentsMargins(18, 14, 18, 14)
        streak_layout.setSpacing(6)

        row = QHBoxLayout()
        row.setSpacing(24)
        row.addWidget(self._make_streak_item("safe_streak", "🔥", t("fox.streak.current")))
        row.addWidget(self._make_streak_item("best_safe_streak", "🏆", t("fox.streak.best")))
        row.addStretch(1)
        streak_layout.addLayout(row)

        hint = QLabel(t("fox.streak.hint"))
        hint.setWordWrap(True)
        hint.setStyleSheet("font-size: 12px; color: #8a6d3b;")
        streak_layout.addWidget(hint)
        layout.addWidget(streak_box)

        # ---- ipuçları ----
        tips_box = _frame("foxTipsBox", "#f5f5f8", "#e2e2ea")
        tips_layout = QVBoxLayout(tips_box)
        tips_layout.setContentsMargins(18, 14, 18, 14)
        tips_layout.setSpacing(8)

        tips_title = QLabel(t("fox.tips.title"))
        tips_title.setStyleSheet("font-size: 14px; font-weight: 600; color: #333;")
        tips_layout.addWidget(tips_title)
        for i in range(1, 6):
            tip = QLabel(t(f"fox.tip.{i}"))
            tip.setWordWrap(True)
            tip.setStyleSheet("font-size: 13px; color: #444;")
            tips_layout.addWidget(tip)
        layout.addWidget(tips_box)

        layout.addStretch(1)

        # ---- yenileme ----
        self._refresh()
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._refresh)
        self._timer.start(1000)

    # ---------------- parçalar ----------------

    def _make_stat_card(self, key: str, emoji: str, label: str, color: str) -> QFrame:
        card = _frame(f"foxCard_{key}", "#fafafc", "#e4e4ee")
        lay = QHBoxLayout(card)
        lay.setContentsMargins(16, 12, 16, 12)
        lay.setSpacing(12)

        icon = QLabel(emoji)
        icon.setStyleSheet("font-size: 28px;")
        lay.addWidget(icon)

        col = QVBoxLayout()
        col.setSpacing(0)
        value = QLabel("0")
        value.setStyleSheet(f"font-size: 24px; font-weight: 700; color: {color};")
        text = QLabel(label)
        text.setStyleSheet("font-size: 12px; color: #666;")
        col.addWidget(value)
        col.addWidget(text)
        lay.addLayout(col)
        lay.addStretch(1)

        self._value_labels[key] = value
        return card

    def _make_streak_item(self, key: str, emoji: str, label: str) -> QWidget:
        w = QWidget()
        lay = QHBoxLayout(w)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(8)

        icon = QLabel(emoji)
        icon.setStyleSheet("font-size: 24px;")
        lay.addWidget(icon)

        col = QVBoxLayout()
        col.setSpacing(0)
        value = QLabel("0")
        value.setStyleSheet("font-size: 22px; font-weight: 700; color: #b26a00;")
        text = QLabel(label)
        text.setStyleSheet("font-size: 12px; color: #8a6d3b;")
        col.addWidget(value)
        col.addWidget(text)
        lay.addLayout(col)

        self._value_labels[key] = value
        return w

    # ---------------- yenileme ----------------

    def _refresh(self) -> None:
        stats = self.haven_app.get_fox_stats()
        for key, label in self._value_labels.items():
            label.setText(str(stats.get(key, 0)))