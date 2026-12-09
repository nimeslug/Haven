"""
main.py
-------
Haven - masaüstü pet uygulaması.
"""
from __future__ import annotations

import sys
import math        # ← YENİ
import random      # ← YENİ
import time
from pathlib import Path
from typing import Optional, List, Tuple

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import QApplication, QMenu, QSystemTrayIcon, QMessageBox
from PySide6.QtGui import QAction, QGuiApplication, QIcon, QCursor

from pet_loader import list_available_pets, load_pet, Pet
from animator import Animator
from overlay import OverlayWindow, HURT_STUN_MS
from fox import FoxController                              # ← YENİ (tilki)
from burrow import BurrowWindow                            # ← YENİ (yuva)
from egg import EggController                              # ← YENİ (yumurta)
from growth import (                                       # ← YENİ (yumurta, büyüme)
    scaled_size, care_points_for, points_to_grow, next_stage, blocked_behaviors,
    GROWTH_HUNGER_MIN, STAGE_EMOJI,
)
from panel.main_window import PanelWindow
from user_settings import UserSettingsStore
from i18n import set_language, get_language                # ← YENİ
from inventory import (
    Inventory, can_claim_daily_reward, claim_daily_reward, try_happy_jump_reward,
    try_random_find, WALK_END_CARROT_CHANCE, LOOK_AROUND_CARROT_CHANCE,
)
from quests import (
    should_regenerate_quests, generate_daily_quests, today_str, record_event,
    get_template_by_key, quest_keys, all_quests_completed, can_start_new_round,
    MAX_ROUNDS_PER_DAY,
)


PROJECT_ROOT = Path(__file__).resolve().parent.parent
ASSETS_DIR = PROJECT_ROOT / "assets"
USER_SETTINGS_PATH = PROJECT_ROOT / "user_settings.json"

# Tilki yakalarsa                                            ← YENİ (tilki)
FOX_STEAL_MIN = 1          # en az kaç yem çalar
FOX_STEAL_MAX = 3          # en çok kaç yem çalar
FOX_HUNGER_PENALTY = 10    # açlık kaç puan düşer


class HavenApp:
    def __init__(self):
        self.qt_app = QApplication(sys.argv)
        self.qt_app.setQuitOnLastWindowClosed(False)

        self.available_pet_dirs = list_available_pets(ASSETS_DIR)
        if not self.available_pet_dirs:
            print(f"HATA: {ASSETS_DIR} altında pet bulunamadı.")
            sys.exit(1)

        # Önce ayarları oku: resimler kayıtlı boyda ve büyüme aşamasının boyunda yüklensin
        # (yoksa pencere küçük, resim büyük kalır ve kenarlar kesilir)
        self.user_settings = UserSettingsStore(USER_SETTINGS_PATH)
        self.current_pet: Pet = self._load_pet_for_stage(self.available_pet_dirs[0])   # ← YENİ (yumurta)
        set_language(self.user_settings.settings.preferences.language or "tr")   # ← YENİ: kayıtlı dili yükle
        self._apply_preferences_to_pet()

        self.window = OverlayWindow(size=self._draw_size())        # ← YENİ (yumurta): aşamanın boyu
        self.window.set_menu_builder(self._build_menu)

        self.animator = Animator(self.current_pet)
        self.inventory: Optional[Inventory] = None
        self._restore_pet_state()

        # Yumurta: Pamuk yumurtadaysa animator kare göndermez, ekranda yumurta durur  ← YENİ (yumurta)
        self.egg = EggController(ASSETS_DIR / "egg", self.window, self._pet_state())
        self.egg.hatched.connect(self._on_egg_hatched)
        if self._pet_state().growth_stage == "egg":
            self.animator.set_suspended(True)
        self.animator.blocked_behaviors = blocked_behaviors(self._pet_state().growth_stage)  # ← (büyüme)

        # Günlük görevleri yenile (yeni gün geldiyse)
        self._refresh_daily_quests_if_needed()

        # Sinyaller: animator → pencere / uygulama
        self.animator.frame_changed.connect(self.window.set_pixmap)
        self.animator.offset_changed.connect(self.window.set_y_offset)
        self.animator.position_delta.connect(self.window.move_by)
        self.animator.bubble_requested.connect(self._on_bubble_requested)
        self.animator.happy_jump_triggered.connect(self._on_happy_jump)
        self.animator.walk_ended.connect(self._on_walk_ended)
        self.animator.behavior_ended.connect(self._on_behavior_ended)
        self.animator.walk_target_provider = self._pick_walk_target   # ← YENİ: ekranda dolaşma

        # Sinyaller: pencere → animator
        self.window.clicked.connect(self._on_pet_clicked)
        self.window.activity_detected.connect(self.animator.notify_activity)
        self.window.walk_blocked.connect(self.animator.on_walk_blocked)

        self._place_window_initial()                               # ← YENİ: kaldığı yere

        # Yuva: ekranda duran, sürüklenebilen toprak yuva          ← YENİ (yuva)
        self.burrow = BurrowWindow(ASSETS_DIR / "burrow", self.current_pet.display_size)
        self.burrow.moved.connect(self._on_burrow_moved)
        self._place_burrow()

        self._cursor_timer = QTimer()
        self._cursor_timer.timeout.connect(self._check_cursor_direction)
        self._cursor_timer.start(400)

        self._save_timer = QTimer()
        self._save_timer.timeout.connect(self._persist_pet_state)
        self._save_timer.start(30000)

        self._panel: Optional[PanelWindow] = None

        self._setup_tray()

        # Tilki: ara sıra gelip Pamuk'a sinsice yaklaşır ve kovalar
        self.fox = FoxController(
            ASSETS_DIR / "fox",
            pet_window=self.window,
            pet_size_provider=lambda: self.current_pet.display_size,
            animator=self.animator,
            burrow=self.burrow,                                    # ← YENİ (yuva)
        )
        self.fox.pet_caught.connect(self._on_fox_caught)
        self.fox.pet_escaped.connect(self._on_fox_escaped)
        self.fox.pet_hid.connect(self._on_pet_hid)                 # ← YENİ (yuva)
        self.fox.fox_left.connect(self._on_fox_left)               # ← YENİ (yuva)

    # ---------------- yardımcı ----------------

    def current_pet_icon_path(self) -> Optional[Path]:
        path = ASSETS_DIR / self.current_pet.folder_name / "idle_open.png"
        return path if path.exists() else None

    def get_display_name(self) -> str:
        state = self.user_settings.settings.get_or_create_pet_state(
            self.current_pet.folder_name
        )
        if state.custom_name.strip():
            return state.custom_name.strip()
        return self.current_pet.name

    def set_display_name(self, new_name: str) -> None:
        state = self.user_settings.settings.get_or_create_pet_state(
            self.current_pet.folder_name
        )
        new_name = new_name.strip()
        if not new_name or new_name == self.current_pet.name:
            state.custom_name = ""
        else:
            state.custom_name = new_name
        self.user_settings.save()
        display = self.get_display_name()
        self.tray.setToolTip(f"Haven - {display}")
        if self._panel is not None:
            self._panel.setWindowTitle(f"Haven — {display}")

    def _apply_preferences_to_pet(self) -> None:
        prefs = self.user_settings.settings.preferences
        pet = self.current_pet

        if prefs.display_size is not None:
            pet.display_size = prefs.display_size
        if prefs.walk_probability is not None:
            pet.walk.walk_probability = prefs.walk_probability
        if prefs.sleep_idle_timeout_ms is not None:
            pet.sleep.idle_timeout_ms = prefs.sleep_idle_timeout_ms
        if prefs.bubble_min_interval_ms is not None:
            pet.bubbles.min_interval_ms = prefs.bubble_min_interval_ms
        if prefs.bubble_max_interval_ms is not None:
            pet.bubbles.max_interval_ms = prefs.bubble_max_interval_ms
        if prefs.flee_enabled is not None:
            pet.flee.enabled = prefs.flee_enabled

    def apply_and_save_preferences(self) -> None:
        prefs = self.user_settings.settings.preferences

        if prefs.hunger_decay_per_min is not None:
            self.animator.HUNGER_DECAY_PER_MIN = prefs.hunger_decay_per_min

        old_size = self.current_pet.display_size
        new_size = prefs.display_size if prefs.display_size is not None else old_size

        if new_size != old_size:
            pet_dir = ASSETS_DIR / self.current_pet.folder_name
            self._persist_pet_state()
            self.current_pet = self._load_pet_for_stage(pet_dir)          # ← YENİ (yumurta)
            self._apply_preferences_to_pet()
            self.window.set_pet_size(self._draw_size())                  # ← YENİ (yumurta)
            self.burrow.set_pet_size(new_size)                     # ← YENİ (yuva)
            self.animator.switch_pet(self.current_pet)
            self._restore_pet_state()
            self._after_pet_reload()                                     # ← YENİ (yumurta)
        else:
            self._apply_preferences_to_pet()

        self.user_settings.save()

    def reset_preferences_to_defaults(self) -> None:
        from user_settings import UserPreferences

        language = self.user_settings.settings.preferences.language   # dil sıfırlanmasın
        self.user_settings.settings.preferences = UserPreferences(language=language)
        self.animator.HUNGER_DECAY_PER_MIN = 1.0

        pet_dir = ASSETS_DIR / self.current_pet.folder_name
        old_size = self.current_pet.display_size

        self._persist_pet_state()

        self.current_pet = self._load_pet_for_stage(pet_dir)          # ← YENİ (yumurta)
        new_size = self.current_pet.display_size

        if new_size != old_size:
            self.window.set_pet_size(self._draw_size())                  # ← YENİ (yumurta)
            self.burrow.set_pet_size(new_size)                     # ← YENİ (yuva)

        self.animator.switch_pet(self.current_pet)
        self._restore_pet_state()
        self._after_pet_reload()                                         # ← YENİ (yumurta)
        self._place_burrow()                                       # ← YENİ (yuva): varsayılan yere

        self.user_settings.save()

    # ---------------- system tray ----------------

    def _setup_tray(self) -> None:
        icon_path = self.current_pet_icon_path()
        icon = QIcon(str(icon_path)) if icon_path else QIcon()

        self.tray = QSystemTrayIcon(icon, parent=self.qt_app)
        self.tray.setToolTip(f"Haven - {self.get_display_name()}")
        self.tray.setContextMenu(self._build_tray_menu())
        self.tray.activated.connect(self._on_tray_activated)
        self.tray.show()

    def _build_tray_menu(self) -> QMenu:
        menu = QMenu()

        panel_action = QAction("⚙️  Kontrol Paneli", menu)
        panel_action.triggered.connect(self._open_panel)
        menu.addAction(panel_action)

        menu.addSeparator()

        toggle_action = QAction("👁️  Göster / Gizle", menu)
        toggle_action.triggered.connect(self._toggle_visibility)
        menu.addAction(toggle_action)

        menu.addSeparator()

        if self.animator.is_sleeping():
            sleep_action = QAction("🌞  Uyandır", menu)
        else:
            sleep_action = QAction("💤  Uyut", menu)
        sleep_action.triggered.connect(self.toggle_sleep)
        menu.addAction(sleep_action)

        menu.addSeparator()

        pet_submenu = menu.addMenu("🐾  Pet değiştir")
        for pet_dir in self.available_pet_dirs:
            try:
                preview = load_pet(pet_dir)
                label = f"{preview.emoji}  {preview.name} ({preview.species})"
            except Exception:
                label = pet_dir.name

            action = QAction(label, menu)
            action.setCheckable(True)
            if pet_dir.name == self.current_pet.folder_name:
                action.setChecked(True)
            action.triggered.connect(lambda _checked=False, p=pet_dir: self._switch_pet(p))
            pet_submenu.addAction(action)

        menu.addSeparator()

        quit_action = QAction("❌  Çıkış", menu)
        quit_action.triggered.connect(self._quit)
        menu.addAction(quit_action)

        return menu

    def _refresh_tray_menu(self) -> None:
        self.tray.setContextMenu(self._build_tray_menu())

    def _on_tray_activated(self, reason) -> None:
        if reason == QSystemTrayIcon.ActivationReason.Trigger:
            self._toggle_visibility()

    def _toggle_visibility(self) -> None:
        # Pamuk yuvadaysa penceresi gizli ama Pamuk "görünür" sayılır   ← YENİ (yuva)
        pet_shown = self.window.isVisible() or self.burrow.is_occupied()
        if pet_shown:
            self.window.hide()
            self.burrow.hide()
        else:
            self._show_burrow()
            if not self.burrow.is_occupied():
                self.window.show()
                self.window.raise_()

    def toggle_sleep(self) -> None:
        """Kullanıcı uyut/uyandır dedi (tray, sağ tık menüsü, panel). Görev olayı da kaydedilir."""
        if self.egg.is_active():                 # ← YENİ (yumurta): yumurta uyumaz
            return
        self.animator.toggle_sleep()
        self._record_quest_event("sleep_toggle")
        self._refresh_tray_menu()

    # ---------------- büyüme / yumurta ----------------           ← YENİ (yumurta)

    def _pet_state(self):
        return self.user_settings.settings.get_or_create_pet_state(
            self.current_pet.folder_name
        )

    def _load_pet_for_stage(self, pet_dir: Path) -> Pet:
        """Pet'i yükle: resimler büyüme aşamasının boyunda çizilir,
        display_size ise yetişkin (temel) boy olarak kalır. Ayarlar, tilki ve yuva
        temel boyu kullanır; Pamuk'un penceresi _draw_size() boyundadır."""
        stage = self.user_settings.settings.get_or_create_pet_state(pet_dir.name).growth_stage
        pet = load_pet(pet_dir)
        base = self.user_settings.settings.preferences.display_size or pet.display_size
        draw = scaled_size(base, stage)
        if draw != pet.display_size:
            pet = load_pet(pet_dir, size_override=draw)
        pet.display_size = base
        return pet

    def _draw_size(self) -> int:
        """Pamuk'un ekrandaki boyu (aşamaya göre küçültülmüş)."""
        return scaled_size(self.current_pet.display_size, self._pet_state().growth_stage)

    def _after_pet_reload(self) -> None:
        """Pet yeniden yüklendi (boyut değişti vb.): yumurtadaysa animator dursun,
        yumurta yeni boya göre yeniden çizilsin."""
        self.egg.set_state(self._pet_state())
        if self._pet_state().growth_stage == "egg":
            self.animator.stop()
            self.animator.set_suspended(True)
            self.egg.start()

    def get_growth_stage(self) -> str:
        return self._pet_state().growth_stage

    def _apply_stage_size(self) -> None:
        """Büyüme aşaması değişti: Pamuk'u yeni boyda yeniden yükle.
        Ayaklarının ortası aynı yerde kalır (büyürken yerinden kaymasın).
        Not: animator.switch_pet animator'u yeniden başlatır."""
        geo = self.window.frameGeometry()
        center_x, bottom = geo.center().x(), geo.bottom()
        pet_dir = ASSETS_DIR / self.current_pet.folder_name
        self._persist_pet_state()
        self.current_pet = self._load_pet_for_stage(pet_dir)
        self._apply_preferences_to_pet()
        self.window.set_pet_size(self._draw_size())
        self._move_feet_to(center_x, bottom)
        self.animator.blocked_behaviors = blocked_behaviors(self._pet_state().growth_stage)  # ← (büyüme)
        self.animator.switch_pet(self.current_pet)
        self._restore_pet_state()

    def _on_egg_hatched(self) -> None:
        """Kabuk kırıldı: yavru Pamuk çıkar, normal hayat başlar."""
        state = self._pet_state()
        state.growth_stage = "baby"
        state.egg_warmth = 100.0
        self.user_settings.save()
        self.animator.set_suspended(False)
        self._apply_stage_size()                 # yumurta boyundan yavru boyuna (animator da başlar)
        self.window.show_bubble("💕", duration_ms=2500)
        self.fox.start()
        self._refresh_tray_menu()

    # ---- bakım puanı ve büyüme ----                              ← YENİ (büyüme)

    def _add_care_points(self, reason: str) -> None:
        """Bakım yapıldı: yavru ya da gençse puan kazanır, yeterince olunca büyür.
        Pamuk çok açken puan kazanılmaz (büyüme durur)."""
        state = self._pet_state()
        if points_to_grow(state.growth_stage) is None:      # yumurta ya da yetişkin
            return
        if self.animator.get_hunger() < GROWTH_HUNGER_MIN:
            return
        state.care_points += care_points_for(reason)
        self.user_settings.save()
        self._check_growth()

    def _check_growth(self) -> None:
        """Puan yettiyse bir sonraki aşamaya geç. Pamuk görünmüyorsa (yuvada, gizli)
        bekler; bir sonraki bakımda ya da yuvadan çıkınca tekrar bakılır."""
        state = self._pet_state()
        need = points_to_grow(state.growth_stage)
        if need is None or state.care_points < need:
            return
        if not self.window.isVisible() or self.fox.is_active():
            return
        new_stage = next_stage(state.growth_stage)
        if new_stage is None:
            return
        state.growth_stage = new_stage
        self.user_settings.save()
        self.window.show_bubble("✨", duration_ms=900)
        QTimer.singleShot(700, self._finish_growing)

    def _finish_growing(self) -> None:
        self._apply_stage_size()
        stage = self._pet_state().growth_stage
        self.window.show_bubble(f"🎉 {STAGE_EMOJI.get(stage, '')}", duration_ms=3000)
        self._refresh_tray_menu()

    def get_growth_info(self) -> dict:
        """Panelin kullanacağı: aşama, puan, bir sonraki aşama için gereken puan."""
        state = self._pet_state()
        return {
            "stage": state.growth_stage,
            "egg_warmth": state.egg_warmth,
            "care_points": state.care_points,
            "points_to_grow": points_to_grow(state.growth_stage),
            "next_stage": next_stage(state.growth_stage),
            "paused": (points_to_grow(state.growth_stage) is not None
                       and self.animator.get_hunger() < GROWTH_HUNGER_MIN),
        }

    def restart_from_egg(self) -> None:
        """'🥚 Baştan başla': Pamuk yumurtaya döner. Envanter, seri ve istatistikler kalır."""
        answer = QMessageBox.question(
            None, "Haven",
            "Pamuk yumurtaya dönsün mü?\n\nBüyümesi baştan başlar. "
            "Envanter, seri ve tilki istatistikleri kalır.",
        )
        if answer != QMessageBox.StandardButton.Yes:
            return

        state = self._pet_state()
        state.growth_stage = "egg"
        state.egg_warmth = 0.0
        state.care_points = 0

        # Olan biteni durdur: tilki gitsin, yuvadaysa çıksın, bant kalksın
        self.fox.stop()
        if self.burrow.is_occupied():
            self.burrow.set_occupied(False)
        self.window.clear_bandage()

        # Pet'i yumurta boyunda yeniden yükle (ayakları aynı yerde kalsın)
        self.animator.set_suspended(True)        # tavşan karesi bir an bile görünmesin
        self._apply_stage_size()
        self.animator.set_hunger(80.0)
        self._after_pet_reload()

        self._show_burrow()
        self.window.show()
        self.window.raise_()
        self.user_settings.save()
        self._refresh_tray_menu()

    # ---------------- state persist ----------------

    def _restore_pet_state(self) -> None:
        state = self.user_settings.settings.get_or_create_pet_state(
            self.current_pet.folder_name
        )
        self.animator.set_hunger(state.hunger)
        self.animator.set_last_fed_wall_ts(state.last_fed_ts)

        if state.last_saved_ts > 0:
            elapsed = time.time() - state.last_saved_ts
            if elapsed > 0:
                self.animator.apply_offline_hunger_decay(elapsed)

        self.inventory = Inventory(state.inventory)

    def _persist_pet_state(self) -> None:
        state = self.user_settings.settings.get_or_create_pet_state(
            self.current_pet.folder_name
        )
        state.hunger = self.animator.get_hunger()
        state.last_fed_ts = self.animator.get_last_fed_wall_ts()
        state.last_saved_ts = time.time()
        # Ekrandaki yeri: ayaklarının ortası                       ← YENİ
        geo = self.window.frameGeometry()
        state.pos_center_x = geo.center().x()
        state.pos_bottom = geo.bottom()
        self.user_settings.save()

    # ---------------- görevler ----------------

    def _refresh_daily_quests_if_needed(self) -> None:
        """Yeni gün geldiyse (ya da hiç görev yoksa) 1. tur görevlerini üret.
        Aynı günün kayıtlarında, bugün çıkmış görevleri 'kullanılmış' olarak işaretle."""
        state = self.user_settings.settings.get_or_create_pet_state(
            self.current_pet.folder_name
        )
        if should_regenerate_quests(state.quests_generated_date) or not state.daily_quests:
            state.daily_quests = generate_daily_quests(count=3)
            state.quests_generated_date = today_str()
            state.quest_round = 1
            state.quests_used_keys = quest_keys(state.daily_quests)
        else:
            # Bu alanlar eklenmeden önce üretilmiş görevler için eksik anahtarları tamamla
            for key in quest_keys(state.daily_quests):
                if key not in state.quests_used_keys:
                    state.quests_used_keys.append(key)
        self.user_settings.save()

    def get_daily_quests(self) -> list:
        """Panelin kullanacağı: aktif görevler."""
        state = self.user_settings.settings.get_or_create_pet_state(
            self.current_pet.folder_name
        )
        return state.daily_quests

    def get_quest_round_info(self) -> dict:
        """Panelin kullanacağı: tur durumu.
        round / max_rounds: kaçıncı tur / günlük üst sınır
        all_completed: mevcut turun görevleri bitti mi
        can_start_new: şimdi 'Yeni görev al' denebilir mi"""
        state = self.user_settings.settings.get_or_create_pet_state(
            self.current_pet.folder_name
        )
        done = all_quests_completed(state.daily_quests)
        return {
            "round": state.quest_round,
            "max_rounds": MAX_ROUNDS_PER_DAY,
            "all_completed": done,
            "can_start_new": done and can_start_new_round(state.quest_round),
        }

    def start_next_quest_round(self) -> bool:
        """Mevcut tur bittiyse ve günlük sınır dolmadıysa yeni 3 görev üret.
        Bugün çıkmış görevler tekrar seçilmez. Başarılıysa True."""
        state = self.user_settings.settings.get_or_create_pet_state(
            self.current_pet.folder_name
        )
        if not all_quests_completed(state.daily_quests):
            return False
        if not can_start_new_round(state.quest_round):
            return False

        new_quests = generate_daily_quests(count=3, exclude_keys=state.quests_used_keys)
        if not new_quests:
            return False

        state.daily_quests = new_quests
        state.quest_round += 1
        state.quests_used_keys.extend(quest_keys(new_quests))
        self.user_settings.save()
        return True

    def _record_quest_event(self, event_type: str, food_key: Optional[str] = None) -> None:
        """Bir olay olduğunda aktif görevlerin ilerlemesini güncelle,
        tamamlananları ödüllendir."""
        state = self.user_settings.settings.get_or_create_pet_state(
            self.current_pet.folder_name
        )
        if not state.daily_quests:
            return

        newly_completed = record_event(state.daily_quests, event_type, food_key)

        for quest in newly_completed:
            template = get_template_by_key(quest["key"])
            if template is None:
                continue
            if self.inventory is not None:
                self.inventory.add(template.reward_food, template.reward_amount)
            quest["claimed"] = True
            self.window.show_bubble("🎉", duration_ms=2500)
            self._add_care_points("quest")                 # ← YENİ (büyüme)

        # İlerleme değiştiyse (tamamlanmasa bile) kaydet
        self.user_settings.save()

    def on_pet_fed(self, food_key: str) -> None:
        """Panelden çağrılır: bir yem verildi."""
        self.window.clear_bandage()          # ← YENİ (tilki): yem yarayı iyileştirir
        self._add_care_points("feed")        # ← YENİ (büyüme)
        self._record_quest_event("feed", food_key=food_key)
        self._record_quest_event("different_food", food_key=food_key)

    # ---------------- envanter ödülleri ----------------

    def _show_found(self, food_key: str, duration_ms: int = 2000) -> None:
        """Pamuk bir yem buldu: baloncukta o yemin emojisini göster."""
        from inventory import FOODS
        food = FOODS.get(food_key)
        if food is not None:
            self.window.show_bubble(food.bubble_emoji, duration_ms=duration_ms)

    def _on_happy_jump(self) -> None:
        """Pamuk'a tıklandı / mutlu zıplama."""
        self._record_quest_event("click")
        if self.inventory is None:
            return
        found = try_happy_jump_reward(self.inventory)
        if found:
            self._show_found(found, 1800)

    def _on_walk_ended(self) -> None:
        """Yürüme bitti."""
        self._record_quest_event("walk_end")
        if self.inventory is None:
            return
        found = try_random_find(self.inventory, WALK_END_CARROT_CHANCE)
        if found:
            self._show_found(found)

    def _on_behavior_ended(self, behavior_name: str) -> None:
        """Bir davranış (look_around, yawn, dig_find...) bitti."""
        if behavior_name == "look_around":
            self._record_quest_event("look_around")
        elif behavior_name == "yawn":
            self._record_quest_event("behavior_yawn")

        if self.inventory is None:
            return
        if behavior_name == "look_around":
            from inventory import try_look_around_daisy
            if try_look_around_daisy(self.inventory):
                self._show_found("daisy", 2500)
            else:
                found = try_random_find(self.inventory, LOOK_AROUND_CARROT_CHANCE)
                if found:
                    self._show_found(found)
        elif behavior_name == "dig_find":
            # Kazma "buldum" pozuyla bitti: her zaman bir yem çıkar.
            # Hangi yemin çıkacağı RANDOM_FIND_WEIGHTS tablosuna göre seçilir.
            found = try_random_find(self.inventory, 1.0)
            if found:
                self._show_found(found, 2500)

    def claim_daily_reward_if_possible(self) -> List[Tuple[str, int]]:
        """Günlük ödülü + streak bonusunu envantere ekle."""
        from inventory import calculate_streak_bonus, update_streak

        if self.inventory is None:
            return []
        state = self.user_settings.settings.get_or_create_pet_state(
            self.current_pet.folder_name
        )
        if not can_claim_daily_reward(state.last_daily_reward_ts):
            return []

        if state.last_daily_reward_ts == 0.0:
            new_streak = 1
        else:
            new_streak = update_streak(state.last_daily_reward_ts, state.streak_count)

        state.streak_count = new_streak
        state.max_streak_count = max(state.max_streak_count, new_streak)

        added = claim_daily_reward(self.inventory)

        for food_key, amount in calculate_streak_bonus(new_streak):
            self.inventory.add(food_key, amount)
            added.append((food_key, amount))

        state.last_daily_reward_ts = time.time()
        self.user_settings.save()

        self._record_quest_event("daily_claim")
        self._add_care_points("daily")                     # ← YENİ (büyüme)
        return added

    # ---------------- panel ----------------

    def _open_panel(self) -> None:
        if self._panel is None:
            self._panel = PanelWindow(self)
        self._panel.show()
        self._panel.raise_()
        self._panel.activateWindow()

     # ↓ YENİ
    def set_app_language(self, lang: str) -> None:
        """Dili değiştir ve kaydet. Menüleri ve paneli yeni dille yeniden kur.
        Panel açıksa aynı konumda ve aynı sekmede yeniden açılır."""
        set_language(lang)
        self.user_settings.settings.preferences.language = get_language()
        self.user_settings.save()
        self._refresh_tray_menu()

        if self._panel is not None:
            geometry = self._panel.geometry()
            tab_index = self._panel.current_tab_index()
            old_panel = self._panel
            self._panel = None
            old_panel.close()
            old_panel.deleteLater()   # eski panelin zamanlayıcıları da kapansın
            self._open_panel()
            self._panel.setGeometry(geometry)
            self._panel.select_tab(tab_index)

    # ---------------- konumlandırma ----------------

    def _pick_walk_target(self) -> Optional[Tuple[float, float]]:
        """Yürüyüş için (dx, dy) yer değiştirmesi seç. None dönerse animator
        klasik yatay yürüyüş yapar."""
        mode = self.user_settings.settings.preferences.roam_mode or "bottom_half"
        if mode == "horizontal":
            return None

        screen = QGuiApplication.primaryScreen()
        if screen is None:
            return None
        geo = screen.availableGeometry()      # görev çubuğu hariç alan
        w, h = self.window.width(), self.window.height()
        margin = 10

        min_x = geo.left() + margin
        max_x = geo.right() - w - margin
        max_y = geo.bottom() - h - margin
        if mode == "screen":
            min_y = geo.top() + margin
        else:  # bottom_half: Pamuk'un ortası ekranın alt yarısında kalsın
            min_y = geo.top() + geo.height() // 2 - h // 2
        if max_x <= min_x or max_y < min_y:
            return None

        cur_x, cur_y = self.window.x(), self.window.y()
        wc = self.current_pet.walk
        max_step = wc.max_distance_px * 1.5

        for _ in range(12):
            tx = random.randint(min_x, max_x)
            ty = random.randint(min_y, max_y)
            dx, dy = tx - cur_x, ty - cur_y
            dist = math.hypot(dx, dy)
            if dist < wc.min_distance_px:
                continue
            if abs(dx) < abs(dy) * 0.15:       # çok dik: yandan görünüşlü karelerde garip durur
                continue
            if dist > max_step:               # yönü koru, mesafeyi kısalt
                scale = max_step / dist
                dx, dy = dx * scale, dy * scale
            return dx, dy

        return None  # uygun hedef bulunamadı: klasik yatay yürüyüş

    # ---------------- yuva ----------------                      ← YENİ (yuva)

    def _place_burrow(self) -> None:
        """Yuvayı kayıtlı yerine koy; kayıt yoksa ya da ekran dışındaysa sol alta."""
        if not self.burrow.enabled:
            return
        screen = QGuiApplication.primaryScreen()
        if screen is None:
            return
        geo = screen.availableGeometry()
        w, h = self.burrow.width(), self.burrow.height()
        prefs = self.user_settings.settings.preferences

        if prefs.burrow_x is not None and prefs.burrow_y is not None:
            x, y = prefs.burrow_x, prefs.burrow_y
        else:
            x = geo.left() + 60
            y = geo.bottom() - h - 10
        # Ekran değiştiyse (çözünürlük, monitör) görünür alana çek
        x = max(geo.left(), min(x, geo.right() - w))
        y = max(geo.top(), min(y, geo.bottom() - h))
        self.burrow.move(x, y)

    def _show_burrow(self) -> None:
        if self.burrow.enabled:
            self.burrow.show()

    def _on_burrow_moved(self) -> None:
        """Kullanıcı yuvayı taşıdı: yerini kaydet, Pamuk yine önde görünsün."""
        prefs = self.user_settings.settings.preferences
        prefs.burrow_x = self.burrow.x()
        prefs.burrow_y = self.burrow.y()
        self.user_settings.save()
        self.window.raise_()

    def _on_pet_hid(self) -> None:
        """Pamuk tilkiden kaçıp yuvaya girdi: penceresini gizle, yuvada kulakları görünsün."""
        self.animator.stun(10 * 60 * 1000)     # içerideyken yürümesin, davranış yapmasın
        self.window.hide()
        self.burrow.set_occupied(True)
        self._record_fox_outcome("hid")        # ← YENİ (istatistik)
        self._add_care_points("fox_safe")      # ← YENİ (büyüme): Pamuk yuvada, büyüme çıkınca

    def _on_fox_left(self) -> None:
        """Tilki ekrandan çıktı: Pamuk yuvadaysa biraz bekleyip dışarı çıksın."""
        if self.burrow.is_occupied():
            QTimer.singleShot(1200, self._leave_burrow)
        else:
            QTimer.singleShot(800, self._check_growth)    # ← YENİ (büyüme): tilki varken büyüme bekler

    def _leave_burrow(self) -> None:
        if not self.burrow.is_occupied():
            return
        self.burrow.set_occupied(False)
        if not self.burrow.isVisible():        # kullanıcı bu arada gizlediyse çıkma
            return
        # Pamuk'u yuvanın girişine, alt kenarları hizalı koy
        entrance = self.burrow.entrance_center()
        x = entrance.x() - self.window.width() // 2
        y = self.burrow.frameGeometry().bottom() - self.window.height()
        self.window.move(x, y)
        self.window.show()
        self.window.raise_()
        self.animator.stun(0)                  # sersemlik/bekleme biter, normal hayat
        self.window.show_bubble("😌", duration_ms=2000)
        QTimer.singleShot(2200, self._check_growth)   # ← YENİ (büyüme): yuvadayken büyümesi beklediyse

    def _place_window_initial(self) -> None:
        """Açılışta Pamuk'u (ya da yumurtayı) kaldığı yere koy; kayıt yoksa sağ alta."""
        state = self._pet_state()
        if state.pos_center_x is not None and state.pos_bottom is not None:
            self._move_feet_to(state.pos_center_x, state.pos_bottom)
        else:
            self._place_window_bottom_right()

    def _move_feet_to(self, center_x: int, bottom: int) -> None:
        """Pencereyi, Pamuk'un ayaklarının ortası verilen noktaya gelecek şekilde taşı
        (ekranın görünür alanının içinde kalsın)."""
        w, h = self.window.width(), self.window.height()
        x = center_x - w // 2
        y = bottom - h + 1
        screen = QGuiApplication.primaryScreen()
        if screen is not None:
            geo = screen.availableGeometry()
            x = max(geo.left(), min(x, geo.right() - w))
            y = max(geo.top(), min(y, geo.bottom() - h))
        self.window.move(x, y)

    def _place_window_bottom_right(self) -> None:
        screen = QGuiApplication.primaryScreen()
        if screen is None:
            return
        geo = screen.availableGeometry()
        margin = 40
        x = geo.right() - self.window.width() - margin
        y = geo.bottom() - self.window.height() - margin
        self.window.move(x, y)

    # ---------------- olaylar ----------------

    def _on_fox_caught(self) -> None:
        """Tilki Pamuk'u yakaladı: envanterden 1-3 yem çalar, açlık 10 düşer."""
        from inventory import FOODS

        state = self.user_settings.settings.get_or_create_pet_state(
            self.current_pet.folder_name
        )
        items = state.inventory      # {"carrot": 5, "strawberry": 3, ...}

        # Çalınacak yemleri seç: her yem tanesi eşit şansla (çok olan daha sık çalınır)
        pool = [key for key, amount in items.items() for _ in range(max(0, int(amount)))]
        steal_count = min(len(pool), random.randint(FOX_STEAL_MIN, FOX_STEAL_MAX))
        stolen = random.sample(pool, k=steal_count)
        for key in stolen:
            items[key] -= 1
        self.inventory = Inventory(items)

        # Açlık cezası
        self.animator.set_hunger(self.animator.get_hunger() - FOX_HUNGER_PENALTY)
        self._record_fox_outcome("caught")                # ← YENİ (istatistik)
        self._persist_pet_state()

        # Yara efektleri: Pamuk tilkinin tersine savrulur, kızarır, kanar, sersemler
        fox_cx = self.fox.window.x() + self.fox.window.width() // 2
        pet_cx = self.window.x() + self.window.width() // 2
        knock_dir = 1 if pet_cx >= fox_cx else -1
        self.animator.stun(HURT_STUN_MS)
        self.window.play_hurt(knock_dir)

        # Tilkinin üstünde çaldıkları, Pamuk'un üstünde üzüntü + açlık kaybı
        loot = "".join(FOODS[key].bubble_emoji for key in stolen if key in FOODS)
        self.fox.show_loot(loot)
        self.window.show_bubble(f"😢 -{FOX_HUNGER_PENALTY}", duration_ms=3000)

    def _on_fox_escaped(self, reason: str) -> None:
        """Pamuk tilkiden kurtuldu. reason: "rescued" / "outran" / "gone"."""
        if reason in ("rescued", "outran"):              # ← YENİ (istatistik)
            self._record_fox_outcome(reason)
            self._add_care_points("fox_safe")            # ← YENİ (büyüme)
        if self.window.isVisible():
            self.window.show_bubble("😅", duration_ms=2000)

    # ---------------- tilki istatistikleri ----------------        ← YENİ (istatistik)

    def _record_fox_outcome(self, outcome: str) -> None:
        """Tilki karşılaşmasının sonucunu say. outcome: caught / rescued / hid / outran."""
        state = self.user_settings.settings.get_or_create_pet_state(
            self.current_pet.folder_name
        )
        if outcome == "caught":
            state.fox_caught_count += 1
            state.fox_safe_streak = 0
        else:
            if outcome == "rescued":
                state.fox_rescued_count += 1
            elif outcome == "hid":
                state.fox_hid_count += 1
            elif outcome == "outran":
                state.fox_outran_count += 1
            state.fox_safe_streak += 1
            state.fox_best_safe_streak = max(state.fox_best_safe_streak, state.fox_safe_streak)
        self.user_settings.save()

    def get_fox_stats(self) -> dict:
        """Panelin Tilki sekmesi için sayılar."""
        state = self.user_settings.settings.get_or_create_pet_state(
            self.current_pet.folder_name
        )
        return {
            "caught": state.fox_caught_count,
            "rescued": state.fox_rescued_count,
            "hid": state.fox_hid_count,
            "outran": state.fox_outran_count,
            "safe_streak": state.fox_safe_streak,
            "best_safe_streak": state.fox_best_safe_streak,
        }

    def _on_pet_clicked(self) -> None:
        if self.egg.is_active():                 # ← YENİ (yumurta): yumurtaya tıklamak ısıtır
            self.egg.on_click()
            return
        self.animator.trigger_behavior("happy_jump")

    def _on_bubble_requested(self, emoji: str) -> None:
        if not self.window.isVisible():          # ← YENİ (yuva): yuvadayken baloncuk çıkmasın
            return
        self.window.show_bubble(emoji, duration_ms=self.current_pet.bubbles.duration_ms)

    def _check_cursor_direction(self) -> None:
        prefs = self.user_settings.settings.preferences
        if prefs.cursor_tracking_enabled is False:
            return
        if not self.window.isVisible() or self.egg.is_active():   # ← (yumurta)
            return
        cursor_pos = QCursor.pos()
        pet_center_x = self.window.x() + self.window.width() // 2
        pet_center_y = self.window.y() + self.window.height() - self.window.width() // 2   # Pamuk'un çizildiği karenin ortası
        self.animator.face_toward_cursor(
            cursor_pos.x(), cursor_pos.y(),
            pet_center_x, pet_center_y
        )

    # ---------------- pet üzerinde sağ tık menüsü ----------------

    def _build_menu(self) -> QMenu:
        menu = QMenu()

        panel_action = QAction("⚙️ Kontrol Paneli", menu)
        panel_action.triggered.connect(self._open_panel)
        menu.addAction(panel_action)

        menu.addSeparator()

        if self.egg.is_active():
            # ↓ YENİ (yumurta): yumurtadayken sadece ısınma durumu
            warmth_action = QAction(f"🥚 Yumurta: %{self.egg.warmth():.0f} ısındı", menu)
            warmth_action.setEnabled(False)
            menu.addAction(warmth_action)
        else:
            if self.animator.is_sleeping():
                sleep_action = QAction("🌞 Uyandır", menu)
            else:
                sleep_action = QAction("💤 Uyut", menu)
            sleep_action.triggered.connect(self.toggle_sleep)
            menu.addAction(sleep_action)

            # ↓ YENİ (tilki): test için tilkiyi hemen çağır
            fox_action = QAction("🦊 Tilkiyi çağır", menu)
            fox_action.setEnabled(not self.fox.is_active())
            fox_action.triggered.connect(self.fox.summon_now)
            menu.addAction(fox_action)

            # ↓ YENİ (yumurta): büyümeyi baştan başlat
            egg_action = QAction("🥚 Baştan başla", menu)
            egg_action.triggered.connect(self.restart_from_egg)
            menu.addAction(egg_action)

        menu.addSeparator()

        pet_submenu = menu.addMenu("Pet değiştir")
        for pet_dir in self.available_pet_dirs:
            try:
                preview = load_pet(pet_dir)
                label = f"{preview.emoji}  {preview.name} ({preview.species})"
            except Exception:
                label = pet_dir.name

            action = QAction(label, menu)
            action.setCheckable(True)
            if pet_dir.name == self.current_pet.folder_name:
                action.setChecked(True)
            action.triggered.connect(lambda _checked=False, p=pet_dir: self._switch_pet(p))
            pet_submenu.addAction(action)

        menu.addSeparator()

        quit_action = QAction("Çıkış", menu)
        quit_action.triggered.connect(self._quit)
        menu.addAction(quit_action)

        return menu

    def _switch_pet(self, pet_dir: Path) -> None:
        if pet_dir.name == self.current_pet.folder_name:
            return
        self._persist_pet_state()
        self.egg.stop()                                              # ← YENİ (yumurta)
        self.current_pet = self._load_pet_for_stage(pet_dir)            # ← YENİ (yumurta)
        self._apply_preferences_to_pet()
        self.window.set_pet_size(self._draw_size())
        self.animator.set_suspended(False)
        self.animator.switch_pet(self.current_pet)
        self._restore_pet_state()
        self._after_pet_reload()
        self._refresh_daily_quests_if_needed()
        icon_path = self.current_pet_icon_path()
        if icon_path:
            self.tray.setIcon(QIcon(str(icon_path)))
        self.tray.setToolTip(f"Haven - {self.get_display_name()}")
        self._refresh_tray_menu()
        if self._panel is not None:
            self._panel.close()
            self._panel = None

    def _quit(self) -> None:
        self._persist_pet_state()
        self.fox.stop()                                           # ← YENİ (tilki)
        self.burrow.hide()                                        # ← YENİ (yuva)
        if self._panel is not None:
            self._panel.close()
        self.tray.hide()
        self.qt_app.quit()

    def run(self) -> int:
        self._show_burrow()          # ← YENİ (yuva): önce yuva, sonra Pamuk (Pamuk önde dursun)
        self.window.show()
        if self._pet_state().growth_stage == "egg":              # ← YENİ (yumurta)
            self.egg.start()         # tilki ve Pamuk'un motoru yumurta çatlayınca başlar
        else:
            self.animator.start()
            self.fox.start()                                      # ← YENİ (tilki)
        return self.qt_app.exec()


def main() -> int:
    app = HavenApp()
    return app.run()


if __name__ == "__main__":
    sys.exit(main())