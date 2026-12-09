"""
user_settings.py
----------------
Kullanıcı kalıcı ayarları: pet durumu (açlık, envanter, seri, görevler) + kullanıcı tercihleri.
"""
from __future__ import annotations

import json
import time
from dataclasses import dataclass, asdict, field, fields
from pathlib import Path
from typing import Dict, List, Optional


@dataclass
class PetState:
    """Bir pet'in kalıcı durumu."""
    hunger: float = 80.0
    last_saved_ts: float = 0.0
    last_fed_ts: float = 0.0
    inventory: Dict[str, int] = field(default_factory=lambda: {
        "carrot": 5, "strawberry": 3, "apple": 2, "daisy": 1
    })
    last_daily_reward_ts: float = 0.0
    custom_name: str = ""
    streak_count: int = 0
    max_streak_count: int = 0
    daily_quests: List[dict] = field(default_factory=list)
    quests_generated_date: str = ""
    quest_round: int = 1                                   # bugün kaçıncı görev turunda
    quests_used_keys: List[str] = field(default_factory=list)  # bugün çıkmış görev anahtarları
    # Tilki istatistikleri                                  ← YENİ (tilki, Adım 3'te panelde görünecek)
    fox_caught_count: int = 0          # tilki kaç kez yakaladı
    fox_rescued_count: int = 0         # tilkiye tıklayıp kaç kez kurtarıldı
    fox_hid_count: int = 0             # yuvaya saklanıp kaç kez kurtuldu
    fox_outran_count: int = 0          # tilki yetişemeyip kaç kez vazgeçti
    fox_safe_streak: int = 0           # üst üste kaç kez yakalanmadan kurtuldu
    fox_best_safe_streak: int = 0      # en uzun kurtulma serisi
    # Büyüme                                                ← YENİ (yumurta)
    growth_stage: str = "adult"        # "egg" / "baby" / "teen" / "adult" (eski kayıtlar yetişkin)
    egg_warmth: float = 0.0            # yumurtanın ısınması, 0-100
    care_points: int = 0               # bakım puanı (büyüme için, sonraki adım)
    # Ekrandaki yeri: ayaklarının ortası (boy değişse de aynı yerde dursun)  ← YENİ
    pos_center_x: Optional[int] = None
    pos_bottom: Optional[int] = None


@dataclass
class UserPreferences:
    """Kullanıcının ayarladığı tercihler. None = pet.json'daki default geçerli."""
    display_size: Optional[int] = None
    walk_probability: Optional[float] = None
    sleep_idle_timeout_ms: Optional[int] = None
    bubble_min_interval_ms: Optional[int] = None
    bubble_max_interval_ms: Optional[int] = None
    hunger_decay_per_min: Optional[float] = None
    cursor_tracking_enabled: Optional[bool] = None
    flee_enabled: Optional[bool] = None
    opacity: Optional[float] = None
    startup_position: Optional[str] = None
    autostart_enabled: Optional[bool] = None
    language: Optional[str] = None                  # ← YENİ: "tr" / "en", None = Türkçe
    roam_mode: Optional[str] = None                 # ← YENİ: "horizontal" / "bottom_half" / "screen", None = bottom_half
    burrow_x: Optional[int] = None                  # ← YENİ (yuva): yuvanın ekrandaki yeri, None = sol alt
    burrow_y: Optional[int] = None                  # ← YENİ (yuva)


@dataclass
class UserSettings:
    pet_states: Dict[str, PetState] = field(default_factory=dict)
    preferences: UserPreferences = field(default_factory=UserPreferences)

    def get_or_create_pet_state(self, folder_name: str) -> PetState:
        if folder_name not in self.pet_states:
            # İlk kez açılıyor: Pamuk yumurta olarak başlar          ← YENİ (yumurta)
            self.pet_states[folder_name] = PetState(last_saved_ts=time.time(), growth_stage="egg")
        return self.pet_states[folder_name]


def _only_known_fields(cls, data: dict) -> dict:
    """JSON'daki bilinmeyen anahtarları at: eski/yeni dosya yüzünden yükleme patlamasın."""
    known = {f.name for f in fields(cls)}
    return {k: v for k, v in data.items() if k in known}


class UserSettingsStore:
    def __init__(self, path: Path):
        self.path = path
        self.settings = self._load()

    def _load(self) -> UserSettings:
        if not self.path.exists():
            return UserSettings()
        try:
            with open(self.path, "r", encoding="utf-8") as f:
                data = json.load(f)

            pet_states = {
                name: PetState(**_only_known_fields(PetState, state))
                for name, state in data.get("pet_states", {}).items()
            }
            preferences = UserPreferences(
                **_only_known_fields(UserPreferences, data.get("preferences", {}))
            )
            return UserSettings(pet_states=pet_states, preferences=preferences)
        except Exception as e:
            print(f"UYARI: user_settings.json okunamadı: {e}")
            return UserSettings()

    def save(self) -> None:
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            data = {
                "pet_states": {
                    name: asdict(state)
                    for name, state in self.settings.pet_states.items()
                },
                "preferences": asdict(self.settings.preferences),
            }
            with open(self.path, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=2)
        except Exception as e:
            print(f"UYARI: user_settings.json yazılamadı: {e}")