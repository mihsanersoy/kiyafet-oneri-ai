<p align="center">
  <img src="./public/logo.png" alt="OptiWear Logo" width="140" />
</p>

# 🌤️🧥 OptiWear - Akıllı Hava Durumu, Seyahat Valizi ve Kişiselleştirilmiş Giyim AI (Web & Mobil v1.7.0)

> **Klasik hava durumu uygulamaları sadece gökyüzüne bakar; OptiWear ise seni, terleme eğilimini, konumunun yerel saatini ve geçmiş deneyimlerini tanır.**

Klasik hava durumu servisleri *"Hava 10°C, mont giyin"* der ve geçer. Ancak gerçek dünyada **10°C**, herkes için aynı hissettirmez:
- Soğukta tempolu yürürken çabuk terleyen biri için kalın tek parça bir kazak veya ağır mont, 10 dakika içinde terleyip ardından rüzgarda üşümek demektir.
- Gece saat 23:40'ta gökyüzü açıkken *"Hava güneşli, güneş gözlüğünü al"* diyen bir sistem gerçeklikten kopuktur.
- Daha önce *"12 derecede yürüyüşte montla terledim"* veya *"Rüzgarlı havada ince ceketle üşüdüm"* diyen bir kullanıcının geçmiş deneyimleri dikkate alınmadığında yapay zeka sıradan öneriler üretir.

**OptiWear**; kullanıcının fiziksel profilini (**Boy, Kilo, Soğukta Hareket Edince Çabuk Terleme Eğilimi**), konumun yerel saatine duyarlı meteoroloji verilerini (**Hissedilen Sıcaklık, Rüzgar Hızı/Hamlesi, Nem, Yağış, WMO Kodu, Gece/Gündüz Farkındalığı**) ve **Kişisel Termal Hafızası'nı (`user_scenarios`)** bir araya getirerek **Google Gemini AI** ile sade, doğal bir Türkçe kullanarak kat kat giyim, ayakkabı ve ekipman önerisi sunar.

---

## ✨ Öne Çıkan Özellikler (v1.7.0)

- 📱 **Flutter Mobil Uygulaması (Android Release APK & AAB) & Next.js Web Arayüzü:**
  - **Carrara (Açık) & Oniks (Koyu) Mermer Tasarım Sistemi:** Prosedürel mermer damar dokusu (`MarbleBackgroundPainter`), yarı saydam mermer kartlar ve WCAG AA kontrast uyumlu sıcaklık renk skalası.
  - **6 Adımlı İnteraktif Tanıtım Eğitimi (Onboarding):** Kullanıcı bazlı ilk girişte (veya Profilim ekranından tekrar açılabilen) özel vektör çizimli uygulama rehberi.
- 🌙 **Gece / Gündüz ve Yerel Saat Farkındalığı:**
  - Open-Meteo `timezone=auto` entegrasyonu ile sunucu (UTC) saatine değil, aranan konumun gerçek **yerel saatine (`yerel_saat`)** ve **gün dilimine (`sabah`, `öğleden sonra`, `akşam`, `gece`)** göre analiz yapar.
  - Gece açık gökyüzünde `"Güneşli"` yerine **`"Açık Gece"`** (WMO 0/1) veya **`"Bulutlu Gece"`** (WMO 2/3) etiketi gösterir; arka plan animasyonunu güneş ışınları yerine koyu gece gökyüzü, soluk ay ve parıldayan yıldızlara dönüştürür.
  - Gece saatlerinde güneş gözlüğü veya şapka önermez; gece serinliğine uygun dış kat ve ayakkabı önerir.
- 🧳 **16 Günlük Seyahat Valizi & Bavul Hazırlama Modu (`POST /recommendation/travel`):**
  - Gidilecek şehir/ilçe ve tarih aralığı (bugünden itibaren en fazla **16 gün**) için günlük en düşük/en yüksek sıcaklık, rüzgar ve yağış tahminlerini çeker.
  - Seyahate özel yapay zeka talimatıyla (`TRAVEL_SYSTEM_INSTRUCTION`) genel hava özetini, **`Bavula koy:`** maddelerini ve yalnızca farklı/yağışlı günleri gruplayan **`Dikkat edilecek günler:`** uyarılarını üretir.
- 🏃 **Terleme Eğilimi & Sade Türkçe Öneri Motoru:**
  - *"Soğukta hareket edince çabuk terler misin?"* anahtarı `"Evet"` olduğunda, soğukta bile tek kalın parça yerine kolay çıkarılıp giyilebilen **üç kat (iç kat, fermuarlı orta kat, koruyucu dış kat)** giyimi ve iç katta teri tutan pamuklu yerine nemi dışarı taşıyan çabuk kuruyan sentetik veya merino yün kumaşı önerir.
  - Teknik veya yabancı terimler (*"soğan sistemi"*, *"layering"*, *"wind-chill"*, *"VKE"*, *"Gore-Tex"*) yasaklanmıştır; bir arkadaşın anlatacağı kadar sade ve kısa cümleler kurulur.
- 🌍 **Hibrit Uluslararası & İlçe Konum Arama (`GET /locations/search`):**
  - **Open-Meteo Geocoding + OpenStreetMap Nominatim + Büyükşehir İlçe Dizini** hibrit mimarisiyle hem dünya şehirlerini (`Berlin Mitte`, `Paris`, `Tokyo`) hem de Türkiye'nin tüm il ve ilçelerini (`Samsun Atakum`, `İlkadım`, `Tekkeköy`, `Kadıköy`) Türkçe karakter duyarsız olarak bulur.
- 🧠 **Kişisel Termal Hafıza & Toplu Senaryo Yönetimi (`/scenarios`):**
  - Kullanıcının geçmiş giyim deneyimleri PostgreSQL (Neon.tech) veya yerel SQLite (`scenarios.db`) veritabanında saklanır.
  - Mobil uygulamada tam ekran **Senaryo Listesi**, arama/filtreleme, tekli silme ve çoklu seçimle toplu silme (`POST /scenarios/bulk-delete`) özellikleri bulunur.
- ⏰ **Özel Günlük Rutinler & Sesli Bildirimler (`/routines/custom`):**
  - Sabah uyanma, işe gidiş veya akşam yürüyüşü için gün ve saat seçimi; rutinden seçilen dakika kadar önce (5–120 dk) 3-4 cümlelik kişisel kombin özetiyle özel sesli (`routine_alert.mp3`) yerel bildirim kurulumu.

---

## 🛠️ Mimari ve Teknolojiler

### 📱 Mobil (Flutter)
- **Flutter 3.24+ & Dart 3** – Android (Release APK & AAB)
- **Dio + JWT Auto-Refresh Interceptor** – 401 durumunda `refresh_token` ile kesintisiz oturum yenileme
- **Flutter Secure Storage** – JWT token ve fiziksel profil tercihlerinin cihazda şifreli saklanması
- **Flutter Local Notifications** – Özel sesli zamanlanmış rutin ve ani hava değişimi bildirimleri
- **GitHub Actions CI/CD** – GitHub Secrets (`KEYSTORE_BASE64`) ile imzalı Release APK & AAB üretimi ve `apksigner` SHA-256 doğrulaması

### 💻 Web (Next.js)
- **Next.js (App Router) & React 18 + TypeScript**
- **Tailwind CSS** – Glassmorphism ve gece/gündüz duyarlı 6 canlı CSS hava durumu arka plan animasyonu

### ⚙️ Backend & Güvenlik (FastAPI)
- **Python & FastAPI + Uvicorn** – Canlı sunucu: `https://kiyafet-oneri-ai.onrender.com`
- **SQLAlchemy 2.0+ & PostgreSQL (Neon) / SQLite (`scenarios.db`)** – Otomatik tablo ve şema göçü (`init_db()`)
- **Argon2id / Scrypt + Fernet (AES-128-CBC + HMAC-SHA256) + HS256 JWT** – Şifre özetleme, telefon numarası (PII) şifreleme, 6 haneli e-posta OTP doğrulaması ve kayan pencereli (Sliding Window) IP Rate Limiter
- **Google Gemini API + Open-Meteo + MET Norway (`api.met.no`) + OpenWeatherMap** – Çok kademeli yedekli yapay zeka ve meteoroloji zinciri

---

## 📁 Proje Dizin Yapısı

```text
Proje2/ (OptiWear)
├── .github/workflows/
│   └── build-safe-apk.yml          # İmzalı Release APK & AAB derleyici ve GitHub Release iş akışı
├── app/                            # Next.js App Router sayfaları (layout.tsx, page.tsx, globals.css)
├── components/
│   └── UserPreferenceForm.tsx      # Web arayüzü, 81 İl Combobox, Termal Hafıza ve Gece/Gündüz CSS animasyonları
├── mobile/                         # Flutter Mobil Uygulaması (v1.7.0)
│   ├── android/                    # AndroidManifest, network_security_config ve raw bildirim sesleri
│   ├── assets/                     # Logo ve özel bildirim sesleri (routine_alert.mp3, weather_shift_alert.mp3)
│   ├── lib/
│   │   ├── core/
│   │   │   ├── background/         # Ani hava değişimi kontrolcüsü
│   │   │   ├── network/            # ApiClient (Dio, Render HTTPS bağlantısı, JWT Refresh Interceptor)
│   │   │   ├── notifications/      # LocalNotificationService
│   │   │   ├── storage/            # SecureStorageService
│   │   │   ├── theme/              # Carrara & Oniks Mermer Teması ve MarbleBackgroundPainter
│   │   │   └── widgets/            # WeatherAnimatedBackground (Gece/Gündüz) & GlobalLocationAutocomplete
│   │   ├── features/
│   │   │   ├── auth/               # AuthService (Kayıt, 6 Haneli OTP Doğrulama, Giriş, Profil, Hesap Silme)
│   │   │   ├── onboarding/         # 6 Adımlı Tanıtım Eğitimi (OnboardingScreen & Vektör İllüstrasyonlar)
│   │   │   ├── routine/            # RoutineService (Kombin, 16 Günlük Seyahat Valizi, Hızlı Hava, Rutinler)
│   │   │   └── scenario/           # ScenarioListScreen (Arama, Tekli ve Toplu Senaryo Silme)
│   │   └── main.dart               # Ana uygulama akışı, Kombin/Seyahat/Hava sekmeleri ve Profilim ekranı
│   └── pubspec.yaml                # Flutter bağımlılıkları ve sürüm (1.7.0+7)
├── public/                         # Web statik dosyaları ve sesler
├── database.py                     # PostgreSQL / SQLite ORM modelleri (User, UserRoutine, UserCustomRoutine, EmailOTP, UserScenario)
├── security.py                     # Argon2id/Scrypt, Fernet PII şifreleme, JWT motoru ve Rate Limiter
├── main.py                         # FastAPI sunucusu, Gece/Gündüz & Seyahat Gemini AI motoru ve uç noktalar
├── render.yaml                     # Render.com bulut dağıtım şablonu
├── Procfile                        # Bulut sunucu başlangıç komutu
├── RELEASE.md                      # İmzalı Release APK/AAB ve GitHub Secrets yayın rehberi
├── requirements.txt                # Python bağımlılıkları
└── .env.example                    # Örnek ortam değişkenleri şablonu
```

---

## 🚀 Kurulum ve Çalıştırma

### 1️⃣ Ortam Değişkenlerini Tanımlayın (`.env`)
`.env.example` dosyasını kopyalayarak `.env` oluşturun:
```bash
cp .env.example .env
```
Temel değişkenler:
```env
# Google AI Studio'dan alınan Gemini API Anahtarı
GEMINI_API_KEY=your_gemini_api_key_here

# PostgreSQL Bağlantısı (Boş bırakılırsa yerel SQLite scenarios.db kullanılır)
# SQLAlchemy 2.1+ için postgresql+psycopg2:// ile başlamalıdır:
DATABASE_URL=postgresql+psycopg2://kullanici:sifre@host/veritabani?sslmode=require

# Güvenlik Anahtarları (32+ karakter rastgele güçlü anahtarlar)
JWT_SECRET_KEY=replace_with_a_strong_256_bit_secret_key_here
PII_ENCRYPTION_KEY=replace_with_32_byte_base64_fernet_key_here
```

### 2️⃣ Backend (FastAPI) Sunucusunu Başlatın
```powershell
python -m venv venv
.\venv\Scripts\activate
pip install -r requirements.txt
python -m uvicorn main:app --port 8001 --reload
```
- 🌐 **Yerel API:** `http://127.0.0.1:8001` (Swagger UI: `http://127.0.0.1:8001/docs`)
- ☁️ **Canlı Render API:** `https://kiyafet-oneri-ai.onrender.com`

### 3️⃣ Mobil Uygulamayı (Flutter) Çalıştırın
```powershell
cd mobile
flutter pub get
flutter run
```
*(İmzalı Release APK ve AAB üretimi için [RELEASE.md](file:///c:/Users/memet/Desktop/Proje2/RELEASE.md) rehberine bakabilirsiniz).*

### 4️⃣ Web Arayüzünü (Next.js) Çalıştırın
```bash
npm install
npm run dev
```
- 🖥️ **Web Arayüzü:** `http://localhost:3000`

---

## 📡 Temel API Uç Noktaları

| Metot | Uç Nokta | Açıklama |
| :--- | :--- | :--- |
| `POST` | `/auth/register` | Yeni kullanıcı kaydı ve 6 haneli OTP doğrulama kodu üretimi |
| `POST` | `/auth/verify-email` | 6 haneli OTP kodunu doğrular ve JWT Access + Refresh Token döner |
| `POST` | `/auth/login` | E-posta ve şifre ile güvenli giriş (Rate-Limit: 5/dk) |
| `POST` | `/auth/refresh` | Refresh Token ile oturum yenileme |
| `GET` / `PUT` | `/auth/me` | Kullanıcı profilini ve varsayılan konumunu görüntüleme / güncelleme |
| `PATCH` / `DELETE` | `/auth/account` | Hesabı dondurma (Soft-Delete) veya kalıcı olarak silme (Hard-Delete) |
| `POST` | `/get-recommendation` | Gece/gündüz, yerel saat, terleme eğilimi ve termal hafıza ile anlık kombin önerisi |
| `POST` | `/recommendation/travel` | **16 güne kadar** çok günlük seyahat valizi ve bavul listesi üretimi |
| `GET` | `/locations/search` | Hibrit (Open-Meteo + Nominatim + İlçe Dizini) uluslararası ve ilçe konum arama |
| `GET` | `/weather/current` | Gemini AI çağırmadan yerel saat, gün dilimi ve etiketle hızlı anlık hava durumu |
| `GET` | `/weather/hourly-alert` | Önümüzdeki 12 saat için ani sıcaklık/yağış değişimi uyarısı |
| `GET` / `POST` / `DELETE` | `/scenarios` | Kişisel termal hafıza senaryolarını listeleme, ekleme ve silme |
| `POST` | `/scenarios/bulk-delete` | Seçilen senaryoları tek işlemde toplu silme |
| `GET` / `PUT` | `/routines/me` | Günlük rutin ve fiziksel profil (`boy`, `kilo`, `terleme_egilimi`) senkronizasyonu |
| `GET` / `POST` / `PATCH` / `DELETE` | `/routines/custom` | Özel günlük rutinler ve bildirim özeti yönetimi |

---

## 🔒 Güvenlik & Gizlilik
- Gerçek API anahtarları (`.env`), yerel veritabanı dosyaları (`*.db`, `*.sqlite3`) ve Android imzalama anahtarları (`*.jks`, `*.keystore`, `key.properties`) `.gitignore` ile korunmaktadır ve depoya dahil edilmez.
