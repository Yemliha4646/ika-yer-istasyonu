"""
camera_worker.py
----------------
Kamera akış işçisi (QThread).
Her CameraWorker örneği; verilen porta bağlanan bir MJPEG/UDP akışını
OpenCV ile yakalar ve her kareyi ana GUI thread'ine frame_ready sinyaliyle gönderir.
"""

import logging
import socket
from typing import Optional

# OpenCV opsiyonel - kurulu değilse kamera decode devre dışı kalır
try:
    import cv2
    import numpy as np
    _CV2_AVAILABLE = True
except ImportError:
    _CV2_AVAILABLE = False
    import numpy as np

from PyQt6.QtCore import QThread, pyqtSignal
from PyQt6.QtGui import QImage, QPixmap

from src import config

logger = logging.getLogger(__name__)


class CameraWorker(QThread):
    """
    MJPEG/UDP kamera akışını arka planda okuyan QThread.

    Signals
    -------
    frame_ready : pyqtSignal(QPixmap)
        Her yeni kare yakalandığında, QPixmap olarak emit edilir.
    connection_status : pyqtSignal(bool)
        Bağlantı durumu değiştiğinde (True=bağlandı, False=kesildi) emit edilir.
    """

    frame_ready: pyqtSignal = pyqtSignal(object)           # QPixmap
    connection_status: pyqtSignal = pyqtSignal(bool, str)  # (durum, etiket)

    def __init__(
        self,
        camera_label: str,
        udp_port: int,
        camera_key: str,
        parent=None,
    ) -> None:
        """
        Parameters
        ----------
        camera_label : str
            Arayüzde gösterilecek kamera adı (örn: "İleri Kamera").
        udp_port : int
            Kamera akışının dinleneceği UDP portu.
        camera_key : str
            Kayıt yöneticisine iletilecek anahtar ('forward', 'reverse', 'aim').
        """
        super().__init__(parent)
        self._label: str = camera_label
        self._port: int = udp_port
        self._key: str = camera_key
        self._running: bool = False

        # Kayıt callback'i; DataRecordingSession.write_frame ile bağlanır
        self._record_callback = None

    # ------------------------------------------------------------------
    # Dışarıdan ayarlanabilir kayıt callback'i
    # ------------------------------------------------------------------

    def set_record_callback(self, callback) -> None:
        """
        Kayıt aktifken çağrılacak fonksiyonu bağlar.

        Parameters
        ----------
        callback : Callable[[str, np.ndarray], None]
            DataRecordingSession.write_frame gibi (camera_key, frame) alır.
        """
        self._record_callback = callback

    # ------------------------------------------------------------------
    # QThread ana döngüsü
    # ------------------------------------------------------------------

    def run(self) -> None:
        """UDP soketinden MJPEG karelerini okur ve sinyal gönderir."""
        self._running = True
        sock: Optional[socket.socket] = None
        failure_count: int = 0

        try:
            sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            sock.bind(("", self._port))
            sock.settimeout(config.UDP_TIMEOUT)
            logger.info("[%s] UDP kamera soketi dinleniyor: port %d", self._label, self._port)
            self.connection_status.emit(True, self._label)
        except OSError as exc:
            logger.error("[%s] Soket oluşturulamadı: %s", self._label, exc)
            self.connection_status.emit(False, self._label)
            return

        # MJPEG çerçeve tamponu
        buffer: bytes = b""

        while self._running:
            try:
                # Ham MJPEG baytlarını al
                chunk, _ = sock.recvfrom(config.UDP_BUFFER_SIZE)
                buffer += chunk
                failure_count = 0  # Başarılı okumada sayacı sıfırla

                # MJPEG sınır etiketlerini ara (SOI ve EOI işaretleri)
                start = buffer.find(b"\xff\xd8")
                end   = buffer.find(b"\xff\xd9")

                if start != -1 and end != -1 and end > start:
                    jpeg_data = buffer[start: end + 2]
                    buffer = buffer[end + 2:]

                    frame = self._decode_jpeg(jpeg_data)
                    if frame is not None:
                        # Kayıt aktifse kareyi diske yaz
                        if self._record_callback is not None:
                            self._record_callback(self._key, frame)
                        # BGR'dan RGB'ye çevir ve QPixmap oluştur
                        pixmap = self._frame_to_pixmap(frame)
                        self.frame_ready.emit(pixmap)

            except TimeoutError:
                # UDP zaman aşımı - bağlantı kesilmiş olabilir
                failure_count += 1
                if failure_count == 1:
                    logger.warning("[%s] Kamera akışı zaman aşımı.", self._label)
                    self.connection_status.emit(False, self._label)
                buffer = b""  # Bozuk tamponu temizle

            except OSError as exc:
                if self._running:
                    logger.error("[%s] Soket okuma hatası: %s", self._label, exc)
                    self.connection_status.emit(False, self._label)
                break

        # Temizlik
        try:
            sock.close()
        except OSError:
            pass
        logger.info("[%s] Kamera iş parçacığı sonlandı.", self._label)

    # ------------------------------------------------------------------
    # Dahili yardımcılar
    # ------------------------------------------------------------------

    @staticmethod
    def _decode_jpeg(data: bytes) -> Optional[np.ndarray]:
        """
        Ham JPEG baytını OpenCV ndarray'ine çözer.

        Returns
        -------
        np.ndarray veya None (OpenCV yoksa veya çözme başarısız ise).
        """
        if not _CV2_AVAILABLE:
            return None
        try:
            arr = np.frombuffer(data, dtype=np.uint8)
            frame = cv2.imdecode(arr, cv2.IMREAD_COLOR)
            return frame
        except Exception as exc:
            logger.debug("JPEG çözme hatası: %s", exc)
            return None

    @staticmethod
    def _frame_to_pixmap(frame: np.ndarray) -> QPixmap:
        """OpenCV BGR ndarray'ini QPixmap'e dönüştürür."""
        rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        h, w, ch = rgb.shape
        bytes_per_line = ch * w
        qimg = QImage(
            rgb.data, w, h, bytes_per_line, QImage.Format.Format_RGB888
        )
        return QPixmap.fromImage(qimg)

    # ------------------------------------------------------------------
    # Durdurma
    # ------------------------------------------------------------------

    def stop(self) -> None:
        """İş parçacığını güvenli şekilde durdurur."""
        self._running = False
        self.wait(3000)  # En fazla 3 saniye bekle
