"""
growth.py
---------
Pamuk'un büyüme aşamaları: yumurta → yavru → genç → yetişkin.
Her aşamanın ekrandaki boyutu (yetişkin boyuna oranla) burada.
"""
from __future__ import annotations

STAGES = ["egg", "baby", "teen", "adult"]

# Ekrandaki boy: yetişkin boyunun yüzde kaçı
STAGE_SCALE = {
    "egg": 0.7,      # yumurta (çatlayınca yavru boyuna küçülür)
    "baby": 0.55,
    "teen": 0.75,
    "adult": 1.0,
}

MIN_DISPLAY_SIZE = 48


def stage_scale(stage: str) -> float:
    return STAGE_SCALE.get(stage, 1.0)


def scaled_size(base_size: int, stage: str) -> int:
    """Yetişkin boyundan bu aşamanın ekran boyunu hesapla."""
    return max(MIN_DISPLAY_SIZE, int(round(base_size * stage_scale(stage))))


# ---------------- bakım puanı ve büyüme ----------------

# Hangi bakım kaç puan verir
CARE_POINTS = {
    "feed": 5,           # yem vermek
    "quest": 15,         # görev tamamlamak
    "daily": 10,         # günlük sepeti almak
    "fox_safe": 5,       # tilkiden kurtulmak (tıklama, yuva, tilki yetişemedi)
}

# Bir sonraki aşamaya geçmek için gereken TOPLAM bakım puanı
GROW_AT = {
    "baby": 10,         # yavru → genç
    "teen": 20,         # genç → yetişkin
}

NEXT_STAGE = {"baby": "teen", "teen": "adult"}

# Pamuk bu açlığın altındayken puan kazanamaz (büyüme durur)
GROWTH_HUNGER_MIN = 20.0

# Aşamaya göre yapamadığı davranışlar (pet.json'daki adlarla)
BLOCKED_BEHAVIORS = {
    "egg": set(),
    "baby": {"dig", "dig_find"},     # yavru henüz kazamaz
    "teen": set(),
    "adult": set(),
}

# Büyüme anında gösterilecek emoji
STAGE_EMOJI = {"egg": "🥚", "baby": "🐣", "teen": "🐰", "adult": "🐇"}


def care_points_for(reason: str) -> int:
    return CARE_POINTS.get(reason, 0)


def points_to_grow(stage: str):
    """Bu aşamadan bir sonrakine geçmek için gereken toplam puan (son aşamada None)."""
    return GROW_AT.get(stage)


def next_stage(stage: str):
    return NEXT_STAGE.get(stage)


def blocked_behaviors(stage: str) -> set:
    return set(BLOCKED_BEHAVIORS.get(stage, set()))