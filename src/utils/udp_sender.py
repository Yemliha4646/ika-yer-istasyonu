"""
udp_sender.py
-------------
UDP üzerinden paket gönderme yardımcı sınıfı.
Thread-safe olarak tasarlanmıştır; birden fazla iş parçacığından
aynı anda çağrılabilir.
"""

import socket
import threading
import logging
from typing import Optional

import msgpack

logger = logging.getLogger(__name__)


class UDPSender:
    """
    Verilen IP ve porta UDP datagram'ları gönderen, thread-safe yardımcı sınıf.
    msgpack ile serileştirilmiş sözlük veya ham bayt gönderimini destekler.
    """

    def __init__(self, target_ip: str, target_port: int) -> None:
        self._target_ip: str = target_ip
        self._target_port: int = target_port
        self._lock: threading.Lock = threading.Lock()
        self._sock: Optional[socket.socket] = None
        self._create_socket()

    # ------------------------------------------------------------------
    # Dahili yardımcılar
    # ------------------------------------------------------------------

    def _create_socket(self) -> None:
        """UDP soketini oluşturur."""
        try:
            self._sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            self._sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            logger.debug(
                "UDPSender soketi oluşturuldu → %s:%d",
                self._target_ip,
                self._target_port,
            )
        except OSError as exc:
            logger.error("Soket oluşturulamadı: %s", exc)
            self._sock = None

    # ------------------------------------------------------------------
    # Genel API
    # ------------------------------------------------------------------

    def send_bytes(self, data: bytes) -> bool:
        """
        Ham bayt dizisini hedefe gönderir.

        Parameters
        ----------
        data : bytes
            Gönderilecek ham veri.

        Returns
        -------
        bool
            Gönderim başarılıysa True, aksi hâlde False.
        """
        if self._sock is None:
            self._create_socket()
        if self._sock is None:
            return False

        with self._lock:
            try:
                self._sock.sendto(data, (self._target_ip, self._target_port))
                return True
            except OSError as exc:
                logger.warning("UDP gönderim hatası: %s", exc)
                return False

    def send_dict(self, payload: dict) -> bool:
        """
        Sözlüğü msgpack ile serileştirip hedefe gönderir.

        Parameters
        ----------
        payload : dict
            Serileştirilecek ve gönderilecek veri sözlüğü.

        Returns
        -------
        bool
            Gönderim başarılıysa True, aksi hâlde False.
        """
        try:
            packed: bytes = msgpack.packb(payload, use_bin_type=True)
            return self.send_bytes(packed)
        except (msgpack.PackException, TypeError) as exc:
            logger.error("msgpack serileştirme hatası: %s", exc)
            return False

    def close(self) -> None:
        """Soket kaynağını serbest bırakır."""
        with self._lock:
            if self._sock is not None:
                try:
                    self._sock.close()
                except OSError:
                    pass
                finally:
                    self._sock = None
        logger.debug(
            "UDPSender soketi kapatıldı → %s:%d",
            self._target_ip,
            self._target_port,
        )

    # ------------------------------------------------------------------
    # Context manager desteği
    # ------------------------------------------------------------------

    def __enter__(self) -> "UDPSender":
        return self

    def __exit__(self, *_args) -> None:
        self.close()
