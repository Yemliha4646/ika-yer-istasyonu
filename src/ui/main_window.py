"""
main_window.py
--------------
İKA Yer İstasyonu - Ana Pencere (QMainWindow).
Tüm worker'ları, panelleri ve kullanıcı etkileşimlerini koordine eder.
"""

import logging
import time
from typing import Optional

import msgpack
from PyQt6.QtCore import Qt, QTimer
from PyQt6.QtGui import QCloseEvent, QFont, QKeyEvent
from PyQt6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QSplitter,
    QStatusBar,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from src import config
from src.workers.camera_worker import CameraWorker
from src.workers.telemetry_worker import TelemetryWorker
from src.workers.heartbeat_worker import HeartbeatWorker
from src.utils.udp_sender import UDPSender
from src.utils.data_recorder import DataRecordingSession
from src.ui.camera_panel import CameraPanel
from src.ui.telemetry_panel import TelemetryPanel
from src.ui.map_panel import MapPanel
from src.ui.control_panel import ControlPanel

logger = logging.getLogger(__name__)

# Durum çubuğu güncelleme aralığı (ms)
_STATUS_BAR_UPDATE_MS: int = 1000


class MainWindow(QMainWindow):
    """
    İKA Yer İstasyonu ana penceresi.

    Sorumluluklar:
    - Tüm QThread worker'larını başlatır ve durdurur.
    - Sinyal/slot bağlantılarını kurar.
    - Klavye girdilerini yakalayıp UDP komutuna dönüştürür.
    - Kayıt oturumunu yönetir.
    """

    def __init__(self) -> None:
        super().__init__()
        self._setup_window_properties()

        # Aktif klavye tuşlarını takip eden küme
        self._pressed_keys: set = set()

        # UDP komut gönderici (araç komut portuna)
        self._cmd_sender: UDPSender = UDPSender(
            config.VEHICLE_IP, config.VEHICLE_CMD_PORT
        )

        # Veri kayıt oturumu
        self._recording_session: DataRecordingSession = DataRecordingSession()

        # Kamera ve telemetri worker'ları
        self._camera_workers: dict[str, CameraWorker] = {}
        self._telemetry_worker: Optional[TelemetryWorker] = None

        # Heartbeat
        self._heartbeat: HeartbeatWorker = HeartbeatWorker(self)

        # Durum çubuğu güncelleme zamanlayıcısı
        self._status_timer: QTimer = QTimer(self)
        self._status_timer.setInterval(_STATUS_BAR_UPDATE_MS)
        self._status_timer.timeout.connect(self._refresh_status_bar)

        # Klavye komut gönderme zamanlayıcısı (sürekli basılı tuşlar için)
        self._key_cmd_timer: QTimer = QTimer(self)
        self._key_cmd_timer.setInterval(50)  # 20 Hz komut gönderimi
        self._key_cmd_timer.timeout.connect(self._send_drive_command)

        self._build_ui()
        self._connect_workers()
        self._start_workers()

    # ------------------------------------------------------------------
    # Pencere özellikleri
    # ------------------------------------------------------------------

    def _setup_window_properties(self) -> None:
        """Temel pencere niteliklerini ayarlar."""
        self.setWindowTitle("İKA Yer İstasyonu v1.0  |  Bağlantı Bekleniyor...")
        self.setMinimumSize(1280, 800)
        self.resize(1600, 950)
        self.setStyleSheet(
            """
            QMainWindow { background: #060a10; }
            QTabWidget::pane {
                border: 1px solid #1e3a5f;
                background: #0a0e14;
                border-radius: 4px;
            }
            QTabBar::tab {
                background: #0d1117;
                color: #6699cc;
                font: 700 9pt 'Segoe UI';
                padding: 6px 18px;
                border: 1px solid #1e3a5f;
                border-bottom: none;
                border-top-left-radius: 4px;
                border-top-right-radius: 4px;
                margin-right: 2px;
            }
            QTabBar::tab:selected {
                background: #142438;
                color: #a0cfff;
            }
            QTabBar::tab:hover { background: #0f1e30; }
            QSplitter::handle { background: #1e3a5f; width: 2px; }
            QStatusBar { background: #060a10; color: #446688; font: 9pt 'Segoe UI'; }
            """
        )

    # ------------------------------------------------------------------
    # Arayüz inşası
    # ------------------------------------------------------------------

    def _build_ui(self) -> None:
        """Tüm UI bileşenlerini oluşturur ve düzene yerleştirir."""

        # Merkez widget
        central = QWidget()
        self.setCentralWidget(central)
        root_layout = QVBoxLayout(central)
        root_layout.setContentsMargins(6, 6, 6, 4)
        root_layout.setSpacing(4)

        # ---- Üst başlık ----
        self._build_header(root_layout)

        # ---- Ana içerik alanı ----
        content_splitter = QSplitter(Qt.Orientation.Horizontal)

        # Sol: Telemetri paneli
        self._telemetry_panel = TelemetryPanel()
        self._telemetry_panel.setMaximumWidth(250)
        content_splitter.addWidget(self._telemetry_panel)

        # Orta: Tab widget (Kamera / Harita)
        self._tabs = QTabWidget()
        self._build_camera_tab()
        self._build_map_tab()
        content_splitter.addWidget(self._tabs)

        content_splitter.setStretchFactor(0, 0)
        content_splitter.setStretchFactor(1, 1)
        content_splitter.setSizes([240, 1200])

        root_layout.addWidget(content_splitter, stretch=1)

        # ---- Alt kontrol paneli ----
        self._control_panel = ControlPanel()
        self._control_panel.mode_changed.connect(self._on_mode_changed)
        self._control_panel.recording_toggled.connect(self._on_recording_toggled)
        root_layout.addWidget(self._control_panel)

        # ---- Durum çubuğu ----
        self._status_bar_lbl = QLabel("● Başlatılıyor...")
        self._status_bar_lbl.setStyleSheet("color: #446688; padding: 2px 8px;")
        self.statusBar().addWidget(self._status_bar_lbl)

    def _build_header(self, layout: QVBoxLayout) -> None:
        """Üst başlık çubuğunu oluşturur."""
        header = QWidget()
        header.setFixedHeight(46)
        header.setStyleSheet(
            "background: qlineargradient("
            "x1:0, y1:0, x2:1, y2:0, "
            "stop:0 #060a10, stop:0.4 #0d1a2a, stop:1 #060a10"
            ");"
        )
        h_layout = QHBoxLayout(header)
        h_layout.setContentsMargins(12, 0, 12, 0)

        # Logo/başlık
        title = QLabel("⚙ İKA YER İSTASYONU")
        title.setStyleSheet(
            "color: #a0cfff; font: 700 14pt 'Segoe UI'; letter-spacing: 2px;"
        )
        h_layout.addWidget(title)
        h_layout.addStretch()

        # Araç IP bilgisi
        ip_lbl = QLabel(
            f"ARAÇ: {config.VEHICLE_IP}:{config.VEHICLE_CMD_PORT}  |  "
            f"TELEMETRİ: :{config.TELEMETRY_LISTEN_PORT}  |  "
            f"HB: {config.HEARTBEAT_INTERVAL_MS} ms"
        )
        ip_lbl.setStyleSheet("color: #3a6090; font: 400 9pt 'Consolas';")
        h_layout.addWidget(ip_lbl)

        layout.addWidget(header)

    def _build_camera_tab(self) -> None:
        """Kamera sekmesini oluşturur: 3 kamera paneli."""
        cam_tab = QWidget()
        cam_layout = QHBoxLayout(cam_tab)
        cam_layout.setContentsMargins(4, 4, 4, 4)
        cam_layout.setSpacing(4)

        # İleri sürüş kamerası - büyük (4/6)
        self._cam_forward = CameraPanel("İLERİ SÜRÜŞ", 854, 480)
        cam_layout.addWidget(self._cam_forward, stretch=2)

        # Sağ sütun: Geri sürüş + Nişan
        right_col = QVBoxLayout()
        right_col.setSpacing(4)
        self._cam_reverse = CameraPanel("GERİ SÜRÜŞ", 427, 240)
        self._cam_aim = CameraPanel("NİŞAN", 427, 240)
        right_col.addWidget(self._cam_reverse)
        right_col.addWidget(self._cam_aim)

        right_widget = QWidget()
        right_widget.setLayout(right_col)
        cam_layout.addWidget(right_widget, stretch=1)

        self._tabs.addTab(cam_tab, "📷 KAMERA")

    def _build_map_tab(self) -> None:
        """Harita sekmesini oluşturur."""
        self._map_panel = MapPanel()
        self._tabs.addTab(self._map_panel, "🗺 HARİTA & LiDAR")

    # ------------------------------------------------------------------
    # Worker oluşturma ve bağlantı
    # ------------------------------------------------------------------

    def _connect_workers(self) -> None:
        """
        Tüm worker sinyal-slot bağlantılarını kurar.
        Worker'lar henüz başlatılmamış olabilir; sadece bağlantılar kurulur.
        """

        # --- İleri kamera ---
        fwd = CameraWorker(
            camera_label="İleri Sürüş",
            udp_port=config.CAMERA_FORWARD_PORT,
            camera_key="forward",
        )
        fwd.frame_ready.connect(self._cam_forward.update_frame)
        fwd.connection_status.connect(
            lambda ok, lbl: self._cam_forward.update_connection_status(ok)
        )
        self._camera_workers["forward"] = fwd

        # --- Geri kamera ---
        rev = CameraWorker(
            camera_label="Geri Sürüş",
            udp_port=config.CAMERA_REVERSE_PORT,
            camera_key="reverse",
        )
        rev.frame_ready.connect(self._cam_reverse.update_frame)
        rev.connection_status.connect(
            lambda ok, lbl: self._cam_reverse.update_connection_status(ok)
        )
        self._camera_workers["reverse"] = rev

        # --- Nişan kamerası ---
        aim = CameraWorker(
            camera_label="Nişan",
            udp_port=config.CAMERA_AIM_PORT,
            camera_key="aim",
        )
        aim.frame_ready.connect(self._cam_aim.update_frame)
        aim.connection_status.connect(
            lambda ok, lbl: self._cam_aim.update_connection_status(ok)
        )
        self._camera_workers["aim"] = aim

        # --- Telemetri ---
        self._telemetry_worker = TelemetryWorker()
        self._telemetry_worker.telemetry_received.connect(self._on_telemetry)
        self._telemetry_worker.connection_status.connect(
            self._telemetry_panel.update_connection_status
        )

    def _start_workers(self) -> None:
        """Tüm arka plan iş parçacıklarını başlatır."""

        # Kamera kayıt callback'lerini bağla
        for key, worker in self._camera_workers.items():
            worker.set_record_callback(self._recording_session.write_frame)
            worker.start()

        # Telemetri kayıt callback'ini bağla
        self._telemetry_worker.set_record_callback(
            self._recording_session.write_telemetry
        )
        self._telemetry_worker.start()

        # Heartbeat'i başlat
        self._heartbeat.start()

        # Durum çubuğunu güncelleme zamanlayıcısı
        self._status_timer.start()
        self._key_cmd_timer.start()

        logger.info("Tüm worker'lar başlatıldı.")

    # ------------------------------------------------------------------
    # Telemetri veri işleme slot'u
    # ------------------------------------------------------------------

    def _on_telemetry(self, data: dict) -> None:
        """
        Telemetri verisi geldiğinde çağrılır.
        Telemetri panelini ve harita panelini günceller.

        Parameters
        ----------
        data : dict
            TelemetryWorker'dan gelen tam telemetri sözlüğü.
        """
        # Telemetri panelini güncelle
        self._telemetry_panel.update_telemetry(data)

        # Harita panelini güncelle
        self._map_panel.update_map(
            pos_x=data.get("pos_x", 0.0),
            pos_y=data.get("pos_y", 0.0),
            yaw_deg=data.get("yaw", 0.0),
            lidar_points=data.get("lidar_points", []),
        )

        # Pencere başlığında araç hızı göster
        speed = data.get("speed", 0.0)
        mode  = data.get("drive_mode", config.MODE_MANUAL)
        self.setWindowTitle(
            f"İKA Yer İstasyonu  |  Hız: {speed:.2f} m/s  |  Mod: {mode}"
        )

    # ------------------------------------------------------------------
    # Klavye yakalama (override)
    # ------------------------------------------------------------------

    def keyPressEvent(self, event: QKeyEvent) -> None:
        """W/A/S/D tuş basımlarını yakalar."""
        if event.isAutoRepeat():
            return  # Otomatik tekrarı filtrele

        key = event.key()
        char = self._key_to_char(key)
        if char:
            self._pressed_keys.add(char)
            self._control_panel.set_key_state(char, True)
            logger.debug("Tuş basıldı: %s", char)
        else:
            super().keyPressEvent(event)

    def keyReleaseEvent(self, event: QKeyEvent) -> None:
        """W/A/S/D tuş bırakmalarını yakalar."""
        if event.isAutoRepeat():
            return

        key = event.key()
        char = self._key_to_char(key)
        if char:
            self._pressed_keys.discard(char)
            self._control_panel.set_key_state(char, False)
            # Tüm tuşlar serbest bırakıldığında dur komutu gönder
            if not self._pressed_keys:
                self._send_stop_command()
        else:
            super().keyReleaseEvent(event)

    @staticmethod
    def _key_to_char(qt_key: int) -> Optional[str]:
        """Qt tuş kodunu W/A/S/D karakterine dönüştürür."""
        mapping = {
            Qt.Key.Key_W: "W",
            Qt.Key.Key_A: "A",
            Qt.Key.Key_S: "S",
            Qt.Key.Key_D: "D",
        }
        return mapping.get(qt_key)

    # ------------------------------------------------------------------
    # Sürüş komutları
    # ------------------------------------------------------------------

    def _send_drive_command(self) -> None:
        """
        Aktif klavye tuşlarına göre sürüş komutu oluşturur ve gönderir.
        QTimer tarafından periyodik olarak çağrılır (20 Hz).
        """
        if not self._pressed_keys:
            return  # Basılı tuş yoksa komut gönderme

        # Komut belirle: İleri/Geri baskın, Sol/Sağ ek yön
        linear:  int = 0
        angular: int = 0

        if "W" in self._pressed_keys:
            linear = config.DRIVE_SPEED
        elif "S" in self._pressed_keys:
            linear = -config.DRIVE_SPEED

        if "A" in self._pressed_keys:
            angular = -config.TURN_SPEED
        elif "D" in self._pressed_keys:
            angular = config.TURN_SPEED

        payload: dict = {
            "type":    "CMD_DRIVE",
            "linear":  linear,
            "angular": angular,
            "ts":      int(time.time() * 1000),
        }
        sent = self._cmd_sender.send_dict(payload)
        if not sent:
            logger.debug("Sürüş komutu gönderilemedi.")

    def _send_stop_command(self) -> None:
        """Dur komutunu araç portuna gönderir."""
        payload: dict = {
            "type":    "CMD_DRIVE",
            "linear":  config.DRIVE_STOP,
            "angular": config.DRIVE_STOP,
            "ts":      int(time.time() * 1000),
        }
        self._cmd_sender.send_dict(payload)
        logger.debug("DUR komutu gönderildi.")

    def _on_mode_changed(self, mode: str) -> None:
        """
        Sürüş modu değiştiğinde mod komutunu araca gönderir.

        Parameters
        ----------
        mode : str
            config.MODE_MANUAL veya config.MODE_AUTONOMY.
        """
        payload: dict = {
            "type": "CMD_MODE",
            "mode": mode,
            "ts":   int(time.time() * 1000),
        }
        sent = self._cmd_sender.send_dict(payload)
        logger.info("Mod komutu gönderildi: %s (başarı=%s)", mode, sent)

    # ------------------------------------------------------------------
    # Kayıt yönetimi
    # ------------------------------------------------------------------

    def _on_recording_toggled(self, active: bool) -> None:
        """
        Kayıt başlat/durdur sinyalini işler.

        Parameters
        ----------
        active : bool
            True ise kayıt başlatılacak, False ise durdurulacak.
        """
        if active:
            ok = self._recording_session.start_session()
            if ok:
                self._control_panel.set_status(
                    f"Kayıt → {self._recording_session.session_dir}"
                )
                logger.info(
                    "Kayıt oturumu başladı: %s",
                    self._recording_session.session_dir,
                )
            else:
                self._control_panel.set_status("⚠ Kayıt başlatılamadı!")
                logger.error("Kayıt oturumu başlatılamadı.")
        else:
            self._recording_session.stop_session()
            self._control_panel.set_status("Kayıt tamamlandı.")
            logger.info("Kayıt oturumu durduruldu.")

    # ------------------------------------------------------------------
    # Durum çubuğu
    # ------------------------------------------------------------------

    def _refresh_status_bar(self) -> None:
        """Durum çubuğunu periyodik olarak günceller."""
        rec_info = (
            " | ⏺ KAYIT AKTİF"
            if self._recording_session.is_running
            else ""
        )
        self._status_bar_lbl.setText(
            f"Araç: {config.VEHICLE_IP}  |  "
            f"HB: {config.HEARTBEAT_INTERVAL_MS} ms  |  "
            f"Kameralar: {len(self._camera_workers)}{rec_info}"
        )

    # ------------------------------------------------------------------
    # Pencere kapatma
    # ------------------------------------------------------------------

    def closeEvent(self, event: QCloseEvent) -> None:
        """Pencere kapatılırken tüm kaynakları temizler."""
        logger.info("Uygulama kapatılıyor, kaynaklar temizleniyor...")

        # Heartbeat'i durdur
        self._heartbeat.stop()

        # Zamanlayıcıları durdur
        self._status_timer.stop()
        self._key_cmd_timer.stop()

        # Kaydı durdur
        if self._recording_session.is_running:
            self._recording_session.stop_session()

        # Kamera worker'larını durdur
        for worker in self._camera_workers.values():
            worker.stop()

        # Telemetri worker'ını durdur
        if self._telemetry_worker:
            self._telemetry_worker.stop()

        # UDP göndericiyi kapat
        self._cmd_sender.close()

        logger.info("Tüm kaynaklar temizlendi.")
        event.accept()
