"""
camera_panel.py
---------------
Tek bir kamera kanalının görüntüleme ve durum gösterimi bileşeni.
"""

import logging

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QColor, QFont, QPainter, QPixmap
from PyQt6.QtWidgets import QLabel, QSizePolicy, QVBoxLayout, QWidget

logger = logging.getLogger(__name__)

# "Sinyal Yok" placeholder'ının rengi
_NO_SIGNAL_COLOR = QColor(25, 25, 35)
_NO_SIGNAL_TEXT_COLOR = QColor(200, 50, 50)


def _make_no_signal_pixmap(width: int, height: int, label: str) -> QPixmap:
    """Kamera bağlı değilken gösterilen siyah placeholder pixmap'ini üretir."""
    pixmap = QPixmap(width, height)
    pixmap.fill(_NO_SIGNAL_COLOR)
    painter = QPainter(pixmap)
    painter.setPen(_NO_SIGNAL_TEXT_COLOR)
    font = QFont("Segoe UI", 14, QFont.Weight.Bold)
    painter.setFont(font)
    painter.drawText(
        pixmap.rect(),
        Qt.AlignmentFlag.AlignCenter,
        f"📷 {label}\nSİNYAL YOK",
    )
    painter.end()
    return pixmap


class CameraPanel(QWidget):
    """
    Bir kamera kanalını gösteren yeniden kullanılabilir panel widget'ı.

    Parameters
    ----------
    camera_label : str
        Kameranın adı (örn: "İleri Sürüş").
    preferred_width : int
        Tercih edilen panel genişliği (piksel).
    preferred_height : int
        Tercih edilen panel yüksekliği (piksel).
    """

    def __init__(
        self,
        camera_label: str,
        preferred_width: int = 640,
        preferred_height: int = 360,
        parent=None,
    ) -> None:
        super().__init__(parent)
        self._label_text: str = camera_label
        self._pref_w: int = preferred_width
        self._pref_h: int = preferred_height
        self._connected: bool = False
        self._setup_ui()

    # ------------------------------------------------------------------
    # Arayüz kurulumu
    # ------------------------------------------------------------------

    def _setup_ui(self) -> None:
        """Widget bileşenlerini oluşturur ve düzeni kurar."""
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(2)

        # Kamera adı başlığı
        self._title_label = QLabel(self._label_text)
        self._title_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._title_label.setStyleSheet(
            "color: #a0cfff; font: 700 10pt 'Segoe UI'; "
            "background: #0d1117; padding: 3px;"
        )
        layout.addWidget(self._title_label)

        # Görüntü gösterme etiketi
        self._image_label = QLabel()
        self._image_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._image_label.setMinimumSize(320, 180)
        self._image_label.setSizePolicy(
            QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding
        )
        self._image_label.setStyleSheet(
            "background: #0d1117; border: 1px solid #1e3a5f;"
        )
        layout.addWidget(self._image_label)

        # Durum çubuğu
        self._status_label = QLabel("● BAĞLANTI YOK")
        self._status_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._status_label.setStyleSheet(
            "color: #c83232; font: 700 8pt 'Segoe UI'; "
            "background: #0a0e14; padding: 2px;"
        )
        layout.addWidget(self._status_label)

        # Başlangıç placeholder'ı
        self._show_no_signal()

    # ------------------------------------------------------------------
    # Genel API - sinyal slot'ları
    # ------------------------------------------------------------------

    def update_frame(self, pixmap: QPixmap) -> None:
        """
        Yeni bir kare pixmap'ini görüntüler.

        Parameters
        ----------
        pixmap : QPixmap
            Gösterilecek yeni kare.
        """
        scaled = pixmap.scaled(
            self._image_label.size(),
            Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation,
        )
        self._image_label.setPixmap(scaled)

    def update_connection_status(self, connected: bool) -> None:
        """
        Bağlantı durumu değiştiğinde durum çubuğunu günceller.

        Parameters
        ----------
        connected : bool
            True ise bağlı, False ise bağlantı yok.
        """
        self._connected = connected
        if connected:
            self._status_label.setText("● CANLI")
            self._status_label.setStyleSheet(
                "color: #32c832; font: 700 8pt 'Segoe UI'; "
                "background: #0a0e14; padding: 2px;"
            )
        else:
            self._status_label.setText("● BAĞLANTI YOK")
            self._status_label.setStyleSheet(
                "color: #c83232; font: 700 8pt 'Segoe UI'; "
                "background: #0a0e14; padding: 2px;"
            )
            self._show_no_signal()

    # ------------------------------------------------------------------
    # Dahili yardımcılar
    # ------------------------------------------------------------------

    def _show_no_signal(self) -> None:
        """Placeholder 'sinyal yok' görüntüsünü gösterir."""
        pm = _make_no_signal_pixmap(
            self._pref_w, self._pref_h, self._label_text
        )
        self._image_label.setPixmap(pm)
