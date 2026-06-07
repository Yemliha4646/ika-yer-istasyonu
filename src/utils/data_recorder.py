"""
data_recorder.py
----------------
Video (MP4) ve telemetri (CSV) kayıt yöneticisi.
Kayıt başlatma/durdurma işlemleri thread-safe'dir.
"""

import csv
import logging
import os
import threading
import time
from datetime import datetime
from typing import IO, Optional

# OpenCV opsiyonel - kurulu değilse video kaydi devre dışı kalır
try:
    import cv2
    _CV2_AVAILABLE = True
except ImportError:
    _CV2_AVAILABLE = False
    cv2 = None  # tip hint'leri için placeholder
import numpy as np

from src import config

logger = logging.getLogger(__name__)


def _ensure_record_dir() -> str:
    """Kayıt klasörünü yoksa oluşturur ve yolunu döndürür."""
    path = os.path.abspath(config.RECORD_DIR)
    os.makedirs(path, exist_ok=True)
    return path


class VideoRecorder:
    """
    Tek bir kamera kanalı için OpenCV VideoWriter sarmalayıcısı.
    Thread-safe write() yöntemini sunar.
    """

    def __init__(self, filename: str) -> None:
        self._filename: str = filename
        self._writer = None  # cv2.VideoWriter veya None
        self._lock: threading.Lock = threading.Lock()
        self._active: bool = False

    def start(self) -> bool:
        """Kayıt yazıcısını başlatır. OpenCV kurulu değilse False döner."""
        with self._lock:
            if self._active:
                return True
            if not _CV2_AVAILABLE:
                logger.warning("VideoRecorder: OpenCV (cv2) kurulu değil, video kaydı atlanıyor.")
                return False
            fourcc = cv2.VideoWriter_fourcc(*config.RECORD_CODEC)
            self._writer = cv2.VideoWriter(
                self._filename,
                fourcc,
                float(config.RECORD_FPS),
                (config.RECORD_WIDTH, config.RECORD_HEIGHT),
            )
            if not self._writer.isOpened():
                logger.error("VideoWriter açılamadı: %s", self._filename)
                self._writer = None
                return False
            self._active = True
            logger.info("Video kaydı başladı: %s", self._filename)
            return True

    def write(self, frame: np.ndarray) -> None:
        """
        Kareyi dosyaya yazar. Kayıt aktif değilse sessizce görmezden gelir.

        Parameters
        ----------
        frame : np.ndarray
            BGR formatında görüntü karesi.
        """
        with self._lock:
            if not self._active or self._writer is None:
                return
            if not _CV2_AVAILABLE:
                return
            # Kareyi hedef boyuta ölçeklendir
            if (
                frame.shape[1] != config.RECORD_WIDTH
                or frame.shape[0] != config.RECORD_HEIGHT
            ):
                frame = cv2.resize(
                    frame, (config.RECORD_WIDTH, config.RECORD_HEIGHT)
                )
            self._writer.write(frame)

    def stop(self) -> None:
        """Kaydı sonlandırır ve dosyayı diske yazar."""
        with self._lock:
            if not self._active:
                return
            self._active = False
            if self._writer is not None:
                self._writer.release()
                self._writer = None
            logger.info("Video kaydı durduruldu: %s", self._filename)

    @property
    def is_active(self) -> bool:
        return self._active


class TelemetryCSVRecorder:
    """
    Telemetri verilerini zaman damgasıyla CSV dosyasına ardışık yazar.
    Thread-safe write() yöntemini sunar.
    """

    # CSV başlık satırı - telemetri sözlüğü anahtarlarıyla eşleşmeli
    FIELDNAMES = [
        "timestamp",
        "speed",
        "battery_voltage",
        "pitch",
        "roll",
        "yaw",
        "drive_mode",
        "lidar_connected",
        "pos_x",
        "pos_y",
    ]

    def __init__(self, filename: str) -> None:
        self._filename: str = filename
        self._file: Optional[IO] = None
        self._writer: Optional[csv.DictWriter] = None
        self._lock: threading.Lock = threading.Lock()
        self._active: bool = False

    def start(self) -> bool:
        """CSV dosyasını oluşturur ve başlık satırını yazar."""
        with self._lock:
            if self._active:
                return True
            try:
                self._file = open(
                    self._filename, "w", newline="", encoding="utf-8"
                )
                self._writer = csv.DictWriter(
                    self._file, fieldnames=self.FIELDNAMES, extrasaction="ignore"
                )
                self._writer.writeheader()
                self._file.flush()
                self._active = True
                logger.info("CSV kaydı başladı: %s", self._filename)
                return True
            except OSError as exc:
                logger.error("CSV dosyası açılamadı: %s", exc)
                return False

    def write(self, telemetry: dict) -> None:
        """
        Tek bir telemetri satırını zaman damgasıyla dosyaya yazar.

        Parameters
        ----------
        telemetry : dict
            Telemetri veri sözlüğü; bilinmeyen anahtarlar görmezden gelinir.
        """
        with self._lock:
            if not self._active or self._writer is None:
                return
            row = {"timestamp": datetime.utcnow().isoformat()}
            row.update(telemetry)
            try:
                self._writer.writerow(row)
                # Veri kaybını önlemek için flush (performans etkisi minimal)
                self._file.flush()  # type: ignore[union-attr]
            except (OSError, csv.Error) as exc:
                logger.warning("CSV yazım hatası: %s", exc)

    def stop(self) -> None:
        """CSV dosyasını kapatır."""
        with self._lock:
            if not self._active:
                return
            self._active = False
            if self._file is not None:
                try:
                    self._file.close()
                except OSError:
                    pass
                finally:
                    self._file = None
                    self._writer = None
            logger.info("CSV kaydı durduruldu: %s", self._filename)

    @property
    def is_active(self) -> bool:
        return self._active


class DataRecordingSession:
    """
    Bir oturum boyunca 3 kamera + 1 CSV kaydını koordine eden facade sınıfı.
    """

    def __init__(self) -> None:
        self._video_recorders: dict[str, VideoRecorder] = {}
        self._csv_recorder: Optional[TelemetryCSVRecorder] = None
        self._session_dir: str = ""
        self._running: bool = False

    def start_session(self) -> bool:
        """
        Zaman damgalı bir oturum klasörü oluşturur ve tüm yazıcıları başlatır.

        Returns
        -------
        bool
            Tüm yazıcılar başarıyla başlatıldıysa True.
        """
        if self._running:
            logger.warning("Kayıt oturumu zaten aktif.")
            return False

        base_dir = _ensure_record_dir()
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        self._session_dir = os.path.join(base_dir, stamp)
        os.makedirs(self._session_dir, exist_ok=True)

        # Kamera yazıcıları
        camera_labels = {
            "forward": "ileri_kamera",
            "reverse": "geri_kamera",
            "aim":     "nisan_kamera",
        }
        self._video_recorders.clear()
        ok = True
        for key, label in camera_labels.items():
            filepath = os.path.join(
                self._session_dir, f"{label}_{stamp}.mp4"
            )
            rec = VideoRecorder(filepath)
            if rec.start():
                self._video_recorders[key] = rec
            else:
                # OpenCV yoksa video kaydı atlanır, bu kritik hata değil
                if _CV2_AVAILABLE:
                    logger.error("%s yazıcısı başlatılamadı.", label)
                    ok = False
                else:
                    logger.warning("%s video kaydı atlandı (OpenCV yok).", label)

        # CSV yazıcı
        csv_path = os.path.join(
            self._session_dir, f"telemetri_{stamp}.csv"
        )
        self._csv_recorder = TelemetryCSVRecorder(csv_path)
        if not self._csv_recorder.start():
            ok = False

        self._running = ok
        return ok

    def write_frame(self, camera_key: str, frame: np.ndarray) -> None:
        """
        Belirtilen kamera kanalına kare yazar.

        Parameters
        ----------
        camera_key : str
            'forward', 'reverse' veya 'aim'.
        frame : np.ndarray
            Kare verisi.
        """
        recorder = self._video_recorders.get(camera_key)
        if recorder:
            recorder.write(frame)

    def write_telemetry(self, data: dict) -> None:
        """Telemetri verisini CSV'ye yazar."""
        if self._csv_recorder:
            self._csv_recorder.write(data)

    def stop_session(self) -> None:
        """Tüm yazıcıları durdurur."""
        for rec in self._video_recorders.values():
            rec.stop()
        self._video_recorders.clear()
        if self._csv_recorder:
            self._csv_recorder.stop()
            self._csv_recorder = None
        self._running = False
        logger.info("Kayıt oturumu sonlandırıldı: %s", self._session_dir)

    @property
    def is_running(self) -> bool:
        return self._running

    @property
    def session_dir(self) -> str:
        return self._session_dir
