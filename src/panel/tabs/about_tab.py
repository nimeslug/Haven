"""
about_tab.py
------------
ℹ️ Hakkında sekmesi: nasıl oynanır, yem kazanma, görevler, kontroller.
"""
from __future__ import annotations

from PySide6.QtCore import Qt, QUrl
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QFrame, QScrollArea, QPushButton
)
from PySide6.QtGui import QFont, QDesktopServices


APP_VERSION = "0.8.0"
GITHUB_URL = "https://github.com/nimeslug/Haven"  # git remote get-url origin ile aynı olsun (.git olmadan)


class AboutTab(QWidget):
    def __init__(self, haven_app, parent=None):
        super().__init__(parent)
        self.haven_app = haven_app

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setStyleSheet("QScrollArea { background: transparent; }")
        outer.addWidget(scroll)

        content = QWidget()
        content.setObjectName("aboutContent")
        content.setStyleSheet("QWidget#aboutContent { background: transparent; }")
        scroll.setWidget(content)

        self._build_ui(content)

    def _build_ui(self, content: QWidget) -> None:
        layout = QVBoxLayout(content)
        layout.setContentsMargins(24, 24, 24, 24)
        layout.setSpacing(14)

        # ---- Başlık ----
        title = QLabel("ℹ️  Haven")
        tf = QFont()
        tf.setPointSize(22)
        tf.setBold(True)
        title.setFont(tf)
        layout.addWidget(title)

        subtitle = QLabel(f"Sürüm {APP_VERSION} · Pixel-art masaüstü evcil hayvanı")
        subtitle.setStyleSheet("color: #888; font-size: 13px;")
        layout.addWidget(subtitle)

        gh_row = QHBoxLayout()
        gh_btn = QPushButton("🐙  GitHub'da görüntüle")
        gh_btn.setMinimumHeight(36)
        gh_btn.setStyleSheet(self._button_style())
        gh_btn.clicked.connect(lambda: QDesktopServices.openUrl(QUrl(GITHUB_URL)))
        gh_row.addWidget(gh_btn)
        gh_row.addStretch()
        layout.addLayout(gh_row)

        line = QFrame()
        line.setFrameShape(QFrame.Shape.HLine)
        line.setStyleSheet("color: #ddd;")
        layout.addWidget(line)

        # ---- Nasıl Oynanır ----
        layout.addWidget(self._section_title("🎮 Nasıl Oynanır"))
        layout.addWidget(self._info_box(
            "Evcil hayvanın masaüstünde yaşar: zıplar, etrafa bakar, esner, uyur. "
            "Ona iyi bak: beslersen mutlu olur, ilgilendikçe yem kazanırsın.<br><br>"
            "<b>Hayvanlar:</b><br>"
            "• 🐰 <b>Pamuk</b> (tavşan): kendi kendine kazıp yem bulabilir<br>"
            "• 🦭 <b>Foku</b> (fok balığı): yüzgecini sallar, kayarak ilerler<br><br>"
            "Hayvan değiştirmek için hayvana ya da sistem tepsisindeki ikona sağ tıkla → "
            "<b>Pet değiştir</b>. Her hayvanın açlığı, envanteri ve görevleri ayrı tutulur."
        ))

        # ---- Beslenme ----
        layout.addWidget(self._section_title("🥕 Beslenme"))
        layout.addWidget(self._info_box(
            "Açlık zamanla düşer (varsayılan: dakikada 1 puan, Ayarlar'dan değiştirilebilir). "
            "Ruh hali açlığa göre değişir:<br>"
            "• 😊 <b>Tok</b> (70-100)<br>"
            "• 🙂 <b>Normal</b> (40-70)<br>"
            "• 😐 <b>Aç</b> (20-40): ara ara 🥕 baloncuğu çıkarır<br>"
            "• 😟 <b>Çok aç</b> (0-20): 🥺 baloncuğuyla seni çağırır<br><br>"
            "<b>Uygulama kapalıyken</b> de açlık düşer ama %48'in altına inmez. "
            "Kapatırken zaten daha aşağıdaysa o değerde kalır.<br><br>"
            "<b>Yemler:</b><br>"
            "• 🥕 Havuç: +8 açlık<br>"
            "• 🍓 Çilek: +12 açlık<br>"
            "• 🍎 Elma: +15 açlık<br>"
            "• 🌸 Papatya: +5 açlık (nadir)<br><br>"
            "Her yemden sonra birkaç saniye beklemen gerekir. Kalan süre yem butonlarının altında görünür."
        ))

        # ---- Yem Kazanma ----
        layout.addWidget(self._section_title("🎁 Yem Kazanma"))
        layout.addWidget(self._info_box(
            "<b>1. Günlük yem sepeti:</b> 24 saatte bir alınır. "
            "Garanti 6🥕 + 2🍓, ayrıca %60 şansla 🍎 ve %25 şansla 🌸.<br><br>"
            "<b>2. Günlük seri:</b> Sepeti art arda günlerde alırsan bonus kazanırsın:<br>"
            "• 3 gün → +2🥕 · 7 gün → +1🍎 · 14 gün → +2🍓 · 30 gün → +1🌸<br>"
            "48 saatten uzun ara verirsen seri sıfırlanır.<br><br>"
            "<b>3. Kazma:</b> Pamuk ara sıra kendi kendine toprağı kazar. "
            "Bazen bir şey bulamaz, bazen ✨ \"buldum\" pozuyla bir yem çıkarır.<br><br>"
            "<b>4. Rastgele bulmalar:</b><br>"
            "• Hayvana tıklayınca: %20 şans<br>"
            "• Yürüme bitince: %20 şans<br>"
            "• Etrafa bakınca: %30 şans, ayrıca %5 ekstra 🌸 şansı<br><br>"
            "Bulunan yemlerin yaklaşık yarısı havuç, kalanı çilek, elma ve nadiren papatyadır. "
            "Bulunan yem hayvanın üstünde baloncukla gösterilir."
        ))

        # ---- Görevler ----
        layout.addWidget(self._section_title("🎯 Günlük Görevler"))
        layout.addWidget(self._info_box(
            "Ana sekmede her gün 3 görev çıkar. Örneğin \"5 kere okşa\", \"3 farklı yem ver\", "
            "\"5 kere yürümesini bekle\". İlerleme kendiliğinden sayılır, "
            "tamamlanan görevin ödülü 🎉 ile envantere eklenir.<br><br>"
            "3 görevin hepsi bitince <b>🆕 Yeni görev al</b> butonu çıkar ve ikinci tur başlar. "
            "Günde en fazla 2 tur yapılabilir. Aynı gün aynı görev tekrar gelmez."
        ))

        # ---- Kontroller ----
        layout.addWidget(self._section_title("🖱️ Kontroller"))
        layout.addWidget(self._info_box(
            "<b>Hayvanın üzerinde:</b><br>"
            "• Sol tık → Mutlu et (zıplar, ❤️ çıkar)<br>"
            "• Sol tık + sürükle → Yerini değiştir<br>"
            "• Sağ tık → Menü (kontrol paneli, uyut/uyandır, pet değiştir, çıkış)<br><br>"
            "<b>Sistem tepsisi:</b><br>"
            "• Sol tık → Göster / gizle<br>"
            "• Sağ tık → Tüm kontroller<br><br>"
            "<b>Fare:</b> Fareyi yaklaştırınca hayvan sana döner, yukarı ya da aşağı bakar. "
            "Çok yaklaşırsan ürker ve kaçar."
        ))

        # ---- Kişiselleştirme ----
        layout.addWidget(self._section_title("⚙️ Kişiselleştirme"))
        layout.addWidget(self._info_box(
            "<b>Ayarlar sekmesi:</b> Yürüme sıklığı, uyku süresi, baloncuk sıklığı, açlık hızı, "
            "boyut ve fare davranışları. <b>Varsayılana dön</b> her şeyi sıfırlar.<br><br>"
            "<b>İsim:</b> Ana sekmede ✏️ ikonuna tıklayarak hayvanına istediğin ismi ver.<br><br>"
            "<b>Kayıt:</b> Açlık, envanter, seri, görevler ve ayarlar "
            "<code>user_settings.json</code> dosyasında saklanır."
        ))

    # ---------------- yardımcılar ----------------

    def _section_title(self, text: str) -> QLabel:
        lbl = QLabel(text)
        lbl.setStyleSheet("font-size: 15px; font-weight: 700; color: #444; margin-top: 12px;")
        return lbl

    def _info_box(self, html: str) -> QFrame:
        box = QFrame()
        box.setObjectName("infoBox")
        box.setStyleSheet("QFrame#infoBox { background: #f7f7f9; border-radius: 10px; }")
        bl = QVBoxLayout(box)
        bl.setContentsMargins(14, 12, 14, 12)

        lbl = QLabel(html)
        lbl.setStyleSheet("font-size: 12px; color: #444;")
        lbl.setWordWrap(True)
        lbl.setTextFormat(Qt.TextFormat.RichText)
        bl.addWidget(lbl)
        return box

    def _button_style(self) -> str:
        return """
            QPushButton {
                background: #fff;
                border: 1.5px solid #d0d0d0;
                border-radius: 8px;
                font-size: 13px;
                font-weight: 500;
                padding: 6px 14px;
            }
            QPushButton:hover {
                background: #f2f2f5;
                border-color: #b0b0b0;
            }
        """