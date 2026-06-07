"""
simulator.py
------------
IKA Yer Istasyonu - UDP Arac Simulatoru

Gercek arac olmadan yer istasyonunu test etmek icin kullanilir.
Gonderilen veriler:
  - Telemetri paketi (msgpack) -> PORT 5001
  - Heartbeat cevaplanamaz ama goruntulenir

Calistirmak icin:
    python simulator.py

NOT: Bu script msgpack yuklu olmaldir:
    pip install msgpack
"""

import math
import random
import socket
import struct
import time
import io

try:
    import msgpack
except ImportError:
    print("HATA: msgpack yuklu degil. 'pip install msgpack' calistirin.")
    import sys
    sys.exit(1)

# ---- Hedef adresler (yer istasyonu dinliyor) ----
GCS_HOST = "127.0.0.1"
TELEMETRY_PORT = 5001   # TelemetryWorker'in dinledigi port

# ---- MJPEG kamera simulasyonu portlari ----
CAM_FORWARD_PORT = 5010
CAM_REVERSE_PORT = 5011
CAM_AIM_PORT     = 5012

SEND_HZ = 10   # Telemetri gonderim frekansi (10 Hz)

# ---- Basit JPEG testkaresi (kirmizi/yesil degisimli gradient) ----
def _make_dummy_jpeg(width=320, height=240, hue_shift=0):
    """
    PIL/numpy olmadan minimal gecerli JPEG bayt dizisi uretir.
    cv2 yerine saf Python ile yapilir (cv2 henuz yuklu olmayabilir).
    Ham JPEG SOI+EOI yerine OpenCV'nin okuyacagi
    minimal valid bir JPEG byte sequence dondurur.
    """
    try:
        # cv2 yuklu ise gercek kare uret
        import cv2
        import numpy as np
        frame = np.zeros((height, width, 3), dtype=np.uint8)
        t = time.time() + hue_shift
        r = int(127 + 127 * math.sin(t))
        g = int(127 + 127 * math.sin(t + 2.09))
        b = int(127 + 127 * math.sin(t + 4.18))
        frame[:] = (b, g, r)
        # Basit metin overlay
        cv2.putText(frame, f"SIM KAMERA {hue_shift}", (10, 30),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2)
        cv2.putText(frame, time.strftime("%H:%M:%S"), (10, 60),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.5, (200, 200, 200), 1)
        _, jpeg_bytes = cv2.imencode(".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, 70])
        return bytes(jpeg_bytes)
    except ImportError:
        # cv2 yuklu degil - bos JPEG SOI+EOI dondur (gorunmez ama hata vermez)
        return b"\xff\xd8\xff\xe0\x00\x10JFIF\x00\x01\x01\x00\x00\x01\x00\x01\x00\x00" \
               b"\xff\xdb\x00C\x00\x08\x06\x06\x07\x06\x05\x08\x07\x07\x07\t\t" \
               b"\x08\n\x0c\x14\r\x0c\x0b\x0b\x0c\x19\x12\x13\x0f\x14\x1d\x1a" \
               b"\x1f\x1e\x1d\x1a\x1c\x1c $.' \",#\x1c\x1c(7),01444\x1f'" \
               b"9=82<.342\x1edL@H\x7f\x00\xff\xd9"


class VehicleSimulator:
    """
    Sahte arac durumunu simule eden sinif.
    Sinusoidal hareket + rastgele LiDAR noktalari.
    """

    def __init__(self):
        self.t        = 0.0         # Simulasyon zamani (saniye)
        self.pos_x    = 0.0
        self.pos_y    = 0.0
        self.yaw      = 0.0
        self.speed    = 0.0
        self.battery  = 14.8
        self.mode     = "MANUEL"
        self.lidar_ok = True

        # UDP soketleri
        self._sock_tel = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self._sock_cam = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)

    def _update_state(self, dt: float):
        """Arac durumunu gunceller (basit daire hareketi)."""
        self.t += dt

        # Dairesel yol simulasyonu
        RADIUS = 8.0
        OMEGA  = 0.3   # rad/s

        self.pos_x = RADIUS * math.cos(OMEGA * self.t)
        self.pos_y = RADIUS * math.sin(OMEGA * self.t)
        self.yaw   = math.degrees(OMEGA * self.t + math.pi / 2) % 360
        self.speed = RADIUS * OMEGA + random.gauss(0, 0.05)

        # Batarya yavas bosaliyor
        self.battery = max(10.0, 14.8 - self.t * 0.001)

        # Mod degisimi (her 30 saniyede bir)
        if int(self.t) % 30 == 0:
            self.mode = "OTONOM" if int(self.t) % 60 < 30 else "MANUEL"

    def _make_lidar_points(self) -> list:
        """
        Arac etrafinda rastgele LiDAR noktalari uretir.
        Gercek LiDAR gibi dairesel tarama simule edilir.
        """
        points = []
        num_beams = 90   # 90 yon taramasi
        for i in range(num_beams):
            angle_rad = (2 * math.pi * i) / num_beams
            # Engel mesafesi: 3-15 metre arasi rastgele, engel varsa yakin
            base_dist = random.uniform(5.0, 12.0)
            # Bazi yonlerde yakin engel (duvar simulasyonu)
            if 0.8 < angle_rad < 1.2 or 3.5 < angle_rad < 4.0:
                base_dist = random.uniform(1.5, 3.0)
            noise = random.gauss(0, 0.05)
            dist = base_dist + noise
            lx = dist * math.cos(angle_rad)
            ly = dist * math.sin(angle_rad)
            points.append([round(lx, 3), round(ly, 3)])
        return points

    def _send_telemetry(self):
        """msgpack telemetri paketi olusturur ve gonder."""
        payload = {
            "speed":           round(self.speed, 3),
            "battery_voltage": round(self.battery, 2),
            "pitch":           round(math.sin(self.t * 0.7) * 3.0, 2),
            "roll":            round(math.cos(self.t * 0.5) * 2.0, 2),
            "yaw":             round(self.yaw, 1),
            "drive_mode":      self.mode,
            "lidar_connected": self.lidar_ok,
            "pos_x":           round(self.pos_x, 3),
            "pos_y":           round(self.pos_y, 3),
            "lidar_points":    self._make_lidar_points(),
        }
        packed = msgpack.packb(payload, use_bin_type=True)
        try:
            self._sock_tel.sendto(packed, (GCS_HOST, TELEMETRY_PORT))
        except OSError as e:
            print(f"[SIM] Telemetri gonderim hatasi: {e}")

    def _send_camera_frame(self, port: int, cam_id: int):
        """Tek bir kamera kanali icin MJPEG karesi gonder."""
        jpeg = _make_dummy_jpeg(hue_shift=cam_id * 2.09)
        try:
            self._sock_cam.sendto(jpeg, (GCS_HOST, port))
        except OSError as e:
            print(f"[SIM] Kamera ({port}) gonderim hatasi: {e}")

    def run(self):
        """Simulasyon ana dongusu."""
        interval = 1.0 / SEND_HZ
        cam_interval = 1.0 / 15   # 15 FPS kamera
        last_tel_time = 0.0
        last_cam_time = 0.0

        print("=" * 55)
        print("  IKA Arac Simulatoru Basladi")
        print(f"  Telemetri -> {GCS_HOST}:{TELEMETRY_PORT} ({SEND_HZ} Hz)")
        print(f"  Kamera    -> portlar {CAM_FORWARD_PORT}/{CAM_REVERSE_PORT}/{CAM_AIM_PORT} (15 FPS)")
        print("  Durdurmak icin Ctrl+C")
        print("=" * 55)

        try:
            while True:
                now = time.monotonic()

                if now - last_tel_time >= interval:
                    self._update_state(interval)
                    self._send_telemetry()
                    last_tel_time = now
                    print(
                        f"\r[SIM] t={self.t:6.1f}s  "
                        f"Pos=({self.pos_x:5.1f}, {self.pos_y:5.1f})  "
                        f"Yaw={self.yaw:5.1f}  "
                        f"Bat={self.battery:.2f}V  "
                        f"Mod={self.mode}",
                        end="",
                        flush=True,
                    )

                if now - last_cam_time >= cam_interval:
                    self._send_camera_frame(CAM_FORWARD_PORT, 0)
                    self._send_camera_frame(CAM_REVERSE_PORT, 1)
                    self._send_camera_frame(CAM_AIM_PORT,     2)
                    last_cam_time = now

                # CPU'yu bosalt
                time.sleep(0.005)

        except KeyboardInterrupt:
            print("\n\n[SIM] Simulasyon durduruldu.")
        finally:
            self._sock_tel.close()
            self._sock_cam.close()


if __name__ == "__main__":
    sim = VehicleSimulator()
    sim.run()
