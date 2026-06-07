"""
main.py
-------
İKA Yer İstasyonu - Uygulama Giriş Noktası.

Çalıştırmak için:
    python main.py

Gereksinimler (requirements.txt):
    PyQt6>=6.6.0
    opencv-python>=4.9.0
    numpy>=1.26.0
    msgpack>=1.0.7
    pyqtgraph>=0.13.3
"""

import logging
import sys

from PyQt6.QtWidgets import QApplication
from PyQt6.QtCore import Qt

# src paketinin kök dizinden bulunabilmesi için PATH ayarı
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from src.ui.main_window import MainWindow


def _configure_logging() -> None:
    """Uygulama geneli loglama yapılandırması."""
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)-8s] %(name)s: %(message)s",
        datefmt="%H:%M:%S",
        handlers=[
            logging.StreamHandler(sys.stdout),
            logging.FileHandler("ika_yer_istasyonu.log", encoding="utf-8"),
        ],
    )


def main() -> None:
    """Uygulamayı başlatır."""
    _configure_logging()
    logger = logging.getLogger(__name__)
    logger.info("=" * 60)
    logger.info("İKA Yer İstasyonu başlatılıyor...")
    logger.info("=" * 60)

    # Yüksek DPI ekranlar için ölçeklendirme
    QApplication.setHighDpiScaleFactorRoundingPolicy(
        Qt.HighDpiScaleFactorRoundingPolicy.PassThrough
    )

    app = QApplication(sys.argv)
    app.setApplicationName("İKA Yer İstasyonu")
    app.setOrganizationName("İKA Takımı")
    app.setApplicationVersion("1.0.0")

    # Uygulama geneli font
    from PyQt6.QtGui import QFont
    app.setFont(QFont("Segoe UI", 9))

    # Ana pencereyi oluştur ve göster
    window = MainWindow()
    window.show()

    logger.info("Pencere açıldı. Uygulama döngüsü başlıyor.")
    exit_code = app.exec()
    logger.info("Uygulama sonlandı (kod=%d).", exit_code)
    sys.exit(exit_code)


if __name__ == "__main__":
    main()
