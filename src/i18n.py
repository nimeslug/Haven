"""
i18n.py
-------
Basit çeviri altyapısı. Metinler anahtarla saklanır, t("anahtar") o anki dilde döner.
Dil, açılışta kullanıcı tercihinden (UserPreferences.language) ayarlanır.
"""
from __future__ import annotations

from typing import Dict

SUPPORTED_LANGUAGES = ("tr", "en")
DEFAULT_LANGUAGE = "tr"

_current = DEFAULT_LANGUAGE

STRINGS: Dict[str, Dict[str, str]] = {
    "tr": {
        "tab.main": "🐾  Ana",
        "tab.settings": "⚙️  Ayarlar",
        "tab.appearance": "🎨  Görünüm",
        "tab.inventory": "🎒  Envanter",
        "tab.chat": "💬  Sohbet",
        "tab.reminders": "⏰  Hatırlatıcılar",
        "tab.about": "ℹ️  Hakkında",
        "lang.tooltip": "Dil / Language",
        "settings.roam.label": "Dolaşma alanı",
        "settings.roam.horizontal": "Sadece yatay",
        "settings.roam.bottom_half": "Ekranın alt yarısı",
        "settings.roam.screen": "Tüm ekran",
    },
    "en": {
        "tab.main": "🐾  Home",
        "tab.settings": "⚙️  Settings",
        "tab.appearance": "🎨  Appearance",
        "tab.inventory": "🎒  Inventory",
        "tab.chat": "💬  Chat",
        "tab.reminders": "⏰  Reminders",
        "tab.about": "ℹ️  About",
        "lang.tooltip": "Dil / Language",
        "settings.roam.label": "Roaming area",
        "settings.roam.horizontal": "Horizontal only",
        "settings.roam.bottom_half": "Bottom half of the screen",
        "settings.roam.screen": "Whole screen",
    },
}


def set_language(lang: str) -> None:
    global _current
    _current = lang if lang in SUPPORTED_LANGUAGES else DEFAULT_LANGUAGE


def get_language() -> str:
    return _current


def t(key: str, **kwargs) -> str:
    """Anahtarın o anki dildeki metni. Çeviri yoksa Türkçeye, o da yoksa anahtarın kendisine düşer.
    {isim} yer tutucuları kwargs ile doldurulur, örn. t("feed.done", food="Havuç")."""
    text = STRINGS.get(_current, {}).get(key) or STRINGS[DEFAULT_LANGUAGE].get(key) or key
    return text.format(**kwargs) if kwargs else text