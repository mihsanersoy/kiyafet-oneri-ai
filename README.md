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
- 📜 **Yardım, Yasal Altyapı & Açık Rıza Yönetimi (`user_consents`):**
  - Mobil ve Web için **tekil içerik kaynağından** (`mobile/assets/legal/legal_content.json`) beslenen çevrimdışı Gizlilik Politikası, KVKK Aydınlatma Metni, Kullanım Koşulları, 13 soruluk akordeon SSS, düzenlenebilir hata önizlemeli Destek ekranı ve Hakkında/Açık Kaynak Lisansları (`showLicensePage`).
  - Kayıt sırasında önceden işaretli olmayan ayrı onay kutuları ve Profil ekranından geri çekilebilen Google Gemini açık rızası (rızası kapalı kullanıcıların verileri Gemini'ye gönderilmeden yerel öneri motoruyla işlenir).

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
├── app/                            # Next.js App Router sayfaları (/, /gizlilik, /kvkk, /kosullar, /sss, /destek)
├── components/
│   ├── LegalPageShell.tsx          # Web yasal/SSS/destek sayfaları için ortak düzen bileşeni
│   └── UserPreferenceForm.tsx      # Web arayüzü, 81 İl Combobox, Termal Hafıza, Gece/Gündüz animasyonları ve footer
├── lib/
│   └── legalContent.ts             # Web için tekil kaynak JSON (legal_content.json) yükleyici
├── mobile/                         # Flutter Mobil Uygulaması (v1.7.0)
│   ├── android/                    # AndroidManifest, network_security_config ve raw bildirim sesleri
│   ├── assets/                     # Logo, bildirim sesleri ve tekil kaynak legal_content.json
│   ├── lib/
│   │   ├── core/
│   │   │   ├── background/         # Ani hava değişimi kontrolcüsü
│   │   │   ├── legal/              # LegalConfig yer tutucuları ve çevrimdışı içerik yükleyici
│   │   │   ├── network/            # ApiClient (Dio, Render HTTPS bağlantısı, JWT Refresh Interceptor)
│   │   │   ├── notifications/      # LocalNotificationService
│   │   │   ├── storage/            # SecureStorageService
│   │   │   ├── theme/              # Carrara & Oniks Mermer Teması ve MarbleBackgroundPainter
│   │   │   └── widgets/            # WeatherAnimatedBackground (Gece/Gündüz) & GlobalLocationAutocomplete
│   │   ├── features/
│   │   │   ├── auth/               # AuthService (Kayıt, OTP Doğrulama, Giriş, Profil, Rıza & Hesap Silme)
│   │   │   ├── legal/              # Yardım ve Yasal ekranları (SSS, Destek, Hakkında, Açık Rıza Yönetimi)
│   │   │   ├── onboarding/         # 6 Adımlı Tanıtım Eğitimi (OnboardingScreen & Vektör İllüstrasyonlar)
│   │   │   ├── routine/            # RoutineService (Kombin, 16 Günlük Seyahat Valizi, Hızlı Hava, Rutinler)
│   │   │   └── scenario/           # ScenarioListScreen (Arama, Tekli ve Toplu Senaryo Silme)
│   │   └── main.dart               # Ana uygulama akışı, Kombin/Seyahat/Hava sekmeleri ve Profilim ekranı
│   └── pubspec.yaml                # Flutter bağımlılıkları ve sürüm (1.7.0+7)
├── public/                         # Web statik dosyaları ve sesler
├── database.py                     # PostgreSQL / SQLite ORM modelleri (User, UserConsent, UserRoutine, UserCustomRoutine, EmailOTP, UserScenario)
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
*(İmzalı Release APK ve AAB üretimi için [RELEASE.md](./RELEASE.md) rehberine bakabilirsiniz).*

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
| `GET` / `POST` | `/consents/me` | KVKK Aydınlatma Metni beyanı ve Google Gemini açık rıza durumunu görüntüleme / geri çekme |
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

---

## 🚧 Ürünleştirme Yol Haritası & Bilinen Eksiklikler (Ticari Yayın Öncesi)

OptiWear şu an **kapalı test / prototip (MVP)** aşamasındadır. Projenin bireysel test ortamından çıkıp **ticari, halka açık ve mağaza standartlarında bir ürüne** dönüşebilmesi için tamamlanması gereken yazılım, mağaza ve hukuk/şirket gereksinimleri aşağıda şeffaf biçimde listelenmiştir:

### 1. ⚖️ Hukuki ve Kurumsal Gereksinimler (Avukat & Şirket Bünyesi Gerektirenler)
Bireysel geliştirici tarafından tek başına kesin karara bağlanamayacak, ticari yayın öncesinde **bilişim hukukçusu ve/veya tüzel kişilik (şirket)** gerektiren başlıklar:

- **Şirketleşme, Resmi İletişim ve Veri Sorumlusu Bilgileri:** Gelir modeli (reklam/abonelik) veya geniş ölçekli ticari yayına geçildiğinde şahıs/sermaye şirketi kurulması, resmi tebligat adresi, MERSİS/VKN, kurumsal destek e-postası ve yanıt süresi taahhütlerinin `mobile/assets/legal/legal_content.json` ve `legal_config.dart` içindeki yer tutuculara (`DESTEK_EPOSTA`, `VERI_SORUMLUSU_ILETISIM` vb.) işlenmesi.
- **Marka Tescili ve İsim Hakkı (TÜRKPATENT):** `OptiWear` adı şu an tescilsiz bir proje adıdır. Ticari lansman öncesi marka benzerlik araştırması (9 ve 42. sınıflar) yapılmalı; tescil mümkün değilse uygulama adı, alan adı ve Android `applicationId` (`app.optiwear.optiwear_mobile`) mağaza yayınından önce kesinleştirilmelidir.
- **KVKK / GDPR Hukuki İncelemesi:** Uygulama içindeki Gizlilik Politikası, KVKK Aydınlatma Metni ve Kullanım Koşulları teknik işleyişe uygun taslaklardır; hukuki geçerlilik için bir avukat tarafından incelenip onaylanmalıdır.
- **Yurt Dışına Veri Aktarımı (KVKK md. 9 - 2024 Değişiklikleri):** Sunucu (Render), veritabanı (Neon PostgreSQL) ve yapay zeka (Google Gemini) altyapılarının yurt dışında bulunması nedeniyle; yalnızca AI aktarımı değil, temel hesap verilerinin yurt dışı bulutta saklanması için Standart Sözleşme (SCC) / açık rıza / Türkiye veya AB veri merkezi kurgusunun hukuken doğrulanması.
- **Boy/Kilo/Terleme Verilerinin Niteliği (KVKK md. 6) ve Yaş Sınırı:** Boy, kilo, VKE ve terleme eğilimi verilerinin "özel nitelikli kişisel veri (sağlık verisi)" sayılıp sayılmayacağının hukuki görüşle netleştirilmesi; 18 yaş altı / çocuk kullanıcılar için yaş doğrulama politikasının belirlenmesi.
- **KVKK Veri Envanteri, Saklama-İmha Politikası ve VERBİS:** Kurumsal ölçeğe ulaşıldığında kişisel veri işleme envanteri, periyodik imha takvimi ve resmi başvuru yanıt süreçlerinin (30 gün yasal süre) prosedüre bağlanması.

### 2. 💻 Yazılım, Güvenlik ve Altyapı Eksiklikleri
Halka açık üretim (production) ortamı öncesinde geliştirilmesi gereken teknik başlıklar:

- **Gerçek E-Posta (Transactional Mail) Servisi ve OTP Güvenliği:** Test aşamasında SMTP ayarsızken 6 haneli doğrulama kodu kolaylık amacıyla API yanıtındaki `mesaj` alanında ve sunucu loglarında gösterilmektedir. Halka açık yayında **Resend, SendGrid veya AWS SES** gibi HTTP tabanlı bir e-posta sağlayıcısı bağlanmalı; OTP kodunun HTTP yanıtında dönmesi ve loglara yazılması **kesinlikle kaldırılmalıdır**.
- **Şifremi Unuttum (Password Reset) Akışı:** Mevcut sürümde şifresini unutan kullanıcı için e-posta/OTP doğrulamalı kendi kendine şifre sıfırlama uç noktası ve mobil ekranı bulunmamaktadır.
- **Soğuk Başlangıç (Cold Start), `/health` ve Otomatik Yeniden Deneme:** Ücretsiz Render planında sunucu 15 dakika sonra uykuya dalmaktadır (35–45 sn uyanma süresi). Üretimde kesintisiz (always-on) sunucu planına geçilmeli, hafif bir `/health` uç noktası eklenmeli ve mobil istemcide (`ApiClient`) ağ hataları için otomatik retry ile *"Sunucu uyanıyor..."* durum bildirimi eklenmelidir.
- **Dağıtık Rate Limiter ve Önbellek (Redis):** Mevcut hız sınırlandırıcı (`SlidingWindowRateLimiter`) ve hava durumu önbelleği (`_WEATHER_CACHE`) tek süreç belleğinde (RAM) tutulduğu için çoklu worker/instance ölçeklemesinde Redis'e taşınmalıdır.
- **Veritabanı Migration Altyapısı (Alembic):** Mevcut `init_db()` başlangıçta `create_all` ve temel `ALTER TABLE` kontrolleri yapmaktadır; üretimde geriye dönük güvenli şema değişiklikleri için **Alembic** migration yapısına geçilmelidir.
- **Gözlemlenebilirlik, Hata İzleme ve Yedekleme:** Mobil ve backend çökme/hata takibi için **Sentry / Firebase Crashlytics** entegrasyonu, yapısal loglama ve otomatik veritabanı yedekleme (point-in-time recovery) politikası kurulmalıdır.
- **Otomatik Test Paketi (CI Test Suite):** Backend (`pytest`) ve Flutter (`flutter test` / widget testleri) için her PR ve push'ta çalışan otomatik test kapsamı oluşturulmalıdır.
- **Web Arayüzünde Hesap Senkronizasyonu:** Next.js web uygulaması şu an üyeliksiz/misafir modunda çalışmaktadır; mobildeki hesap, profil ve rutinlerin web üzerinden de yönetilebilmesi için web arayüzüne kimlik doğrulama akışı eklenebilir.

### 3. 📱 Mağaza Yayını (Google Play & App Store) Gereksinimleri
Uygulama mağazalarına gönderim öncesinde tamamlanması gereken dağıtım adımları:

- **Google Play `targetSdkVersion` Gereksinimi:** Mevcut CI yapılandırmasında `targetSdk = 34` kullanılmaktadır; Google Play Console'a ilk `.aab` yüklemesi yapılmadan önce güncel zorunlu seviye olan **API 35 (Android 15)** değerine yükseltilmelidir.
- **`android/` Klasörünün Kalıcı Tutulması ve R8/ProGuard:** `.github/workflows/build-safe-apk.yml` içindeki her derlemede `rm -rf android` + `flutter create .` yaklaşımı yerine `android/` dizini repoda kalıcı hale getirilmeli; uygulama boyutunu küçültmek ve kodu korumak için `minifyEnabled true` / `shrinkResources true` açılıp `proguard-rules.pro` kuralları (`dio`, `flutter_local_notifications`, `res/raw` sesleri) test edilmelidir.
- **iOS Desteği ve Apple Store Hattı:** Şu an yalnızca Android (APK/AAB) derlenmektedir; iOS yayını için macOS CI ortamı, APNs bildirim izinleri, Xcode imzalama profilleri ve Apple Developer hesabı gerekir.
- **Mağaza Hesapları ve Yayın Politikaları:** Google Play Developer hesabı, Play App Signing kurulumu, **Veri Güvenliği (Data Safety)** beyan formu, yaş derecelendirmesi (IARC), mağaza görselleri/tanıtım metinleri ve bireysel Play hesapları için zorunlu olan 14 günlük kapalı test (testçi kotası) süreci.
- **Git Geçmişi Temizliği (İsteğe Bağlı Güvenlik Hijyeni):** Önceki test commit'lerinden birinde (`2ae4e7d`) deneme amaçlı eklenip sonradan kaldırılan eski `mobile/optiwear_release.jks` anahtar dosyası git geçmişinde yer almaktadır (canlı APK'lar bu anahtarla değil, GitHub Secrets'taki yeni üretim anahtarıyla imzalanmaktadır). Repo uzun vadede açık kaynak kalacaksa `git filter-repo` ile eski test dosyasının git geçmişinden tamamen temizlenmesi önerilir.
