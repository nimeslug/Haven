"""
clean_alpha.py
--------------
Yarı saydam (yumuşak) kenarları temizler: alfa >= 128 olan pikseller tam opak,
geri kalanı tam saydam olur. Haven'ın renk-anahtarı şeffaflığı yarı saydam
pikselleri temiz çizemediği için kenarda renkli halka kalıyor; bu script onu önler.

Dosyaların ÜZERİNE yazar, orijinallerini indirilenler klasöründe sakla.

Kullanım (proje kökünden):
    python tools\clean_alpha.py assets\bunny dig_1.png dig_2.png dig_3.png dig_found.png
r"""
from __future__ import annotations

import sys
from pathlib import Path

from PIL import Image

THRESHOLD = 128


def clean(path: Path) -> None:
    im = Image.open(path).convert("RGBA")
    alpha = im.getchannel("A")
    before = sum(alpha.histogram()[1:255])  # 0 ve 255 dışındaki alfa değerleri
    im.putalpha(alpha.point(lambda v: 255 if v >= THRESHOLD else 0))
    im.save(path)
    print(f"{path.name}: {before} yarı saydam piksel temizlendi")


def main() -> int:
    if len(sys.argv) < 3:
        print(__doc__)
        return 1
    folder = Path(sys.argv[1])
    for name in sys.argv[2:]:
        path = folder / name
        if not path.exists():
            print(f"Bulunamadı: {path}")
            continue
        clean(path)
    return 0


if __name__ == "__main__":
    sys.exit(main())