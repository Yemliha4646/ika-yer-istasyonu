"""
test_syntax.py
--------------
Tüm modüllerin sözdizimini ve import edilebilirliğini hızlıca doğrular.
Gerçek GUI oluşturmaz; sadece import zincirini kontrol eder.
"""

import sys
import ast
import os

print("=" * 60)
print("İKA Yer İstasyonu - Sözdizimi & Import Kontrolü")
print("=" * 60)

# Test edilecek dosyalar
files_to_check = [
    "main.py",
    "src/config.py",
    "src/utils/udp_sender.py",
    "src/utils/data_recorder.py",
    "src/workers/camera_worker.py",
    "src/workers/telemetry_worker.py",
    "src/workers/heartbeat_worker.py",
    "src/ui/camera_panel.py",
    "src/ui/telemetry_panel.py",
    "src/ui/map_panel.py",
    "src/ui/control_panel.py",
    "src/ui/main_window.py",
]

errors = []
for filepath in files_to_check:
    try:
        with open(filepath, "r", encoding="utf-8") as f:
            source = f.read()
        ast.parse(source)
        print(f"  [OK]  {filepath}")
    except SyntaxError as e:
        print(f"  [FAIL]  {filepath}  ->  SyntaxError: {e}")
        errors.append(filepath)
    except FileNotFoundError:
        print(f"  [MISSING]  {filepath}  ->  DOSYA BULUNAMADI")
        errors.append(filepath)

print()
if errors:
    print(f"HATA: {len(errors)} dosyada sorun bulundu!")
    sys.exit(1)
else:
    print("Tum dosyalar sozdizimi acisindan gecerli! [OK]")
    print()

# Import testi (PyQt6 olmadan da calisabilen moduller)
print("Import kontrolu...")
sys.path.insert(0, os.path.abspath("."))

try:
    import src.config as cfg
    print(f"  [OK]  config -> Arac IP: {cfg.VEHICLE_IP}, HB: {cfg.HEARTBEAT_INTERVAL_MS} ms")
except Exception as e:
    print(f"  [FAIL]  config: {e}")

try:
    from src.utils.udp_sender import UDPSender
    sender = UDPSender("127.0.0.1", 9999)
    sender.close()
    print("  [OK]  UDPSender")
except Exception as e:
    print(f"  [FAIL]  UDPSender: {e}")

try:
    from src.utils.data_recorder import DataRecordingSession
    print("  [OK]  DataRecordingSession")
except Exception as e:
    print(f"  [FAIL]  DataRecordingSession: {e}")

print()
print("Kontrol tamamlandi.")
