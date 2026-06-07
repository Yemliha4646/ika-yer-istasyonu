"""
config.py
---------
İKA Yer İstasyonu - Merkezi Yapılandırma Sabitleri.
Tüm IP adresleri, portlar ve sistem parametreleri buradan yönetilir.
"""

# ---------------------------------------------------------------------------
# Ağ Yapılandırması
# ---------------------------------------------------------------------------

# Aracın IP adresi ve komut portu (W/A/S/D girdileri buraya gönderilir)
VEHICLE_IP: str = "192.168.1.100"
VEHICLE_CMD_PORT: int = 5000

# Telemetri dinleme portu (araç buraya telemetri paketi gönderir)
TELEMETRY_LISTEN_PORT: int = 5001

# Heartbeat gönderim portu
HEARTBEAT_PORT: int = 5002

# Kamera akış portları (MJPEG/UDP)
CAMERA_FORWARD_PORT: int = 5010   # İleri sürüş kamerası
CAMERA_REVERSE_PORT: int = 5011   # Geri sürüş kamerası
CAMERA_AIM_PORT: int    = 5012   # Nişan kamerası

# UDP soket zaman aşımı (saniye)
UDP_TIMEOUT: float = 2.0

# UDP tampon boyutu (byte)
UDP_BUFFER_SIZE: int = 65535

# ---------------------------------------------------------------------------
# Zamanlama Parametreleri
# ---------------------------------------------------------------------------

# Heartbeat gönderim aralığı (ms) - Sistem gereksiniminde 100 ms istendi
HEARTBEAT_INTERVAL_MS: int = 100

# Telemetri dinleme döngüsü zaman aşımı (saniye)
TELEMETRY_SOCKET_TIMEOUT: float = 1.0

# ---------------------------------------------------------------------------
# Kamera Yapılandırması
# ---------------------------------------------------------------------------

# OpenCV VideoCapture çerçeve boyutları
CAMERA_WIDTH:  int = 1280
CAMERA_HEIGHT: int = 720

# Kamera okuma başarısızlık sınırı (bu kadar başarısız okumadan sonra yeniden bağlan)
CAMERA_MAX_FAILURES: int = 30

# ---------------------------------------------------------------------------
# Video Kayıt Yapılandırması
# ---------------------------------------------------------------------------

RECORD_FPS:    int = 20
RECORD_WIDTH:  int = 1280
RECORD_HEIGHT: int = 720
RECORD_CODEC:  str = "mp4v"           # OpenCV FourCC kodu
RECORD_DIR:    str = "recordings"     # Kayıt klasörü (proje köküne göreli)

# ---------------------------------------------------------------------------
# LiDAR / Harita Yapılandırması
# ---------------------------------------------------------------------------

# Harita penceresi görüntü aralığı (metre)
MAP_VIEW_RANGE: float = 20.0

# Nokta bulutu maksimum nokta sayısı (performans için sınır)
LIDAR_MAX_POINTS: int = 5000

# ---------------------------------------------------------------------------
# Sürüş Modu Sabitleri
# ---------------------------------------------------------------------------

MODE_MANUAL:   str = "MANUEL"
MODE_AUTONOMY: str = "OTONOM"

# ---------------------------------------------------------------------------
# Klavye Kontrol Parametreleri
# ---------------------------------------------------------------------------

# Komut hızı (0-255 ölçeğinde)
DRIVE_SPEED:  int = 180
TURN_SPEED:   int = 140
DRIVE_STOP:   int = 0
