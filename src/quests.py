"""
quests.py
---------
Günlük görev sistemi: görev üretme, takip, tamamlama, tur mantığı.
"""
from __future__ import annotations

import random
from dataclasses import dataclass
from datetime import date
from typing import Iterable, List, Optional


MAX_ROUNDS_PER_DAY = 2   # günde en fazla kaç görev turu (tur başına 3 görev)


@dataclass
class QuestTemplate:
    """Bir görev şablonu: havuzdan seçilir, günlük görev üretmek için kullanılır."""
    key: str
    title: str
    target: int
    reward_food: str
    reward_amount: int
    event_type: str   # "feed", "click", "look_around", "walk_end", "sleep_toggle",
                      # "different_food", "daily_claim", "behavior_yawn"
    icon: str


QUEST_POOL: List[QuestTemplate] = [
    QuestTemplate("feed_3_times", "Pamuk'a 3 kere yem ver", 3, "carrot", 3, "feed", "🍽️"),
    QuestTemplate("feed_5_times", "Pamuk'a 5 kere yem ver", 5, "carrot", 5, "feed", "🥄"),
    QuestTemplate("pet_5_times", "Pamuk'u 5 kere okşa (tıkla)", 5, "carrot", 2, "click", "❤️"),
    QuestTemplate("pet_10_times", "Pamuk'u 10 kere okşa", 10, "strawberry", 2, "click", "💗"),
    QuestTemplate("look_around_3", "Pamuk'a 3 kere 'etrafa bak' komutunu ver", 3, "strawberry", 1, "look_around", "👀"),
    QuestTemplate("walk_5", "5 kere yürümesini bekle", 5, "carrot", 3, "walk_end", "🚶"),
    QuestTemplate("sleep_toggle_2", "Pamuk'u 2 kere uyut ve uyandır", 2, "strawberry", 1, "sleep_toggle", "💤"),
    QuestTemplate("different_foods_3", "3 farklı yem türü ver", 3, "apple", 1, "different_food", "🌈"),
    QuestTemplate("daily_claim", "Günlük yem sepetini al", 1, "strawberry", 2, "daily_claim", "🎁"),
    QuestTemplate("yawn_2", "Pamuk 2 kere esnesin", 2, "daisy", 1, "behavior_yawn", "😴"),
]


def get_template_by_key(key: str) -> Optional[QuestTemplate]:
    for t in QUEST_POOL:
        if t.key == key:
            return t
    return None


def today_str() -> str:
    return date.today().isoformat()


def should_regenerate_quests(last_generated_date: str) -> bool:
    """Yeni gün geldiyse True."""
    return last_generated_date != today_str()


def generate_daily_quests(count: int = 3, exclude_keys: Optional[Iterable[str]] = None) -> List[dict]:
    """Havuzdan rastgele görev seç. exclude_keys'teki görevler seçilmez
    (aynı gün aynı görev tekrar gelmesin diye). Havuzda yeterli görev kalmadıysa
    kalanı kadar üretir."""
    excluded = set(exclude_keys or [])
    available = [t for t in QUEST_POOL if t.key not in excluded]
    templates = random.sample(available, min(count, len(available)))
    return [
        {
            "key": t.key,
            "progress": 0,
            "completed": False,
            "claimed": False,
            "different_foods_seen": [],
        }
        for t in templates
    ]


def quest_keys(quests: List[dict]) -> List[str]:
    return [q["key"] for q in quests]


def all_quests_completed(quests: List[dict]) -> bool:
    """Liste boş değilse ve hepsi tamamlandıysa True."""
    return bool(quests) and all(q["completed"] for q in quests)


def can_start_new_round(current_round: int) -> bool:
    """Bugün yeni bir tur daha alınabilir mi?"""
    return current_round < MAX_ROUNDS_PER_DAY


def record_event(quests: List[dict], event_type: str, food_key: Optional[str] = None) -> List[dict]:
    """Bir olay olduğunda ilgili görevlerin ilerlemesini artır.
    Bu çağrıda yeni tamamlanan görevleri döner."""
    newly_completed = []

    for q in quests:
        if q["completed"]:
            continue
        template = get_template_by_key(q["key"])
        if template is None:
            continue

        if template.event_type == "different_food":
            # Sadece "feed" olayında ve daha önce verilmemiş bir yem türüyse ilerler
            if event_type == "feed" and food_key and food_key not in q["different_foods_seen"]:
                q["different_foods_seen"].append(food_key)
                q["progress"] = min(len(q["different_foods_seen"]), template.target)
        elif template.event_type == event_type:
            q["progress"] = min(q["progress"] + 1, template.target)

        if q["progress"] >= template.target:
            q["completed"] = True
            newly_completed.append(q)

    return newly_completed


def get_all_completed_unclaimed(quests: List[dict]) -> List[dict]:
    return [q for q in quests if q["completed"] and not q["claimed"]]