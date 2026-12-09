"""
main_tab.py
-----------
🐾 Ana sekme: durum, görevler, beslenme, envanter özeti, hızlı komutlar.
"""
from __future__ import annotations

import math
import time

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QFrame,
    QGridLayout, QProgressBar, QScrollArea, QInputDialog
)
from PySide6.QtGui import QFont

from inventory import FOODS, seconds_until_next_daily, can_claim_daily_reward
from quests import get_template_by_key
from i18n import t                                          # ← YENİ (büyüme)
from growth import STAGES, GROW_AT, CARE_POINTS             # ← YENİ (büyüme)


# Davranış adlarının panelde görünen karşılıkları.
# Listede olmayan bir davranış gelirse "🎭 <ad>" olarak gösterilir.
BEHAVIOR_LABELS = {
    "blink": "😊 Boşta",               # göz kırpma çok kısa, ayrıca duyurmaya gerek yok
    "ear_wiggle": "👂 Kulak oynatıyor",
    "yawn": "🥱 Esniyor",
    "look_around": "👀 Etrafa bakıyor",
    "dig": "⛏️ Kazıyor",
    "dig_find": "⛏️ Kazıyor"
}

class MainTab(QWidget):
    def __init__(self, haven_app, parent=None):
        super().__init__(parent)
        self.haven_app = haven_app

        outer_layout = QVBoxLayout(self)
        outer_layout.setContentsMargins(0, 0, 0, 0)
        outer_layout.setSpacing(0)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setStyleSheet("QScrollArea { background: transparent; }")
        outer_layout.addWidget(scroll)

        self._content = QWidget()
        self._content.setObjectName("mainContent")
        self._content.setStyleSheet("QWidget#mainContent { background: transparent; }")
        scroll.setWidget(self._content)

        self._quest_widgets = {}
        self._build_ui()

        self._status_timer = QTimer(self)
        self._status_timer.timeout.connect(self._refresh_status)
        self._status_timer.start(500)

    # ---------------- stil yardımcıları ----------------

    @staticmethod
    def _box_style(name: str, bg: str, border: str = "") -> str:
        """Kutu stilini SADECE o kutuya uygular (#isim seçici).
        'QFrame { ... }' yazarsak içindeki tüm QLabel'lar da çerçeve alır."""
        border_css = f"border: 1px solid {border};" if border else ""
        return f"QFrame#{name} {{ background: {bg}; {border_css} border-radius: 10px; }}"

    def _button_style(self) -> str:
        return """
            QPushButton {
                background: #fff;
                border: 1.5px solid #e0e0e0;
                border-radius: 10px;
                font-size: 14px;
                font-weight: 500;
                padding: 6px 14px;
            }
            QPushButton:hover {
                background: #f2f2f5;
                border-color: #c9c9d0;
            }
            QPushButton:pressed {
                background: #e8e8ed;
            }
            QPushButton:disabled {
                background: #f5f5f5;
                color: #aaa;
                border-color: #eee;
            }
        """

    def _hunger_bar_style(self, color: str) -> str:
        return f"""
            QProgressBar {{
                background: #f0e6d2;
                border-radius: 7px;
                border: none;
            }}
            QProgressBar::chunk {{
                background: {color};
                border-radius: 7px;
            }}
        """

    # ---------------- arayüz ----------------

    def _build_ui(self) -> None:
        layout = QVBoxLayout(self._content)
        layout.setContentsMargins(24, 24, 24, 24)
        layout.setSpacing(14)

        # ---- Başlık (isim + düzenle butonu) ----
        title_row = QHBoxLayout()
        title_row.setSpacing(8)

        display_name = self.haven_app.get_display_name()
        self._title_label = QLabel(f"{self.haven_app.current_pet.emoji}  {display_name}")
        tf = QFont()
        tf.setPointSize(20)
        tf.setBold(True)
        self._title_label.setFont(tf)
        title_row.addWidget(self._title_label)

        self._edit_name_btn = QPushButton("✏️")
        self._edit_name_btn.setToolTip("İsmi düzenle")
        self._edit_name_btn.setFixedSize(32, 32)
        self._edit_name_btn.setStyleSheet("""
            QPushButton {
                background: transparent;
                border: none;
                font-size: 16px;
                border-radius: 6px;
            }
            QPushButton:hover {
                background: #eaeaef;
            }
        """)
        self._edit_name_btn.clicked.connect(self._on_edit_name)
        title_row.addWidget(self._edit_name_btn)

        title_row.addStretch()
        layout.addLayout(title_row)

        subtitle = QLabel(f"{self.haven_app.current_pet.species} · Quick controls")
        subtitle.setStyleSheet("color: #888;")
        layout.addWidget(subtitle)

        line = QFrame()
        line.setFrameShape(QFrame.Shape.HLine)
        line.setStyleSheet("color: #ddd;")
        layout.addWidget(line)

        # ---- Durum kutusu ----
        status_box = QFrame()
        status_box.setObjectName("statusBox")
        status_box.setStyleSheet(self._box_style("statusBox", "#f7f7f9"))
        sl = QVBoxLayout(status_box)
        sl.setContentsMargins(14, 12, 14, 12)
        sl.setSpacing(6)

        self._status_label = QLabel("Durum: —")
        self._status_label.setStyleSheet("font-size: 14px; font-weight: 600;")
        sl.addWidget(self._status_label)

        self._position_label = QLabel("Konum: —")
        self._position_label.setStyleSheet("font-size: 12px; color: #666;")
        sl.addWidget(self._position_label)

        layout.addWidget(status_box)

        # ---- Büyüme kutusu ----                                 ← YENİ (büyüme)
        layout.addWidget(self._build_growth_box())

        # ---- Görevler kutusu ----
        quests_box = QFrame()
        quests_box.setObjectName("questsBox")
        quests_box.setStyleSheet(self._box_style("questsBox", "#fef4f7", "#f0c8d0"))
        ql = QVBoxLayout(quests_box)
        ql.setContentsMargins(14, 12, 14, 12)
        ql.setSpacing(8)

        qh = QHBoxLayout()
        qtitle = QLabel("🎯 Bugünkü Görevler")
        qtitle.setStyleSheet("font-size: 13px; font-weight: 700; color: #a04060;")
        qh.addWidget(qtitle)
        qh.addStretch()
        self._quest_round_label = QLabel("")
        self._quest_round_label.setStyleSheet("font-size: 11px; font-weight: 600; color: #b07080;")
        qh.addWidget(self._quest_round_label)
        ql.addLayout(qh)

        self._quest_rows_container = QVBoxLayout()
        self._quest_rows_container.setSpacing(6)
        ql.addLayout(self._quest_rows_container)
        self._build_quest_rows()

        self._new_quest_btn = QPushButton("🆕  Yeni görev al")
        self._new_quest_btn.setMinimumHeight(38)
        self._new_quest_btn.setStyleSheet(self._button_style())
        self._new_quest_btn.clicked.connect(self._on_new_quests_clicked)
        self._new_quest_btn.hide()
        ql.addWidget(self._new_quest_btn)

        self._quests_done_label = QLabel("Bugünlük hepsi tamam 🎉 Yarın yeni görevler gelecek")
        self._quests_done_label.setStyleSheet("font-size: 12px; font-weight: 600; color: #6a9a6a;")
        self._quests_done_label.setWordWrap(True)
        self._quests_done_label.hide()
        ql.addWidget(self._quests_done_label)

        layout.addWidget(quests_box)

        # ---- Açlık göstergesi ----
        hunger_box = QFrame()
        hunger_box.setObjectName("hungerBox")
        hunger_box.setStyleSheet(self._box_style("hungerBox", "#fff8ee", "#f0e0c0"))
        hl = QVBoxLayout(hunger_box)
        hl.setContentsMargins(14, 14, 14, 14)
        hl.setSpacing(10)

        hh = QHBoxLayout()
        ht = QLabel("🥕 Beslenme")
        ht.setStyleSheet("font-size: 13px; font-weight: 700; color: #555;")
        hh.addWidget(ht)
        hh.addStretch()
        self._hunger_percent_label = QLabel("—%")
        self._hunger_percent_label.setStyleSheet("font-size: 13px; color: #666;")
        hh.addWidget(self._hunger_percent_label)
        hl.addLayout(hh)

        self._hunger_bar = QProgressBar()
        self._hunger_bar.setMinimum(0)
        self._hunger_bar.setMaximum(100)
        self._hunger_bar.setValue(80)
        self._hunger_bar.setTextVisible(False)
        self._hunger_bar.setFixedHeight(14)
        self._hunger_bar.setStyleSheet(self._hunger_bar_style("#8BC34A"))
        hl.addWidget(self._hunger_bar)

        self._hunger_mood_label = QLabel("Ruh hali: —")
        self._hunger_mood_label.setStyleSheet("font-size: 12px; color: #666;")
        hl.addWidget(self._hunger_mood_label)

        feed_row = QHBoxLayout()
        feed_row.setSpacing(8)
        self._feed_buttons = {}
        for food_key, food in FOODS.items():
            btn = QPushButton(f"{food.emoji}  {food.display_name} ver")
            btn.setMinimumHeight(36)
            btn.setStyleSheet(self._button_style())
            btn.clicked.connect(lambda _c=False, k=food_key: self._on_feed_clicked(k))
            feed_row.addWidget(btn)
            self._feed_buttons[food_key] = btn
        hl.addLayout(feed_row)

        self._feed_status_label = QLabel("")
        self._feed_status_label.setStyleSheet("font-size: 11px; color: #999;")
        self._feed_status_label.setMinimumHeight(16)
        hl.addWidget(self._feed_status_label)

        layout.addWidget(hunger_box)

        # ---- Envanter ----
        inv_box = QFrame()
        inv_box.setObjectName("invBox")
        inv_box.setStyleSheet(self._box_style("invBox", "#f0f9f0", "#d4e8d4"))
        il = QVBoxLayout(inv_box)
        il.setContentsMargins(14, 14, 14, 14)
        il.setSpacing(10)

        it = QLabel("🎒 Envanter")
        it.setStyleSheet("font-size: 13px; font-weight: 700; color: #555;")
        il.addWidget(it)

        counts_row = QHBoxLayout()
        counts_row.setSpacing(20)
        self._count_labels = {}
        for food_key, food in FOODS.items():
            lbl = QLabel(f"{food.emoji}  0")
            lbl.setStyleSheet("font-size: 16px; font-weight: 600; color: #333;")
            counts_row.addWidget(lbl)
            self._count_labels[food_key] = lbl
        counts_row.addStretch()
        il.addLayout(counts_row)

        daily_row = QHBoxLayout()
        daily_row.setSpacing(10)
        self._daily_btn = QPushButton("🎁 Günlük havuç sepeti")
        self._daily_btn.setMinimumHeight(38)
        self._daily_btn.setMinimumWidth(200)
        self._daily_btn.setStyleSheet(self._button_style())
        self._daily_btn.clicked.connect(self._on_daily_clicked)
        daily_row.addWidget(self._daily_btn)

        self._daily_status_label = QLabel("")
        self._daily_status_label.setStyleSheet("font-size: 11px; color: #999;")
        daily_row.addWidget(self._daily_status_label, 1)
        il.addLayout(daily_row)

        layout.addWidget(inv_box)

        # ---- Hızlı komutlar ----
        commands_label = QLabel("Hızlı komutlar")
        commands_label.setStyleSheet("font-size: 13px; font-weight: 600; color: #555;")
        layout.addWidget(commands_label)

        grid = QGridLayout()
        grid.setSpacing(10)
        buttons = [
            ("🚶 Yürü",       "walk"),
            ("🐰 Zıpla",      "happy_jump"),
            ("👀 Etrafa bak", "look_around"),
            ("😴 Esne",       "yawn"),
            ("💤 Uyu/Uyan",   "toggle_sleep"),
            ("👋 Selamla",    "bubble_wave"),
        ]
        for i, (text, action) in enumerate(buttons):
            btn = QPushButton(text)
            btn.setMinimumHeight(42)
            btn.setStyleSheet(self._button_style())
            btn.clicked.connect(lambda _c=False, a=action: self._on_command(a))
            grid.addWidget(btn, i // 2, i % 2)

        layout.addLayout(grid)
        layout.addStretch()

    # ---------------- büyüme ----------------                  ← YENİ (büyüme)

    def _build_growth_box(self) -> QFrame:
        box = QFrame()
        box.setObjectName("growthBox")
        box.setStyleSheet(self._box_style("growthBox", "#f3f8ff", "#cfe0f5"))
        gl = QVBoxLayout(box)
        gl.setContentsMargins(14, 12, 14, 12)
        gl.setSpacing(8)

        title = QLabel(t("growth.title"))
        title.setStyleSheet("font-size: 13px; font-weight: 700; color: #3a6ea5;")
        gl.addWidget(title)

        # Aşamalar: 🥚 → 🐣 → 🐰 → 🐇 (şu anki vurgulu)
        stage_row = QHBoxLayout()
        stage_row.setSpacing(6)
        self._stage_labels = {}
        for i, stage in enumerate(STAGES):
            if i > 0:
                arrow = QLabel("→")
                arrow.setStyleSheet("font-size: 12px; color: #b0bccb;")
                stage_row.addWidget(arrow)
            lbl = QLabel(t(f"growth.stage.{stage}"))
            stage_row.addWidget(lbl)
            self._stage_labels[stage] = lbl
        stage_row.addStretch()
        gl.addLayout(stage_row)

        self._growth_bar = QProgressBar()
        self._growth_bar.setMinimum(0)
        self._growth_bar.setMaximum(100)
        self._growth_bar.setTextVisible(False)
        self._growth_bar.setFixedHeight(12)
        self._growth_bar.setStyleSheet(self._growth_bar_style("#5b9bd5"))
        gl.addWidget(self._growth_bar)

        self._growth_info_label = QLabel("")
        self._growth_info_label.setStyleSheet("font-size: 12px; color: #4a5a6a;")
        self._growth_info_label.setWordWrap(True)
        gl.addWidget(self._growth_info_label)

        hint = QLabel(t("growth.hint", feed=CARE_POINTS["feed"], quest=CARE_POINTS["quest"],
                        daily=CARE_POINTS["daily"], fox=CARE_POINTS["fox_safe"]))
        hint.setStyleSheet("font-size: 10px; color: #8a9aaa;")
        hint.setWordWrap(True)
        gl.addWidget(hint)
        return box

    @staticmethod
    def _growth_bar_style(color: str) -> str:
        return f"""
            QProgressBar {{
                background: #dde8f5;
                border-radius: 6px;
                border: none;
            }}
            QProgressBar::chunk {{
                background: {color};
                border-radius: 6px;
            }}
        """

    def _refresh_growth(self) -> None:
        info = self.haven_app.get_growth_info()
        stage = info["stage"]
        current = STAGES.index(stage) if stage in STAGES else len(STAGES) - 1

        # Aşama etiketleri: geçmiş yeşil, şimdiki vurgulu, gelecek soluk
        for i, s in enumerate(STAGES):
            lbl = self._stage_labels[s]
            if i < current:
                lbl.setStyleSheet("font-size: 12px; color: #6a9a6a;")
            elif i == current:
                lbl.setStyleSheet("font-size: 13px; font-weight: 700; color: #2f5f95; "
                                  "background: #dbe9fa; border-radius: 6px; padding: 2px 6px;")
            else:
                lbl.setStyleSheet("font-size: 12px; color: #b0bccb;")

        if stage == "egg":
            pct = int(info["egg_warmth"])
            self._growth_bar.setRange(0, 100)
            self._growth_bar.setValue(pct)
            self._growth_bar.setStyleSheet(self._growth_bar_style("#f0b860"))
            self._growth_info_label.setText(t("growth.egg_info", pct=pct))
        elif info["points_to_grow"] is None:
            self._growth_bar.setRange(0, 1)
            self._growth_bar.setValue(1)
            self._growth_bar.setStyleSheet(self._growth_bar_style("#8BC34A"))
            self._growth_info_label.setText(t("growth.adult"))
        else:
            need = info["points_to_grow"]
            # Çubuk bu aşamanın başından sonuna (örn. genç: 100 → 250)
            start = GROW_AT.get(STAGES[current - 1], 0) if current > 1 else 0
            self._growth_bar.setRange(start, need)
            self._growth_bar.setValue(max(start, min(need, info["care_points"])))
            next_label = t(f"growth.stage.{info['next_stage']}")
            if info["paused"]:
                self._growth_bar.setStyleSheet(self._growth_bar_style("#c0c8d0"))
                self._growth_info_label.setText(t("growth.paused"))
            else:
                self._growth_bar.setStyleSheet(self._growth_bar_style("#5b9bd5"))
                self._growth_info_label.setText(
                    t("growth.points", points=info["care_points"], need=need, next=next_label))

    # ---------------- görevler ----------------

    def _build_quest_rows(self) -> None:
        """Mevcut görevler için satırları baştan kur."""
        while self._quest_rows_container.count():
            item = self._quest_rows_container.takeAt(0)
            w = item.widget()
            if w is not None:
                w.deleteLater()
        self._quest_widgets = {}

        quests = self.haven_app.get_daily_quests()
        if not quests:
            empty = QLabel("Görev yok. Yeni görevler yakında geliyor.")
            empty.setStyleSheet("font-size: 11px; color: #999; padding: 4px;")
            self._quest_rows_container.addWidget(empty)
            return

        for quest in quests:
            template = get_template_by_key(quest["key"])
            if template is None:
                continue

            row = QWidget()
            rl = QHBoxLayout(row)
            rl.setContentsMargins(0, 0, 0, 0)
            rl.setSpacing(8)

            icon_lbl = QLabel(template.icon)
            icon_lbl.setStyleSheet("font-size: 18px;")
            icon_lbl.setFixedWidth(28)
            rl.addWidget(icon_lbl)

            text_col = QVBoxLayout()
            text_col.setSpacing(2)

            title_row = QHBoxLayout()
            title_row.setSpacing(6)
            title_lbl = QLabel(template.title)
            title_lbl.setStyleSheet("font-size: 12px; color: #444;")
            title_row.addWidget(title_lbl)
            title_row.addStretch()
            progress_lbl = QLabel(f"{quest['progress']}/{template.target}")
            progress_lbl.setStyleSheet("font-size: 11px; color: #888; font-weight: 600;")
            title_row.addWidget(progress_lbl)
            text_col.addLayout(title_row)

            reward_food = FOODS.get(template.reward_food)
            reward_emoji = reward_food.emoji if reward_food else "🎁"

            status_row = QHBoxLayout()
            status_row.setSpacing(6)
            reward_lbl = QLabel(f"Ödül: {reward_emoji}×{template.reward_amount}")
            reward_lbl.setStyleSheet("font-size: 10px; color: #a08080;")
            status_row.addWidget(reward_lbl)
            status_lbl = QLabel("")
            status_lbl.setStyleSheet("font-size: 10px; font-weight: 600; color: #6a9a6a;")
            status_row.addWidget(status_lbl)
            status_row.addStretch()
            text_col.addLayout(status_row)

            rl.addLayout(text_col, 1)

            self._quest_rows_container.addWidget(row)
            self._quest_widgets[quest["key"]] = {
                "progress_lbl": progress_lbl,
                "status_lbl": status_lbl,
                "title_lbl": title_lbl,
            }

    def _refresh_quests(self) -> None:
        """Görev ilerlemelerini, tur etiketini ve butonu güncelle."""
        quests = self.haven_app.get_daily_quests()

        # Görev listesi değiştiyse (yeni tur, yeni gün) satırları yeniden kur
        expected_keys = [q["key"] for q in quests if get_template_by_key(q["key"]) is not None]
        if expected_keys != list(self._quest_widgets.keys()):
            self._build_quest_rows()

        for quest in quests:
            template = get_template_by_key(quest["key"])
            widgets = self._quest_widgets.get(quest["key"])
            if template is None or widgets is None:
                continue

            widgets["progress_lbl"].setText(f"{quest['progress']}/{template.target}")
            if quest["completed"]:
                widgets["status_lbl"].setText("✅ Tamamlandı!")
                widgets["title_lbl"].setStyleSheet(
                    "font-size: 12px; color: #6a9a6a; text-decoration: line-through;"
                )
            else:
                widgets["status_lbl"].setText("")
                widgets["title_lbl"].setStyleSheet("font-size: 12px; color: #444;")

        info = self.haven_app.get_quest_round_info()
        self._quest_round_label.setText(f"Tur {info['round']}/{info['max_rounds']}")
        self._new_quest_btn.setVisible(info["can_start_new"])
        self._quests_done_label.setVisible(info["all_completed"] and not info["can_start_new"])

    def _on_new_quests_clicked(self) -> None:
        if self.haven_app.start_next_quest_round():
            self._build_quest_rows()
            self._refresh_quests()

    # ---------------- olaylar ----------------

    def _on_command(self, action: str) -> None:
        animator = self.haven_app.animator
        window = self.haven_app.window
        if action == "walk":
            if not animator._is_walking and not animator._is_sleeping:
                animator._start_walking()
        elif action == "happy_jump":
            animator.trigger_behavior("happy_jump")
        elif action == "toggle_sleep":
            self.haven_app.toggle_sleep()
        elif action == "bubble_wave":
            window.show_bubble("👋", duration_ms=2000)
        elif action in animator.pet.behaviors:
            animator.trigger_behavior(action)

    def _on_feed_clicked(self, food_key: str) -> None:
        animator = self.haven_app.animator
        inventory = self.haven_app.inventory
        if inventory is None:
            return
        if inventory.get(food_key) <= 0:
            self._feed_status_label.setText(f"{FOODS[food_key].display_name} yok! Günlük ödül al 🎁")
            return
        if not animator.can_feed():
            self._feed_status_label.setText("Henüz aç değil, biraz bekle")
            return
        inventory.consume(food_key)
        animator.feed(food_key)
        self.haven_app.on_pet_fed(food_key)
        self._feed_status_label.setText(f"{FOODS[food_key].emoji} verildi!")

    def _on_daily_clicked(self) -> None:
        added = self.haven_app.claim_daily_reward_if_possible()
        if not added:
            self._daily_status_label.setText("Yarın tekrar gel!")
            return
        parts = [f"{FOODS[k].emoji}×{a}" for k, a in added]
        self._daily_status_label.setText("Aldın: " + ", ".join(parts))

    def _on_edit_name(self) -> None:
        current = self.haven_app.get_display_name()
        default_name = self.haven_app.current_pet.name
        new_name, ok = QInputDialog.getText(
            self,
            "İsmi düzenle",
            f"Yeni isim (boş bırakırsan varsayılana döner: {default_name})",
            text=current,
        )
        if not ok:
            return

        self.haven_app.set_display_name(new_name)

        display = self.haven_app.get_display_name()
        emoji = self.haven_app.current_pet.emoji
        self._title_label.setText(f"{emoji}  {display}")

    # ---------------- periyodik yenileme ----------------

    def _refresh_status(self) -> None:
        self._refresh_quests()
        self._refresh_growth()                                   # ← YENİ (büyüme)

        animator = self.haven_app.animator
        window = self.haven_app.window
        inventory = self.haven_app.inventory

        # Durum
        if self.haven_app.egg.is_active():                       # ← YENİ (büyüme)
            status = t("status.egg")
        elif animator.is_sleeping():
            status = "💤 Uyuyor"
        elif animator._is_walking:
            direction = "sola" if animator._walk_direction == -1 else "sağa"
            status = f"🚶 Yürüyor ({direction})"
        elif animator._current_behavior is not None:
            name = animator._current_behavior.name
            status = BEHAVIOR_LABELS.get(name, f"🎭 {name}")
        elif animator._is_click_jumping:
            status = "❤️ Mutlu"
        else:
            status = "😊 Boşta"
        self._status_label.setText(f"Durum: {status}")
        self._position_label.setText(f"Konum: X {window.x()}, Y {window.y()}")

        # Açlık
        hunger = animator.get_hunger()
        self._hunger_bar.setValue(int(hunger))
        self._hunger_percent_label.setText(f"{int(hunger)}%")
        mood = animator.get_hunger_mood()
        mood_labels = {
            "tok":    ("😊 Tok",    "#8BC34A"),
            "normal": ("🙂 Normal", "#FFC107"),
            "aç":     ("😐 Aç",     "#FF9800"),
            "çok_aç": ("😟 Çok aç", "#F44336"),
        }
        label_text, bar_color = mood_labels.get(mood, ("—", "#8BC34A"))
        self._hunger_mood_label.setText(f"Ruh hali: {label_text}")
        self._hunger_bar.setStyleSheet(self._hunger_bar_style(bar_color))

        # Yem butonları: bekleme süresi + envanterde var mı
        can_feed_now = animator.can_feed()
        for food_key, btn in self._feed_buttons.items():
            has_stock = inventory is not None and inventory.get(food_key) > 0
            btn.setEnabled(can_feed_now and has_stock)

        if can_feed_now:
            if self._feed_status_label.text().startswith("⏳"):
                self._feed_status_label.setText("")
        else:
            cooldown_total = animator.HUNGER_FEED_COOLDOWN_MS / 1000
            elapsed = time.time() - animator.get_last_fed_wall_ts()
            remaining = max(1, math.ceil(cooldown_total - elapsed))
            just_fed = self._feed_status_label.text().endswith("verildi!") and elapsed < 2
            if not just_fed:
                self._feed_status_label.setText(f"⏳ Sonraki yem: {remaining}s")

        # Envanter sayıları
        if inventory is not None:
            for food_key, lbl in self._count_labels.items():
                lbl.setText(f"{FOODS[food_key].emoji} {inventory.get(food_key)}")

        # Günlük ödül durumu
        state = self.haven_app.user_settings.settings.get_or_create_pet_state(
            self.haven_app.current_pet.folder_name
        )
        if can_claim_daily_reward(state.last_daily_reward_ts):
            self._daily_btn.setEnabled(True)
            if not self._daily_status_label.text().startswith(("Aldın", "Yarın")):
                self._daily_status_label.setText("Hazır! 🎁")
        else:
            self._daily_btn.setEnabled(False)
            remaining_daily = seconds_until_next_daily(state.last_daily_reward_ts)
            hours = remaining_daily // 3600
            minutes = (remaining_daily % 3600) // 60
            self._daily_status_label.setText(f"Sonraki: {hours}s {minutes}dk")