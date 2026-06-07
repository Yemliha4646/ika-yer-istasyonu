# 🤖 İKA Yer İstasyonu (Ground Control Station - GCS)

Bu proje, otonom ve uzaktan kontrol edilebilir **İnsansız Kara Araçları (İKA / UGV)** için geliştirilmiş, yüksek performanslı ve modüler bir **Yer İstasyonu Yazılımı**dır. PyQt6 framework'ü üzerine inşa edilmiş olup, arayüz donmalarını engellemek amacıyla tüm ağır iş yüklerini ve ağ iletişimini arka plan iş parçacıklarında (`QThread`) asenkron olarak yönetir.

---

## 🚀 Genel Özellikler

*   **Çoklu Kamera Akışı (3x Video):** İleri, geri ve nişan kameralarından gelen MJPEG/UDP akışlarını ayrı iş parçacıklarında donmadan, gerçek zamanlı olarak çözer ve gösterir.
*   **Asenkron Veri Kaydı:** 3 farklı kameranın akışını asenkron olarak `.mp4` formatında kaydeder ve gelen telemetri verilerini zaman damgalı `.csv` formatında saklar.
*   **Watchdog / Heartbeat Güvenliği:** Her 100 ms'de bir araca otomatik watchdog (Heartbeat) paketi göndererek bağlantı sağlığını denetler.
*   **Gerçek Zamanlı LiDAR ve Harita Gösterimi:** `pyqtgraph` kütüphanesi kullanılarak optimize edilmiş 2B harita üzerinde aracın konumunu ve LiDAR tarama noktalarını yüksek hızda render eder.
*   **Klavye ile Sürüş Kontrolü (WASD):** Arayüz odaklı klavye dinleme algoritmasıyla 20 Hz sıklıkta kesintisiz ve hassas sürüş komutları iletir.
*   **Dahili Araç Simülatörü:** Fiziksel bir araç olmaksızın yer istasyonunu test edebilmeniz için yapay telemetri, LiDAR ve kamera akışı üreten entegre simülatör içerir.

---

## 📂 Proje Klasör Yapısı

```text
ika-yer-istasyonu/
├── main.py                     # Uygulama giriş noktası ve loglama yönetimi
├── simulator.py                # Testler için UDP tabanlı araç simülatörü
├── requirements.txt            # Proje Python bağımlılıkları
├── install_deps.py             # Ağ/ISP kısıtlamalarına karşı güvenli kurulum aracı
├── test_syntax.py              # Tüm kaynak kodlarının sözdizimi doğrulama testi
├── wheel_cache/                # (opsiyonel) Yerel kurulum için indirilen tekerlek (.whl) paketleri
├── recordings/                 # (otomatik oluşur) Video ve CSV telemetri kayıt klasörü
│   └── YYYYMMDD_HHMMSS/
│       ├── ileri_kamera_*.mp4
│       ├── geri_kamera_*.mp4
│       ├── nisan_kamera_*.mp4
│       └── telemetri_*.csv
└── src/                        # Proje kaynak kodları
    ├── __init__.py
    ├── config.py               # Merkezi yapılandırma ve ağ ayarları
    ├── ui/                     # PyQt6 Grafik Arayüz Bileşenleri
    │   ├── main_window.py      # Ana uygulama penceresi yönetimi
    │   ├── camera_panel.py     # Çoklu kamera izleme paneli
    │   ├── telemetry_panel.py  # Sayısal ve grafiksel telemetri paneli
    │   ├── map_panel.py        # LiDAR ve konum haritalama paneli
    │   └── control_panel.py    # Sürüş modları, kayıt ve kontrol paneli
    ├── workers/                # Asenkron İş Parçacıkları (QThread)
    │   ├── camera_worker.py    # UDP portlarından MJPEG video akış çözücü
    │   ├── telemetry_worker.py # msgpack formatında telemetri dinleyici
    │   └── heartbeat_worker.py # Güvenlik için periyodik watchdog gönderici
    └── utils/                  # Yardımcı Araçlar
        ├── udp_sender.py       # Thread-safe UDP soket yöneticisi
        └── data_recorder.py    # Video (OpenCV) ve veri (CSV) yazıcı
```

---

## 🛠️ Kurulum Adımları

Projenin çalışması için Python 3.10+ sürümü gereklidir.

### 1. Otomatik Kurulum (Standart)

Bağımlılıkları doğrudan PyPI üzerinden kurmak için:

```bash
pip install -r requirements.txt
```

### 2. Güvenli/Alternatif Kurulum (Bağlantı Sorunları İçin)

Büyük paketlerin indirilmesi sırasında (özellikle `PyQt6-Qt6` ve `opencv-python`) ağ veya ISP kaynaklı kesintiler/hash uyuşmazlığı hataları alıyorsanız, alternatif PyPI yansılarını kullanan ve paketleri tek tek yükleyen özel kurulum scriptini çalıştırabilirsiniz:

```bash
python install_deps.py
```

Eğer kurulumu tamamen yerel olarak indirilmiş `.whl` paketlerinden yapmak isterseniz:

```bash
pip install ./wheel_cache/*.whl --no-deps
```

---

## 🚀 Çalıştırma ve Test Etme

### Adım 1: Simülatörü Başlatın
Yer istasyonunun çalışmasını doğrulamak ve yapay veri akışı sağlamak için öncelikle araç simülatörünü çalıştırın:

```bash
python simulator.py
```

Simülatör, `config.py` içinde tanımlanan portlara asenkron olarak telemetri ve yapay gürültülü LiDAR koordinatları ile birlikte JPEG formatında test görüntüleri göndermeye başlayacaktır.

### Adım 2: Yer İstasyonunu Başlatın
Ayrı bir terminal penceresinde yer istasyonunun ana arayüzünü çalıştırın:

```bash
python main.py
```

---

## 🔌 Ağ ve İletişim Protokolü

### 1. Giden Veriler (Yer İstasyonu ➔ Araç)

Yer istasyonu belirlenen hedef araç IP'sine (`VEHICLE_IP`) UDP üzerinden JSON formatında paketler gönderir.

*   **Heartbeat (Port: 5002 - Her 100ms):**
    ```json
    {"type": "HB", "source": "GCS", "seq": 1024, "ts": 1749335400100}
    ```
*   **Sürüş Komutu (Port: 5000 - Klavye tuşlarına basıldığında 20Hz):**
    ```json
    {"type": "CMD_DRIVE", "linear": 180, "angular": -90, "ts": 1749335400200}
    ```
    *   `linear`: İleri/Geri hız parametresi (Örn: -255 ile 255 arası)
    *   `angular`: Sağ/Sol yönelim parametresi (Örn: -255 ile 255 arası)
*   **Mod Seçim Komutu (Port: 5000 - Mod değiştiğinde):**
    ```json
    {"type": "CMD_MODE", "mode": "MANUEL", "ts": 1749335400300}
    ```
    *(Kullanılabilir modlar: `MANUEL`, `OTONOM`, `TEST`)*

### 2. Gelen Veriler (Araç ➔ Yer İstasyonu)

*   **Telemetri & LiDAR Verileri (Port: 5001 - UDP / msgpack):**
    Ağ bant genişliğini optimize etmek amacıyla telemetri verileri JSON yerine **msgpack** ile serileştirilir.
    ```json
    {
      "speed": 1.45,
      "battery_voltage": 14.82,
      "pitch": 1.25,
      "roll": -0.85,
      "yaw": 120.4,
      "drive_mode": "MANUEL",
      "lidar_connected": true,
      "pos_x": 4.12,
      "pos_y": -2.35,
      "lidar_points": [[0.5, 1.2], [1.1, -0.4], [-0.8, 0.9]]
    }
    ```
*   **Kamera Yayınları (Port: 5010, 5011, 5012 - UDP / MJPEG):**
    Her bir kamera için UDP portuna gelen ham JPEG kareleri yakalanır ve arayüzde çözülerek gösterilir.

---

## ⚙️ Yapılandırma (`src/config.py`)

Uygulamanın ağ ayarları, zaman aşımı süreleri ve varsayılan parametreleri `src/config.py` dosyası üzerinden kolayca değiştirilebilir:

| Değişken Adı | Varsayılan Değer | Açıklama |
|---|---|---|
| `VEHICLE_IP` | `192.168.1.100` | Aracın statik ağ üzerindeki IP adresi |
| `VEHICLE_CMD_PORT` | `5000` | Araca komutların gönderildiği UDP portu |
| `TELEMETRY_LISTEN_PORT` | `5001` | Telemetri verisinin dinlendiği UDP portu |
| `HEARTBEAT_LISTEN_PORT` | `5002` | Watchdog sinyallerinin gönderildiği port |
| `HEARTBEAT_INTERVAL_MS` | `100` | Watchdog sinyal gönderim periyodu (ms) |
| `CAMERA_FORWARD_PORT` | `5010` | İleri yön kamerası UDP portu |
| `CAMERA_REVERSE_PORT` | `5011` | Geri yön kamerası UDP portu |
| `CAMERA_AIM_PORT` | `5012` | Nişan/Silah sistemi kamerası UDP portu |
| `DRIVE_SPEED` | `180` | Klavye ile sürüşte gönderilen varsayılan hız/açı genliği |
| `MAP_VIEW_RANGE` | `20.0` | LiDAR haritasının varsayılan yakınlaştırma ölçeği (metre) |

---

## 🎮 Klavye ile Kontroller

Ana pencere aktifken (odaklanmışken) aşağıdaki tuşları kullanarak aracı yönlendirebilirsiniz:

*   **W / S:** İleri / Geri sürüş
*   **A / D:** Sol / Sağ yönelim
*   **W+A / W+D:** İleri giderken dönüş yapma
*   **S+A / S+D:** Geri giderken dönüş yapma
*   **Tuş bırakıldığında:** Sıfır komutu (`linear: 0, angular: 0`) anında iletilerek araç durdurulur.

---

## 📝 Lisans ve Katkıda Bulunma

Bu proje yarışma standartları ve endüstriyel standartlar göz önüne alınarak temiz kod mimarisi (Clean Code) ve nesne yönelimli programlama (OOP) prensiplerine sadık kalınarak geliştirilmiştir. Katkıda bulunmak için lütfen bir *Pull Request* açın veya karşılaştığınız sorunları *Issues* bölümünden bildirin.
