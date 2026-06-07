"""
heartbeat_worker.py
-------------------
Heartbeat (Watchdog) gönderici.
QTimer tabanlıdır; ana iş parçacığında çalışır (QThread değil).
Her 100 ms'de araç IP/portuna sabit bir "HB" paketi gönderir.
"""

import logging
import time

import msgpack
from PyQt6.QtCore import QObject, QTimer

from src import config
from src.utils.udp_sender import UDPSender

logger = logging.getLogger(__name__)

# Gönderilecek heartbeat paketi
_HEARTBEAT_PAYLOAD: dict = {"type": "HB", "source": "GCS"}


class HeartbeatWorker(QObject):
    """
    QTimer ile periyodik heartbeat sinyali gönderen QObject.
    Ana GUI thread'inde çalışır; soket işlemleri çok hızlıdır.

    Kullanım
    --------
    .. code-block:: python

        hb = HeartbeatWorker()
        hb.start()          # QTimer başlatır
        ...
        hb.stop()           # QTimer durdurur
    """

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self._sender: UDPSender = UDPSender(
            config.VEHICLE_IP, config.HEARTBEAT_PORT
        )
        self._timer: QTimer = QTimer(self)
        self._timer.setInterval(config.HEARTBEAT_INTERVAL_MS)
        self._timer.timeout.connect(self._send_heartbeat)
        self._seq: int = 0  # Sıra numarası (debug için)

    def start(self) -> None:
        """Heartbeat zamanlayıcısını başlatır."""
        self._timer.start()
        logger.info(
            "Heartbeat başlatıldı → %s:%d (her %d ms)",
            config.VEHICLE_IP,
            config.HEARTBEAT_PORT,
            config.HEARTBEAT_INTERVAL_MS,
        )

    def stop(self) -> None:
        """Heartbeat zamanlayıcısını durdurur ve soketi kapatır."""
        self._timer.stop()
        self._sender.close()
        logger.info("Heartbeat durduruldu.")

    # ------------------------------------------------------------------
    # Zamanlayıcı slot'u
    # ------------------------------------------------------------------

    def _send_heartbeat(self) -> None:
        """Her timer tetiklendiğinde çağrılır; heartbeat paketi gönderir."""
        self._seq += 1
        payload = {**_HEARTBEAT_PAYLOAD, "seq": self._seq, "ts": int(time.time() * 1000)}
        sent = self._sender.send_dict(payload)
        if not sent:
            logger.debug("Heartbeat gönderilemedi (seq=%d).", self._seq)
