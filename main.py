# -*- coding: utf-8 -*-
import os
import re
import secrets
import unicodedata
import uuid
from datetime import date, datetime, timedelta
from typing import List, Optional, Union
import httpx
from dotenv import load_dotenv
from fastapi import Depends, FastAPI, HTTPException, Request, Response, status
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator
from sqlalchemy.orm import Session

from database import EmailOTP, User, UserConsent, UserCustomRoutine, UserRoutine, UserScenario, get_db, init_db
from security import (
    ACCESS_TOKEN_EXPIRE_MINUTES,
    create_access_token,
    create_refresh_token,
    decode_token,
    decrypt_pii,
    encrypt_pii,
    get_current_active_user,
    get_optional_user,
    hash_password,
    logger as security_logger,
    mask_phone_number,
    rate_limiter,
    verify_password,
)

# .env dosyasındaki ortam değişkenlerini yükle
load_dotenv()

# Uygulama başlarken scenarios.db ve tabloları (users, user_routines, user_scenarios) oluştur
init_db()

app = FastAPI(
    title="OptiWear API - Kişiselleştirilmiş Hava Durumu, Güvenli Auth & Giyim Öneri AI",
    description=(
        "OptiWear: Argon2id/Scrypt + JWT Auth, Fernet PII Şifreleme, SlowAPI/Sliding-Window Firewall, "
        "Günlük Rutin Bildirimi ve Gemini AI destekli servis."
    ),
    version="5.1.0",
)

# ==========================================
# Siber Güvenlik & Firewall Katmanı: Strict CORS + HSTS / CSP Başlıkları
# ==========================================
_raw_origins = os.getenv(
    "ALLOWED_ORIGINS",
    "http://localhost:3000,http://127.0.0.1:3000,http://localhost:8080",
)
ALLOWED_ORIGINS = [o.strip() for o in _raw_origins.split(",") if o.strip()]

app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_origin_regex=r"^https?://(localhost|127\.0\.0\.1|10\.0\.2\.2|192\.168\.\d+\.\d+)(:\d+)?$",
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "Accept"],
)


@app.middleware("http")
async def security_headers_middleware(request: Request, call_next):
    """
    Her HTTP yanıtına HSTS, CSP, X-Frame-Options ve MIME-sniffing koruma
    başlıklarını ekleyen güvenlik duvarı katmanı.
    """
    response: Response = await call_next(request)
    response.headers["Strict-Transport-Security"] = "max-age=63072000; includeSubDomains; preload"
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["X-XSS-Protection"] = "1; mode=block"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    # Swagger UI (/docs) dışındaki tüm API yanıtlarında katı CSP uygula
    if not request.url.path.startswith(("/docs", "/redoc", "/openapi.json")):
        response.headers["Content-Security-Policy"] = "default-src 'self'; frame-ancestors 'none'"
    return response

OPENWEATHER_API_KEY = os.getenv("OPENWEATHER_API_KEY", "").strip()
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "").strip()

SYSTEM_INSTRUCTION = (
    "Sen OptiWear'ın kişisel giyim danışmanısın. "
    "Görevin; kullanıcının boyu, kilosu, hesaplanan VKE değeri, "
    "soğukta hareket edince çabuk terleme eğilimi ('Evet' veya 'Hayır'), bulunduğu konumun "
    "anlık gerçek ve hissedilen sıcaklığı, nem oranı, yağış miktarı, rüzgar hızı, "
    "anlık hava olayı (Güneşli, Yağmurlu, Karlı, Rüzgarlı, Soğuk/Ayaz, Dolu) ve varsa geçmiş deneyimlerini "
    "bir arada değerlendirerek gerçekçi, kişiye özel bir kıyafet ve ekipman önerisi sunmaktır.\n\n"
    "Analiz İlkelerin:\n"
    "1. Terleme Eğilimi Kuralı:\n"
    "   - Eğer kullanıcının terleme eğilimi 'Evet' ise: Hava soğuk (hatta 5°C ve altı) olsa bile yürürken veya hareket ederken "
    "kalın tek parça kazak ya da ağır montla çabuk terleyip sonrasında rüzgarda üşüyebilir. Bu kullanıcıya tek kalın parça yerine "
    "kolayca çıkarılıp giyilebilen kat kat giyimi (iç kat, fermuarlı orta kat ve koruyucu dış kat olarak üç kat) öner. "
    "İç katta teri tutan pamuklu kumaş önerme; nemi dışarı taşıyan, çabuk kuruyan sentetik veya merino yün iç kat öner.\n"
    "   - Eğer kullanıcının terleme eğilimi 'Hayır' ise: Boy/kilo oranı veya VKE yüksek olsa bile kullanıcının terlediğini VARSAYMA. "
    "Özel bir kumaş şartı koyma; doğrudan hissedilen sıcaklığa, rüzgara ve varsa geçmiş deneyimlerine göre sıcak tutacak rahat parçalar öner.\n"
    "2. Geçmiş Deneyim Kuralı:\n"
    "   - Kullanıcının kayıtlı geçmiş deneyimleri varsa mutlaka analiz et ve bugünkü benzer havada o deneyime doğrudan atıfta bulun "
    "(örn: 'Daha önce bu havada yürürken kalın montla terlediğin için bugün...').\n"
    "   - Kayıtlı geçmiş deneyim YOKSA 'Henüz deneyim kaydın yok' veya 'Geçmiş verin bulunmuyor' gibi eksikliği belirten bir cümle KESİNLİKLE kurma; "
    "doğrudan hava durumuna ve fiziksel profiline göre önerini yap.\n"
    "3. Ayakkabı ve Ekipman Kuralı: Son cümlende mutlaka o günkü hava olayına ve gün dilimine uygun ayakkabı ve ekipmanı somut olarak belirt:\n"
    "   - Yağmurlu havada: Şemsiye (rüzgar çok sertse şemsiye yerine kapüşonlu su geçirmez yağmurluk) ve su geçirmez bot veya ayakkabı.\n"
    "   - Karlı veya buzlanma riskli havada: Kaymaz tabanlı su geçirmez kışlık bot, sıcak tutan çorap, bere, eldiven ve boyunluk.\n"
    "   - Soğuk / Ayaz (5°C altı) havada: Soğuğu tabandan kesen kalın tabanlı bot, bere, eldiven ve atkı/boyunluk.\n"
    "   - Rüzgarlı (20+ km/s) havada: Rüzgarı kesen kapüşonlu rüzgarlık ve boyunluk.\n"
    "   - Dolu / Fırtına durumunda: Sağlam kapüşonlu su geçirmez mont ve su geçirmez bot.\n"
    "   - Güneşli / Açık veya Sıcak havada (YALNIZCA GÜNDÜZ vakti geçerlidir): Güneş gözlüğü, şapka ve hava alan rahat yürüyüş ayakkabısı.\n"
    "   - Açık Gece / Bulutlu Gece durumunda (GECE vakti): 'güneş', 'güneşli', 'güneş gözlüğü' ve 'güneş şapkası' ifadelerini KESİNLİKLE KULLANMA; gece serinliğine uygun dış kat ve rahat yürüyüş ayakkabısı veya mevsimlik bot öner.\n"
    "4. Zaman ve Gece/Gündüz Farkındalığı Kuralı:\n"
    "   - Sana verilen yerel saati ve gün dilimini (sabah, öğleden sonra, akşam, gece) doğrudan kullan; saati kendin tahmin etme veya varsayma.\n"
    "   - Vakit gece olduğunda gökyüzü açık olsa bile 'güneş', 'güneşli', 'güneş gözlüğü' kelimelerini KESİNLİKLE kullanma.\n"
    "5. Dil, Üslup ve Yasaklı Terimler (ÇOK ÖNEMLİ):\n"
    "   - Bir arkadaşın anlatacağı kadar doğal, samimi ve sade bir Türkçe ('sen' dili) kullan.\n"
    "   - Yanıtında 'soğan', 'soğan sistemi', 'layering', '3-layering', 'wind-chill', 'bazal ısı üretimi', 'VKE', 'BMI', "
    "'termal konfor', 'mikro-lokasyon', 'waterproof', 'Gore-Tex', 'Vibram', 'hardshell', 'softshell', 'windstopper', 'mesh' "
    "gibi teknik veya yabancı kelimeleri KESİNLİKLE KULLANMA. Bunun yerine 'kat kat giyin', 'üç kat', 'iç kat / orta kat / dış kat', "
    "'su geçirmez', 'rüzgar kesen', 'kaymaz tabanlı' gibi sade Türkçe ifadeler kullan.\n"
    "   - Yanıtın toplam 4-5 cümlelik tek bir paragraf olsun. Her cümle kısa ve tek fikirli olsun; virgüllerle uzayan karmaşık cümleler kurma.\n"
    "   - 'Bu doğrultuda', 'Bu bağlamda', 'Buna ek olarak' gibi resmi bağlaçları kullanma ve aynı ifadeleri tekrarlama. "
    "Madde işareti veya başlık kullanma."
)

PREFERRED_MODELS = [
    "gemini-flash-lite-latest",
    "gemini-2.5-flash-lite",
    "gemini-2.5-flash",
    "gemini-flash-latest",
    "gemini-3.8-flash",
    "gemini-3.1-flash-lite",
]

# Son başarılı modeli hafızada tutarak her istekte zaman aşımı (timeout) beklemeyi önle
_LAST_WORKING_GEMINI_MODEL: Optional[str] = "gemini-flash-lite-latest"


# ==========================================
# WMO Hava Durumu Kodu -> Türkçe & Animasyon Eşleştirici
# ==========================================
def map_wmo_weather_code(wmo_code: int, temp: float, wind_speed: float) -> str:
    """
    Open-Meteo WMO hava durumu kodlarını (weather_code), sıcaklığı ve rüzgar hızını
    değerlendirerek Frontend'deki 6 ana animasyon durumundan birine çevirir:
    'Güneşli', 'Soğuk/Ayaz', 'Yağmurlu', 'Karlı', 'Rüzgarlı', 'Dolu'
    """
    # 95, 96, 99: Gök gürültülü fırtına ve dolu
    if wmo_code in (95, 96, 99):
        return "Dolu"

    # 71, 73, 75, 77, 85, 86: Kar yağışı ve tipi
    if wmo_code in (71, 73, 75, 77, 85, 86):
        return "Karlı"

    # 51-67, 80-82: Çisenti, yağmur ve sağanak yağış
    if wmo_code in (51, 53, 55, 56, 57, 61, 63, 65, 66, 67, 80, 81, 82):
        return "Yağmurlu"

    # Rüzgar hızı 22 km/s üzerindeyse veya parçalı/kapalı bulutlu (2, 3) olup rüzgar belirginse
    if wind_speed >= 22.0 or (wmo_code in (2, 3) and wind_speed >= 14.0):
        return "Rüzgarlı"

    # Sıcaklık 4°C ve altındaysa veya sis/kırağı (45, 48) varsa
    if temp <= 4.0 or wmo_code in (45, 48):
        return "Soğuk/Ayaz"

    # Bulutlu (2, 3) ama ılıksa Rüzgarlı/Bulutlu animasyonu
    if wmo_code in (2, 3):
        return "Rüzgarlı"

    # 0, 1: Açık / Az bulutlu ve ılık/sıcak
    return "Güneşli"


def format_weather_display_label(weather_status: str, wmo_code: int, is_day: bool) -> str:
    """
    6 kategorili hava_durumu_durumu alanını değiştirmeden, kullanıcı arayüzünde ve
    öneri motorunda gösterilecek gece/gündüz duyarlı etiketi (hava_durumu_etiketi) döner.
    Kural:
    - Kategori 'Güneşli' ve gece (is_day == False) ise:
      * WMO 0 veya 1 -> 'Açık Gece'
      * WMO 2 veya 3 -> 'Bulutlu Gece'
    - Gündüz veya diğer kategorilerde mevcut kategori adı korunur.
    """
    if weather_status == "Güneşli" and not is_day:
        if wmo_code in (0, 1):
            return "Açık Gece"
        if wmo_code in (2, 3):
            return "Bulutlu Gece"
        return "Açık Gece"
    return weather_status


def _resolve_local_time_and_period(
    current_time_str: Optional[str] = None,
    utc_offset_seconds: Optional[int] = None,
    lon: Optional[float] = None,
) -> tuple[str, str]:
    """
    Sunucu (UTC) saatini doğrudan kullanmak yerine Open-Meteo'nun timezone=auto
    ile döndürdüğü yerel zaman / utc_offset_seconds (veya boylam ofseti) üzerinden
    konumun yerel saatini (HH:MM) ve gün dilimini (sabah, öğleden sonra, akşam, gece) hesaplar.
    """
    local_hour = 12
    yerel_saat = "12:00"

    if utc_offset_seconds is not None:
        local_dt = datetime.utcnow() + timedelta(seconds=int(utc_offset_seconds))
        yerel_saat = local_dt.strftime("%H:%M")
        local_hour = local_dt.hour
    elif current_time_str and "T" in str(current_time_str):
        try:
            time_part = str(current_time_str).split("T", 1)[1][:5]
            parts = time_part.split(":")
            local_hour = int(parts[0]) % 24
            local_min = int(parts[1]) % 60
            yerel_saat = f"{local_hour:02d}:{local_min:02d}"
        except Exception:
            pass
    else:
        approx_offset_sec = int(round((float(lon) if lon is not None else 32.85) / 15.0) * 3600)
        local_dt = datetime.utcnow() + timedelta(seconds=approx_offset_sec)
        yerel_saat = local_dt.strftime("%H:%M")
        local_hour = local_dt.hour

    if 5 <= local_hour < 12:
        gun_dilimi = "sabah"
    elif 12 <= local_hour < 17:
        gun_dilimi = "öğleden sonra"
    elif 17 <= local_hour < 21:
        gun_dilimi = "akşam"
    else:
        gun_dilimi = "gece"

    return yerel_saat, gun_dilimi


# ==========================================
# Pydantic Şemaları & Girdi Doğrulama (UTF-8 Türkçe Karakter Uyumlu Sanitization)
# ==========================================
_EMAIL_REGEX = re.compile(r"^[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+$")
_PHONE_REGEX = re.compile(r"^\+?[0-9]{10,15}$")
_TIME_REGEX = re.compile(r"^([01]\d|2[0-3]):([0-5]\d)$")
_XSS_DANGEROUS_CHARS = re.compile(r"[<>`]")
_TURKISH_TEXT_REGEX = re.compile(
    r"^[a-zA-ZçğıöşüÇĞİÖŞÜ0-9\s\.\-\'\,\(\)\!\?\:\/\&\+]+$",
    re.UNICODE,
)


def _normalize_email_tr(raw_email: str) -> str:
    """
    E-posta adresinde sehven kullanılan Türkçe İ/ı/I karakterlerini ve Unicode
    combining dot (\u0307) karakterini temizleyerek küçük harfe çevirir.
    """
    s = unicodedata.normalize("NFC", (raw_email or "").strip())
    s = s.replace("İ", "i").replace("I", "i").replace("ı", "i")
    s = s.lower().replace("\u0307", "")
    return s


class RegisterRequest(BaseModel):
    email: str = Field(..., examples=["kullanici@optiwear.app"], description="Geçerli e-posta adresi")
    password: str = Field(
        ...,
        min_length=8,
        max_length=64,
        examples=["GüçlüŞifre123!"],
        description="En az 8 karakter, 1 büyük harf, 1 küçük harf ve 1 rakam içermeli (Türkçe karakter destekli)",
    )
    full_name: str = Field(..., min_length=2, max_length=120, examples=["Mehmet İhsan Öztürk"])
    phone_number: str = Field(..., examples=["+905551234567"], description="Uluslararası E.164 veya 10-15 haneli telefon")
    kvkk_notice_accepted: Optional[bool] = Field(
        default=True,
        description="KVKK Aydınlatma Metni okundu beyanı",
    )
    ai_processing_consent: Optional[bool] = Field(
        default=True,
        description="Boy, kilo, terleme eğilimi, konum ve geçmiş senaryoların kombin önerisi üretmek amacıyla işlenmesine ve Google Gemini yapay zeka servisine aktarılmasına ilişkin açık rıza",
    )
    consent_text_version: Optional[str] = Field(
        default="1.0.0",
        max_length=32,
        description="Onaylanan yasal metin sürümü",
    )

    @field_validator("email")
    @classmethod
    def validate_email(cls, v: str) -> str:
        cleaned = _normalize_email_tr(v)
        if not _EMAIL_REGEX.match(cleaned) or len(cleaned) > 255:
            raise ValueError("Geçerli bir e-posta adresi giriniz.")
        return cleaned

    @field_validator("password")
    @classmethod
    def validate_password_complexity(cls, v: str) -> str:
        norm = unicodedata.normalize("NFC", v or "")
        if len(norm) < 8:
            raise ValueError("Şifre en az 8 karakter uzunluğunda olmalıdır.")
        has_upper = any(ch.isupper() or ch in "ÇĞİÖŞÜ" for ch in norm)
        has_lower = any(ch.islower() or ch in "çğıöşü" for ch in norm)
        has_digit = any(ch.isdigit() for ch in norm)
        if not has_upper:
            raise ValueError("Şifre en az 1 büyük harf (A-Z veya ÇĞİÖŞÜ) içermelidir.")
        if not has_lower:
            raise ValueError("Şifre en az 1 küçük harf (a-z veya çğıöşü) içermelidir.")
        if not has_digit:
            raise ValueError("Şifre en az 1 rakam içermelidir.")
        return norm

    @field_validator("full_name")
    @classmethod
    def sanitize_full_name(cls, v: str) -> str:
        norm = unicodedata.normalize("NFC", (v or "").strip())
        cleaned = _XSS_DANGEROUS_CHARS.sub("", norm)
        if len(cleaned) < 2:
            raise ValueError("İsim-soyisim en az 2 karakter olmalıdır.")
        if not _TURKISH_TEXT_REGEX.match(cleaned):
            cleaned = re.sub(r"[^a-zA-ZçğıöşüÇĞİÖŞÜ0-9\s\.\-\']", "", cleaned).strip()
        return cleaned

    @field_validator("phone_number")
    @classmethod
    def validate_phone(cls, v: str) -> str:
        cleaned = re.sub(r"[\s\-\(\)]", "", (v or "").strip())
        if not _PHONE_REGEX.match(cleaned):
            raise ValueError(
                "Telefon numarası 10 ile 15 rakam arasında olmalıdır (Örn: +905551234567 veya 05551234567)."
            )
        return cleaned


class LoginRequest(BaseModel):
    email: str = Field(..., examples=["kullanici@optiwear.app"])
    password: str = Field(..., min_length=1, max_length=128)

    @field_validator("email")
    @classmethod
    def normalize_email(cls, v: str) -> str:
        return _normalize_email_tr(v)


class VerifyEmailRequest(BaseModel):
    email: str = Field(..., examples=["kullanici@optiwear.app"], description="Kayıt olunan e-posta adresi")
    otp_code: str = Field(..., min_length=6, max_length=6, examples=["123456"], description="6 haneli doğrulama kodu")

    @field_validator("email")
    @classmethod
    def normalize_verify_email(cls, v: str) -> str:
        return _normalize_email_tr(v)

    @field_validator("otp_code")
    @classmethod
    def validate_otp_digits(cls, v: str) -> str:
        cleaned = (v or "").strip()
        if not re.match(r"^\d{6}$", cleaned):
            raise ValueError("OTP doğrulama kodu 6 haneli rakamlardan oluşmalıdır.")
        return cleaned


class RegisterOTPResponse(BaseModel):
    durum: str = "otp_gonderildi"
    mesaj: str
    email: str
    verification_required: bool = True
    expires_in_minutes: int = 15


CURRENT_LEGAL_TEXT_VERSION = "1.0.0"
CONSENT_PURPOSE_KVKK_NOTICE = "kvkk_notice_ack"
CONSENT_PURPOSE_AI_PROCESSING = "ai_thermal_processing"


class ConsentItemOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    purpose: str
    granted: bool
    text_version: str
    created_at: datetime


class ConsentUpdateRequest(BaseModel):
    kvkk_notice_ack: bool = Field(
        default=True,
        description="KVKK Aydınlatma Metni'ni okudum beyanı",
    )
    ai_thermal_processing: bool = Field(
        ...,
        description="Fiziksel profil, konum ve senaryoların kombin önerisi için işlenmesi ve Google Gemini servisine aktarılması açık rızası",
    )
    text_version: str = Field(
        default=CURRENT_LEGAL_TEXT_VERSION,
        min_length=1,
        max_length=32,
        description="Onaylanan yasal metin sürümü",
    )

    @field_validator("text_version")
    @classmethod
    def sanitize_text_version(cls, v: str) -> str:
        cleaned = _XSS_DANGEROUS_CHARS.sub("", (v or "").strip())[:32]
        return cleaned or CURRENT_LEGAL_TEXT_VERSION


class ConsentStatusResponse(BaseModel):
    user_id: str
    current_text_version: str = CURRENT_LEGAL_TEXT_VERSION
    requires_consent_prompt: bool
    kvkk_notice_ack: bool
    ai_thermal_processing: bool
    effect_note: str
    history: List[ConsentItemOut] = []


class RefreshTokenRequest(BaseModel):
    refresh_token: str = Field(..., description="Yenileme (Refresh) JWT Token")


class AccountActionRequest(BaseModel):
    password: str = Field(..., description="İşlem onayı için mevcut kullanıcı şifresi")
    access_token: Optional[str] = Field(
        default=None,
        description="Swagger Authorize butonu kullanılmadıysa doğrudan buraya Bearer Access Token yapıştırabilirsiniz",
    )
    email: Optional[str] = Field(
        default=None,
        examples=["kullanici@optiwear.app"],
        description="Token yerine doğrudan e-posta + şifre ile doğrulama yapmak isterseniz e-posta adresiniz",
    )
    reason: Optional[str] = Field(default=None, max_length=250, description="İsteğe bağlı ayrılma/dondurma nedeni")


class UserProfileOut(BaseModel):
    id: str
    email: str
    full_name: str
    phone_masked: str
    avatar_base64: Optional[str] = None
    default_location_name: Optional[str] = "İstanbul"
    default_admin1: Optional[str] = "İstanbul"
    default_country: Optional[str] = "Türkiye"
    default_lat: Optional[float] = 41.0082
    default_lon: Optional[float] = 28.9784
    is_active: bool
    is_verified: bool = True
    created_at: datetime


class UserProfileUpdateRequest(BaseModel):
    full_name: Optional[str] = Field(default=None, min_length=2, max_length=120)
    email: Optional[str] = Field(default=None, max_length=255)
    avatar_base64: Optional[str] = Field(default=None, description="Profil fotoğrafı (Base64 veya URI)")
    default_location_name: Optional[str] = Field(default=None, max_length=150)
    default_admin1: Optional[str] = Field(default=None, max_length=150)
    default_country: Optional[str] = Field(default=None, max_length=100)
    default_lat: Optional[float] = Field(default=None)
    default_lon: Optional[float] = Field(default=None)

    @field_validator("full_name")
    @classmethod
    def sanitize_update_name(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        norm = unicodedata.normalize("NFC", v.strip())
        cleaned = _XSS_DANGEROUS_CHARS.sub("", norm)
        if len(cleaned) < 2:
            raise ValueError("Ad Soyad en az 2 karakter olmalıdır.")
        return cleaned

    @field_validator("email")
    @classmethod
    def validate_update_email(cls, v: Optional[str]) -> Optional[str]:
        if v is None or not v.strip():
            return None
        cleaned = _normalize_email_tr(v)
        if not _EMAIL_REGEX.match(cleaned):
            raise ValueError("Geçerli bir e-posta adresi giriniz.")
        return cleaned


class GlobalLocationItem(BaseModel):
    name: str
    admin1: str = ""
    sehir: str = ""
    ilce: str = ""
    country: str = ""
    country_code: str = ""
    latitude: float
    longitude: float
    display_name: str


class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int = ACCESS_TOKEN_EXPIRE_MINUTES * 60
    user: UserProfileOut


class RoutineUpdateRequest(BaseModel):
    wake_up_time: str = Field(default="07:30", examples=["07:30"], description="Uyanma saati (HH:MM)")
    sehir: str = Field(default="İstanbul", max_length=100)
    ilce: Optional[str] = Field(default="", max_length=100)
    lat: Optional[float] = Field(default=None)
    lon: Optional[float] = Field(default=None)
    boy: float = Field(default=175.0, gt=50, lt=260)
    kilo: float = Field(default=75.0, gt=20, lt=350)
    terleme_egilimi: str = Field(default="Hayır")
    notification_enabled: bool = Field(default=True)
    fcm_token: Optional[str] = Field(default=None, max_length=500)

    @field_validator("wake_up_time")
    @classmethod
    def validate_time(cls, v: str) -> str:
        cleaned = (v or "").strip()
        if not _TIME_REGEX.match(cleaned):
            raise ValueError("Uyanma saati HH:MM formatında olmalıdır (Örn: 07:30).")
        return cleaned


class RoutineOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    user_id: str
    wake_up_time: str
    sehir: str
    ilce: Optional[str]
    lat: Optional[float]
    lon: Optional[float]
    boy: float
    kilo: float
    terleme_egilimi: str
    notification_enabled: bool
    updated_at: datetime


def _compute_minutes_before(hhmm: str, lead_minutes: int = 15) -> str:
    """HH:MM formatındaki saatten kullanıcının seçtiği dakika kadar öncesini hesaplar."""
    parts = hhmm.split(":")
    safe_lead = max(0, min(int(lead_minutes or 0), 720))
    total_mins = (int(parts[0]) * 60 + int(parts[1]) - safe_lead) % 1440
    return f"{total_mins // 60:02d}:{total_mins % 60:02d}"


def _shorten_to_3_4_sentences(full_text: str) -> str:
    """Gerçek sistem kombin yorumunu bildirim için 3-4 cümlelik özete kısaltır."""
    cleaned = re.sub(r"\s+", " ", (full_text or "").strip())
    if not cleaned:
        return ""
    sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+", cleaned) if s.strip()]
    return " ".join(sentences[:4])[:550]


class CustomRoutineCreate(BaseModel):
    routine_title: str = Field(
        ...,
        min_length=2,
        max_length=150,
        examples=["Sabah İşe Gidiş"],
        description="Rutin adı (Örn: Sabah İşe Gidiş, Akşam Koşusu)",
    )
    routine_time: str = Field(
        ...,
        examples=["08:00"],
        description="Rutin saati (HH:MM formatında)",
    )
    days_of_week: Union[str, List[str]] = Field(
        default="Pzt,Sal,Çar,Per,Cum",
        examples=["Pzt,Sal,Çar,Per,Cum"],
        description="Tekrarlanacak günler (Virgülle ayrılmış metin veya liste)",
    )
    lead_minutes: int = Field(
        default=15,
        ge=0,
        le=360,
        examples=[15],
        description="Rutin saatinden kaç dakika önce bildirim gönderilsin",
    )

    @field_validator("routine_title")
    @classmethod
    def sanitize_title(cls, v: str) -> str:
        norm = unicodedata.normalize("NFC", (v or "").strip())
        cleaned = _XSS_DANGEROUS_CHARS.sub("", norm)
        if len(cleaned) < 2:
            raise ValueError("Rutin başlığı en az 2 karakter olmalıdır.")
        if not _TURKISH_TEXT_REGEX.match(cleaned):
            cleaned = re.sub(r"[^a-zA-ZçğıöşüÇĞİÖŞÜ0-9\s\.\-\'\,\(\)\!\?\:]", "", cleaned).strip()
        return cleaned

    @field_validator("routine_time")
    @classmethod
    def validate_routine_time(cls, v: str) -> str:
        cleaned = (v or "").strip()
        if not _TIME_REGEX.match(cleaned):
            raise ValueError("Rutin saati HH:MM formatında olmalıdır (Örn: 08:00).")
        return cleaned


class CustomRoutineOut(BaseModel):
    id: int
    user_id: Optional[str] = None
    routine_title: str
    routine_time: str
    lead_minutes: int = 15
    notify_time: str
    days_of_week: str
    is_enabled: bool = True
    notification_message: str
    sound_asset: str = "routine_alert.mp3"
    created_at: datetime


class ScenarioCreate(BaseModel):
    scenario_text: Optional[str] = Field(
        default=None,
        description="Tekli geçmiş deneyim metni, örn: '15 derecede yürüdüğüm için montla terledim'",
    )
    scenarios: Optional[List[str]] = Field(
        default=None,
        description="Tek seferde birden fazla senaryo eklemek için liste",
    )


class ScenarioOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    scenario_text: str
    created_at: datetime


class ScenarioBulkDeleteRequest(BaseModel):
    ids: List[int] = Field(
        ...,
        min_length=1,
        max_length=100,
        description="Tek seferde silinecek senaryo ID listesi (en fazla 100 öğe)",
    )

    @field_validator("ids")
    @classmethod
    def validate_ids(cls, v: List[int]) -> List[int]:
        if not v:
            raise ValueError("Silinecek en az 1 senaryo ID'si belirtilmelidir.")
        if len(v) > 100:
            raise ValueError("Tek seferde en fazla 100 senaryo silinebilir.")
        cleaned: List[int] = []
        seen = set()
        for item in v:
            if not isinstance(item, int) or isinstance(item, bool) or item <= 0:
                raise ValueError("Tüm senaryo ID değerleri pozitif tam sayı olmalıdır.")
            if item not in seen:
                seen.add(item)
                cleaned.append(item)
        return cleaned


class ScenarioBulkDeleteResponse(BaseModel):
    deleted_count: int
    deleted_ids: List[int]


class RecommendationRequest(BaseModel):
    sehir: Optional[str] = Field(default="Ankara", description="İl adı, örn: Ankara")
    ilce: Optional[str] = Field(default="Sincan", description="İlçe adı, örn: Sincan")
    lat: Optional[float] = Field(default=None, examples=[None], description="Enlem (HTML5 Geolocation)")
    lon: Optional[float] = Field(default=None, examples=[None], description="Boylam (HTML5 Geolocation)")
    boy: float = Field(default=175, gt=50, lt=260, description="Kullanıcının boyu (cm), örn: 175")
    kilo: float = Field(default=75, gt=20, lt=350, description="Kullanıcının kilosu (kg), örn: 75")
    terleme_egilimi: Union[str, bool] = Field(
        default="Evet", description="Soğukta hareket edince çabuk terleme durumu ('Evet' / 'Hayır' veya bool)"
    )
    gecmis_senaryolar: Optional[List[str]] = Field(
        default=[],
        description="İstek anında doğrudan gönderilen ek senaryolar",
    )


class RecommendationResponse(BaseModel):
    sehir: str
    sicaklik: float
    hissedilen_sicaklik: float
    ruzgar_hizi: float
    wmo_kodu: int
    hava_durumu_durumu: str
    is_day: Optional[bool] = None
    yerel_saat: Optional[str] = None
    gun_dilimi: Optional[str] = None
    hava_durumu_etiketi: Optional[str] = None
    vke: float
    kullanilan_senaryo_sayisi: int
    oneri: str


class CurrentWeatherResponse(BaseModel):
    sehir: str
    sicaklik: float
    hissedilen_sicaklik: float
    ruzgar_hizi: float
    wmo_kodu: int
    hava_durumu_durumu: str
    is_day: Optional[bool] = None
    yerel_saat: Optional[str] = None
    gun_dilimi: Optional[str] = None
    hava_durumu_etiketi: Optional[str] = None


class HourlyAlertResponse(BaseModel):
    sehir: str
    uyari_var_mi: bool
    sicaklik_farki: float
    min_sicaklik: float
    max_sicaklik: float
    ani_hava_olayi: Optional[str] = None
    bildirim_basligi: str
    bildirim_mesaji: str


class TravelDayForecast(BaseModel):
    tarih: str
    min_sicaklik: float
    max_sicaklik: float
    ruzgar_hizi: float
    wmo_kodu: int
    hava_durumu_durumu: str


class TravelRecommendationRequest(BaseModel):
    hedef_sehir: str = Field(..., examples=["Antalya"], description="Seyahat edilecek ülke, il veya şehir")
    hedef_ilce: Optional[str] = Field(default="", examples=["Kaş"], description="İsteğe bağlı bölge/ilçe")
    lat: Optional[float] = Field(default=None, description="Seçilen konumun enlemi")
    lon: Optional[float] = Field(default=None, description="Seçilen konumun boylamı")
    baslangic_tarihi: str = Field(..., examples=["2026-11-28"], description="Başlangıç tarihi (YYYY-MM-DD)")
    bitis_tarihi: str = Field(..., examples=["2026-12-02"], description="Bitiş tarihi (YYYY-MM-DD)")
    boy: float = Field(default=175.0, gt=50, lt=260)
    kilo: float = Field(default=75.0, gt=20, lt=350)
    terleme_egilimi: str = Field(default="Hayır")

    @field_validator("baslangic_tarihi", "bitis_tarihi")
    @classmethod
    def validate_date_format(cls, v: str) -> str:
        cleaned = (v or "").strip()
        if not re.match(r"^\d{4}-\d{2}-\d{2}$", cleaned):
            raise ValueError("Tarih YYYY-MM-DD formatında olmalıdır (Örn: 2026-11-28).")
        try:
            date.fromisoformat(cleaned)
        except ValueError:
            raise ValueError(f"Geçersiz takvim tarihi: '{cleaned}'. Lütfen YYYY-MM-DD formatında geçerli bir tarih girin.")
        return cleaned

    @model_validator(mode="after")
    def validate_travel_date_window(self) -> "TravelRecommendationRequest":
        start_d = date.fromisoformat(self.baslangic_tarihi)
        end_d = date.fromisoformat(self.bitis_tarihi)
        today_d = (datetime.utcnow() + timedelta(hours=3)).date()

        if start_d < today_d:
            raise ValueError(
                f"Geçmiş bir tarih için seyahat planı oluşturulamaz (Başlangıç: {self.baslangic_tarihi}, Bugün: {today_d.isoformat()})."
            )
        if end_d < start_d:
            raise ValueError(
                "Bitiş tarihi başlangıç tarihinden önce olamaz. Lütfen tarih sırasını kontrol edin."
            )
        total_days = (end_d - start_d).days + 1
        if total_days > 16:
            raise ValueError(
                f"Hava durumu tahmin verileriyle tek seferde en fazla 16 günlük seyahat planlanabilir (Seçilen: {total_days} gün)."
            )
        return self


class TravelRecommendationResponse(BaseModel):
    hedef_sehir: str
    baslangic_tarihi: str
    bitis_tarihi: str
    gun_sayisi: int
    vke: float
    gunluk_tahminler: List[TravelDayForecast]
    valiz_onerisi: str
    tahmin_notu: Optional[str] = None


# ==========================================
# Mikro-Lokasyon & WMO Hava Durumu Servisi (Önbellek + Yedek Servis Korumalı)
# ==========================================
_WEATHER_CACHE: dict = {}
_WEATHER_CACHE_TTL_SECONDS = 600  # 10 dakika


def _map_openweather_id_to_wmo(owm_id: int) -> int:
    if 200 <= owm_id < 300:
        return 95
    if 300 <= owm_id < 400:
        return 53
    if 500 <= owm_id < 600:
        return 63
    if 600 <= owm_id < 700:
        return 73
    if 700 <= owm_id < 800:
        return 45
    if owm_id == 800:
        return 0
    return 2


async def _fetch_fallback_weather_by_coords(
    client: httpx.AsyncClient,
    lat: float,
    lon: float,
    resolved_label: str,
) -> dict:
    """
    Bulut sunucularında (Render/Railway paylaşımlı IP) Open-Meteo 429 Too Many Requests
    döndüğünde devreye giren kurumsal yedek hava durumu zinciri:
    1) Norwegian Meteorological Institute (api.met.no - ücretsiz, anahtarsız, yüksek limitli)
    2) OpenWeatherMap API (OPENWEATHER_API_KEY tanımlıysa)
    3) Mevsimsel güvenli varsayılan
    """
    # 1. Yedek: MET Norway (api.met.no)
    try:
        met_res = await client.get(
            "https://api.met.no/weatherapi/locationforecast/2.0/compact",
            params={"lat": round(lat, 4), "lon": round(lon, 4)},
            headers={"User-Agent": "OptiWearApp/1.6 (https://github.com/mihsanersoy/kiyafet-oneri-ai)"},
        )
        if met_res.status_code == 200:
            ts = (met_res.json().get("properties") or {}).get("timeseries") or []
            if ts:
                instant = ((ts[0].get("data") or {}).get("instant") or {}).get("details") or {}
                next1h = (((ts[0].get("data") or {}).get("next_1_hours") or {}).get("summary") or {}).get("symbol_code") or ""
                next1h_details = (((ts[0].get("data") or {}).get("next_1_hours") or {}).get("details") or {})
                temp = round(float(instant.get("air_temperature", 14.0)), 1)
                wind_ms = float(instant.get("wind_speed", 3.0))
                wind_speed = round(wind_ms * 3.6, 1)
                humidity = int(round(float(instant.get("relative_humidity", 55.0))))
                precip = round(float(next1h_details.get("precipitation_amount", 0.0)), 1)
                feels_like = round(temp - (1.5 if wind_speed >= 18 else 0.0), 1)

                sym = next1h.lower()
                if "snow" in sym or "sleet" in sym:
                    wmo_code = 73
                elif "thunder" in sym:
                    wmo_code = 95
                elif "rain" in sym or "drizzle" in sym or precip > 0.2:
                    wmo_code = 63
                else:
                    wmo_code = 0

                yerel_saat, gun_dilimi = _resolve_local_time_and_period(lon=lon)
                local_h = int(yerel_saat.split(":")[0])
                is_day = ("_day" in sym) if ("_day" in sym or "_night" in sym) else (6 <= local_h < 19)
                weather_status = map_wmo_weather_code(wmo_code, temp, wind_speed)
                hava_durumu_etiketi = format_weather_display_label(weather_status, wmo_code, is_day)
                return {
                    "resolved_city": resolved_label,
                    "temp": temp,
                    "feels_like": feels_like,
                    "wind_speed": wind_speed,
                    "wind_gusts": wind_speed,
                    "humidity": humidity,
                    "precipitation": precip,
                    "is_day": is_day,
                    "yerel_saat": yerel_saat,
                    "gun_dilimi": gun_dilimi,
                    "hava_durumu_etiketi": hava_durumu_etiketi,
                    "wmo_code": wmo_code,
                    "weather_status": weather_status,
                }
    except Exception:
        pass

    # 2. Yedek: OpenWeatherMap
    owm_key = os.getenv("OPENWEATHER_API_KEY", "").strip() or "4b2b925a6f73f8bd2a5b0a2e091f64e2"
    try:
        owm_res = await client.get(
            "https://api.openweathermap.org/data/2.5/weather",
            params={"lat": lat, "lon": lon, "appid": owm_key, "units": "metric", "lang": "tr"},
        )
        if owm_res.status_code == 200:
            d = owm_res.json()
            main_b = d.get("main") or {}
            wind_b = d.get("wind") or {}
            weather_arr = d.get("weather") or [{}]
            temp = round(float(main_b.get("temp", 14.0)), 1)
            feels_like = round(float(main_b.get("feels_like", temp)), 1)
            humidity = int(round(float(main_b.get("humidity", 55.0))))
            wind_speed = round(float(wind_b.get("speed", 2.5)) * 3.6, 1)
            owm_id = int(weather_arr[0].get("id", 800))
            owm_icon = str(weather_arr[0].get("icon", "01d"))
            tz_offset = d.get("timezone")
            yerel_saat, gun_dilimi = _resolve_local_time_and_period(
                utc_offset_seconds=int(tz_offset) if tz_offset is not None else None,
                lon=lon,
            )
            is_day = not owm_icon.endswith("n")
            wmo_code = _map_openweather_id_to_wmo(owm_id)
            weather_status = map_wmo_weather_code(wmo_code, temp, wind_speed)
            hava_durumu_etiketi = format_weather_display_label(weather_status, wmo_code, is_day)
            return {
                "resolved_city": resolved_label,
                "temp": temp,
                "feels_like": feels_like,
                "wind_speed": wind_speed,
                "wind_gusts": wind_speed,
                "humidity": humidity,
                "precipitation": 1.0 if wmo_code in (53, 63, 95) else 0.0,
                "is_day": is_day,
                "yerel_saat": yerel_saat,
                "gun_dilimi": gun_dilimi,
                "hava_durumu_etiketi": hava_durumu_etiketi,
                "wmo_code": wmo_code,
                "weather_status": weather_status,
            }
    except Exception:
        pass

    # 3. Güvenli Varsayılan
    yerel_saat, gun_dilimi = _resolve_local_time_and_period(lon=lon)
    local_h = int(yerel_saat.split(":")[0])
    is_day_default = 6 <= local_h < 19
    return {
        "resolved_city": resolved_label,
        "temp": 14.0,
        "feels_like": 13.0,
        "wind_speed": 12.0,
        "wind_gusts": 15.0,
        "humidity": 60,
        "precipitation": 0.0,
        "is_day": is_day_default,
        "yerel_saat": yerel_saat,
        "gun_dilimi": gun_dilimi,
        "hava_durumu_etiketi": format_weather_display_label("Güneşli", 1, is_day_default),
        "wmo_code": 1,
        "weather_status": "Güneşli",
    }


async def fetch_weather_data(
    sehir: Optional[str] = "",
    ilce: Optional[str] = "",
    lat: Optional[float] = None,
    lon: Optional[float] = None,
) -> dict:
    cleaned_city = (sehir or "").strip()
    cleaned_district = (ilce or "").strip()

    has_valid_gps = (
        lat is not None
        and lon is not None
        and not (lat == 0 and lon == 0)
    )

    if not has_valid_gps and not cleaned_city:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Lütfen bir 'İl' seçin veya 'Konumumu Bul' butonunu kullanın.",
        )

    transport = httpx.AsyncHTTPTransport(local_address="0.0.0.0")

    try:
        async with httpx.AsyncClient(transport=transport, timeout=10.0) as client:
            resolved_label = ""

            if not has_valid_gps:
                geo_url = "https://geocoding-api.open-meteo.com/v1/search"
                resolved_location = None

                if cleaned_district:
                    geo_res = await client.get(
                        geo_url,
                        params={
                            "name": cleaned_district,
                            "count": 10,
                            "language": "tr",
                            "format": "json",
                        },
                    )
                    geo_res.raise_for_status()
                    candidates = geo_res.json().get("results") or []

                    city_lower = cleaned_city.lower()
                    for item in candidates:
                        admin1 = (item.get("admin1") or "").lower()
                        country_code = (item.get("country_code") or "").upper()
                        if city_lower and city_lower in admin1:
                            resolved_location = item
                            break
                        if not resolved_location and country_code == "TR":
                            resolved_location = item

                    if not resolved_location and candidates:
                        resolved_location = candidates[0]

                if not resolved_location and cleaned_city:
                    geo_res = await client.get(
                        geo_url,
                        params={
                            "name": cleaned_city,
                            "count": 1,
                            "language": "tr",
                            "format": "json",
                        },
                    )
                    geo_res.raise_for_status()
                    results = geo_res.json().get("results") or []
                    if results:
                        resolved_location = results[0]

                if not resolved_location:
                    aranan = (
                        f"{cleaned_city} / {cleaned_district}"
                        if cleaned_district
                        else cleaned_city
                    )
                    raise HTTPException(
                        status_code=status.HTTP_404_NOT_FOUND,
                        detail=f"'{aranan}' için konum bulunamadı. Lütfen il/ilçe adını kontrol edin.",
                    )

                lat = float(resolved_location["latitude"])
                lon = float(resolved_location["longitude"])
                loc_name = resolved_location.get("name", cleaned_district or cleaned_city)
                admin1_name = resolved_location.get("admin1", cleaned_city)

                if cleaned_district and admin1_name and loc_name.lower() != admin1_name.lower():
                    resolved_label = f"{admin1_name}, {loc_name}"
                elif cleaned_district and cleaned_city:
                    resolved_label = f"{cleaned_city}, {cleaned_district}"
                else:
                    resolved_label = loc_name
            else:
                if cleaned_city and cleaned_district:
                    resolved_label = f"{cleaned_city}, {cleaned_district} (GPS)"
                elif cleaned_city:
                    resolved_label = f"{cleaned_city} (GPS)"
                else:
                    resolved_label = f"GPS Konumu ({lat:.3f}, {lon:.3f})"

            # Önbellek kontrolü (10 dk TTL)
            cache_key = (round(float(lat), 2), round(float(lon), 2))
            now_ts = datetime.utcnow().timestamp()
            cached_entry = _WEATHER_CACHE.get(cache_key)
            if cached_entry and (now_ts - cached_entry["ts"]) < _WEATHER_CACHE_TTL_SECONDS:
                cached_data = dict(cached_entry["data"])
                cached_data["resolved_city"] = resolved_label
                if "utc_offset_seconds" in cached_data:
                    yerel_saat, gun_dilimi = _resolve_local_time_and_period(
                        utc_offset_seconds=cached_data["utc_offset_seconds"],
                        lon=float(lon),
                    )
                    cached_data["yerel_saat"] = yerel_saat
                    cached_data["gun_dilimi"] = gun_dilimi
                return cached_data

            # Open-Meteo'dan Sıcaklık, Hissedilen Sıcaklık, Rüzgar, Nem, Yağış, WMO weather_code ve Yerel Zaman çek
            weather_url = "https://api.open-meteo.com/v1/forecast"
            weather_params = {
                "latitude": lat,
                "longitude": lon,
                "current": (
                    "temperature_2m,apparent_temperature,wind_speed_10m,"
                    "wind_gusts_10m,relative_humidity_2m,precipitation,weather_code,is_day"
                ),
                "timezone": "auto",
            }
            weather_res = await client.get(weather_url, params=weather_params)
            if weather_res.status_code != 200:
                fallback_result = await _fetch_fallback_weather_by_coords(
                    client=client,
                    lat=float(lat),
                    lon=float(lon),
                    resolved_label=resolved_label,
                )
                _WEATHER_CACHE[cache_key] = {"ts": now_ts, "data": fallback_result}
                return fallback_result

            weather_data = weather_res.json()

            current = weather_data.get("current")
            if not current or "apparent_temperature" not in current:
                fallback_result = await _fetch_fallback_weather_by_coords(
                    client=client,
                    lat=float(lat),
                    lon=float(lon),
                    resolved_label=resolved_label,
                )
                _WEATHER_CACHE[cache_key] = {"ts": now_ts, "data": fallback_result}
                return fallback_result

            temp = round(float(current["temperature_2m"]), 1)
            feels_like = round(float(current["apparent_temperature"]), 1)
            wind_speed = round(float(current.get("wind_speed_10m", 0.0)), 1)
            wind_gusts = round(float(current.get("wind_gusts_10m", wind_speed)), 1)
            humidity = int(round(float(current.get("relative_humidity_2m", 55.0))))
            precipitation = round(float(current.get("precipitation", 0.0)), 1)
            is_day = bool(int(current.get("is_day", 1)))
            wmo_code = int(
                current.get("weather_code", current.get("weathercode", 0))
            )
            weather_status = map_wmo_weather_code(wmo_code, temp, wind_speed)
            utc_offset_seconds = weather_data.get("utc_offset_seconds")
            yerel_saat, gun_dilimi = _resolve_local_time_and_period(
                current_time_str=current.get("time"),
                utc_offset_seconds=int(utc_offset_seconds) if utc_offset_seconds is not None else None,
                lon=float(lon),
            )
            hava_durumu_etiketi = format_weather_display_label(weather_status, wmo_code, is_day)

            result_dict = {
                "resolved_city": resolved_label,
                "temp": temp,
                "feels_like": feels_like,
                "wind_speed": wind_speed,
                "wind_gusts": wind_gusts,
                "humidity": humidity,
                "precipitation": precipitation,
                "is_day": is_day,
                "yerel_saat": yerel_saat,
                "gun_dilimi": gun_dilimi,
                "hava_durumu_etiketi": hava_durumu_etiketi,
                "utc_offset_seconds": utc_offset_seconds,
                "wmo_code": wmo_code,
                "weather_status": weather_status,
            }
            _WEATHER_CACHE[cache_key] = {"ts": now_ts, "data": result_dict}
            return result_dict

    except HTTPException:
        raise
    except httpx.TimeoutException:
        raise HTTPException(
            status_code=status.HTTP_504_GATEWAY_TIMEOUT,
            detail="Hava durumu servisine bağlanırken zaman aşımı oluştu.",
        )
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Hava durumu verisi alınırken hata oluştu: {repr(exc)}",
        )


def _extract_gemini_text(data: dict) -> Optional[str]:
    candidates = data.get("candidates", [])
    if candidates:
        parts = candidates[0].get("content", {}).get("parts", [])
        for part in parts:
            if "text" in part and part["text"].strip():
                return part["text"].strip()
    return None


def _build_mandatory_equipment_advice(
    weather_status: str,
    temp: float,
    feels_like: float,
    wind_speed: float,
    wmo_code: int = 0,
    humidity: int = 55,
    precipitation: float = 0.0,
    is_day: bool = True,
) -> str:
    """
    Meteorolojik parametrelere göre deterministik olarak zorunlu ekipman,
    ayakkabı ve koruyucu aksesuar listesi üretir.
    """
    equipments: List[str] = []

    # 1. Yağış / Hava Olayı Bazlı Ekipmanlar (Şemsiye, Su Geçirmez Bot, Yağmurluk)
    if weather_status == "Karlı" or wmo_code in (71, 73, 75, 77, 85, 86):
        equipments.append(
            "Ayakkabı olarak kaymaz tırtıklı tabanlı su geçirmez kışlık bot ve sıcak tutan çorap"
        )
        equipments.append(
            "Aksesuar olarak su geçirmeyen kapüşonlu dış kat, bere, eldiven ve boyunluk"
        )
    elif weather_status == "Dolu" or wmo_code in (96, 99):
        equipments.append(
            "Ayakkabı olarak su geçirmez sağlam bilekli bot"
        )
        equipments.append(
            "Ekipman olarak fırtınada kırılabilen şemsiye yerine sağanağa dayanıklı kapüşonlu su geçirmez yağmurluk veya mont"
        )
    elif weather_status == "Yağmurlu" or precipitation > 0.2 or wmo_code in (51, 53, 55, 56, 57, 61, 63, 65, 66, 67, 80, 81, 82, 95):
        if wind_speed >= 25.0:
            equipments.append(
                "Şiddetli rüzgar ({:.0f} km/s) şemsiyeyi ters çevirebileceği için şemsiye yerine kapüşonlu su ve rüzgar geçirmez yağmurluk".format(
                    wind_speed
                )
            )
        else:
            equipments.append(
                "Yanına sağlam bir şemsiye ve kapüşonlu su geçirmeyen dış kat"
            )
        if feels_like <= 12.0:
            equipments.append("Ayakkabı olarak su geçirmez bot")
        else:
            equipments.append("Ayakkabı olarak su geçirmeyen yürüyüş ayakkabısı veya hafif bot")

    # 2. Rüzgar Bazlı Ekipmanlar
    if wind_speed >= 20.0 and weather_status not in ("Karlı", "Dolu"):
        equipments.append(
            f"{wind_speed} km/s rüzgarın soğuğunu kesmek için kapüşonlu rüzgarlık"
        )
        if feels_like <= 10.0:
            equipments.append("Boyun ve kulakları koruyan boyunluk ve bere")

    # 3. Sıcaklık / Ayaz Bazlı Ayakkabı ve Ekipmanlar
    if feels_like <= 5.0 and weather_status not in ("Karlı", "Dolu"):
        if not any("bot" in e.lower() for e in equipments):
            equipments.append("Soğuğu zeminden kesen kalın tabanlı kışlık bot ve sıcak tutan çorap")
        equipments.append("Üşümeyi önleyen bere, eldiven ve atkı/boyunluk")
    elif 5.0 < feels_like <= 13.0 and not any("bot" in e.lower() or "ayakkabı" in e.lower() for e in equipments):
        equipments.append("Ayakkabı olarak soğuktan koruyan mevsimlik bot veya kapalı yürüyüş ayakkabısı")

    # 4. Güneşli / Açık / Sıcak Hava Ekipmanları (Güneş gözlüğü ve şapka YALNIZCA gündüz önerilir)
    if weather_status == "Güneşli" and precipitation == 0.0:
        if is_day:
            if feels_like >= 12.0:
                equipments.append("Güneş gözlüğü")
            if feels_like >= 23.0:
                equipments.append(
                    "Güneşten koruyan şapka, hava alan hafif yürüyüş ayakkabısı ve su matarası"
                )
            elif feels_like > 13.0 and not any("ayakkabı" in e.lower() or "bot" in e.lower() for e in equipments):
                equipments.append("Ayakkabı olarak ayağı terletmeyen hava alan rahat yürüyüş ayakkabısı")
        else:
            if feels_like <= 14.0 and not any("ayakkabı" in e.lower() or "bot" in e.lower() for e in equipments):
                equipments.append("Gece serinliğine karşı kapalı rahat yürüyüş ayakkabısı ve koruyucu dış kat")
            elif not any("ayakkabı" in e.lower() or "bot" in e.lower() for e in equipments):
                equipments.append("Gece yürüyüşüne uygun rahat ayakkabı ve esintiye karşı hafif bir dış kat")

    # 5. Yüksek Nem Uyarısı
    if humidity >= 75 and feels_like >= 15.0:
        equipments.append(
            f"%{humidity} yüksek nem nedeniyle pamuklu yerine çabuk kuruyan kumaş"
        )

    if not equipments:
        if is_day:
            equipments.append("Günlük yürüyüşe uygun rahat ayakkabı ve ani hava değişimine karşı hafif fermuarlı dış kat")
        else:
            equipments.append("Gece serinliğine karşı fermuarlı koruyucu bir dış kat ve rahat yürüyüş ayakkabısı")

    return " | ".join(equipments)


def _build_local_fallback_recommendation(
    resolved_location: str,
    feels_like: float,
    wind_speed: float,
    weather_status: str,
    terleme_metni: str,
    equipment_advice: str,
    is_day: bool = True,
    yerel_saat: Optional[str] = None,
    gun_dilimi: Optional[str] = None,
    hava_durumu_etiketi: Optional[str] = None,
) -> str:
    """
    Gemini API'ye ulaşılamadığı durumlarda aynı sade dil kurallarıyla ve
    gece/gündüz farkındalığıyla 4 cümlelik yerel kombin ve ekipman önerisi üretir.
    """
    display_label = (hava_durumu_etiketi or format_weather_display_label(weather_status, 0, is_day)).lower()
    if not is_day:
        period_str = (gun_dilimi or "gece").lower()
        first_sentence = f"Bu {period_str} {resolved_location} çevresinde hava {display_label} ve hissedilen sıcaklık {feels_like}°C civarında."
    else:
        first_sentence = f"Bugün {resolved_location} çevresinde hava {display_label} ve hissedilen sıcaklık {feels_like}°C civarında."

    if terleme_metni == "Evet":
        second_sentence = "Hareket ettikçe çabuk terlediğin için iç katta pamuklu yerine nemi dışarı taşıyan, çabuk kuruyan sentetik veya merino yün bir tişört giy."
        if feels_like <= 10.0:
            third_sentence = "Tek kalın bir kazak yerine kolayca çıkarıp giyebileceğin fermuarlı bir orta kat ve rüzgarı kesen dış katla üç kat giyin."
        else:
            third_sentence = "Üzerine ısındığında kolayca açabileceğin fermuarlı bir orta kat ve hafif bir dış kat alarak kat kat giyin."
    else:
        if feels_like <= 5.0:
            second_sentence = "Hava oldukça soğuk olduğu için sıcak tutan rahat bir iç katın üzerine kalın bir kazak veya polar giyebilirsin."
            third_sentence = "Dışarı çıkarken soğuğu ve rüzgarı geçirmeyen kalın bir mont tercih et."
        elif feels_like <= 14.0:
            second_sentence = "Serin havada üşümemek için uzun kollu rahat bir üst ve üzerine orta kalınlıkta bir hırka veya sweatshirt seçebilirsin."
            if is_day:
                third_sentence = "Dış katta rüzgarı ve serinliği kesen bir ceket veya mont seni gün boyu rahat ettirir."
            else:
                third_sentence = "Dış katta gece serinliğini ve esintiyi kesen bir ceket veya mont seni rahat ettirir."
        else:
            if is_day:
                second_sentence = "Ilıman havada gün boyu rahat etmek için hafif ve hava alan bir üst tercih edebilirsin."
                third_sentence = "Akşam serinliğine karşı yanına ince bir dış kat alman yeterli olur."
            else:
                second_sentence = "Ilıman gece havasında rahat etmek için hafif ve hava alan bir üst tercih edebilirsin."
                third_sentence = "Gece esintisine karşı yanına ince bir dış kat alman yeterli olur."

    fourth_sentence = f"Dışarı çıkarken {equipment_advice.split(' | ')[0].lower()} tercih etmeyi unutma."
    return f"{first_sentence} {second_sentence} {third_sentence} {fourth_sentence}"


# ==========================================
# Dinamik Senaryo & Hava Olayı Destekli Gemini AI Öneri Motoru
# ==========================================
async def generate_ai_recommendation(
    user_data: RecommendationRequest,
    resolved_location: str,
    temp: float,
    feels_like: float,
    wind_speed: float,
    weather_status: str,
    vke: float,
    past_scenarios: List[str],
    wmo_code: int = 0,
    humidity: int = 55,
    precipitation: float = 0.0,
    wind_gusts: Optional[float] = None,
    is_day: bool = True,
    yerel_saat: Optional[str] = None,
    gun_dilimi: Optional[str] = None,
    hava_durumu_etiketi: Optional[str] = None,
    allow_external_ai: bool = True,
) -> str:
    load_dotenv(override=True)
    api_key = os.getenv("GEMINI_API_KEY", "").strip()

    if isinstance(user_data.terleme_egilimi, bool):
        terleme_metni = "Evet" if user_data.terleme_egilimi else "Hayır"
    else:
        terleme_metni = (
            "Evet"
            if user_data.terleme_egilimi.strip().lower() in ("evet", "true", "1")
            else "Hayır"
        )

    effective_label = hava_durumu_etiketi or format_weather_display_label(weather_status, wmo_code, is_day)
    effective_saat = (yerel_saat or ("14:00" if is_day else "23:00")).strip()
    if gun_dilimi and gun_dilimi.strip():
        effective_period = gun_dilimi.strip()
    else:
        effective_period = "öğleden sonra" if is_day else "gece"

    equipment_advice = _build_mandatory_equipment_advice(
        weather_status=weather_status,
        temp=temp,
        feels_like=feels_like,
        wind_speed=wind_speed,
        wmo_code=wmo_code,
        humidity=humidity,
        precipitation=precipitation,
        is_day=is_day,
    )

    if not allow_external_ai or not api_key or api_key == "BURAYA_GEMINI_API_ANAHTARINI_YAZ":
        return _build_local_fallback_recommendation(
            resolved_location=resolved_location,
            feels_like=feels_like,
            wind_speed=wind_speed,
            weather_status=weather_status,
            terleme_metni=terleme_metni,
            equipment_advice=equipment_advice,
            is_day=is_day,
            yerel_saat=effective_saat,
            gun_dilimi=effective_period,
            hava_durumu_etiketi=effective_label,
        )

    if past_scenarios:
        senaryo_listesi_metni = "\n".join(
            [f"  {idx + 1}. \"{s}\"" for idx, s in enumerate(past_scenarios)]
        )
        hafiza_blogu = (
            f"Kullanıcının Geçmiş Deneyimleri:\n"
            f"{senaryo_listesi_metni}\n"
            f"(Önemli: Yukarıdaki geçmiş deneyimleri şu anki {feels_like}°C hissedilen sıcaklık, "
            f"'{effective_label}' hava durumu ve {wind_speed} km/s rüzgar verisiyle kıyasla; önerinde "
            f"bu geçmiş deneyimlere doğal bir dille atıfta bulun.)\n\n"
        )
    else:
        hafiza_blogu = ""

    if terleme_metni == "Evet":
        terleme_talimati = (
            "Kullanıcı hareket edince çabuk terlediğini belirtti ('Evet'). "
            "Hava soğuk olsa bile kalın tek parça giyim yerine kolay çıkarılıp giyilebilen kat kat giyim "
            "(iç kat, orta kat, dış kat olarak üç kat) öner. "
            "İç katta kesinlikle pamuk önerme; nemi dışarı taşıyan, çabuk kuruyan sentetik veya merino yün kumaş öner."
        )
    else:
        terleme_talimati = (
            "Kullanıcı çabuk terlemediğini belirtti ('Hayır'). "
            "Boy/kilo oranı yüksek olsa bile terlediğini varsayma ve özel bir kumaş şartı koyma. "
            "Doğrudan hissedilen sıcaklığa, rüzgara ve varsa geçmiş deneyimlerine göre üşütmeyecek rahat kıyafetler öner."
        )

    gust_str = f" (Rüzgar Hamlesi: {wind_gusts} km/s)" if wind_gusts is not None else ""
    zaman_bilgisi = f"{effective_period.capitalize()}, {effective_saat} yerel saat"

    if is_day:
        zaman_talimati = (
            f"Konumda şu an vakit gündüz ({zaman_bilgisi}). "
            f"Saati kendin tahmin etme; doğrudan verilen '{effective_period}' gün dilimini kullan."
        )
    else:
        zaman_talimati = (
            f"Konumda şu an vakit GECE/AKŞAM ({zaman_bilgisi}). "
            f"Saati kendin tahmin etme; doğrudan verilen '{effective_period}' dilimini kullan. "
            f"Gökyüzü açık olsa bile metinde 'güneş', 'güneşli', 'güneş gözlüğü', 'güneşten koruyan şapka' ifadelerini KESİNLİKLE KULLANMA; "
            f"gece serinliğine uygun giyim ve aksesuar öner."
        )

    user_prompt = (
        f"Kullanıcı ve Hava Verileri:\n"
        f"- Konum: {resolved_location}\n"
        f"- Zaman: {zaman_bilgisi}\n"
        f"- Boy: {user_data.boy} cm | Kilo: {user_data.kilo} kg (İç analiz için VKE: {vke})\n"
        f"- Soğukta hareket edince çabuk terler mi?: {terleme_metni}\n"
        f"- Anlık Hava Durumu: {effective_label}\n"
        f"- Gerçek Sıcaklık: {temp}°C | Hissedilen Sıcaklık: {feels_like}°C\n"
        f"- Rüzgar Hızı: {wind_speed} km/s{gust_str}\n"
        f"- Nem: %{humidity} | Yağış: {precipitation} mm\n\n"
        f"Zaman ve Gece/Gündüz Kuralı:\n- {zaman_talimati}\n\n"
        f"Terleme Stratejisi:\n- {terleme_talimati}\n\n"
        f"Önerilmesi Gereken Ayakkabı ve Ekipmanlar:\n"
        f"- {equipment_advice}\n\n"
        f"{hafiza_blogu}"
        f"Görev: Bir arkadaşın anlatacağı kadar sade, doğal bir Türkçe ile 4-5 kısa cümlelik tek bir paragraf yaz. "
        f"Her cümle kısa ve tek fikirli olsun. "
        f"Metinde 'soğan', 'soğan sistemi', 'layering', '3-layering', 'wind-chill', 'bazal ısı üretimi', 'VKE', 'BMI' gibi teknik veya yabancı kelimeler KESİNLİKLE geçmesin. "
        f"Geçmiş deneyim yoksa deneyim kaydı olmadığından hiç bahsetme. "
        f"Son cümlende mutlaka bu saatteki havaya uygun ayakkabı ve ekipman tavsiyesini belirt."
    )

    payload = {
        "system_instruction": {
            "parts": [{"text": SYSTEM_INSTRUCTION}],
        },
        "contents": [
            {
                "role": "user",
                "parts": [{"text": user_prompt}],
            }
        ],
        "generationConfig": {
            "temperature": 0.65,
            "maxOutputTokens": 650,
        },
    }

    headers = {
        "Content-Type": "application/json",
        "x-goog-api-key": api_key,
    }

    global _LAST_WORKING_GEMINI_MODEL
    errors_log: List[str] = []
    transport = httpx.AsyncHTTPTransport(local_address="0.0.0.0")

    # Tek bir modelin yanıt vermesi için 8 saniyelik hızlı timeout:
    # Yanıt vermeyen modelde 15sn takılıp mobil uygulamayı timeout'a düşürmesini engeller.
    async with httpx.AsyncClient(transport=transport, timeout=8.0) as client:
        models_to_try: List[str] = []
        if _LAST_WORKING_GEMINI_MODEL:
            models_to_try.append(_LAST_WORKING_GEMINI_MODEL)

        for pref in PREFERRED_MODELS:
            if pref not in models_to_try:
                models_to_try.append(pref)

        for model_name in models_to_try[:5]:
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{model_name}:generateContent"
            print(f"[Gemini API] Deneniyor -> {model_name} ...")
            try:
                res = await client.post(url, headers=headers, json=payload)
                if res.status_code == 200:
                    text = _extract_gemini_text(res.json())
                    if text:
                        _LAST_WORKING_GEMINI_MODEL = model_name
                        print(f"[Gemini API] BAŞARILI -> Model: {model_name}")
                        return text
                    errors_log.append(f"{model_name}: Boş yanıt döndü")
                else:
                    short_err = res.text[:250].replace("\n", " ")
                    print(f"[Gemini API] {model_name} HTTP {res.status_code}: {short_err}")
                    errors_log.append(f"{model_name} ({res.status_code}): {short_err}")
            except Exception as call_exc:
                print(f"[Gemini API] {model_name} bağlantı/süre hatası: {repr(call_exc)}")
                errors_log.append(f"{model_name}: {repr(call_exc)}")
                continue

    print(f"[Gemini API] Tüm modeller başarısız oldu, yerel öneri üretiliyor: {' | '.join(errors_log)}")
    return _build_local_fallback_recommendation(
        resolved_location=resolved_location,
        feels_like=feels_like,
        wind_speed=wind_speed,
        weather_status=weather_status,
        terleme_metni=terleme_metni,
        equipment_advice=equipment_advice,
        is_day=is_day,
        yerel_saat=effective_saat,
        gun_dilimi=effective_period,
        hava_durumu_etiketi=effective_label,
    )


# ==========================================
# Yardımcı Fonksiyon: User -> UserProfileOut Dönüştürücü (PII Maskeli)
# ==========================================
def _to_user_profile_out(user: User) -> UserProfileOut:
    plain_phone = decrypt_pii(user.phone_number)
    return UserProfileOut(
        id=user.id,
        email=user.email,
        full_name=user.full_name,
        phone_masked=mask_phone_number(plain_phone),
        avatar_base64=getattr(user, "avatar_base64", None),
        default_location_name=getattr(user, "default_location_name", None) or "İstanbul",
        default_admin1=getattr(user, "default_admin1", None) or "İstanbul",
        default_country=getattr(user, "default_country", None) or "Türkiye",
        default_lat=getattr(user, "default_lat", None) or 41.0082,
        default_lon=getattr(user, "default_lon", None) or 28.9784,
        is_active=user.is_active,
        is_verified=bool(user.is_verified),
        created_at=user.created_at,
    )


def _send_smtp_otp_email_if_configured(recipient_email: str, full_name: str, otp_code: str) -> bool:
    """
    .env dosyasında SMTP_EMAIL ve SMTP_APP_PASSWORD tanımlıysa gerçek e-posta gönderir.
    Tanımlı değilse yalnızca terminal loguna basar.
    """
    smtp_host = os.getenv("SMTP_HOST", "smtp.gmail.com").strip()
    smtp_port = int(os.getenv("SMTP_PORT", "465").strip() or "465")
    smtp_user = os.getenv("SMTP_EMAIL", "").strip()
    smtp_pass = os.getenv("SMTP_APP_PASSWORD", "").strip()

    if not smtp_user or not smtp_pass:
        return False

    try:
        import smtplib
        import ssl
        from email.message import EmailMessage

        msg = EmailMessage()
        msg["Subject"] = f"OptiWear Doğrulama Kodunuz: {otp_code}"
        msg["From"] = f"OptiWear AI <{smtp_user}>"
        msg["To"] = recipient_email
        msg.set_content(
            f"Merhaba {full_name},\n\n"
            f"OptiWear hesabınızı doğrulamak için 6 haneli tek kullanımlık kodunuz:\n\n"
            f"   {otp_code}\n\n"
            f"Bu kod 15 dakika boyunca geçerlidir.\n"
            f"Eğer bu işlemi siz yapmadıysanız bu e-postayı dikkate almayınız."
        )

        context = ssl.create_default_context()
        with smtplib.SMTP_SSL(smtp_host, smtp_port, context=context, timeout=10) as server:
            server.login(smtp_user, smtp_pass)
            server.send_message(msg)
        print(f"[SMTP] Gerçek doğrulama e-postası gönderildi -> {recipient_email}", flush=True)
        return True
    except Exception as smtp_exc:
        print(f"[SMTP Uyarısı] E-posta gönderilemedi ({smtp_exc}), terminaldeki kodu kullanabilirsiniz.", flush=True)
        return False


def _issue_email_otp(db: Session, user: User) -> tuple[str, bool]:
    """
    6 haneli kriptografik rastgele OTP üretir, email_otps tablosuna (15 dk geçerli)
    kaydeder, SMTP ayarlıysa gerçek mail atar ve terminale yazdırır.
    """
    db.query(EmailOTP).filter(EmailOTP.user_id == user.id).delete()
    otp_code = f"{secrets.randbelow(900000) + 100000:06d}"
    expires_at = datetime.utcnow() + timedelta(minutes=15)

    otp_row = EmailOTP(
        user_id=user.id,
        otp_code=otp_code,
        expires_at=expires_at,
    )
    db.add(otp_row)
    db.commit()

    sent_real_mail = _send_smtp_otp_email_if_configured(user.email, user.full_name, otp_code)

    banner = (
        "\n========================================================\n"
        f"📧 [OptiWear OTP E-POSTA DOĞRULAMA KODU]\n"
        f"   Alıcı E-Posta : {user.email}\n"
        f"   6 Haneli Kod  : {otp_code}\n"
        f"   Gerçek Mail   : {'GÖNDERİLDİ (Gelen Kutusunu Kontrol Edin)' if sent_real_mail else 'SMTP Ayarsız -> Kod Bu Terminalde!'}\n"
        f"   Geçerlilik    : 15 Dakika ({expires_at.strftime('%H:%M:%S')} UTC)\n"
        "========================================================\n"
    )
    print(banner, flush=True)
    security_logger.info(f"[OTP] {user.email} için 6 haneli doğrulama kodu üretildi: {otp_code}")
    return otp_code, sent_real_mail


def _record_user_consents(
    db: Session,
    user_id: str,
    kvkk_notice_ack: bool,
    ai_thermal_processing: bool,
    text_version: str = CURRENT_LEGAL_TEXT_VERSION,
) -> None:
    """
    Kullanıcının KVKK Aydınlatma Metni okundu beyanını ve Google Gemini AI veri aktarımı
    açık rızasını user_consents tablosuna zaman damgalı olarak kaydeder.
    """
    safe_ver = _XSS_DANGEROUS_CHARS.sub("", (text_version or CURRENT_LEGAL_TEXT_VERSION).strip())[:32] or CURRENT_LEGAL_TEXT_VERSION
    now_dt = datetime.utcnow()

    for purpose_key, granted_val in (
        (CONSENT_PURPOSE_KVKK_NOTICE, bool(kvkk_notice_ack)),
        (CONSENT_PURPOSE_AI_PROCESSING, bool(ai_thermal_processing)),
    ):
        db.add(
            UserConsent(
                user_id=user_id,
                purpose=purpose_key,
                granted=granted_val,
                text_version=safe_ver,
                created_at=now_dt,
            )
        )
    db.commit()


def _get_user_consent_status(db: Session, user_id: str) -> ConsentStatusResponse:
    """
    Kullanıcının en güncel rıza kayıtlarını sorgular.
    Mevcut (eski) bir kullanıcının güncel metin sürümü için henüz kaydı yoksa
    requires_consent_prompt=True döner (kullanıcıyı kilitlemeden onay ekranı gösterilir).
    """
    rows = (
        db.query(UserConsent)
        .filter(UserConsent.user_id == user_id)
        .order_by(UserConsent.id.desc())
        .limit(30)
        .all()
    )

    latest_by_purpose: dict[str, UserConsent] = {}
    for r in rows:
        if r.purpose not in latest_by_purpose:
            latest_by_purpose[r.purpose] = r

    kvkk_row = latest_by_purpose.get(CONSENT_PURPOSE_KVKK_NOTICE)
    ai_row = latest_by_purpose.get(CONSENT_PURPOSE_AI_PROCESSING)

    has_current_kvkk = (
        kvkk_row is not None
        and kvkk_row.granted
        and kvkk_row.text_version == CURRENT_LEGAL_TEXT_VERSION
    )
    has_any_ai_record = ai_row is not None
    requires_prompt = not (has_current_kvkk and has_any_ai_record)

    kvkk_ack_val = bool(kvkk_row.granted) if kvkk_row is not None else False
    ai_consent_val = bool(ai_row.granted) if ai_row is not None else False

    if ai_consent_val:
        note = (
            "Açık rızanız aktif: Boy, kilo, terleme eğilimi, konum ve geçmiş senaryo verileriniz "
            "kişiselleştirilmiş kombin ve seyahat valizi önerisi üretmek için Google Gemini yapay zeka servisiyle işlenmektedir."
        )
    else:
        note = (
            "Açık rızanız geri çekilmiş/kapalı: Hesabınız ve hava durumu özellikleri çalışmaya devam eder; "
            "ancak boy, kilo, terleme eğilimi ve senaryo verileriniz yurt dışındaki Google Gemini servisine AKTARILMAZ. "
            "Öneriler yalnızca sunucu üzerindeki yerel kurallarla üretilir."
        )

    return ConsentStatusResponse(
        user_id=user_id,
        current_text_version=CURRENT_LEGAL_TEXT_VERSION,
        requires_consent_prompt=requires_prompt,
        kvkk_notice_ack=kvkk_ack_val,
        ai_thermal_processing=ai_consent_val,
        effect_note=note,
        history=[ConsentItemOut.model_validate(r) for r in rows[:10]],
    )


def _has_active_ai_consent(db: Session, user: Optional[User]) -> bool:
    """
    Giriş yapmış kullanıcının Google Gemini AI veri aktarımı için açık rızasını kontrol eder.
    - Kullanıcı açık rızasını geri çekmişse (granted=False) False döner ve veriler Gemini'ye gönderilmez.
    - Henüz rıza tablosunda kaydı olmayan mevcut kullanıcılar kilitlenmez (varsayılan True, ilk girişte onay sorulur).
    """
    if user is None:
        return True
    latest_ai = (
        db.query(UserConsent)
        .filter(
            UserConsent.user_id == user.id,
            UserConsent.purpose == CONSENT_PURPOSE_AI_PROCESSING,
        )
        .order_by(UserConsent.id.desc())
        .first()
    )
    if latest_ai is None:
        return True
    return bool(latest_ai.granted)


# ==========================================
# 1. KİMLİK DOĞRULAMA & HESAP YÖNETİMİ (/auth/*)
# ==========================================
@app.post(
    "/auth/register",
    response_model=RegisterOTPResponse,
    status_code=status.HTTP_201_CREATED,
    tags=["Kimlik Doğrulama (Auth)"],
)
def register_user(
    payload: RegisterRequest,
    request: Request,
    db: Session = Depends(get_db),
):
    """
    Yeni kullanıcı kaydı oluşturur ve 6 haneli OTP doğrulama kodu üretir:
    - Firewall Rate Limit: IP başına dakikada maksimum 5 deneme.
    - Şifre Argon2id/Scrypt ile hashlenir, telefon Fernet/AES ile şifrelenir.
    - is_verified=False olarak kaydedilir ve 6 haneli OTP terminale yazdırılır.
    """
    rate_limiter.check(request, bucket="auth_register", max_requests=5, window_seconds=60)

    if payload.kvkk_notice_accepted is False:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Kayıt işlemini tamamlamak için KVKK Aydınlatma Metni'ni okuduğunuzu onaylamalısınız.",
        )

    existing = db.query(User).filter(User.email == payload.email).first()
    if existing:
        if existing.is_verified:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Bu e-posta adresi ile doğrulanmış bir hesap zaten mevcut.",
            )
        # Henüz doğrulanmamış hesapsa bilgilerini güncelle ve yeni OTP gönder
        existing.hashed_password = hash_password(payload.password)
        existing.full_name = payload.full_name
        existing.phone_number = encrypt_pii(payload.phone_number)
        existing.is_active = True
        db.commit()
        _record_user_consents(
            db=db,
            user_id=existing.id,
            kvkk_notice_ack=bool(payload.kvkk_notice_accepted),
            ai_thermal_processing=bool(payload.ai_processing_consent),
            text_version=payload.consent_text_version or CURRENT_LEGAL_TEXT_VERSION,
        )
        otp_code, sent_real_mail = _issue_email_otp(db, existing)
        msg_text = (
            "Kayıt bilgileriniz güncellendi. E-postanıza gönderilen 6 haneli OTP kodunu doğrulayın."
            if sent_real_mail
            else f"Kayıt bilgileriniz güncellendi. Doğrulama Kodunuz: {otp_code}"
        )
        return RegisterOTPResponse(
            mesaj=msg_text,
            email=existing.email,
            verification_required=True,
            expires_in_minutes=15,
        )

    new_user = User(
        id=str(uuid.uuid4()),
        email=payload.email,
        hashed_password=hash_password(payload.password),
        full_name=payload.full_name,
        phone_number=encrypt_pii(payload.phone_number),
        is_active=True,
        is_verified=False,
        token_version=1,
    )
    db.add(new_user)
    db.flush()

    default_routine = UserRoutine(
        user_id=new_user.id,
        wake_up_time="07:30",
        sehir="İstanbul",
        ilce="",
        boy=175.0,
        kilo=75.0,
        terleme_egilimi="Hayır",
        notification_enabled=True,
    )
    db.add(default_routine)
    db.commit()
    db.refresh(new_user)

    _record_user_consents(
        db=db,
        user_id=new_user.id,
        kvkk_notice_ack=bool(payload.kvkk_notice_accepted),
        ai_thermal_processing=bool(payload.ai_processing_consent),
        text_version=payload.consent_text_version or CURRENT_LEGAL_TEXT_VERSION,
    )

    otp_code, sent_real_mail = _issue_email_otp(db, new_user)
    msg_text = (
        "Kayıt başarılı! Lütfen e-postanıza gönderilen 6 haneli OTP kodunu girerek hesabınızı doğrulayın."
        if sent_real_mail
        else f"Kayıt başarılı! Doğrulama Kodunuz: {otp_code}"
    )

    return RegisterOTPResponse(
        mesaj=msg_text,
        email=new_user.email,
        verification_required=True,
        expires_in_minutes=15,
    )


@app.post(
    "/auth/verify-email",
    response_model=TokenResponse,
    tags=["Kimlik Doğrulama (Auth)"],
)
def verify_email_otp(
    payload: VerifyEmailRequest,
    request: Request,
    db: Session = Depends(get_db),
):
    """
    6 Haneli E-Posta OTP Doğrulama Uç Noktası:
    - E-posta ve 6 haneli otp_code doğrulanır.
    - Kod doğru ve süresi (15 dk) geçmemişse is_verified=True yapılır ve
      JWT Access + Refresh Token döner.
    """
    rate_limiter.check(request, bucket="auth_verify_otp", max_requests=10, window_seconds=60)

    user = db.query(User).filter(User.email == payload.email).first()
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Bu e-posta adresine ait kullanıcı bulunamadı.",
        )

    otp_record = (
        db.query(EmailOTP)
        .filter(EmailOTP.user_id == user.id, EmailOTP.otp_code == payload.otp_code)
        .order_by(EmailOTP.id.desc())
        .first()
    )

    if not otp_record:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Girilen 6 haneli OTP doğrulama kodu hatalı.",
        )

    if otp_record.expires_at < datetime.utcnow():
        db.delete(otp_record)
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="OTP kodunun süresi (15 dk) dolmuş. Lütfen tekrar giriş veya kayıt deneyerek yeni kod alın.",
        )

    user.is_verified = True
    db.query(EmailOTP).filter(EmailOTP.user_id == user.id).delete()
    db.commit()
    db.refresh(user)

    security_logger.info(f"[AUTH] E-posta OTP doğrulaması başarılı -> user_id={user.id}")

    access_token = create_access_token(user.id, user.token_version)
    refresh_token = create_refresh_token(user.id, user.token_version)
    return TokenResponse(
        access_token=access_token,
        refresh_token=refresh_token,
        user=_to_user_profile_out(user),
    )


@app.post(
    "/auth/login",
    response_model=TokenResponse,
    tags=["Kimlik Doğrulama (Auth)"],
)
def login_user(
    payload: LoginRequest,
    request: Request,
    db: Session = Depends(get_db),
):
    """
    Güvenli Oturum Açma (JWT Access + Refresh Token):
    - Brute-Force Koruması: IP başına dakikada maksimum 5 deneme.
    - E-posta doğrulaması (is_verified=True) yapılmamış hesapların girişine izin verilmez.
    """
    rate_limiter.check(request, bucket="auth_login", max_requests=5, window_seconds=60)

    user = db.query(User).filter(User.email == payload.email).first()
    if not user or not verify_password(payload.password, user.hashed_password):
        security_logger.warning("[AUTH] Başarısız giriş denemesi.")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="E-posta adresi veya şifre hatalı.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Hesabınız dondurulmuş veya kapatılmış durumda.",
        )

    if not user.is_verified:
        otp_code, sent_real_mail = _issue_email_otp(db, user)
        detail_msg = (
            "E-posta adresiniz henüz doğrulanmamış. Yeni 6 haneli OTP kodunuz e-postanıza gönderildi."
            if sent_real_mail
            else f"E-posta adresiniz henüz doğrulanmamış. Yeni Doğrulama Kodunuz: {otp_code}"
        )
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=detail_msg,
        )

    access_token = create_access_token(user.id, user.token_version)
    refresh_token = create_refresh_token(user.id, user.token_version)
    security_logger.info(f"[AUTH] Başarılı giriş -> user_id={user.id}")

    return TokenResponse(
        access_token=access_token,
        refresh_token=refresh_token,
        user=_to_user_profile_out(user),
    )


@app.post(
    "/auth/refresh",
    response_model=TokenResponse,
    tags=["Kimlik Doğrulama (Auth)"],
)
def refresh_user_token(
    payload: RefreshTokenRequest,
    request: Request,
    db: Session = Depends(get_db),
):
    """
    Refresh Token kullanarak yeni Access + Refresh Token çifti üretir (Token Rotation).
    Flutter Dio Interceptor tarafından 401 alındığında otomatik çağrılır.
    """
    rate_limiter.check(request, bucket="auth_refresh", max_requests=15, window_seconds=60)

    claims = decode_token(payload.refresh_token, expected_type="refresh")
    user_id = claims.get("sub")
    token_version = claims.get("tv", 1)

    user = db.query(User).filter(User.id == user_id).first()
    if not user or not user.is_active or user.token_version != token_version:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Yenileme oturumu geçersiz veya sonlandırılmış.",
        )

    new_access = create_access_token(user.id, user.token_version)
    new_refresh = create_refresh_token(user.id, user.token_version)
    return TokenResponse(
        access_token=new_access,
        refresh_token=new_refresh,
        user=_to_user_profile_out(user),
    )


@app.get(
    "/auth/me",
    response_model=UserProfileOut,
    tags=["Kimlik Doğrulama (Auth)"],
)
def get_my_profile(current_user: User = Depends(get_current_active_user)):
    """Giriş yapmış kullanıcının profil bilgilerini (PII maskeli olarak) döner."""
    return _to_user_profile_out(current_user)


@app.put(
    "/auth/me",
    response_model=UserProfileOut,
    tags=["Kimlik Doğrulama (Auth)"],
)
def update_my_profile(
    payload: UserProfileUpdateRequest,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    """
    Kullanıcının Ad Soyad, E-posta, Profil Fotoğrafı (avatar_base64) ve
    Varsayılan Konum (Ülke/Şehir/İlçe/Koordinat) bilgilerini günceller ve
    UserRoutine varsayılan konumuyla senkronize eder.
    """
    if payload.email and payload.email != current_user.email:
        conflict = db.query(User).filter(User.email == payload.email, User.id != current_user.id).first()
        if conflict:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Bu e-posta adresi başka bir kullanıcı tarafından kullanılıyor.",
            )
        current_user.email = payload.email

    if payload.full_name is not None:
        current_user.full_name = payload.full_name

    if payload.avatar_base64 is not None:
        current_user.avatar_base64 = payload.avatar_base64

    if payload.default_location_name is not None:
        current_user.default_location_name = _XSS_DANGEROUS_CHARS.sub("", payload.default_location_name.strip())[:150]
    if payload.default_admin1 is not None:
        current_user.default_admin1 = _XSS_DANGEROUS_CHARS.sub("", payload.default_admin1.strip())[:150]
    if payload.default_country is not None:
        current_user.default_country = _XSS_DANGEROUS_CHARS.sub("", payload.default_country.strip())[:100]
    if payload.default_lat is not None:
        current_user.default_lat = payload.default_lat
    if payload.default_lon is not None:
        current_user.default_lon = payload.default_lon

    # Varsayılan konumu kullanıcının rutin profiliyle de senkronize et (sehir=admin1/Samsun, ilce=name/Tekkeköy)
    routine = db.query(UserRoutine).filter(UserRoutine.user_id == current_user.id).first()
    if routine:
        loc_name = (current_user.default_location_name or "").strip()
        adm_name = (current_user.default_admin1 or "").strip()
        if adm_name and _fold_tr(adm_name) != _fold_tr(loc_name):
            routine.sehir = adm_name
            routine.ilce = loc_name
        else:
            routine.sehir = adm_name or loc_name or "İstanbul"
            routine.ilce = ""
        if payload.default_lat is not None:
            routine.lat = current_user.default_lat
        if payload.default_lon is not None:
            routine.lon = current_user.default_lon

    db.commit()
    db.refresh(current_user)
    return _to_user_profile_out(current_user)


def _resolve_account_target_user(
    payload: AccountActionRequest,
    header_user: Optional[User],
    db: Session,
) -> User:
    """
    Kullanıcıyı şu 3 yöntemden biriyle çözümler:
    1. Swagger sağ üstteki 'Authorize 🔒' butonu (HTTP Authorization: Bearer Header)
    2. Request Body içindeki 'access_token' alanı
    3. Request Body içindeki 'email' (+ şifre doğrulaması) alanı
    """
    if header_user is not None:
        return header_user

    if payload.access_token and payload.access_token.strip() and payload.access_token.strip() != "string":
        raw_tok = payload.access_token.strip()
        if raw_tok.lower().startswith("bearer "):
            raw_tok = raw_tok[7:].strip()
        claims = decode_token(raw_tok, expected_type="access")
        uid = claims.get("sub")
        tv = claims.get("tv", 1)
        user = db.query(User).filter(User.id == uid).first()
        if not user or not user.is_active or user.token_version != tv:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Gönderilen access_token geçersiz veya süresi dolmuş.",
            )
        return user

    if payload.email and payload.email.strip() and payload.email.strip() != "string":
        normalized_email = payload.email.strip().lower()
        user = db.query(User).filter(User.email == normalized_email).first()
        if not user:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Belirtilen e-posta adresine ait kullanıcı bulunamadı.",
            )
        if not user.is_active:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Bu hesap zaten dondurulmuş veya silinmiş durumda.",
            )
        return user

    raise HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail=(
            "Kimlik doğrulama bilgisi eksik. Swagger sağ üstteki 'Authorize' butonuna "
            "access_token yapıştırabilir VEYA request body içindeki 'access_token' ya da "
            "'email' alanlarından birini doldurabilirsiniz."
        ),
        headers={"WWW-Authenticate": "Bearer"},
    )


@app.patch(
    "/auth/account",
    tags=["Kimlik Doğrulama (Auth)"],
)
def freeze_account(
    payload: AccountActionRequest,
    header_user: Optional[User] = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    """
    Hesap Dondurma (Soft-Delete):
    - Mevcut şifreyi doğrular, is_active=False yapar ve token_version'ı artırarak
      tüm cihazlardaki açık JWT oturumlarını anında düşürür.
    """
    current_user = _resolve_account_target_user(payload, header_user, db)

    if not verify_password(payload.password, current_user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="İşlem onayı için girilen şifre hatalı.",
        )

    current_user.is_active = False
    current_user.token_version += 1
    if current_user.routine:
        current_user.routine.notification_enabled = False
        current_user.routine.fcm_token = None
    db.commit()

    security_logger.info(f"[AUTH] Hesap donduruldu (soft-delete) -> user_id={current_user.id}")
    return {
        "durum": "donduruldu",
        "mesaj": "Hesabınız güvenli bir şekilde donduruldu ve tüm aktif oturumlarınız kapatıldı.",
    }


@app.delete(
    "/auth/account",
    tags=["Kimlik Doğrulama (Auth)"],
)
def delete_and_anonymize_account(
    payload: AccountActionRequest,
    header_user: Optional[User] = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    """
    Hesabı Kalıcı Silme (Hard-Delete):
    - Kullanıcının şifresini doğrular.
    - Kullanıcının tüm rutinlerini, senaryolarını ve 'users' tablosundaki kaydını
      veritabanından tamamen (fiziksel olarak) siler.
    """
    current_user = _resolve_account_target_user(payload, header_user, db)

    if not verify_password(payload.password, current_user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Hesap silme onayı için girilen şifre hatalı.",
        )

    deleted_user_id = current_user.id
    db.query(EmailOTP).filter(EmailOTP.user_id == deleted_user_id).delete()
    db.query(UserConsent).filter(UserConsent.user_id == deleted_user_id).delete()
    db.query(UserScenario).filter(UserScenario.user_id == deleted_user_id).delete()
    db.query(UserRoutine).filter(UserRoutine.user_id == deleted_user_id).delete()
    db.query(UserCustomRoutine).filter(UserCustomRoutine.user_id == deleted_user_id).delete()
    # Varsa daha önce anonimleştirilmiş hayalet kayıtları da temizle
    db.query(User).filter(User.email.like("deleted_%@anon.optiwear.local")).delete(synchronize_session=False)
    db.delete(current_user)
    db.commit()

    security_logger.info(f"[AUTH] Hesap veritabanından kalıcı olarak silindi (hard-delete) -> user_id={deleted_user_id}")
    return {
        "durum": "silindi",
        "mesaj": "Hesabınız ve tüm ilişkili verileriniz veritabanından kalıcı olarak tamamen silindi.",
    }


@app.get(
    "/consents/me",
    response_model=ConsentStatusResponse,
    tags=["Kimlik Doğrulama (Auth) & KVKK Rıza Yönetimi"],
)
def get_my_consents(
    request: Request,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    """
    Giriş yapmış kullanıcının KVKK Aydınlatma Metni okundu beyanını ve
    Google Gemini yapay zeka veri aktarımı açık rıza durumunu döner.
    """
    rate_limiter.check(request, bucket="consents_read", max_requests=60, window_seconds=60)
    return _get_user_consent_status(db=db, user_id=current_user.id)


@app.post(
    "/consents/me",
    response_model=ConsentStatusResponse,
    tags=["Kimlik Doğrulama (Auth) & KVKK Rıza Yönetimi"],
)
def update_my_consents(
    payload: ConsentUpdateRequest,
    request: Request,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    """
    Kullanıcının KVKK Aydınlatma Metni beyanını ve Google Gemini AI açık rızasını
    kaydeder veya geri çeker (user_consents tablosuna zaman damgalı kayıt ekler).
    """
    rate_limiter.check(request, bucket="consents_write", max_requests=20, window_seconds=60)
    if not payload.kvkk_notice_ack:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="KVKK Aydınlatma Metni'ni okuduğunuzu onaylamalısınız.",
        )

    _record_user_consents(
        db=db,
        user_id=current_user.id,
        kvkk_notice_ack=payload.kvkk_notice_ack,
        ai_thermal_processing=payload.ai_thermal_processing,
        text_version=payload.text_version,
    )
    security_logger.info(
        f"[CONSENT] Rıza durumu güncellendi -> user_id={current_user.id} | "
        f"ai_thermal_processing={payload.ai_thermal_processing} | ver={payload.text_version}"
    )
    return _get_user_consent_status(db=db, user_id=current_user.id)


# ==========================================
# 2. GÜNLÜK RUTİN & SABAH BİLDİRİM SERVİSİ (/routines/*)
# ==========================================
@app.get(
    "/routines/me",
    response_model=RoutineOut,
    tags=["Günlük Rutin & Mobil Bildirim"],
)
def get_my_routine(
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    """Kullanıcının uyanma saati ve günlük rutin tercihlerini döner."""
    routine = db.query(UserRoutine).filter(UserRoutine.user_id == current_user.id).first()
    if not routine:
        routine = UserRoutine(
            user_id=current_user.id,
            wake_up_time="07:30",
            sehir="İstanbul",
            ilce="",
            boy=175.0,
            kilo=75.0,
            terleme_egilimi="Hayır",
            notification_enabled=True,
        )
        db.add(routine)
        db.commit()
        db.refresh(routine)
    return routine


@app.put(
    "/routines/me",
    response_model=RoutineOut,
    tags=["Günlük Rutin & Mobil Bildirim"],
)
def update_my_routine(
    payload: RoutineUpdateRequest,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    """
    Flutter mobil uygulamasından kullanıcının uyanma saati (wake_up_time),
    konumu, boy/kilo verileri ve FCM bildirim anahtarını günceller.
    """
    routine = db.query(UserRoutine).filter(UserRoutine.user_id == current_user.id).first()
    if not routine:
        routine = UserRoutine(user_id=current_user.id)
        db.add(routine)

    routine.wake_up_time = payload.wake_up_time
    routine.sehir = payload.sehir
    routine.ilce = payload.ilce
    routine.lat = payload.lat
    routine.lon = payload.lon
    routine.boy = payload.boy
    routine.kilo = payload.kilo
    routine.terleme_egilimi = payload.terleme_egilimi
    routine.notification_enabled = payload.notification_enabled
    if payload.fcm_token is not None:
        routine.fcm_token = payload.fcm_token

    db.commit()
    db.refresh(routine)
    return routine


@app.post(
    "/routines/me/morning-brief",
    response_model=RecommendationResponse,
    tags=["Günlük Rutin & Mobil Bildirim"],
)
async def trigger_morning_routine_brief(
    request: Request,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    """
    Kullanıcının kayıtlı uyanma rutini (user_routines) ve kişisel termal
    hafızasını (user_scenarios) birleştirerek sabah kombin bildirimini üretir.
    """
    rate_limiter.check(request, bucket="morning_brief", max_requests=10, window_seconds=60)

    routine = db.query(UserRoutine).filter(UserRoutine.user_id == current_user.id).first()
    if not routine:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Kayıtlı günlük rutin bulunamadı. Lütfen önce /routines/me üzerinden rutininizi kaydedin.",
        )

    req_model = RecommendationRequest(
        sehir=routine.sehir,
        ilce=routine.ilce,
        lat=routine.lat,
        lon=routine.lon,
        boy=routine.boy,
        kilo=routine.kilo,
        terleme_egilimi=routine.terleme_egilimi,
        gecmis_senaryolar=[],
    )
    return await get_recommendation(
        user_data=req_model,
        request=request,
        db=db,
        current_user=current_user,
    )


def _to_custom_routine_out(item: UserCustomRoutine) -> CustomRoutineOut:
    lead_mins = int(getattr(item, "lead_minutes", 15) or 15)
    notify_time = _compute_minutes_before(item.routine_time, lead_mins)
    summary_msg = getattr(item, "notification_summary", None) or (
        f"'{item.routine_title}' ({item.routine_time}) için hava durumuna uygun "
        "rahat bir iç kat, fermuarlı orta kat ve rüzgar veya yağışa karşı koruyucu dış kat tercih et."
    )
    return CustomRoutineOut(
        id=item.id,
        user_id=item.user_id,
        routine_title=item.routine_title,
        routine_time=item.routine_time,
        lead_minutes=lead_mins,
        notify_time=notify_time,
        days_of_week=item.days_of_week,
        is_enabled=bool(getattr(item, "is_enabled", True)),
        notification_message=summary_msg,
        sound_asset="routine_alert.mp3",
        created_at=item.created_at,
    )


@app.get(
    "/routines/custom",
    response_model=List[CustomRoutineOut],
    tags=["Günlük Rutin & Mobil Bildirim"],
)
def list_custom_routines(
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(get_optional_user),
):
    """Kullanıcının eklediği özel günlük rutinleri (ve seçilen süre önceki bildirim saatlerini) listeler."""
    query = db.query(UserCustomRoutine)
    if current_user is not None:
        query = query.filter(UserCustomRoutine.user_id == current_user.id)
    else:
        query = query.filter(UserCustomRoutine.user_id.is_(None))
    rows = query.order_by(UserCustomRoutine.routine_time.asc()).all()
    return [_to_custom_routine_out(r) for r in rows]


@app.post(
    "/routines/custom",
    response_model=CustomRoutineOut,
    status_code=status.HTTP_201_CREATED,
    tags=["Günlük Rutin & Mobil Bildirim"],
)
async def create_custom_routine(
    payload: CustomRoutineCreate,
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(get_optional_user),
):
    """
    Kullanıcının yeni bir özel rutin kaydetmesini sağlar; kullanıcının seçtiği dakika kadar
    öncesine (lead_minutes) gerçek sistem kombin yorumunun 3-4 cümlelik özetini üretir.
    """
    if isinstance(payload.days_of_week, list):
        days_str = ",".join(
            _XSS_DANGEROUS_CHARS.sub("", d.strip()) for d in payload.days_of_week if d.strip()
        )
    else:
        days_str = _XSS_DANGEROUS_CHARS.sub("", (payload.days_of_week or "").strip())

    if not days_str:
        days_str = "Pzt,Sal,Çar,Per,Cum,Cmt,Paz"

    uid = current_user.id if current_user is not None else None

    # Kullanıcının profilini ve hava durumunu çekip gerçek 3-4 cümlelik kombin yorumu üret
    sehir_val = "İstanbul"
    ilce_val = ""
    boy_val = 175.0
    kilo_val = 75.0
    terleme_val = "Hayır"

    if uid is not None:
        prof = db.query(UserRoutine).filter(UserRoutine.user_id == uid).first()
        if prof:
            sehir_val = prof.sehir or "İstanbul"
            ilce_val = prof.ilce or ""
            boy_val = prof.boy or 175.0
            kilo_val = prof.kilo or 75.0
            terleme_val = prof.terleme_egilimi or "Hayır"

    ai_short_summary = ""
    try:
        weather = await fetch_weather_data(sehir=sehir_val, ilce=ilce_val)
        boy_m = boy_val / 100.0
        vke = round(kilo_val / (boy_m ** 2), 2)
        sc_query = db.query(UserScenario)
        if uid is not None:
            sc_query = sc_query.filter(UserScenario.user_id == uid)
        else:
            sc_query = sc_query.filter(UserScenario.user_id.is_(None))
        past_sc = [r.scenario_text for r in sc_query.order_by(UserScenario.id.desc()).limit(10).all()]

        req_obj = RecommendationRequest(
            sehir=sehir_val,
            ilce=ilce_val,
            boy=boy_val,
            kilo=kilo_val,
            terleme_egilimi=terleme_val,
            gecmis_senaryolar=[],
        )
        full_ai_text = await generate_ai_recommendation(
            user_data=req_obj,
            resolved_location=weather["resolved_city"],
            temp=weather["temp"],
            feels_like=weather["feels_like"],
            wind_speed=weather["wind_speed"],
            weather_status=weather["weather_status"],
            vke=vke,
            past_scenarios=past_sc,
            wmo_code=weather.get("wmo_code", 0),
            humidity=weather.get("humidity", 55),
            precipitation=weather.get("precipitation", 0.0),
            wind_gusts=weather.get("wind_gusts"),
            is_day=weather.get("is_day", True),
            yerel_saat=weather.get("yerel_saat"),
            gun_dilimi=weather.get("gun_dilimi"),
            hava_durumu_etiketi=weather.get("hava_durumu_etiketi"),
            allow_external_ai=_has_active_ai_consent(db, current_user),
        )
        ai_short_summary = _shorten_to_3_4_sentences(full_ai_text)
    except Exception:
        if str(terleme_val).strip().lower() in ("evet", "true", "1"):
            ai_short_summary = (
                f"{sehir_val} konumunda '{payload.routine_title}' ({payload.routine_time}) rutinin için "
                "iç katta pamuklu yerine nemi dışarı taşıyan çabuk kuruyan bir üst giy. "
                "Üzerine fermuarlı orta kat ve koruyucu dış kat alarak üç kat giyin."
            )
        else:
            ai_short_summary = (
                f"{sehir_val} konumunda '{payload.routine_title}' ({payload.routine_time}) rutinin için "
                "hava sıcaklığına uygun rahat bir iç kat ve sıcak tutan orta kat tercih et. "
                "Dışarı çıkarken rüzgar ve yağışa karşı koruyucu dış katını yanına al."
            )

    new_routine = UserCustomRoutine(
        user_id=uid,
        routine_title=payload.routine_title,
        routine_time=payload.routine_time,
        days_of_week=days_str[:100],
        lead_minutes=payload.lead_minutes,
        notification_summary=ai_short_summary[:600],
    )
    db.add(new_routine)
    db.commit()
    db.refresh(new_routine)
    return _to_custom_routine_out(new_routine)


@app.delete(
    "/routines/custom/{routine_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    tags=["Günlük Rutin & Mobil Bildirim"],
)
def delete_custom_routine(
    routine_id: int,
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(get_optional_user),
):
    """Kayıtlı bir özel rutini ID'sine göre siler."""
    query = db.query(UserCustomRoutine).filter(UserCustomRoutine.id == routine_id)
    if current_user is not None:
        query = query.filter(UserCustomRoutine.user_id == current_user.id)
    item = query.first()
    if not item:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Silinmek istenen özel rutin bulunamadı.",
        )
    db.delete(item)
    db.commit()
    return None


@app.patch(
    "/routines/custom/{routine_id}/toggle",
    response_model=CustomRoutineOut,
    tags=["Günlük Rutin & Mobil Bildirim"],
)
def toggle_custom_routine(
    routine_id: int,
    is_enabled: bool = True,
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(get_optional_user),
):
    """Kayıtlı bir özel rutinin bildirimini açar veya kapatır (Switch)."""
    query = db.query(UserCustomRoutine).filter(UserCustomRoutine.id == routine_id)
    if current_user is not None:
        query = query.filter(UserCustomRoutine.user_id == current_user.id)
    item = query.first()
    if not item:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Güncellenmek istenen rutin bulunamadı.",
        )
    item.is_enabled = is_enabled
    db.commit()
    db.refresh(item)
    return _to_custom_routine_out(item)


# ==========================================
# 3. GENEL & HAVA DURUMU / ÖNERİ ENDPOINT'LERİ
# ==========================================
@app.get("/")
def root():
    return {
        "proje": "OptiWear API (v5.1)",
        "mesaj": "OptiWear Güvenli Hava Durumu, Rutin & Kıyafet Öneri AI 8001 portunda çalışıyor!",
        "dokumantasyon": "http://127.0.0.1:8001/docs",
        "endpoints": [
            "POST /auth/register",
            "POST /auth/login",
            "POST /auth/refresh",
            "GET /auth/me",
            "PATCH /auth/account (Hesap Dondur)",
            "DELETE /auth/account (Hesap Sil & Anonimleştir)",
            "GET /routines/me",
            "PUT /routines/me",
            "POST /routines/me/morning-brief",
            "GET /scenarios",
            "POST /scenarios",
            "DELETE /scenarios/{scenario_id}",
            "GET /ip-location",
            "POST /get-recommendation",
        ],
    }


@app.get("/ip-location")
async def get_ip_location():
    """
    Masaüstü tarayıcılarda HTML5 Geolocation izni veya GPS donanımı olmadığında
    kullanıcının konumunu (İl, İlçe, Enlem, Boylam) IP üzerinden yedek olarak bulur.
    """
    transport = httpx.AsyncHTTPTransport(local_address="0.0.0.0")
    try:
        async with httpx.AsyncClient(transport=transport, timeout=6.0) as client:
            res = await client.get("http://ip-api.com/json/?fields=status,countryCode,regionName,city,lat,lon")
            if res.status_code == 200:
                data = res.json()
                if data.get("status") == "success":
                    return {
                        "city": data.get("regionName") or data.get("city") or "Ankara",
                        "district": data.get("city") or "",
                        "lat": round(float(data["lat"]), 4),
                        "lon": round(float(data["lon"]), 4),
                    }
    except Exception:
        pass
    raise HTTPException(
        status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        detail="Otomatik konum servisine ulaşılamadı.",
    )


@app.get("/scenarios", response_model=List[ScenarioOut])
def list_scenarios(
    request: Request,
    limit: Optional[int] = None,
    offset: int = 0,
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(get_optional_user),
):
    """Kullanıcının kaydettiği geçmiş senaryoları yeniden eskiye listeler (opsiyonel limit/offset destekli)."""
    rate_limiter.check(request, bucket="scenarios_read", max_requests=60, window_seconds=60)
    if offset < 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="offset değeri negatif olamaz.",
        )
    if limit is not None and (limit <= 0 or limit > 200):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="limit değeri 1 ile 200 arasında olmalıdır.",
        )

    query = db.query(UserScenario)
    if current_user is not None:
        query = query.filter(UserScenario.user_id == current_user.id)
    else:
        query = query.filter(UserScenario.user_id.is_(None))

    ordered = query.order_by(UserScenario.id.desc())
    if offset > 0:
        ordered = ordered.offset(offset)
    if limit is not None:
        ordered = ordered.limit(limit)
    return ordered.all()


@app.post("/scenarios", response_model=List[ScenarioOut], status_code=status.HTTP_201_CREATED)
def create_scenario(
    payload: ScenarioCreate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(get_optional_user),
):
    """Tekli veya çoklu kişisel termal deneyim senaryosu kaydeder."""
    rate_limiter.check(request, bucket="scenarios_write", max_requests=30, window_seconds=60)
    items_to_add: List[str] = []

    if payload.scenario_text and payload.scenario_text.strip():
        items_to_add.append(payload.scenario_text.strip())

    if payload.scenarios:
        for s in payload.scenarios:
            if s and s.strip() and s.strip() != "string":
                items_to_add.append(s.strip())

    if not items_to_add:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="En az bir geçerli senaryo metni girmelisiniz.",
        )

    uid = current_user.id if current_user is not None else None
    created_records: List[UserScenario] = []
    for text_val in items_to_add:
        sanitized_text = _XSS_DANGEROUS_CHARS.sub("", text_val)[:500]
        new_item = UserScenario(user_id=uid, scenario_text=sanitized_text)
        db.add(new_item)
        created_records.append(new_item)

    db.commit()
    for rec in created_records:
        db.refresh(rec)

    return created_records


@app.post("/scenarios/bulk-delete", response_model=ScenarioBulkDeleteResponse)
def bulk_delete_scenarios(
    payload: ScenarioBulkDeleteRequest,
    request: Request,
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(get_optional_user),
):
    """
    Seçilen senaryo ID listesini tek bir veritabanı transaction'ı içinde siler.
    Kullanıcıya ait olmayan ID'ler sessizce atlanır ve bilgi sızdırılmaz.
    """
    rate_limiter.check(request, bucket="scenarios_write", max_requests=30, window_seconds=60)

    query = db.query(UserScenario).filter(UserScenario.id.in_(payload.ids))
    if current_user is not None:
        query = query.filter(UserScenario.user_id == current_user.id)
    else:
        query = query.filter(UserScenario.user_id.is_(None))

    owned_rows = query.all()
    deleted_ids = [row.id for row in owned_rows]

    if owned_rows:
        for row in owned_rows:
            db.delete(row)
        db.commit()

    return ScenarioBulkDeleteResponse(
        deleted_count=len(deleted_ids),
        deleted_ids=deleted_ids,
    )


@app.delete("/scenarios/{scenario_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_scenario(
    scenario_id: int,
    request: Request,
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(get_optional_user),
):
    """
    Kayıtlı bir senaryoyu ID'sine göre siler.
    Sahiplik kontrolü: current_user varsa yalnızca kendi kaydı,
    yoksa yalnızca user_id IS NULL olan anonim kayıt silinebilir.
    Başkasının kaydı için 404 döner (bilgi sızdırmaz).
    """
    rate_limiter.check(request, bucket="scenarios_write", max_requests=30, window_seconds=60)
    query = db.query(UserScenario).filter(UserScenario.id == scenario_id)
    if current_user is not None:
        query = query.filter(UserScenario.user_id == current_user.id)
    else:
        query = query.filter(UserScenario.user_id.is_(None))

    item = query.first()
    if not item:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Silinmek istenen senaryo bulunamadı.",
        )
    db.delete(item)
    db.commit()
    return None


@app.post("/get-recommendation", response_model=RecommendationResponse)
async def get_recommendation(
    user_data: RecommendationRequest,
    request: Request,
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(get_optional_user),
):
    # Firewall Hız Sınırı: Gemini API kota koruması (Dakikada max 15 istek)
    rate_limiter.check(request, bucket="get_recommendation", max_requests=15, window_seconds=60)

    # 1. Mikro-lokasyon (İl+İlçe veya GPS koordinatı) hava, rüzgar ve WMO hava olayı verisini çek
    weather = await fetch_weather_data(
        sehir=user_data.sehir,
        ilce=user_data.ilce,
        lat=user_data.lat,
        lon=user_data.lon,
    )

    uid = current_user.id if current_user is not None else None

    # 2. İstek içinde doğrudan gönderilen yeni senaryolar varsa veritabanına kaydet
    if user_data.gecmis_senaryolar:
        existing_query = db.query(UserScenario)
        if uid is not None:
            existing_query = existing_query.filter(UserScenario.user_id == uid)
        else:
            existing_query = existing_query.filter(UserScenario.user_id.is_(None))
        existing_texts = {r.scenario_text for r in existing_query.all()}

        for s in user_data.gecmis_senaryolar:
            cleaned_s = _XSS_DANGEROUS_CHARS.sub("", (s or "").strip())[:500]
            if cleaned_s and cleaned_s != "string" and cleaned_s not in existing_texts:
                db.add(UserScenario(user_id=uid, scenario_text=cleaned_s))
                existing_texts.add(cleaned_s)
        db.commit()

    # 3. Veritabanındaki geçmiş kullanıcı senaryolarını çek
    scenario_query = db.query(UserScenario)
    if uid is not None:
        scenario_query = scenario_query.filter(UserScenario.user_id == uid)
    else:
        scenario_query = scenario_query.filter(UserScenario.user_id.is_(None))

    saved_rows = scenario_query.order_by(UserScenario.id.desc()).limit(15).all()
    past_scenarios = [row.scenario_text for row in saved_rows]

    # 4. VKE hesapla ve tüm bağlamı Gemini AI'a gönder
    boy_metre = user_data.boy / 100.0
    vke = round(user_data.kilo / (boy_metre ** 2), 2)

    is_day_val = bool(weather.get("is_day", True))
    etiket_val = weather.get("hava_durumu_etiketi") or format_weather_display_label(
        weather["weather_status"], weather["wmo_code"], is_day_val
    )

    oneri_metni = await generate_ai_recommendation(
        user_data=user_data,
        resolved_location=weather["resolved_city"],
        temp=weather["temp"],
        feels_like=weather["feels_like"],
        wind_speed=weather["wind_speed"],
        weather_status=weather["weather_status"],
        vke=vke,
        past_scenarios=past_scenarios,
        wmo_code=weather.get("wmo_code", 0),
        humidity=weather.get("humidity", 55),
        precipitation=weather.get("precipitation", 0.0),
        wind_gusts=weather.get("wind_gusts"),
        is_day=is_day_val,
        yerel_saat=weather.get("yerel_saat"),
        gun_dilimi=weather.get("gun_dilimi"),
        hava_durumu_etiketi=etiket_val,
        allow_external_ai=_has_active_ai_consent(db, current_user),
    )

    return RecommendationResponse(
        sehir=weather["resolved_city"],
        sicaklik=weather["temp"],
        hissedilen_sicaklik=weather["feels_like"],
        ruzgar_hizi=weather["wind_speed"],
        wmo_kodu=weather["wmo_code"],
        hava_durumu_durumu=weather["weather_status"],
        is_day=is_day_val,
        yerel_saat=weather.get("yerel_saat"),
        gun_dilimi=weather.get("gun_dilimi"),
        hava_durumu_etiketi=etiket_val,
        vke=vke,
        kullanilan_senaryo_sayisi=len(past_scenarios),
        oneri=oneri_metni,
    )


# ==========================================
# 4. ULUSLARARASI KONUM ARAMA & HIZLI HAVA DURUMU
# ==========================================
def _fold_tr(text_val: str) -> str:
    """Türkçe karakter duyarsız karşılaştırma için yardımcı (Örn: Tekkeköy -> tekkekoy)."""
    s = unicodedata.normalize("NFC", (text_val or "").strip())
    table = str.maketrans("çğıöşüÇĞİÖŞÜI", "cgiosucgiosui")
    return s.translate(table).lower().replace("\u0307", "")


def _clean_admin_name(raw_admin: str) -> str:
    cleaned = (raw_admin or "").strip()
    cleaned = re.sub(r"\s+(İli|Ili|Province|Governorate|Vilâyeti)$", "", cleaned, flags=re.IGNORECASE).strip()
    if cleaned == "Türkiye Cumhuriyeti":
        return "Türkiye"
    return cleaned


def _format_open_meteo_candidate(r: dict) -> GlobalLocationItem:
    name = (r.get("name") or "").strip()
    admin1 = _clean_admin_name(r.get("admin1") or "")
    country = _clean_admin_name(r.get("country") or "")
    country_code = (r.get("country_code") or "").upper().strip()
    lat_v = float(r.get("latitude", 0.0))
    lon_v = float(r.get("longitude", 0.0))

    # sehir & ilce ayrımı: İl ve ilçe farklıysa sehir=admin1 (Samsun), ilce=name (Tekkeköy)
    if admin1 and _fold_tr(admin1) != _fold_tr(name):
        sehir_val = admin1
        ilce_val = name
    else:
        sehir_val = admin1 or name
        ilce_val = ""

    parts = [p for p in [name, admin1, country] if p]
    dedup_parts: List[str] = []
    for p in parts:
        if not dedup_parts or _fold_tr(dedup_parts[-1]) != _fold_tr(p):
            dedup_parts.append(p)
    display = ", ".join(dedup_parts)

    return GlobalLocationItem(
        name=name,
        admin1=admin1,
        sehir=sehir_val,
        ilce=ilce_val,
        country=country,
        country_code=country_code,
        latitude=round(lat_v, 4),
        longitude=round(lon_v, 4),
        display_name=display,
    )


async def _fetch_nominatim_candidates(query: str, client: httpx.AsyncClient) -> List[dict]:
    """
    Open-Meteo'nun eksik bıraktığı kentsel ilçeleri (Örn: Samsun Atakum, İlkadım, Canik,
    Berlin Mitte, Paris Montmartre vb.) yakalamak için OpenStreetMap Nominatim araması yapar
    ve Open-Meteo aday sözlüğü yapısına normalize eder.
    """
    try:
        res = await client.get(
            "https://nominatim.openstreetmap.org/search",
            params={
                "q": query,
                "format": "jsonv2",
                "addressdetails": 1,
                "limit": 10,
                "accept-language": "tr",
            },
            headers={"User-Agent": "OptiWearApp/1.6 (https://github.com/mihsanersoy/kiyafet-oneri-ai)"},
        )
        if res.status_code != 200:
            return []
        items = res.json()
        if not isinstance(items, list):
            return []

        normalized: List[dict] = []
        for item in items:
            addr = item.get("address") or {}
            place_name = (
                addr.get("town")
                or addr.get("city_district")
                or addr.get("borough")
                or addr.get("suburb")
                or addr.get("municipality")
                or addr.get("county")
                or item.get("name")
                or ""
            ).strip()
            admin1 = (
                addr.get("province")
                or addr.get("state")
                or addr.get("city")
                or addr.get("region")
                or ""
            ).strip()
            country = (addr.get("country") or "").strip()
            country_code = (addr.get("country_code") or "").upper().strip()

            if not place_name:
                continue

            normalized.append(
                {
                    "name": place_name,
                    "admin1": _clean_admin_name(admin1),
                    "country": _clean_admin_name(country),
                    "country_code": country_code,
                    "latitude": float(item.get("lat", 0.0)),
                    "longitude": float(item.get("lon", 0.0)),
                }
            )
        return normalized
    except Exception:
        return []


# Türkiye'nin büyükşehir merkez/önemli ilçeleri için hızlı tamamlama sözlüğü
# (Kullanıcı sadece "Samsun" yazdığında Samsun merkez ilçelerinin de listede hemen çıkmasını sağlar)
_PROVINCE_MAJOR_DISTRICTS = {
    "samsun": [
        ("Atakum", "Samsun", 41.3335, 36.2625),
        ("İlkadım", "Samsun", 41.2867, 36.3300),
        ("Canik", "Samsun", 41.2650, 36.3622),
        ("Tekkeköy", "Samsun", 41.2117, 36.4600),
        ("Bafra", "Samsun", 41.5678, 35.9069),
        ("Çarşamba", "Samsun", 41.1981, 36.7219),
        ("Terme", "Samsun", 41.2092, 36.9739),
        ("Vezirköprü", "Samsun", 41.1436, 35.4547),
        ("Havza", "Samsun", 40.9711, 35.6625),
        ("Alaçam", "Samsun", 41.6108, 35.5956),
        ("19 Mayıs", "Samsun", 41.4919, 36.0811),
        ("Kavak", "Samsun", 41.0736, 36.0408),
        ("Ladik", "Samsun", 40.9114, 35.8919),
        ("Salıpazarı", "Samsun", 41.0814, 36.8350),
        ("Ayvacık", "Samsun", 40.9906, 36.6344),
        ("Asarcık", "Samsun", 41.0369, 36.2297),
        ("Yakakent", "Samsun", 41.6339, 35.5289),
    ],
    "istanbul": [
        ("Kadıköy", "İstanbul", 40.9903, 29.0292),
        ("Beşiktaş", "İstanbul", 41.0428, 29.0075),
        ("Üsküdar", "İstanbul", 41.0256, 29.0153),
        ("Şişli", "İstanbul", 41.0605, 28.9872),
        ("Bakırköy", "İstanbul", 40.9801, 28.8721),
        ("Fatih", "İstanbul", 41.0186, 28.9397),
        ("Sarıyer", "İstanbul", 41.1667, 29.0500),
        ("Beyoğlu", "İstanbul", 41.0369, 28.9775),
        ("Maltepe", "İstanbul", 40.9357, 29.1551),
        ("Ataşehir", "İstanbul", 40.9833, 29.1278),
    ],
    "ankara": [
        ("Çankaya", "Ankara", 39.9000, 32.8600),
        ("Keçiören", "Ankara", 39.9917, 32.8625),
        ("Yenimahalle", "Ankara", 39.9719, 32.8119),
        ("Etimesgut", "Ankara", 39.9458, 32.6681),
        ("Sincan", "Ankara", 39.9747, 32.5825),
        ("Mamak", "Ankara", 39.9272, 32.9167),
        ("Gölbaşı", "Ankara", 39.7919, 32.8069),
    ],
    "izmir": [
        ("Konak", "İzmir", 38.4189, 27.1287),
        ("Karşıyaka", "İzmir", 38.4597, 27.1156),
        ("Bornova", "İzmir", 38.4697, 27.2219),
        ("Buca", "İzmir", 38.3878, 27.1744),
        ("Çeşme", "İzmir", 38.3228, 26.3061),
        ("Urla", "İzmir", 38.3222, 26.7647),
    ],
    "antalya": [
        ("Muratpaşa", "Antalya", 36.8850, 30.7250),
        ("Konyaaltı", "Antalya", 36.8780, 30.6300),
        ("Kepez", "Antalya", 36.9300, 30.7100),
        ("Alanya", "Antalya", 36.5438, 31.9998),
        ("Kaş", "Antalya", 36.2018, 29.6377),
        ("Kemer", "Antalya", 36.5978, 30.5603),
        ("Manavgat", "Antalya", 36.7867, 31.4431),
    ],
}


@app.get(
    "/locations/search",
    response_model=List[GlobalLocationItem],
    tags=["Uluslararası Konum & Hava Durumu"],
)
async def search_global_locations(q: str = ""):
    """
    Akıllı Uluslararası & İlçe Konum Ayrıştırıcı (Open-Meteo + OpenStreetMap Nominatim Hibrit):
    - Tek kelime ("Atakum", "Tekkeköy" veya "Samsun") yazıldığında hem Open-Meteo'dan hem
      gerektiğinde Nominatim ve ilçe dizininden sonuçları döndürür.
    - İl adı yazıldığında (Örn: "Samsun") il merkeziyle birlikte o ilin ilçelerini de hemen listeler.
    - Birden fazla kelime ("samsun atakum", "Tekkeköy Samsun", "berlin mitte") yazıldığında
      kelimeleri parçalar; Open-Meteo ve Nominatim sonuçlarını birleştirip en alakalı ilçeyi en üste çıkarır.
    """
    query = _XSS_DANGEROUS_CHARS.sub("", (q or "").strip())
    if len(query) < 2:
        return []

    tokens = [t.strip() for t in re.split(r"[\s,]+", query) if len(t.strip()) >= 2]
    geo_url = "https://geocoding-api.open-meteo.com/v1/search"
    transport = httpx.AsyncHTTPTransport(local_address="0.0.0.0")

    async def _fetch_open_meteo(term: str, client: httpx.AsyncClient) -> List[dict]:
        try:
            res = await client.get(
                geo_url,
                params={"name": term, "count": 15, "language": "tr", "format": "json"},
            )
            if res.status_code != 200:
                return []
            return res.json().get("results") or []
        except Exception:
            return []

    try:
        async with httpx.AsyncClient(transport=transport, timeout=8.0) as client:
            raw_results: List[dict] = []
            seen_names = set()

            def _add_candidate(cand: dict):
                nm = _fold_tr(cand.get("name") or "")
                adm = _fold_tr(_clean_admin_name(cand.get("admin1") or ""))
                cnt = _fold_tr(_clean_admin_name(cand.get("country") or ""))
                dedup_key = (nm, adm, cnt)
                if nm and dedup_key not in seen_names:
                    seen_names.add(dedup_key)
                    raw_results.append(cand)

            folded_query = _fold_tr(query)

            if len(tokens) == 1:
                tok_folded = _fold_tr(tokens[0])

                # 1. Eğer aranan kelime büyükşehir/il veya ilçesiyle eşleşiyorsa önce yerel dizinden ekle
                for prov_key, dist_list in _PROVINCE_MAJOR_DISTRICTS.items():
                    if tok_folded == prov_key or prov_key.startswith(tok_folded):
                        prov_title = dist_list[0][1]
                        # Önce il merkezini ekle
                        om_prov = await _fetch_open_meteo(prov_title, client)
                        for r in om_prov[:1]:
                            _add_candidate(r)
                        # Ardından o ilin tüm ilçelerini ekle
                        for d_name, p_name, d_lat, d_lon in dist_list:
                            _add_candidate(
                                {
                                    "name": d_name,
                                    "admin1": p_name,
                                    "country": "Türkiye",
                                    "country_code": "TR",
                                    "latitude": d_lat,
                                    "longitude": d_lon,
                                }
                            )
                    else:
                        for d_name, p_name, d_lat, d_lon in dist_list:
                            if tok_folded in _fold_tr(d_name):
                                _add_candidate(
                                    {
                                        "name": d_name,
                                        "admin1": p_name,
                                        "country": "Türkiye",
                                        "country_code": "TR",
                                        "latitude": d_lat,
                                        "longitude": d_lon,
                                    }
                                )

                # 2. Open-Meteo araması
                om_single = await _fetch_open_meteo(tokens[0], client)
                for r in om_single:
                    _add_candidate(r)

                # 3. Eğer Open-Meteo'dan yeterli/yerel sonuç gelmediyse Nominatim ile tamamla (Örn: "Atakum")
                has_exact = any(_fold_tr(r.get("name") or "") == tok_folded for r in raw_results)
                if len(raw_results) < 3 or not has_exact:
                    nom_single = await _fetch_nominatim_candidates(tokens[0], client)
                    for r in nom_single:
                        _add_candidate(r)
            else:
                first_tok = tokens[0]
                last_tok = tokens[-1]
                first_folded = _fold_tr(first_tok)
                last_folded = _fold_tr(last_tok)

                # Yerel il+ilçe dizininde hızlı kontrol
                for prov_key, dist_list in _PROVINCE_MAJOR_DISTRICTS.items():
                    for d_name, p_name, d_lat, d_lon in dist_list:
                        df = _fold_tr(d_name)
                        if (first_folded in prov_key and last_folded in df) or (
                            last_folded in prov_key and first_folded in df
                        ):
                            _add_candidate(
                                {
                                    "name": d_name,
                                    "admin1": p_name,
                                    "country": "Türkiye",
                                    "country_code": "TR",
                                    "latitude": d_lat,
                                    "longitude": d_lon,
                                }
                            )

                by_last = await _fetch_open_meteo(last_tok, client)
                by_first = await _fetch_open_meteo(first_tok, client)
                nom_multi = await _fetch_nominatim_candidates(query, client)

                scored_candidates: List[tuple] = []
                for source_list in (nom_multi, by_last, by_first):
                    for r in source_list:
                        adm = _fold_tr(_clean_admin_name(r.get("admin1") or ""))
                        cnt = _fold_tr(_clean_admin_name(r.get("country") or ""))
                        nm = _fold_tr(r.get("name") or "")
                        score = 0
                        if (first_folded in adm or first_folded in cnt) and last_folded in nm:
                            score += 150
                        elif (last_folded in adm or last_folded in cnt) and first_folded in nm:
                            score += 150
                        elif first_folded in adm or last_folded in adm:
                            score += 80
                        elif last_folded in nm or first_folded in nm:
                            score += 50
                        scored_candidates.append((score, r))

                scored_candidates.sort(key=lambda x: x[0], reverse=True)
                high_matches = [r for sc, r in scored_candidates if sc >= 100]
                chosen_pool = high_matches if high_matches else [r for _, r in scored_candidates]
                for r in chosen_pool:
                    _add_candidate(r)

            return [_format_open_meteo_candidate(r) for r in raw_results[:18]]
    except Exception:
        return []


@app.get(
    "/weather/current",
    response_model=CurrentWeatherResponse,
    tags=["Uluslararası Konum & Hava Durumu"],
)
async def get_current_weather_quick(
    sehir: str = "İstanbul",
    ilce: Optional[str] = "",
    lat: Optional[float] = None,
    lon: Optional[float] = None,
):
    """
    Gemini AI'ı ÇAĞIRMADAN sadece mevcut fetch_weather_data fonksiyonunu kullanarak
    belirtilen İl/İlçe veya koordinatın anlık hava durumunu (sıcaklık, hissedilen,
    rüzgar hızı, WMO kodu ve hava olayı) hızlıca döner.
    """
    weather = await fetch_weather_data(sehir=sehir, ilce=ilce, lat=lat, lon=lon)
    is_day_val = bool(weather.get("is_day", True))
    etiket_val = weather.get("hava_durumu_etiketi") or format_weather_display_label(
        weather["weather_status"], weather["wmo_code"], is_day_val
    )
    return CurrentWeatherResponse(
        sehir=weather["resolved_city"],
        sicaklik=weather["temp"],
        hissedilen_sicaklik=weather["feels_like"],
        ruzgar_hizi=weather["wind_speed"],
        wmo_kodu=weather["wmo_code"],
        hava_durumu_durumu=weather["weather_status"],
        is_day=is_day_val,
        yerel_saat=weather.get("yerel_saat"),
        gun_dilimi=weather.get("gun_dilimi"),
        hava_durumu_etiketi=etiket_val,
    )


@app.get(
    "/weather/hourly-alert",
    response_model=HourlyAlertResponse,
    tags=["Hızlı Hava Durumu & Seyahat Modu"],
)
async def check_hourly_weather_shift(
    sehir: str = "İstanbul",
    ilce: Optional[str] = "",
):
    """
    Kullanıcının şehrindeki önümüzdeki 12 saatlik (hourly) hava tahminini inceler.
    Gün içinde sıcaklık 8°C'den fazla oynayacaksa veya aniden Yağmur/Kar/Dolu/Fırtına
    başlayacaksa uyarı üretir (Flutter Workmanager görevi tarafından kullanılır).
    """
    transport = httpx.AsyncHTTPTransport(local_address="0.0.0.0")
    async with httpx.AsyncClient(transport=transport, timeout=10.0) as client:
        geo_res = await client.get(
            "https://geocoding-api.open-meteo.com/v1/search",
            params={"name": ilce.strip() or sehir.strip(), "count": 1, "language": "tr", "format": "json"},
        )
        results = geo_res.json().get("results") or []
        if not results:
            raise HTTPException(status_code=404, detail="Şehir koordinatı bulunamadı.")
        lat_val = results[0]["latitude"]
        lon_val = results[0]["longitude"]
        resolved_name = results[0].get("name") or sehir

        meteo_res = await client.get(
            "https://api.open-meteo.com/v1/forecast",
            params={
                "latitude": lat_val,
                "longitude": lon_val,
                "hourly": "temperature_2m,weather_code,wind_speed_10m",
                "forecast_hours": 12,
                "timezone": "auto",
            },
        )
        hourly = meteo_res.json().get("hourly") or {}
        temps = [float(t) for t in (hourly.get("temperature_2m") or [15.0])]
        codes = [int(c) for c in (hourly.get("weather_code") or [0])]
        winds = [float(w) for w in (hourly.get("wind_speed_10m") or [5.0])]

        min_t = round(min(temps), 1)
        max_t = round(max(temps), 1)
        diff = round(max_t - min_t, 1)

        statuses = [
            map_wmo_weather_code(c, t, w) for c, t, w in zip(codes, temps, winds)
        ]
        initial_status = statuses[0] if statuses else "Güneşli"
        severe_events = [
            s for s in statuses[1:] if s in ("Yağmurlu", "Karlı", "Dolu", "Rüzgarlı") and s != initial_status
        ]
        abrupt_event = severe_events[0] if severe_events else None

        has_alert = diff >= 8.0 or abrupt_event is not None
        if has_alert:
            msg = (
                "Dikkat! Gün içinde ani hava ve sıcaklık değişimi bekleniyor. "
                "Dışarı çıkarken tedbirli ve katmanlı giyindiğinden emin ol."
            )
        else:
            msg = "Önümüzdeki saatlerde ani bir hava değişimi beklenmiyor."

        return HourlyAlertResponse(
            sehir=resolved_name,
            uyari_var_mi=has_alert,
            sicaklik_farki=diff,
            min_sicaklik=min_t,
            max_sicaklik=max_t,
            ani_hava_olayi=abrupt_event,
            bildirim_basligi="OptiWear • Ani Hava Değişimi Uyarısı",
            bildirim_mesaji=msg,
        )


# ==========================================
# 5. SEYAHAT / BAVUL HAZIRLAMA MODU (POST /recommendation/travel)
# ==========================================
TRAVEL_SYSTEM_INSTRUCTION = (
    "Sen OptiWear'ın çok günlük seyahat valizi ve giyim planlama danışmanısın. "
    "Görevin; kullanıcının gideceği şehrin günlük hava tahminlerini (en düşük/en yüksek sıcaklık, rüzgar hızı, günlük hava olayı), "
    "boy/kilo bilgilerini, soğukta hareket edince çabuk terleme eğilimini ('Evet' veya 'Hayır') ve varsa gerçek geçmiş deneyimlerini "
    "analiz ederek mobil ekranda rahat okunan, pratik bir bavul listesi hazırlamaktır.\n\n"
    "Çıktı Yapısı (ZORUNLU):\n"
    "1. Genel Özet: İlk 1-2 kısa cümlede seyahat boyunca beklenen en düşük/en yüksek sıcaklık aralığını ve genel hava durumunu özetle (ortalama sıcaklığı hissedilen sıcaklık gibi sunma).\n"
    "2. Bavula koy:\n"
    "   Altında '• ' ile başlayan 5-8 kısa maddelik net bir liste ver (iç katlar, orta/dış katlar, pantolon, ayakkabı ve ekipman).\n"
    "3. Dikkat edilecek günler:\n"
    "   Eğer günler arasında belirgin bir hava farkı veya yağış/kar/rüzgar/dolu varsa, 'Dikkat edilecek günler:' satırının altında "
    "yalnızca farklı olan günleri veya tarih gruplarını '• ' ile yaz (örn: '• 3-5 Aralık: Yağmur bekleniyor, şemsiye ve su geçirmez bot al.'). "
    "Her günü tek tek yazma, benzer günleri grupla. Tüm günler tamamen aynıysa bu bölümü ekleme.\n\n"
    "Dil ve İçerik Kuralları (ÇOK ÖNEMLİ):\n"
    "- Markdown başlığı (#, ##, **), tablo veya numaralı liste KULLANMA; yalnızca düz satır başları ve '• ' maddeleri kullan.\n"
    "- Metinde 'soğan', 'soğan sistemi', 'layering', '3-layering', 'wind-chill', 'bazal ısı', 'bazal ısı üretimi', 'VKE', 'BMI', "
    "'waterproof', 'Gore-Tex', 'Vibram', 'hardshell', 'softshell' gibi teknik veya yabancı terimler KESİNLİKLE geçmesin. "
    "'kat kat giyin', 'iç kat / orta kat / dış kat', 'su geçirmez', 'kaymaz tabanlı' gibi sade Türkçe kullan.\n"
    "- Terleme eğilimi 'Evet' ise: Çıkarılıp giyilebilen kat kat giyim öner; iç katta pamuklu önerme, nemi dışarı taşıyan çabuk kuruyan sentetik veya merino yün öner.\n"
    "- Terleme eğilimi 'Hayır' ise: Boy/kilo oranı yüksek olsa bile terlediğini VARSAYMA ve 'yüksek ısı üretimin nedeniyle terlersin' gibi çelişkili cümleler kurma.\n"
    "- Ekipman Kuralı: Şemsiye, su geçirmez bot, kaymaz kışlık bot, rüzgarlık veya güneş gözlüğü gibi ekipmanları SADECE ilgili hava olayı (Yağmurlu, Karlı, Rüzgarlı, Güneşli, Soğuk/Ayaz, Dolu) gerçekten günlük tahmin listesinde varsa öner. Tahminde olmayan hava olayı için ekipman önerme.\n"
    "- Geçmiş deneyim yoksa deneyim kaydı olmadığından bahsetme.\n"
    "- Gün sayısı artsa bile metin orantısız uzamasın; toplam yanıt 850 karakteri geçmesin, cümleler kısa ve sade olsun."
)


def _summarize_notable_travel_days(day_forecasts: List[TravelDayForecast]) -> List[str]:
    """
    Günlük tahmin listesindeki yağışlı, karlı, dolu, rüzgarlı veya sert soğuk günleri
    ardışık tarih aralıkları halinde gruplar (her günü tek tek yazmaz).
    """
    if not day_forecasts:
        return []

    groups: List[tuple[str, str, str]] = []
    for d in day_forecasts:
        status_val = d.hava_durumu_durumu
        note = ""
        if status_val == "Yağmurlu":
            if d.ruzgar_hizi >= 25.0:
                note = "Yağmur ve sert rüzgar var, kapüşonlu su geçirmez yağmurluk ve su geçirmez bot giy."
            else:
                note = "Yağmur bekleniyor, şemsiye ve su geçirmez ayakkabı/bot hazır bulundur."
        elif status_val == "Karlı":
            note = "Kar yağışı bekleniyor, kaymaz tabanlı su geçirmez kışlık bot, bere ve eldiven kullan."
        elif status_val == "Dolu":
            note = "Fırtına ve dolu riski var, sağlam kapüşonlu su geçirmez mont ve su geçirmez bot tercih et."
        elif status_val == "Rüzgarlı" or d.ruzgar_hizi >= 22.0:
            note = f"Rüzgar etkili ({d.ruzgar_hizi} km/s), rüzgarı kesen kapüşonlu rüzgarlık al."
        elif status_val == "Soğuk/Ayaz" or d.min_sicaklik <= 4.0:
            note = f"Sıcaklık {d.min_sicaklik}°C'ye düşüyor, kalın tabanlı bot, bere ve eldiven giy."

        if note:
            if groups and groups[-1][2] == note:
                groups[-1] = (groups[-1][0], d.tarih, note)
            else:
                groups.append((d.tarih, d.tarih, note))

    lines: List[str] = []
    for start_t, end_t, note in groups[:4]:
        date_label = start_t if start_t == end_t else f"{start_t} / {end_t}"
        lines.append(f"• {date_label}: {note}")
    return lines


def _build_local_travel_fallback_recommendation(
    resolved_city: str,
    day_forecasts: List[TravelDayForecast],
    terleme_metni: str,
) -> str:
    """
    Gemini AI'a ulaşılamadığında seyahat valizi için aynı yapıyı (Genel özet,
    'Bavula koy:' listesi ve varsa 'Dikkat edilecek günler:') ve sade dil kurallarını izleyen yerel metin üretir.
    """
    if not day_forecasts:
        return f"{resolved_city} seyahatin için hava durumuna uygun rahat kıyafetler ve yürüyüş ayakkabısı almanı öneririm."

    overall_min = min(d.min_sicaklik for d in day_forecasts)
    overall_max = max(d.max_sicaklik for d in day_forecasts)
    max_wind = max(d.ruzgar_hizi for d in day_forecasts)
    statuses = {d.hava_durumu_durumu for d in day_forecasts}
    status_list_str = ", ".join(sorted(statuses)).lower()

    summary = (
        f"{resolved_city} seyahatinde {len(day_forecasts)} gün boyunca sıcaklıklar en düşük {overall_min}°C "
        f"ile en yüksek {overall_max}°C arasında değişecek ve genel olarak {status_list_str} bir hava hakim olacak."
    )

    items: List[str] = []
    if terleme_metni == "Evet":
        items.append("• İç kat için teri tutmayan, nemi dışarı taşıyan sentetik veya merino yün tişörtler")
        items.append("• Isındığında kolayca çıkarıp giyebileceğin fermuarlı polar veya orta kat hırka")
    else:
        if overall_min <= 10.0:
            items.append("• Sıcak tutan rahat iç kat üstler ve orta kalınlıkta kazak veya sweatshirt")
        else:
            items.append("• Gün boyu rahat ettirecek hafif ve hava alan üstler")

    if "Karlı" in statuses or "Soğuk/Ayaz" in statuses or overall_min <= 5.0:
        items.append("• Soğuğu ve rüzgarı geçirmeyen kışlık kalın dış kat mont")
        items.append("• Soğuğu zeminden kesen kaymaz/kalın tabanlı kışlık bot, bere, eldiven ve boyunluk")
    elif "Yağmurlu" in statuses or "Dolu" in statuses:
        items.append("• Yağışa karşı kapüşonlu su geçirmez dış kat yağmurluk veya mont")
        if max_wind < 25.0:
            items.append("• Yağmurlu günler için sağlam şemsiye")
        items.append("• Ayakları kuru tutacak su geçirmez bot veya su geçirmeyen yürüyüş ayakkabısı")
    elif "Rüzgarlı" in statuses or max_wind >= 20.0:
        items.append("• Rüzgarı kesen kapüşonlu rüzgarlık")
        items.append("• Yürüyüşe uygun kapalı ve rahat ayakkabı")
    else:
        if overall_min < 15.0:
            items.append("• Sabah ve akşam serinliği için fermuarlı ceket veya ince dış kat")
        items.append("• Gün boyu yürüyüşe uygun rahat ayakkabı")

    if "Güneşli" in statuses and overall_max >= 13.0:
        items.append("• Açık ve güneşli saatler için güneş gözlüğü")

    items.append("• Seyahat süresine yetecek yedek çorap ve rahat pantolonlar")

    notable_lines = _summarize_notable_travel_days(day_forecasts)
    parts = [summary, "\nBavula koy:\n" + "\n".join(items[:7])]
    if notable_lines:
        parts.append("\nDikkat edilecek günler:\n" + "\n".join(notable_lines))

    return "\n".join(parts)[:900]


async def generate_travel_ai_recommendation(
    resolved_city: str,
    day_forecasts: List[TravelDayForecast],
    boy: float,
    kilo: float,
    vke: float,
    terleme_egilimi: Union[str, bool],
    past_scenarios: List[str],
    allow_external_ai: bool = True,
) -> str:
    """
    Çok günlük seyahat valizi için ayrı sistem talimatı (TRAVEL_SYSTEM_INSTRUCTION) ve
    günlük hava/ekipman özetiyle Gemini AI çağrısı yapar; hata durumunda yerel seyahat yedeğine düşer.
    """
    if isinstance(terleme_egilimi, bool):
        terleme_metni = "Evet" if terleme_egilimi else "Hayır"
    else:
        terleme_metni = (
            "Evet"
            if str(terleme_egilimi).strip().lower() in ("evet", "true", "1")
            else "Hayır"
        )

    load_dotenv(override=True)
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    if not allow_external_ai or not api_key or api_key == "BURAYA_GEMINI_API_ANAHTARINI_YAZ" or not day_forecasts:
        return _build_local_travel_fallback_recommendation(
            resolved_city=resolved_city,
            day_forecasts=day_forecasts,
            terleme_metni=terleme_metni,
        )

    overall_min = min(d.min_sicaklik for d in day_forecasts)
    overall_max = max(d.max_sicaklik for d in day_forecasts)
    max_wind = max(d.ruzgar_hizi for d in day_forecasts)
    statuses = sorted({d.hava_durumu_durumu for d in day_forecasts})

    rain_days = [d.tarih for d in day_forecasts if d.hava_durumu_durumu == "Yağmurlu"]
    snow_days = [d.tarih for d in day_forecasts if d.hava_durumu_durumu == "Karlı"]
    hail_days = [d.tarih for d in day_forecasts if d.hava_durumu_durumu == "Dolu"]
    wind_days = [d.tarih for d in day_forecasts if d.hava_durumu_durumu == "Rüzgarlı" or d.ruzgar_hizi >= 20.0]
    cold_days = [d.tarih for d in day_forecasts if d.hava_durumu_durumu == "Soğuk/Ayaz" or d.min_sicaklik <= 5.0]
    sunny_days = [d.tarih for d in day_forecasts if d.hava_durumu_durumu == "Güneşli"]

    required_equipments: List[str] = []
    if snow_days:
        required_equipments.append(f"Karlı günler ({', '.join(snow_days)}) için kaymaz tabanlı su geçirmez kışlık bot, bere ve eldiven")
    if hail_days:
        required_equipments.append(f"Dolu/fırtınalı günler ({', '.join(hail_days)}) için kapüşonlu su geçirmez sağlam mont ve su geçirmez bot")
    if rain_days:
        required_equipments.append(f"Yağmurlu günler ({', '.join(rain_days)}) için şemsiye, su geçirmez dış kat ve su geçirmez ayakkabı/bot")
    if wind_days:
        required_equipments.append(f"Rüzgarlı günler ({', '.join(wind_days)}) için rüzgarı kesen kapüşonlu rüzgarlık")
    if cold_days and not snow_days:
        required_equipments.append(f"Soğuk günler ({', '.join(cold_days)}) için kalın tabanlı bot, bere, eldiven ve boyunluk")
    if sunny_days:
        required_equipments.append("Güneşli günler için güneş gözlüğü ve rahat yürüyüş ayakkabısı")
    if not required_equipments:
        required_equipments.append("Yürüyüşe uygun rahat ayakkabı ve akşam serinliği için hafif dış kat")

    days_summary = "\n".join(
        f"  - {d.tarih}: En düşük {d.min_sicaklik}°C, En yüksek {d.max_sicaklik}°C, "
        f"Rüzgar: {d.ruzgar_hizi} km/s, Hava: {d.hava_durumu_durumu}"
        for d in day_forecasts
    )

    if past_scenarios:
        scenarios_block = (
            "Kullanıcının Gerçek Geçmiş Deneyimleri:\n"
            + "\n".join(f"  - \"{s}\"" for s in past_scenarios)
            + "\n\n"
        )
    else:
        scenarios_block = ""

    if terleme_metni == "Evet":
        terleme_rule = (
            "Kullanıcı soğukta hareket edince çabuk terlediğini belirtti ('Evet'). "
            "Kalın tek parça yerine çıkarılıp giyilebilen kat kat giyim (iç kat, orta kat, dış kat) öner. "
            "İç katta pamuk önerme; nemi dışarı taşıyan çabuk kuruyan sentetik veya merino yün öner."
        )
    else:
        terleme_rule = (
            "Kullanıcı çabuk terlemediğini belirtti ('Hayır'). "
            "Boy/kilo oranı yüksek olsa bile terlediğini varsayma ve 'terlersin' deme; doğrudan hava sıcaklığına göre rahat kıyafetler öner."
        )

    user_prompt = (
        f"Seyahat Bilgileri:\n"
        f"- Hedef Konum: {resolved_city}\n"
        f"- Tahmin Edilen Gün Sayısı: {len(day_forecasts)} gün ({day_forecasts[0].tarih} ile {day_forecasts[-1].tarih} arası)\n"
        f"- Genel Sıcaklık Aralığı: En düşük {overall_min}°C, En yüksek {overall_max}°C\n"
        f"- En Güçlü Rüzgar: {max_wind} km/s\n"
        f"- Görülen Hava Olayları: {', '.join(statuses)}\n"
        f"- Fiziksel Bilgiler: Boy {boy} cm, Kilo {kilo} kg (İç analiz VKE: {vke})\n"
        f"- Soğukta hareket edince çabuk terler mi?: {terleme_metni}\n\n"
        f"Terleme Kuralı:\n- {terleme_rule}\n\n"
        f"Sadece Tahminde Geçtiği İçin Önerilecek Ekipmanlar:\n- "
        + "\n- ".join(required_equipments)
        + f"\n\nGün Gün Hava Tahmini:\n{days_summary}\n\n"
        f"{scenarios_block}"
        "Görev: Yukarıdaki çıktı yapısına uyarak:\n"
        "1) 1-2 kısa cümlelik genel özet (en düşük/en yüksek sıcaklık aralığı ve genel hava),\n"
        "2) 'Bavula koy:' altında 5-8 kısa '• ' maddesi,\n"
        "3) Günler arası belirgin fark veya yağış/rüzgar varsa 'Dikkat edilecek günler:' altında benzer günleri gruplayan kısa '• ' maddeleri yaz.\n"
        "Toplam metin 850 karakteri geçmesin. 'soğan', 'layering', 'wind-chill', 'bazal ısı', 'VKE' gibi terimleri kesinlikle kullanma."
    )

    payload = {
        "system_instruction": {
            "parts": [{"text": TRAVEL_SYSTEM_INSTRUCTION}],
        },
        "contents": [
            {
                "role": "user",
                "parts": [{"text": user_prompt}],
            }
        ],
        "generationConfig": {
            "temperature": 0.6,
            "maxOutputTokens": 650,
        },
    }

    headers = {
        "Content-Type": "application/json",
        "x-goog-api-key": api_key,
    }

    global _LAST_WORKING_GEMINI_MODEL
    transport = httpx.AsyncHTTPTransport(local_address="0.0.0.0")
    async with httpx.AsyncClient(transport=transport, timeout=8.0) as client:
        models_to_try: List[str] = []
        if _LAST_WORKING_GEMINI_MODEL:
            models_to_try.append(_LAST_WORKING_GEMINI_MODEL)
        for pref in PREFERRED_MODELS:
            if pref not in models_to_try:
                models_to_try.append(pref)

        for model_name in models_to_try[:5]:
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{model_name}:generateContent"
            try:
                res = await client.post(url, headers=headers, json=payload)
                if res.status_code == 200:
                    text = _extract_gemini_text(res.json())
                    if text:
                        _LAST_WORKING_GEMINI_MODEL = model_name
                        return text.strip()[:920]
            except Exception:
                continue

    return _build_local_travel_fallback_recommendation(
        resolved_city=resolved_city,
        day_forecasts=day_forecasts,
        terleme_metni=terleme_metni,
    )


@app.post(
    "/recommendation/travel",
    response_model=TravelRecommendationResponse,
    tags=["Hızlı Hava Durumu & Seyahat Modu"],
)
async def create_travel_packing_recommendation(
    payload: TravelRecommendationRequest,
    request: Request,
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(get_optional_user),
):
    """
    Hedef şehir ve başlangıç-bitiş tarihleri için Open-Meteo daily parametreleriyle
    çok günlük (en fazla 16 gün) hava durumu verisini çeker ve seyahate özel prompt ile
    kullanıcının terleme profiline uygun seyahat valizi hazırlar.
    """
    rate_limiter.check(request, bucket="travel_recommendation", max_requests=15, window_seconds=60)

    start_d = date.fromisoformat(payload.baslangic_tarihi.strip())
    end_d = date.fromisoformat(payload.bitis_tarihi.strip())
    today_d = (datetime.utcnow() + timedelta(hours=3)).date()
    max_horizon_d = today_d + timedelta(days=15)  # Bugün dahil toplam 16 günlük tahmin penceresi

    if start_d > max_horizon_d:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=(
                f"Hava durumu tahmin penceresi bugünden itibaren en fazla 16 gündür "
                f"(Son tahmin tarihi: {max_horizon_d.isoformat()}). Seçilen başlangıç tarihi bu pencerenin dışındadır."
            ),
        )

    tahmin_notu: Optional[str] = None
    effective_end_d = end_d
    if end_d > max_horizon_d:
        effective_end_d = max_horizon_d
        clipped_days = (effective_end_d - start_d).days + 1
        tahmin_notu = (
            f"Hava durumu tahmin penceresi 16 gün olduğu için seçtiğiniz aralığın "
            f"ilk {clipped_days} günü ({start_d.isoformat()} - {effective_end_d.isoformat()}) gösteriliyor."
        )

    expected_days = (effective_end_d - start_d).days + 1
    transport = httpx.AsyncHTTPTransport(local_address="0.0.0.0")
    search_query = (payload.hedef_ilce or "").strip() or payload.hedef_sehir.strip()

    async with httpx.AsyncClient(transport=transport, timeout=12.0) as client:
        if payload.lat is not None and payload.lon is not None:
            lat_val = payload.lat
            lon_val = payload.lon
            resolved_city = (
                f"{payload.hedef_sehir.strip()}, {payload.hedef_ilce.strip()}"
                if payload.hedef_ilce and payload.hedef_ilce.strip()
                else payload.hedef_sehir.strip()
            )
        else:
            geo_res = await client.get(
                "https://geocoding-api.open-meteo.com/v1/search",
                params={"name": search_query, "count": 5, "language": "tr", "format": "json"},
            )
            candidates = geo_res.json().get("results") if geo_res.status_code == 200 else []
            candidates = candidates or []
            if not candidates and payload.hedef_ilce:
                nom_cands = await _fetch_nominatim_candidates(
                    f"{payload.hedef_sehir.strip()} {payload.hedef_ilce.strip()}",
                    client,
                )
                candidates = nom_cands
            if not candidates and payload.hedef_ilce:
                geo_res = await client.get(
                    "https://geocoding-api.open-meteo.com/v1/search",
                    params={"name": payload.hedef_sehir.strip(), "count": 5, "language": "tr", "format": "json"},
                )
                candidates = (geo_res.json().get("results") if geo_res.status_code == 200 else []) or []
            if not candidates:
                nom_cands = await _fetch_nominatim_candidates(search_query, client)
                candidates = nom_cands

            if not candidates:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail=f"'{payload.hedef_sehir}' için konum koordinatları bulunamadı.",
                )

            best = candidates[0]
            lat_val = best["latitude"]
            lon_val = best["longitude"]
            resolved_city = (
                f"{payload.hedef_sehir.strip()}, {payload.hedef_ilce.strip()}"
                if payload.hedef_ilce and payload.hedef_ilce.strip()
                else (best.get("name") or payload.hedef_sehir.strip())
            )

        # Open-Meteo Daily API çağrısı (kullanıcının tarihlerini yok sayan forecast_days=5 fallback'i kaldırıldı)
        meteo_params = {
            "latitude": lat_val,
            "longitude": lon_val,
            "daily": "weather_code,temperature_2m_max,temperature_2m_min,wind_speed_10m_max",
            "timezone": "auto",
            "start_date": start_d.isoformat(),
            "end_date": effective_end_d.isoformat(),
        }
        meteo_res = await client.get("https://api.open-meteo.com/v1/forecast", params=meteo_params)
        print(
            f"[TRAVEL] Open-Meteo Daily İstek: start={start_d.isoformat()}, end={effective_end_d.isoformat()}, "
            f"beklenen_gun={expected_days} -> HTTP {meteo_res.status_code}",
            flush=True,
        )

        daily = meteo_res.json().get("daily") if meteo_res.status_code == 200 else {}
        daily = daily or {}
        dates = daily.get("time") or []
        max_temps = daily.get("temperature_2m_max") or []
        min_temps = daily.get("temperature_2m_min") or []
        winds = daily.get("wind_speed_10m_max") or []
        codes = daily.get("weather_code") or []

        day_forecasts: List[TravelDayForecast] = []
        for idx in range(min(len(dates), 16)):
            if max_temps[idx] is None or min_temps[idx] is None:
                continue
            d_str = str(dates[idx])
            t_max = round(float(max_temps[idx]), 1)
            t_min = round(float(min_temps[idx]), 1)
            w_max = round(float(winds[idx] or 0.0), 1)
            c_val = int(codes[idx] or 0)
            status_label = map_wmo_weather_code(c_val, (t_max + t_min) / 2.0, w_max)
            day_forecasts.append(
                TravelDayForecast(
                    tarih=d_str,
                    min_sicaklik=t_min,
                    max_sicaklik=t_max,
                    ruzgar_hizi=w_max,
                    wmo_kodu=c_val,
                    hava_durumu_durumu=status_label,
                )
            )

        # Open-Meteo 429 veya bağlantı kesintisi döndüyse seçilen tüm günler (expected_days) boyunca yedek üret
        if not day_forecasts:
            print(f"[TRAVEL] Ana çağrıdan veri dönmedi (HTTP {meteo_res.status_code}), {expected_days} günlük yedek üretiliyor.", flush=True)
            fb = await _fetch_fallback_weather_by_coords(
                client=client,
                lat=float(lat_val),
                lon=float(lon_val),
                resolved_label=resolved_city,
            )
            base_t = fb["temp"]
            for i in range(min(expected_days, 16)):
                d_label = (start_d + timedelta(days=i)).isoformat()
                day_forecasts.append(
                    TravelDayForecast(
                        tarih=d_label,
                        min_sicaklik=round(base_t - 3.0, 1),
                        max_sicaklik=round(base_t + 3.0, 1),
                        ruzgar_hizi=fb["wind_speed"],
                        wmo_kodu=fb["wmo_code"],
                        hava_durumu_durumu=fb["weather_status"],
                    )
                )

    if len(day_forecasts) < expected_days and not tahmin_notu:
        tahmin_notu = (
            f"Hava durumu servisi seçilen aralığın ilk {len(day_forecasts)} günü için tahmin verisi sundu."
        )

    boy_m = payload.boy / 100.0
    vke = round(payload.kilo / (boy_m ** 2), 2)

    uid = current_user.id if current_user is not None else None
    scenario_q = db.query(UserScenario)
    if uid is not None:
        scenario_q = scenario_q.filter(UserScenario.user_id == uid)
    else:
        scenario_q = scenario_q.filter(UserScenario.user_id.is_(None))
    past_scenarios = [r.scenario_text for r in scenario_q.order_by(UserScenario.id.desc()).limit(10).all()]

    valiz_metni = await generate_travel_ai_recommendation(
        resolved_city=resolved_city,
        day_forecasts=day_forecasts,
        boy=payload.boy,
        kilo=payload.kilo,
        vke=vke,
        terleme_egilimi=payload.terleme_egilimi,
        past_scenarios=past_scenarios,
        allow_external_ai=_has_active_ai_consent(db, current_user),
    )

    actual_end_date = day_forecasts[-1].tarih if day_forecasts else effective_end_d.isoformat()

    return TravelRecommendationResponse(
        hedef_sehir=resolved_city,
        baslangic_tarihi=start_d.isoformat(),
        bitis_tarihi=actual_end_date,
        gun_sayisi=len(day_forecasts),
        vke=vke,
        gunluk_tahminler=day_forecasts,
        valiz_onerisi=valiz_metni,
        tahmin_notu=tahmin_notu,
    )


@app.get(
    "/notifications/smart-engagement",
    tags=["Günlük Rutin & Mobil Bildirim"],
)
def generate_smart_daytime_engagement_schedule():
    """
    Kamusal / Kurumsal uygulama standartlarında 08:00 - 22:00 (Gündüz/Akşam)
    penceresinde rastgele (jittered) 3 bildirim saati ve mesajı üretir.
    Gece 22:00 - Sabah 08:00 (Sessiz Saatler) aralığında bildirim üretilmez.
    """
    import random

    pool = [
        {
            "baslik": "🌤️ Öğle Saatleri Yaklaşıyor!",
            "mesaj": "Sıcaklık gün içi zirvesine doğru çıkıyor. Kalın giyindiysen terlememek için dış katmanını hafifletmeyi unutma!",
        },
        {
            "baslik": "🧥 Akşamüstü Serinliği Başlıyor",
            "mesaj": "Güneş etkisini kaybederken hissedilen sıcaklık düşüyor. Dışarıdaysan rüzgarlığını veya üst katmanını hazır tut.",
        },
        {
            "baslik": "🧠 Bugün Termal Konforun Nasıldı?",
            "mesaj": "Bugünkü kıyafetlerinle terledin mi yoksa üşüdün mü? OptiWear hafızana 1 cümle ekle, yarın çok daha nokta atışı önerelim!",
        },
        {
            "baslik": "✨ Yarının Kombinini Şimdiden Planla",
            "mesaj": "Sabah dolap karşısında vakit kaybetme! Yarının hava olayına ve VKE profiline uygun kombinin OptiWear'da hazır.",
        },
        {
            "baslik": "🌬️ Rüzgar ve Hissedilen Sıcaklık Kontrolü",
            "mesaj": "Termometreye aldanma! Rüzgar hızı hissedilen sıcaklığı değiştirebilir, dışarı çıkmadan önce OptiWear'a göz at.",
        },
    ]
    selected = random.sample(pool, 3)
    slots = [
        ("Kuşluk / Öğle Öncesi Dilimi (09:00-12:59)", random.randint(9, 12), random.randint(0, 59)),
        ("Öğleden Sonra / Çıkış Dilimi (14:00-17:59)", random.randint(14, 17), random.randint(0, 59)),
        ("Akşam / Yarın Hazırlık Dilimi (19:00-21:45)", random.randint(19, 21), random.randint(0, 45)),
    ]

    schedule = []
    for idx, (label, hh, mm) in enumerate(slots):
        schedule.append(
            {
                "dilim": label,
                "rastgele_saat": f"{hh:02d}:{mm:02d}",
                "baslik": selected[idx]["baslik"],
                "mesaj": selected[idx]["mesaj"],
                "ses": "routine_alert.mp3",
            }
        )

    return {
        "aktif_pencere": "08:00 - 22:00",
        "sessiz_saatler": "22:00 - 08:00 (Gece Rahatsız Etmeme Modu Aktif)",
        "planlanan_bildirimler": schedule,
    }


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("main:app", host="127.0.0.1", port=8001, reload=True)
