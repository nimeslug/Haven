"""
inventory.py
------------
Yem envanteri ve beslenme kuralları.
"""
from __future__ import annotations

import random
import time
from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple


DAY_SECONDS = 24 * 60 * 60


@dataclass(frozen=True)
class FoodItem:
    key: str
    emoji: str
    display_name: str
    hunger_boost: float
    bubble_emoji: str
    description: str
    rarity_label: str


FOODS: Dict[str, FoodItem] = {
    "carrot": FoodItem(
        key="carrot",
        emoji="🥕",
        display_name="Havuç",
        hunger_boost=8.0,
        bubble_emoji="🥕",
        description="Pamuk'un baş yemeği. Bol miktarda bulunur, hafif atıştırmalık.",
        rarity_label="Yaygın",
    ),
    "strawberry": FoodItem(
        key="strawberry",
        emoji="🍓",
        display_name="Çilek",
        hunger_boost=12.0,
        bubble_emoji="🍓",
        description="Tatlı meyveler moral yükseltir. Yedikten sonra mutlu olur.",
        rarity_label="Yaygın",
    ),
    "apple": FoodItem(
        key="apple",
        emoji="🍎",
        display_name="Elma",
        hunger_boost=15.0,
        bubble_emoji="🍎",
        description="Besleyici ve doyurucu. Uzun süre tok tutar.",
        rarity_label="Az bulunur",
    ),
    "daisy": FoodItem(
        key="daisy",
        emoji="🌸",
        display_name="Papatya",
        hunger_boost=5.0,
        bubble_emoji="🌸",
        description="Fazla besleyici değil ama çok özel. Süper mutluluk verir.",
        rarity_label="Nadir",
    ),
}


# Günlük ödül dağılımı
DAILY_REWARD_CARROTS = 6
DAILY_REWARD_STRAWBERRIES = 2
DAILY_REWARD_APPLE_CHANCE = 0.6
DAILY_REWARD_DAISY_CHANCE = 0.25

# Bir şey BULMA şansları (adlar eski kodla uyumlu kalsın diye 'CARROT' geçiyor,
# ama bulunan yem artık RANDOM_FIND_WEIGHTS'e göre seçiliyor)
HAPPY_JUMP_CARROT_CHANCE = 0.20     # Pamuk'a tıklayınca
WALK_END_CARROT_CHANCE = 0.20       # yürüme bitince
LOOK_AROUND_CARROT_CHANCE = 0.30    # etrafa bakınca
LOOK_AROUND_DAISY_CHANCE = 0.05     # etrafa bakınca ekstra papatya şansı

# Bir şey bulunduğunda NE bulunacağının ağırlıkları (toplamın 100 olması şart değil)
RANDOM_FIND_WEIGHTS: Dict[str, int] = {
    "carrot": 55,
    "strawberry": 28,
    "apple": 14,
    "daisy": 3,
}


class Inventory:
    """Bir pet'in envanterini yönetir."""

    def __init__(self, inventory_dict: Dict[str, int]):
        for key in FOODS:
            inventory_dict.setdefault(key, 0)
        self._data = inventory_dict

    def get(self, food_key: str) -> int:
        return self._data.get(food_key, 0)

    def add(self, food_key: str, amount: int = 1) -> None:
        if food_key not in FOODS:
            return
        self._data[food_key] = self.get(food_key) + amount

    def consume(self, food_key: str) -> bool:
        if self.get(food_key) <= 0:
            return False
        self._data[food_key] -= 1
        return True

    def total_items(self) -> int:
        return sum(self._data.values())


# ---------------- günlük ödül ----------------

def can_claim_daily_reward(last_claim_ts: float) -> bool:
    return (time.time() - last_claim_ts) >= DAY_SECONDS


def seconds_until_next_daily(last_claim_ts: float) -> int:
    remaining = DAY_SECONDS - (time.time() - last_claim_ts)
    return max(0, int(remaining))


def claim_daily_reward(inventory: Inventory) -> List[Tuple[str, int]]:
    """Günlük ödülü envantere ekle."""
    added = []

    inventory.add("carrot", DAILY_REWARD_CARROTS)
    added.append(("carrot", DAILY_REWARD_CARROTS))

    inventory.add("strawberry", DAILY_REWARD_STRAWBERRIES)
    added.append(("strawberry", DAILY_REWARD_STRAWBERRIES))

    if random.random() < DAILY_REWARD_APPLE_CHANCE:
        inventory.add("apple", 1)
        added.append(("apple", 1))

    if random.random() < DAILY_REWARD_DAISY_CHANCE:
        amount = 2 if random.random() < 0.2 else 1
        inventory.add("daisy", amount)
        added.append(("daisy", amount))

    return added


# ---------------- rastgele bulmalar ----------------

def roll_random_food() -> str:
    """RANDOM_FIND_WEIGHTS'e göre bir yem türü seç."""
    keys = list(RANDOM_FIND_WEIGHTS.keys())
    weights = list(RANDOM_FIND_WEIGHTS.values())
    return random.choices(keys, weights=weights, k=1)[0]


def try_random_find(inventory: Inventory, chance: float) -> Optional[str]:
    """Verilen şansla bir yem bul. Bulunduysa envantere ekler ve yemin
    anahtarını döner (örn. 'apple'), bulunmadıysa None."""
    if random.random() < chance:
        food_key = roll_random_food()
        inventory.add(food_key, 1)
        return food_key
    return None


def try_happy_jump_reward(inventory: Inventory) -> Optional[str]:
    """Pamuk'a tıklayınca yem bulma şansı. Bulunan yemin anahtarını ya da None döner."""
    return try_random_find(inventory, HAPPY_JUMP_CARROT_CHANCE)


def try_look_around_daisy(inventory: Inventory) -> bool:
    """Etrafa bakarken ekstra papatya bulma şansı."""
    if random.random() < LOOK_AROUND_DAISY_CHANCE:
        inventory.add("daisy", 1)
        return True
    return False


# ---------------- günlük seri (streak) ----------------

STREAK_BONUSES = [
    (3,  "carrot", 2),
    (7,  "apple", 1),
    (14, "strawberry", 2),
    (30, "daisy", 1),
]


def calculate_streak_bonus(streak_count: int) -> List[Tuple[str, int]]:
    """Seri sayısına göre ekstra ödülleri hesapla (ulaşılan tüm eşikler)."""
    return [
        (food_key, amount)
        for threshold, food_key, amount in STREAK_BONUSES
        if streak_count >= threshold
    ]


def update_streak(last_claim_ts: float, current_streak: int) -> int:
    """Yeni seri sayısı: 24-48 saat arası +1, 48 saatten fazlaysa 1'e döner."""
    elapsed = time.time() - last_claim_ts
    if elapsed < DAY_SECONDS:
        return current_streak
    if elapsed < DAY_SECONDS * 2:
        return current_streak + 1
    return 1