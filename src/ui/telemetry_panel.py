"""
telemetry_panel.py
------------------
Telemetri gösterge paneli.
Araçtan gelen anlık verileri LCD ve etiket widget'larına basar.
"""

import logging

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QFrame,
    QGridLayout,
    QLabel,
    QLCDNumber,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from src import config

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Yardımcı bileşenler
# ---------------------------------------------------------------------------

def _section_label(text: str) -> QLabel:
    """Bölüm başlığı etiketi fabrikası."""
    lbl = QLabel(text)
    lbl.setStyleSheet(
        "color: #4d9fff; font: 700 9pt 'Segoe UI'; "
        "border-bottom: 1px solid #1e3a5f; padding: 4px 0;"
    )
    lbl.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
    return lbl


def _value_label(default: str = "—") -> QLabel:
    """Değer gösterme etiketi fabrikası."""
    lbl = QLabel(default)
    lbl.setStyleSheet(
        "color: #e0e8ff; font: 400 10pt 'Consolas'; "
        "background: #0d1117; padding: 2px 6px; border-radius: 3px;"
    )
    lbl.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
    return lbl


def _key_label(text: str) -> QLabel:
    """Parametre adı etiketi fabrikası."""
    lbl = QLabel(text)
    lbl.setStyleSheet("color: #8899bb; font: 400 9pt 'Segoe UI'; padding: 2px 4px;")
    lbl.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
    return lbl


class BatteryBar(QFrame):
    """
    Basit yatay batarya doluluk göstergesi.
    Gerçek gerilim değerinden doluluk yüzdesini renk koduyla gösterir.
    """

    MIN_VOLTAGE: float = 10.0   # Boş kabul edildiği gerilim
    MAX_VOLTAGE: float = 16.8   # Tam kabul edildiği gerilim

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setFixedHeight(18)
        self.setMinimumWidth(80)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self._percent: float = 0.0
        self._update_style()

    def set_voltage(self, voltage: float) -> None:
        """Gerilim değerinden yüzde hesaplar ve görünümü günceller."""
        span = self.MAX_VOLTAGE - self.MIN_VOLTAGE
        if span <= 0:
            self._percent = 0.0
        else:
            self._percent = max(
                0.0, min(100.0, (voltage - self.MIN_VOLTAGE) / span * 100.0)
            )
        self._update_style()

    def _update_style(self) -> None:
        p = self._percent
        if p > 60:
            bar_color = "#32c832"
        elif p > 30:
            bar_color = "#f0a000"
        else:
            bar_color = "#c83232"

        self.setStyleSheet(
            f"background: qlineargradient("
            f"x1:0, y1:0, x2:1, y2:0, "
            f"stop:0 {bar_color}, stop:{p / 100:.3f} {bar_color}, "
            f"stop:{min(p / 100 + 0.001, 1.0):.3f} #1a2030, stop:1 #1a2030"
            f"); border: 1px solid #2a4060; border-radius: 3px;"
        )
        self.setToolTip(f"Batarya: %{p:.0f}")


# ---------------------------------------------------------------------------
# Ana panel
# ---------------------------------------------------------------------------

class TelemetryPanel(QWidget):
    """
    Tüm telemetri verilerini tek bir dikey panelde gösteren widget.
    Araç hızı, batarya, IMU, sürüş modu ve LiDAR durumunu kapsar.
    """

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setMinimumWidth(220)
        self.setSizePolicy(
            QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Expanding
        )
        self._setup_ui()

    # ------------------------------------------------------------------
    # Arayüz kurulumu
    # ------------------------------------------------------------------

    def _setup_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(8, 8, 8, 8)
        root.setSpacing(6)

        self.setStyleSheet("background: #0a0e14;")

        # Başlık
        title = QLabel("📡 TELEMETRİ")
        title.setStyleSheet(
            "color: #a0cfff; font: 700 11pt 'Segoe UI'; "
            "background: #0d1117; padding: 6px; border-radius: 4px;"
        )
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        root.addWidget(title)

        # ---- Sürüş ----
        root.addWidget(_section_label("SÜRÜŞ"))
        grid_drive = QGridLayout()
        grid_drive.setHorizontalSpacing(8)
        grid_drive.setVerticalSpacing(4)

        grid_drive.addWidget(_key_label("Hız"), 0, 0)
        self._lbl_speed = _value_label("0.0 m/s")
        grid_drive.addWidget(self._lbl_speed, 0, 1)

        grid_drive.addWidget(_key_label("Sürüş Modu"), 1, 0)
        self._lbl_mode = _value_label(config.MODE_MANUAL)
        self._lbl_mode.setStyleSheet(
            "color: #ffe040; font: 700 10pt 'Consolas'; "
            "background: #1a1a00; padding: 2px 6px; border-radius: 3px;"
        )
        grid_drive.addWidget(self._lbl_mode, 1, 1)

        root.addLayout(grid_drive)

        # ---- Batarya ----
        root.addWidget(_section_label("BATARYA"))
        grid_bat = QGridLayout()
        grid_bat.setHorizontalSpacing(8)
        grid_bat.setVerticalSpacing(4)

        grid_bat.addWidget(_key_label("Gerilim"), 0, 0)
        self._lbl_voltage = _value_label("— V")
        grid_bat.addWidget(self._lbl_voltage, 0, 1)

        grid_bat.addWidget(_key_label("Doluluk"), 1, 0)
        self._battery_bar = BatteryBar()
        grid_bat.addWidget(self._battery_bar, 1, 1)

        root.addLayout(grid_bat)

        # ---- IMU ----
        root.addWidget(_section_label("IMU"))
        grid_imu = QGridLayout()
        grid_imu.setHorizontalSpacing(8)
        grid_imu.setVerticalSpacing(4)

        grid_imu.addWidget(_key_label("Pitch"), 0, 0)
        self._lbl_pitch = _value_label("0.0°")
        grid_imu.addWidget(self._lbl_pitch, 0, 1)

        grid_imu.addWidget(_key_label("Roll"), 1, 0)
        self._lbl_roll = _value_label("0.0°")
        grid_imu.addWidget(self._lbl_roll, 1, 1)

        grid_imu.addWidget(_key_label("Yaw"), 2, 0)
        self._lbl_yaw = _value_label("0.0°")
        grid_imu.addWidget(self._lbl_yaw, 2, 1)

        root.addLayout(grid_imu)

        # ---- Konum ----
        root.addWidget(_section_label("KONUM"))
        grid_pos = QGridLayout()
        grid_pos.setHorizontalSpacing(8)
        grid_pos.setVerticalSpacing(4)

        grid_pos.addWidget(_key_label("X"), 0, 0)
        self._lbl_pos_x = _value_label("0.00 m")
        grid_pos.addWidget(self._lbl_pos_x, 0, 1)

        grid_pos.addWidget(_key_label("Y"), 1, 0)
        self._lbl_pos_y = _value_label("0.00 m")
        grid_pos.addWidget(self._lbl_pos_y, 1, 1)

        root.addLayout(grid_pos)

        # ---- Sistem ----
        root.addWidget(_section_label("SİSTEM"))
        grid_sys = QGridLayout()
        grid_sys.setHorizontalSpacing(8)
        grid_sys.setVerticalSpacing(4)

        grid_sys.addWidget(_key_label("LiDAR"), 0, 0)
        self._lbl_lidar = _value_label("BAĞLI DEĞİL")
        grid_sys.addWidget(self._lbl_lidar, 0, 1)

        root.addLayout(grid_sys)

        root.addStretch()

        # Bağlantı durum çubuğu (en altta)
        self._conn_bar = QLabel("◉ ARAÇ BAĞLANTISI YOK")
        self._conn_bar.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._conn_bar.setStyleSheet(
            "color: #c83232; font: 700 8pt 'Segoe UI'; "
            "background: #150a0a; padding: 4px; border-radius: 3px;"
        )
        root.addWidget(self._conn_bar)

    # ------------------------------------------------------------------
    # Genel API - sinyal slot'ları
    # ------------------------------------------------------------------

    def update_telemetry(self, data: dict) -> None:
        """
        Telemetri sözlüğünü alarak tüm göstergeleri günceller.

        Parameters
        ----------
        data : dict
            TelemetryWorker'dan gelen çözümlenmiş sözlük.
        """
        # Hız
        speed = data.get("speed", 0.0)
        self._lbl_speed.setText(f"{speed:.2f} m/s")

        # Batarya
        voltage = data.get("battery_voltage", 0.0)
        self._lbl_voltage.setText(f"{voltage:.2f} V")
        self._battery_bar.set_voltage(voltage)

        # IMU
        self._lbl_pitch.setText(f"{data.get('pitch', 0.0):.1f}°")
        self._lbl_roll.setText(f"{data.get('roll', 0.0):.1f}°")
        self._lbl_yaw.setText(f"{data.get('yaw', 0.0):.1f}°")

        # Konum
        self._lbl_pos_x.setText(f"{data.get('pos_x', 0.0):.2f} m")
        self._lbl_pos_y.setText(f"{data.get('pos_y', 0.0):.2f} m")

        # Sürüş modu
        mode = data.get("drive_mode", config.MODE_MANUAL)
        self._lbl_mode.setText(mode)
        if mode == config.MODE_AUTONOMY:
            self._lbl_mode.setStyleSheet(
                "color: #40ff80; font: 700 10pt 'Consolas'; "
                "background: #003320; padding: 2px 6px; border-radius: 3px;"
            )
        else:
            self._lbl_mode.setStyleSheet(
                "color: #ffe040; font: 700 10pt 'Consolas'; "
                "background: #1a1a00; padding: 2px 6px; border-radius: 3px;"
            )

        # LiDAR
        lidar_ok = data.get("lidar_connected", False)
        if lidar_ok:
            self._lbl_lidar.setText("BAĞLI ✓")
            self._lbl_lidar.setStyleSheet(
                "color: #32c832; font: 400 10pt 'Consolas'; "
                "background: #0d1117; padding: 2px 6px; border-radius: 3px;"
            )
        else:
            self._lbl_lidar.setText("BAĞLI DEĞİL ✗")
            self._lbl_lidar.setStyleSheet(
                "color: #c83232; font: 400 10pt 'Consolas'; "
                "background: #0d1117; padding: 2px 6px; border-radius: 3px;"
            )

    def update_connection_status(self, connected: bool) -> None:
        """
        Araç telemetri bağlantı durumunu günceller.

        Parameters
        ----------
        connected : bool
            True ise araçla bağlantı aktif.
        """
        if connected:
            self._conn_bar.setText("◉ ARAÇ BAĞLANDI")
            self._conn_bar.setStyleSheet(
                "color: #32c832; font: 700 8pt 'Segoe UI'; "
                "background: #0a150a; padding: 4px; border-radius: 3px;"
            )
        else:
            self._conn_bar.setText("◉ ARAÇ BAĞLANTISI YOK")
            self._conn_bar.setStyleSheet(
                "color: #c83232; font: 700 8pt 'Segoe UI'; "
                "background: #150a0a; padding: 4px; border-radius: 3px;"
            )
