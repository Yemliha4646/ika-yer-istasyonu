"""
telemetry_worker.py
-------------------
Telemetri dinleme işçisi (QThread).
UDP soketinden gelen msgpack paketlerini çözer ve arayüze sinyal gönderir.
"""

import logging
import socket
import time
from typing import Optional

import msgpack
from PyQt6.QtCore import QThread, pyqtSignal

from src import config

logger = logging.getLogger(__name__)

# Beklenen telemetri paketi anahtarları ve varsayılan değerleri
DEFAULT_TELEMETRY: dict = {
    "speed":           0.0,     # m/s
    "battery_voltage": 0.0,     # Volt
    "pitch":           0.0,     # derece
    "roll":            0.0,     # derece
    "yaw":             0.0,     # derece
    "drive_mode":      config.MODE_MANUAL,
    "lidar_connected": False,
    "pos_x":           0.0,     # metre
    "pos_y":           0.0,     # metre
    "lidar_points":    [],      # [[x, y], ...]
}


class TelemetryWorker(QThread):
    """
    Araçtan gelen msgpack telemetri paketlerini dinleyen QThread.

    Signals
    -------
    telemetry_received : pyqtSignal(dict)
        Her geçerli paketin çözümlenmesinden sonra emit edilir.
    connection_status : pyqtSignal(bool)
        Bağlantı/kopma durumunu bildirir.
    """

    telemetry_received: pyqtSignal = pyqtSignal(dict)
    connection_status: pyqtSignal  = pyqtSignal(bool)

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self._running: bool = False
        self._record_callback = None  # DataRecordingSession.write_telemetry

    # ------------------------------------------------------------------
    # Kayıt callback'i
    # ------------------------------------------------------------------

    def set_record_callback(self, callback) -> None:
        """
        Kayıt aktifken CSV'ye yazılacak fonksiyonu bağlar.

        Parameters
        ----------
        callback : Callable[[dict], None]
        """
        self._record_callback = callback

    # ------------------------------------------------------------------
    # QThread ana döngüsü
    # ------------------------------------------------------------------

    def run(self) -> None:
        """UDP soketinden msgpack paketlerini okur ve sinyaller gönderir."""
        self._running = True
        sock: Optional[socket.socket] = None
        was_connected: bool = False

        try:
            sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            sock.bind(("", config.TELEMETRY_LISTEN_PORT))
            sock.settimeout(config.TELEMETRY_SOCKET_TIMEOUT)
            logger.info(
                "Telemetri soketi dinleniyor: port %d",
                config.TELEMETRY_LISTEN_PORT,
            )
        except OSError as exc:
            logger.error("Telemetri soketi oluşturulamadı: %s", exc)
            self.connection_status.emit(False)
            return

        while self._running:
            try:
                raw_data, addr = sock.recvfrom(config.UDP_BUFFER_SIZE)

                # msgpack ile çöz
                telemetry = self._unpack(raw_data)
                if telemetry is None:
                    continue

                # Eksik anahtarları varsayılan değerlerle tamamla
                full_data = {**DEFAULT_TELEMETRY, **telemetry}

                # İlk başarılı paket sonrası bağlantı sinyali ver
                if not was_connected:
                    was_connected = True
                    self.connection_status.emit(True)
                    logger.info("Telemetri bağlantısı kuruldu: %s", addr)

                # Kayıt aktifse CSV'ye yaz
                if self._record_callback is not None:
                    self._record_callback(full_data)

                # Arayüze sinyal gönder
                self.telemetry_received.emit(full_data)

            except TimeoutError:
                # Zaman aşımı - araç belki bağlı değil
                if was_connected:
                    was_connected = False
                    self.connection_status.emit(False)
                    logger.warning("Telemetri zaman aşımı - bağlantı kesildi.")

            except OSError as exc:
                if self._running:
                    logger.error("Telemetri soket hatası: %s", exc)
                    self.connection_status.emit(False)
                break

        # Temizlik
        try:
            sock.close()
        except OSError:
            pass
        logger.info("Telemetri iş parçacığı sonlandı.")

    # ------------------------------------------------------------------
    # Dahili yardımcılar
    # ------------------------------------------------------------------

    @staticmethod
    def _unpack(raw: bytes) -> Optional[dict]:
        """
        Ham baytı msgpack ile çözer.

        Returns
        -------
        dict veya None (çözme başarısız ise).
        """
        try:
            data = msgpack.unpackb(raw, raw=False)
            if not isinstance(data, dict):
                logger.debug("Beklenen dict, alınan: %s", type(data))
                return None
            return data
        except (msgpack.UnpackException, ValueError, Exception) as exc:
            logger.debug("msgpack çözme hatası: %s", exc)
            return None

    # ------------------------------------------------------------------
    # Durdurma
    # ------------------------------------------------------------------

    def stop(self) -> None:
        """İş parçacığını güvenli şekilde durdurur."""
        self._running = False
        self.wait(3000)
