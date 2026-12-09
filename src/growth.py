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
    "egg": 0.55,     # yumurta, yavrunun penceresine çizilir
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