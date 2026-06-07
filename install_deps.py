"""
install_deps.py
---------------
Bağımlılıkları tek tek kuran güvenli kurulum scripti.
Ağ zaman aşımı sorunlarına karşı her paketi ayrı dener.
"""
import subprocess
import sys

packages = [
    "PyQt6",
    "opencv-python",
    "msgpack",
    "pyqtgraph",
]

python = sys.executable

for pkg in packages:
    print(f"\n>>> Kuruluyor: {pkg} ...")
    result = subprocess.run(
        [python, "-m", "pip", "install", pkg, "--timeout", "180"],
        capture_output=False,
    )
    if result.returncode == 0:
        print(f"    [OK] {pkg} kuruldu.")
    else:
        print(f"    [HATA] {pkg} kurulamadi!")

print("\nKurulum tamamlandi.")
