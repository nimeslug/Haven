"""
main_window.py
--------------
Haven kontrol paneli: solda sekme listesi ve dil düğmesi, sağda içerik.
"""
from __future__ import annotations

from PySide6.QtWidgets import (
    QMainWindow, QWidget, QHBoxLayout, QVBoxLayout, QStackedWidget,
    QListWidget, QListWidgetItem, QPushButton
)
from PySide6.QtGui import QIcon

from i18n import t, get_language
from panel.tabs.main_tab import MainTab
from panel.tabs.placeholder_tab import PlaceholderTab
from panel.tabs.settings_tab import SettingsTab
from panel.tabs.inventory_tab import InventoryTab
from panel.tabs.fox_tab import FoxTab                     # ← YENİ (tilki)
from panel.tabs.about_tab import AboutTab


# Sekme kimlikleri, sırasıyla. Görünen adlar i18n'den gelir: t("tab.<kimlik>")
TABS = ["main", "settings", "appearance", "inventory", "fox", "chat", "reminders", "about"]

LANGUAGES = [("tr", "TR"), ("en", "EN")]


class PanelWindow(QMainWindow):
    """Kontrol paneli ana penceresi."""

    def __init__(self, haven_app):
        super().__init__()
        self.haven_app = haven_app

        self.setWindowTitle(f"Haven — {haven_app.get_display_name()}")
        self.resize(820, 680)
        self.setMinimumSize(720, 600)

        icon_path = haven_app.current_pet_icon_path()
        if icon_path is not None:
            self.setWindowIcon(QIcon(str(icon_path)))

        self._build_ui()

    def _build_ui(self) -> None:
        central = QWidget()
        self.setCentralWidget(central)

        root = QHBoxLayout(central)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # ---- Sol sütun: sekme listesi + dil düğmesi ----
        sidebar = QWidget()
        sidebar.setObjectName("sidebar")
        sidebar.setFixedWidth(180)
        sidebar.setStyleSheet("QWidget#sidebar { background: #f5f5f8; }")
        side = QVBoxLayout(sidebar)
        side.setContentsMargins(0, 0, 0, 12)
        side.setSpacing(0)

        self._tab_list = QListWidget()
        self._tab_list.setStyleSheet("""
            QListWidget {
                background: transparent;
                border: none;
                padding: 12px 8px;
                outline: 0;
            }
            QListWidget::item {
                padding: 12px 14px;
                margin: 2px 0;
                border-radius: 8px;
                color: #333;
                font-size: 14px;
            }
            QListWidget::item:hover {
                background: #eaeaef;
            }
            QListWidget::item:selected {
                background: #d8d8e6;
                color: #222;
                font-weight: 600;
            }
        """)
        for tab_id in TABS:
            QListWidgetItem(t(f"tab.{tab_id}"), self._tab_list)
        self._tab_list.currentRowChanged.connect(self._on_tab_changed)
        side.addWidget(self._tab_list, 1)

        lang_row = QHBoxLayout()
        lang_row.setContentsMargins(16, 0, 16, 0)
        lang_row.setSpacing(6)
        current = get_language()
        for code, label in LANGUAGES:
            btn = QPushButton(label)
            btn.setFixedHeight(30)
            btn.setToolTip(t("lang.tooltip"))
            btn.setStyleSheet(self._lang_button_style(active=(code == current)))
            btn.clicked.connect(lambda _c=False, c=code: self._on_language_clicked(c))
            lang_row.addWidget(btn)
        side.addLayout(lang_row)

        root.addWidget(sidebar)

        # ---- Sağ: içerik alanı ----
        self._stack = QStackedWidget()
        self._stack.setStyleSheet("background: #ffffff;")
        for tab_id in TABS:
            self._stack.addWidget(self._build_tab(tab_id))
        root.addWidget(self._stack, 1)

        self._tab_list.setCurrentRow(0)

    @staticmethod
    def _lang_button_style(active: bool) -> str:
        bg = "#d8d8e6" if active else "transparent"
        weight = 700 if active else 500
        color = "#222" if active else "#777"
        return f"""
            QPushButton {{
                background: {bg};
                border: 1px solid #c9c9d6;
                border-radius: 6px;
                font-size: 12px;
                font-weight: {weight};
                color: {color};
            }}
            QPushButton:hover {{
                background: #eaeaef;
            }}
        """

    def _build_tab(self, tab_id: str) -> QWidget:
        if tab_id == "main":
            return MainTab(self.haven_app)
        if tab_id == "settings":
            return SettingsTab(self.haven_app)
        if tab_id == "inventory":
            return InventoryTab(self.haven_app)
        if tab_id == "fox":                                 # ← YENİ (tilki)
            return FoxTab(self.haven_app)
        if tab_id == "about":
            return AboutTab(self.haven_app)
        return PlaceholderTab(t(f"tab.{tab_id}"))

    # ---------------- dış API ----------------

    def current_tab_index(self) -> int:
        return self._tab_list.currentRow()

    def select_tab(self, index: int) -> None:
        if 0 <= index < len(TABS):
            self._tab_list.setCurrentRow(index)

    # ---------------- olaylar ----------------

    def _on_tab_changed(self, index: int) -> None:
        self._stack.setCurrentIndex(index)

    def _on_language_clicked(self, code: str) -> None:
        if code == get_language():
            return
        self.haven_app.set_app_language(code)