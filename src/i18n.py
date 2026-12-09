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
        "tab.fox": "🦊  Tilki",
        "tab.chat": "💬  Sohbet",
        "tab.reminders": "⏰  Hatırlatıcılar",
        "tab.about": "ℹ️  Hakkında",
        "lang.tooltip": "Dil / Language",
        "settings.roam.label": "Dolaşma alanı",
        "settings.roam.horizontal": "Sadece yatay",
        "settings.roam.bottom_half": "Ekranın alt yarısı",
        "settings.roam.screen": "Tüm ekran",
        # Tilki sekmesi
        "fox.title": "🦊  Tilki",
        "fox.subtitle": "Tilki birkaç dakikada bir gelir ve Pamuk'u yakalamaya çalışır.",
        "fox.stats.title": "İstatistikler",
        "fox.stat.caught": "Yakalandı",
        "fox.stat.rescued": "Tıklayıp kurtardın",
        "fox.stat.hid": "Yuvaya saklandı",
        "fox.stat.outran": "Tilki yetişemedi",
        "fox.streak.current": "Kurtulma serisi",
        "fox.streak.best": "En iyi seri",
        "fox.streak.hint": "Üst üste kaç kez yakalanmadan kurtuldu. Yakalanınca sıfırlanır.",
        "fox.tips.title": "💡  İpuçları",
        "fox.tip.1": "🖱️  Tilki kovalarken ya da sıçrarken üstüne tıklarsan kaçar ve Pamuk kurtulur.",
        "fox.tip.2": "🕳️  Yuvayı Pamuk'un sık dolaştığı yere sürükle. Yolu açıksa Pamuk oraya koşup saklanır.",
        "fox.tip.3": "↔️  Yuva tilkinin geldiği taraftaysa Pamuk oraya koşmaz, ters yöne kaçar.",
        "fox.tip.4": "💤  Uyuyan Pamuk tilkiyi geç fark eder ve yuvaya kaçamaz.",
        "fox.tip.5": "🩹  Yakalanırsa 1–3 yem çalınır ve açlık 10 düşer. Yem vermek yara bandını kaldırır.",
        # Büyüme (Ana sekme)
        "growth.title": "🌱 Büyüme",
        "growth.stage.egg": "🥚 Yumurta",
        "growth.stage.baby": "🐣 Yavru",
        "growth.stage.teen": "🐰 Genç",
        "growth.stage.adult": "🐇 Yetişkin",
        "growth.egg_info": "Isınma: %{pct} · Üstüne tıklayarak ısıtabilirsin",
        "growth.points": "Bakım puanı: {points} / {need}  →  {next}",
        "growth.adult": "Tamamen büyüdü 🎉",
        "growth.paused": "⚠️ Çok aç, büyüme durdu. Önce besle.",
        "growth.hint": "Yem +{feed} · Görev +{quest} · Günlük sepet +{daily} · Tilkiden kurtulmak +{fox}",
        "status.egg": "🥚 Yumurtada",
    },
    "en": {
        "tab.main": "🐾  Home",
        "tab.settings": "⚙️  Settings",
        "tab.appearance": "🎨  Appearance",
        "tab.inventory": "🎒  Inventory",
        "tab.fox": "🦊  Fox",
        "tab.chat": "💬  Chat",
        "tab.reminders": "⏰  Reminders",
        "tab.about": "ℹ️  About",
        "lang.tooltip": "Dil / Language",
        "settings.roam.label": "Roaming area",
        "settings.roam.horizontal": "Horizontal only",
        "settings.roam.bottom_half": "Bottom half of the screen",
        "settings.roam.screen": "Whole screen",
        # Fox tab
        "fox.title": "🦊  Fox",
        "fox.subtitle": "Every few minutes the fox shows up and tries to catch Pamuk.",
        "fox.stats.title": "Statistics",
        "fox.stat.caught": "Caught",
        "fox.stat.rescued": "Rescued by you",
        "fox.stat.hid": "Hid in the burrow",
        "fox.stat.outran": "Outran the fox",
        "fox.streak.current": "Safe streak",
        "fox.streak.best": "Best streak",
        "fox.streak.hint": "How many times in a row she got away. Resets when she's caught.",
        "fox.tips.title": "💡  Tips",
        "fox.tip.1": "🖱️  Click the fox while it chases or pounces and it runs away.",
        "fox.tip.2": "🕳️  Drag the burrow to where Pamuk usually roams. If the way is clear she'll run in and hide.",
        "fox.tip.3": "↔️  If the burrow is on the fox's side, she won't run toward it and flees the other way.",
        "fox.tip.4": "💤  A sleeping Pamuk notices the fox late and can't reach the burrow.",
        "fox.tip.5": "🩹  If she's caught, 1–3 snacks are stolen and hunger drops by 10. Feeding her removes the bandage.",
        # Growth (Home tab)
        "growth.title": "🌱 Growth",
        "growth.stage.egg": "🥚 Egg",
        "growth.stage.baby": "🐣 Baby",
        "growth.stage.teen": "🐰 Teen",
        "growth.stage.adult": "🐇 Adult",
        "growth.egg_info": "Warmth: {pct}% · Click the egg to warm it up",
        "growth.points": "Care points: {points} / {need}  →  {next}",
        "growth.adult": "Fully grown 🎉",
        "growth.paused": "⚠️ Too hungry, growth paused. Feed her first.",
        "growth.hint": "Feed +{feed} · Quest +{quest} · Daily basket +{daily} · Escape the fox +{fox}",
        "status.egg": "🥚 In the egg",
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