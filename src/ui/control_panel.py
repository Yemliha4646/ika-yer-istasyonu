"""
control_panel.py
----------------
Kontrol ve kayıt yönetim paneli.
- Sürüş modu geçiş butonu (Manuel / Otonom)
- Kayıt başlat / durdur butonu
- Aktif klavye tuşları göstergesi
"""

import logging

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtWidgets import (
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from src import config

logger = logging.getLogger(__name__)


class KeyIndicator(QLabel):
    """Tek bir klavye tuşunun basılı/serbest durumunu gösteren gösterge."""

    def __init__(self, key_char: str, parent=None) -> None:
        super().__init__(key_char, parent)
        self._key = key_char
        self._pressed = False
        self.setFixedSize(40, 40)
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._update_style()

    def set_pressed(self, pressed: bool) -> None:
        if pressed != self._pressed:
            self._pressed = pressed
            self._update_style()

    def _update_style(self) -> None:
        if self._pressed:
            self.setStyleSheet(
                "color: #0a0e14; font: 700 12pt 'Segoe UI'; "
                "background: #4d9fff; border: 2px solid #80bfff; "
                "border-radius: 6px;"
            )
        else:
            self.setStyleSheet(
                "color: #6699cc; font: 700 12pt 'Segoe UI'; "
                "background: #0d1117; border: 2px solid #1e3a5f; "
                "border-radius: 6px;"
            )


class ControlPanel(QWidget):
    """
    Operatör kontrol paneli widget'ı.

    Signals
    -------
    mode_changed : pyqtSignal(str)
        Sürüş modu değiştiğinde yeni mod stringini emit eder.
    recording_toggled : pyqtSignal(bool)
        Kayıt durumu değiştiğinde True (başlatıldı) / False (durduruldu) emit eder.
    """

    mode_changed:       pyqtSignal = pyqtSignal(str)
    recording_toggled:  pyqtSignal = pyqtSignal(bool)

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self._current_mode: str = config.MODE_MANUAL
        self._recording: bool = False
        self.setSizePolicy(
            QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Fixed
        )
        self.setStyleSheet("background: #0a0e14;")
        self._setup_ui()

    # ------------------------------------------------------------------
    # Arayüz kurulumu
    # ------------------------------------------------------------------

    def _setup_ui(self) -> None:
        root = QHBoxLayout(self)
        root.setContentsMargins(8, 6, 8, 6)
        root.setSpacing(16)

        # ---- Klavye göstergesi ----
        key_frame = QFrame()
        key_frame.setStyleSheet(
            "background: #0d1117; border: 1px solid #1e3a5f; border-radius: 6px;"
        )
        key_layout = QVBoxLayout(key_frame)
        key_layout.setContentsMargins(8, 4, 8, 4)
        key_layout.setSpacing(4)

        key_title = QLabel("WASD KONTROL")
        key_title.setStyleSheet(
            "color: #4d9fff; font: 700 8pt 'Segoe UI'; border: none;"
        )
        key_title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        key_layout.addWidget(key_title)

        # W tuşu
        w_row = QHBoxLayout()
        w_row.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._key_w = KeyIndicator("W")
        w_row.addWidget(self._key_w)
        key_layout.addLayout(w_row)

        # A, S, D tuşları
        asd_row = QHBoxLayout()
        asd_row.setSpacing(6)
        self._key_a = KeyIndicator("A")
        self._key_s = KeyIndicator("S")
        self._key_d = KeyIndicator("D")
        asd_row.addWidget(self._key_a)
        asd_row.addWidget(self._key_s)
        asd_row.addWidget(self._key_d)
        key_layout.addLayout(asd_row)

        root.addWidget(key_frame)

        # ---- Sürüş Modu Butonu ----
        mode_frame = QFrame()
        mode_frame.setStyleSheet(
            "background: #0d1117; border: 1px solid #1e3a5f; border-radius: 6px;"
        )
        mode_layout = QVBoxLayout(mode_frame)
        mode_layout.setContentsMargins(10, 6, 10, 6)
        mode_layout.setSpacing(4)

        mode_title = QLabel("SÜRÜŞ MODU")
        mode_title.setStyleSheet(
            "color: #4d9fff; font: 700 8pt 'Segoe UI'; border: none;"
        )
        mode_title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        mode_layout.addWidget(mode_title)

        self._mode_display = QLabel(self._current_mode)
        self._mode_display.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._mode_display.setStyleSheet(
            "color: #ffe040; font: 700 12pt 'Segoe UI'; "
            "background: #1a1400; border: none; padding: 2px;"
        )
        mode_layout.addWidget(self._mode_display)

        self._mode_btn = QPushButton("🔄 MOD DEĞİŞTİR")
        self._mode_btn.setStyleSheet(
            "QPushButton {"
            "  color: #a0cfff; font: 700 9pt 'Segoe UI';"
            "  background: #0f2040; border: 1px solid #2a5080; border-radius: 5px;"
            "  padding: 6px 12px;"
            "}"
            "QPushButton:hover { background: #1a3060; }"
            "QPushButton:pressed { background: #0a1830; }"
        )
        self._mode_btn.clicked.connect(self._toggle_mode)
        mode_layout.addWidget(self._mode_btn)

        root.addWidget(mode_frame)

        # ---- Kayıt Butonu ----
        rec_frame = QFrame()
        rec_frame.setStyleSheet(
            "background: #0d1117; border: 1px solid #1e3a5f; border-radius: 6px;"
        )
        rec_layout = QVBoxLayout(rec_frame)
        rec_layout.setContentsMargins(10, 6, 10, 6)
        rec_layout.setSpacing(4)

        rec_title = QLabel("VERİ KAYDI")
        rec_title.setStyleSheet(
            "color: #4d9fff; font: 700 8pt 'Segoe UI'; border: none;"
        )
        rec_title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        rec_layout.addWidget(rec_title)

        self._rec_status = QLabel("● KAYIT KAPALI")
        self._rec_status.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._rec_status.setStyleSheet(
            "color: #666; font: 400 8pt 'Segoe UI'; border: none;"
        )
        rec_layout.addWidget(self._rec_status)

        self._rec_btn = QPushButton("⏺ KAYDI BAŞLAT")
        self._rec_btn.setStyleSheet(
            "QPushButton {"
            "  color: #a0cfff; font: 700 9pt 'Segoe UI';"
            "  background: #0f2040; border: 1px solid #2a5080; border-radius: 5px;"
            "  padding: 6px 12px;"
            "}"
            "QPushButton:hover { background: #1a3060; }"
            "QPushButton:pressed { background: #0a1830; }"
        )
        self._rec_btn.clicked.connect(self._toggle_recording)
        rec_layout.addWidget(self._rec_btn)

        root.addWidget(rec_frame)

        # Boşluk doldur
        root.addStretch()

        # ---- Durum çubuğu ----
        self._status_lbl = QLabel("Hazır")
        self._status_lbl.setStyleSheet(
            "color: #446688; font: 400 8pt 'Segoe UI';"
        )
        root.addWidget(self._status_lbl)

    # ------------------------------------------------------------------
    # Slot'lar
    # ------------------------------------------------------------------

    def _toggle_mode(self) -> None:
        """Sürüş modunu Manuel ve Otonom arasında değiştirir."""
        if self._current_mode == config.MODE_MANUAL:
            self._current_mode = config.MODE_AUTONOMY
            self._mode_display.setText(config.MODE_AUTONOMY)
            self._mode_display.setStyleSheet(
                "color: #40ff80; font: 700 12pt 'Segoe UI'; "
                "background: #002010; border: none; padding: 2px;"
            )
            logger.info("Sürüş modu → OTONOM")
        else:
            self._current_mode = config.MODE_MANUAL
            self._mode_display.setText(config.MODE_MANUAL)
            self._mode_display.setStyleSheet(
                "color: #ffe040; font: 700 12pt 'Segoe UI'; "
                "background: #1a1400; border: none; padding: 2px;"
            )
            logger.info("Sürüş modu → MANUEL")
        self.mode_changed.emit(self._current_mode)

    def _toggle_recording(self) -> None:
        """Kayıt durumunu başlatır veya durdurur."""
        self._recording = not self._recording
        if self._recording:
            self._rec_btn.setText("⏹ KAYDI DURDUR")
            self._rec_btn.setStyleSheet(
                "QPushButton {"
                "  color: #ffaaaa; font: 700 9pt 'Segoe UI';"
                "  background: #300a0a; border: 1px solid #802020; border-radius: 5px;"
                "  padding: 6px 12px;"
                "}"
                "QPushButton:hover { background: #4a1010; }"
            )
            self._rec_status.setText("● KAYIT AKTİF")
            self._rec_status.setStyleSheet(
                "color: #ff5050; font: 700 8pt 'Segoe UI'; border: none;"
            )
            logger.info("Kayıt başlatıldı.")
        else:
            self._rec_btn.setText("⏺ KAYDI BAŞLAT")
            self._rec_btn.setStyleSheet(
                "QPushButton {"
                "  color: #a0cfff; font: 700 9pt 'Segoe UI';"
                "  background: #0f2040; border: 1px solid #2a5080; border-radius: 5px;"
                "  padding: 6px 12px;"
                "}"
                "QPushButton:hover { background: #1a3060; }"
            )
            self._rec_status.setText("● KAYIT KAPALI")
            self._rec_status.setStyleSheet(
                "color: #666; font: 400 8pt 'Segoe UI'; border: none;"
            )
            logger.info("Kayıt durduruldu.")
        self.recording_toggled.emit(self._recording)

    # ------------------------------------------------------------------
    # Klavye göstergesi güncelleme API'si
    # ------------------------------------------------------------------

    def set_key_state(self, key_char: str, pressed: bool) -> None:
        """
        Belirtilen tuşun görsel durumunu günceller.

        Parameters
        ----------
        key_char : str
            'W', 'A', 'S' veya 'D'.
        pressed : bool
            True ise tuş basılı.
        """
        mapping = {
            "W": self._key_w,
            "A": self._key_a,
            "S": self._key_s,
            "D": self._key_d,
        }
        indicator = mapping.get(key_char.upper())
        if indicator:
            indicator.set_pressed(pressed)

    def set_status(self, text: str) -> None:
        """Alt durum çubuğunu günceller."""
        self._status_lbl.setText(text)
