"""
map_panel.py
------------
2B Harita ve LiDAR Nokta Bulutu Gösterge Paneli.
pyqtgraph kullanarak donanım hızlandırmalı çizim yapar.
"""

import logging
from typing import List

import numpy as np
import pyqtgraph as pg
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QTransform
from PyQt6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from src import config

logger = logging.getLogger(__name__)

# pyqtgraph global karanlık tema
pg.setConfigOption("background", "#0d1117")
pg.setConfigOption("foreground", "#a0cfff")
pg.setConfigOption("antialias", True)


class MapPanel(QWidget):
    """
    Araç konumunu ve LiDAR nokta bulutunu 2B düzlemde gerçek zamanlı
    olarak gösteren widget.

    Kullanılan pyqtgraph bileşenleri:
    - PlotWidget          : Ana çizim tuvali
    - ScatterPlotItem     : LiDAR noktaları
    - ArrowItem           : Araç yönelim göstergesi
    - PlotDataItem        : Araç iz çizgisi
    """

    # İz tamponu maksimum uzunluğu
    _TRAIL_MAX: int = 500

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setSizePolicy(
            QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding
        )
        self._trail_x: list = []
        self._trail_y: list = []
        self._setup_ui()

    # ------------------------------------------------------------------
    # Arayüz kurulumu
    # ------------------------------------------------------------------

    def _setup_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        # Başlık çubuğu
        title_bar = QWidget()
        title_bar.setStyleSheet("background: #0d1117;")
        title_layout = QHBoxLayout(title_bar)
        title_layout.setContentsMargins(8, 4, 8, 4)

        title_lbl = QLabel("🗺  2B HARİTA  |  LiDAR NOKTA BULUTU")
        title_lbl.setStyleSheet(
            "color: #a0cfff; font: 700 10pt 'Segoe UI';"
        )
        title_layout.addWidget(title_lbl)
        title_layout.addStretch()

        self._coord_lbl = QLabel("X: 0.00 m  |  Y: 0.00 m  |  Yaw: 0.0°")
        self._coord_lbl.setStyleSheet(
            "color: #6699cc; font: 400 9pt 'Consolas';"
        )
        title_layout.addWidget(self._coord_lbl)

        layout.addWidget(title_bar)

        # pyqtgraph plot widget
        self._plot_widget = pg.PlotWidget()
        self._plot_widget.setAspectLocked(True)
        self._plot_widget.showGrid(x=True, y=True, alpha=0.15)
        self._plot_widget.setRange(
            xRange=[-config.MAP_VIEW_RANGE, config.MAP_VIEW_RANGE],
            yRange=[-config.MAP_VIEW_RANGE, config.MAP_VIEW_RANGE],
        )

        # Eksen etiketleri
        self._plot_widget.setLabel("bottom", "X (m)", color="#6699cc")
        self._plot_widget.setLabel("left",   "Y (m)", color="#6699cc")

        layout.addWidget(self._plot_widget)

        # --- LiDAR scatter plot ---
        self._lidar_scatter = pg.ScatterPlotItem(
            size=3,
            pen=pg.mkPen(None),
            brush=pg.mkBrush(80, 200, 255, 160),
        )
        self._plot_widget.addItem(self._lidar_scatter)

        # --- Araç iz çizgisi ---
        self._trail_curve = self._plot_widget.plot(
            pen=pg.mkPen(color=(100, 200, 100, 120), width=1.5)
        )

        # --- Araç konumu (belirgin nokta) ---
        self._vehicle_dot = pg.ScatterPlotItem(
            size=14,
            pen=pg.mkPen("#ff6040", width=2),
            brush=pg.mkBrush(255, 96, 64, 200),
        )
        self._plot_widget.addItem(self._vehicle_dot)

        # --- Yönelim oku ---
        self._arrow = pg.ArrowItem(
            angle=90,
            tipAngle=40,
            baseAngle=20,
            headLen=20,
            tailLen=10,
            tailWidth=4,
            pen=pg.mkPen("#ffe040", width=2),
            brush=pg.mkBrush("#ffe040"),
        )
        self._plot_widget.addItem(self._arrow)

        # Başlangıç konumu
        self._vehicle_dot.setData([0], [0])
        self._arrow.setPos(0, 0)

    # ------------------------------------------------------------------
    # Genel API - veri güncelleme
    # ------------------------------------------------------------------

    def update_map(
        self,
        pos_x: float,
        pos_y: float,
        yaw_deg: float,
        lidar_points: List[List[float]],
    ) -> None:
        """
        Harita görünümünü araç konumu ve LiDAR noktalarıyla günceller.
        Bu fonksiyon GUI thread'inden çağrılmalıdır.

        Parameters
        ----------
        pos_x : float
            Araç X konumu (metre).
        pos_y : float
            Araç Y konumu (metre).
        yaw_deg : float
            Araç yönelimi (derece, 0=Kuzey/+Y).
        lidar_points : List[List[float]]
            [[x0, y0], [x1, y1], ...] formatında LiDAR noktaları.
        """
        # Koordinat bilgisini güncelle
        self._coord_lbl.setText(
            f"X: {pos_x:.2f} m  |  Y: {pos_y:.2f} m  |  Yaw: {yaw_deg:.1f}°"
        )

        # Araç konumu
        self._vehicle_dot.setData([pos_x], [pos_y])

        # Yönelim oku - pyqtgraph angle: 0=sağ, 90=yukarı, saat yönü pozitif
        self._arrow.setPos(pos_x, pos_y)
        self._arrow.setStyle(angle=-(yaw_deg - 90))

        # İz tamponu
        self._trail_x.append(pos_x)
        self._trail_y.append(pos_y)
        if len(self._trail_x) > self._TRAIL_MAX:
            self._trail_x = self._trail_x[-self._TRAIL_MAX:]
            self._trail_y = self._trail_y[-self._TRAIL_MAX:]
        self._trail_curve.setData(self._trail_x, self._trail_y)

        # LiDAR noktaları - global koordinat sistemine çevir
        if lidar_points:
            pts = np.array(lidar_points, dtype=np.float32)
            # Noktalar araç çerçevesindeyse global'e döndür
            if pts.shape[1] >= 2:
                # Sınırla: maksimum nokta sayısı
                pts = pts[: config.LIDAR_MAX_POINTS]
                yaw_rad = np.deg2rad(yaw_deg)
                cos_y, sin_y = np.cos(yaw_rad), np.sin(yaw_rad)
                # 2B döndürme matrisi uygula
                global_x = pos_x + pts[:, 0] * cos_y - pts[:, 1] * sin_y
                global_y = pos_y + pts[:, 0] * sin_y + pts[:, 1] * cos_y
                self._lidar_scatter.setData(x=global_x, y=global_y)
        else:
            self._lidar_scatter.setData([], [])

        # Görünümü araç konumuna merkezle (isteğe bağlı: panoya kilitli mod)
        self._plot_widget.setRange(
            xRange=[pos_x - config.MAP_VIEW_RANGE, pos_x + config.MAP_VIEW_RANGE],
            yRange=[pos_y - config.MAP_VIEW_RANGE, pos_y + config.MAP_VIEW_RANGE],
            padding=0,
        )

    def clear_trail(self) -> None:
        """Araç izini temizler."""
        self._trail_x.clear()
        self._trail_y.clear()
        self._trail_curve.setData([], [])
