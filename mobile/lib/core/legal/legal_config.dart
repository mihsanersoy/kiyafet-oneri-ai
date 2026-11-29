// [HUKUKİ İNCELEME GEREKLİ]
// Geliştirici Notu: Bu dosya ve mobile/assets/legal/legal_content.json içindeki metinler,
// OptiWear kod tabanındaki gerçek veri işleme akışına göre hazırlanmış teknik bir taslaktır.
// Ticari yayına geçmeden önce bir hukukçu tarafından incelenmeli ve yer tutucular güncellenmelidir.

import 'dart:convert';
import 'package:flutter/services.dart' show rootBundle;

class LegalSection {
  final String heading;
  final String body;

  const LegalSection({
    required this.heading,
    required this.body,
  });
}

class LegalDocumentData {
  final String title;
  final List<LegalSection> sections;

  const LegalDocumentData({
    required this.title,
    required this.sections,
  });
}

class FaqItemData {
  final String question;
  final String answer;

  const FaqItemData({
    required this.question,
    required this.answer,
  });
}

/// Tekil Yasal Yapılandırma ve Yer Tutucu Yönetimi
/// Yer tutuculardan herhangi biri boş bırakılırsa metin içinde otomatik olarak "[DOLDURULACAK]" görünür.
class LegalConfig {
  static const String DESTEK_EPOSTA = 'destek@ornek.mail.tr';
  static const String VERI_SORUMLUSU_ADI =
      'Mehmet İhsan Ersoy (Bireysel Geliştirici - Türkiye)';
  static const String VERI_SORUMLUSU_ILETISIM =
      'Türkiye — E-posta: destek@ornek.mail.tr [DOLDURULACAK: Açık Tebligat Adresi]';
  static const String SUNUCU_BOLGESI =
      'Render.com (ABD / AB Bulut Sunucusu) & Neon.tech PostgreSQL (Yurt Dışı Bulut Veritabanı)';
  static const String SAKLAMA_SURESI =
      'Hesap aktif olduğu sürece (kullanıcı hesabını kalıcı olarak silene kadar)';
  static const String SON_GUNCELLEME_TARIHI = '29 Kasım 2026';
  static const String METIN_SURUMU = '1.0.0';

  static const String GITHUB_ISSUES_URL =
      'https://github.com/mihsanersoy/kiyafet-oneri-ai/issues';
  static const String APP_VERSION = '1.7.0';
  static const String APP_BUILD_NUMBER = '7';
  static const String BRAND_STATUS_NOTE =
      'OptiWear proje ve test aşamasında kullanılan tescilsiz uygulama adıdır; ileride değiştirilebilir.';

  static String valueOrPlaceholder(String raw, String fieldName) {
    final trimmed = raw.trim();
    if (trimmed.isEmpty) {
      return '[DOLDURULACAK: $fieldName]';
    }
    return trimmed;
  }

  static String interpolatePlaceholders(
    String template, [
    Map<String, dynamic>? dynamicConfig,
  ]) {
    String pick(String key, String fallbackConst) {
      final fromJson = dynamicConfig?[key]?.toString().trim() ?? '';
      final chosen = fromJson.isNotEmpty ? fromJson : fallbackConst;
      return valueOrPlaceholder(chosen, key);
    }

    return template
        .replaceAll(
          '{{DESTEK_EPOSTA}}',
          pick('DESTEK_EPOSTA', DESTEK_EPOSTA),
        )
        .replaceAll(
          '{{VERI_SORUMLUSU_ADI}}',
          pick('VERI_SORUMLUSU_ADI', VERI_SORUMLUSU_ADI),
        )
        .replaceAll(
          '{{VERI_SORUMLUSU_ILETISIM}}',
          pick('VERI_SORUMLUSU_ILETISIM', VERI_SORUMLUSU_ILETISIM),
        )
        .replaceAll(
          '{{SUNUCU_BOLGESI}}',
          pick('SUNUCU_BOLGESI', SUNUCU_BOLGESI),
        )
        .replaceAll(
          '{{SAKLAMA_SURESI}}',
          pick('SAKLAMA_SURESI', SAKLAMA_SURESI),
        )
        .replaceAll(
          '{{SON_GUNCELLEME_TARIHI}}',
          pick('SON_GUNCELLEME_TARIHI', SON_GUNCELLEME_TARIHI),
        )
        .replaceAll(
          '{{METIN_SURUMU}}',
          pick('METIN_SURUMU', METIN_SURUMU),
        )
        .replaceAll(
          '{{BRAND_STATUS_NOTE}}',
          pick('BRAND_STATUS_NOTE', BRAND_STATUS_NOTE),
        );
  }
}

/// Mobil ve Web'in paylaştığı `assets/legal/legal_content.json` dosyasını
/// çevrimdışı (offline) olarak belleğe yükleyen depo sınıfı.
class LegalContentRepository {
  LegalContentRepository._();
  static final LegalContentRepository instance = LegalContentRepository._();

  Map<String, dynamic>? _cachedJson;

  Future<void> ensureLoaded() async {
    if (_cachedJson != null) return;
    try {
      final rawStr =
          await rootBundle.loadString('assets/legal/legal_content.json');
      _cachedJson = jsonDecode(rawStr) as Map<String, dynamic>;
    } catch (_) {
      _cachedJson = <String, dynamic>{};
    }
  }

  Map<String, dynamic>? get _cfg =>
      _cachedJson?['config'] as Map<String, dynamic>?;

  String get kvkkCheckboxLabel {
    final consents = _cachedJson?['consent_texts'] as Map<String, dynamic>?;
    return consents?['kvkk_checkbox_label']?.toString() ??
        "KVKK Aydınlatma Metni'ni ve Gizlilik Politikası'nı okudum, anladım.";
  }

  String get aiCheckboxLabel {
    final consents = _cachedJson?['consent_texts'] as Map<String, dynamic>?;
    return consents?['ai_checkbox_label']?.toString() ??
        'Boy, kilo, terleme eğilimi, konum (şehir/ilçe) ve geçmiş giyim senaryosu verilerimin kişiselleştirilmiş kombin/valiz önerisi üretilmesi amacıyla işlenmesine ve yurt dışında bulunan Google Gemini yapay zeka servisine aktarılmasına açık rıza veriyorum.';
  }

  String get withdrawalEffectNotice {
    final consents = _cachedJson?['consent_texts'] as Map<String, dynamic>?;
    return consents?['withdrawal_effect_notice']?.toString() ??
        'Bu açık rızayı istediğiniz zaman Profilim > Yardım ve Yasal > Açık Rıza ve Veri Tercihlerim ekranından geri çekebilirsiniz. Rızanızı geri çektiğinizde hesabınız kapanmaz; ancak fiziksel profiliniz ve senaryolarınız Google Gemini servisine aktarılmaz, kombin ve valiz önerileri yalnızca sunucu üzerindeki yerel kurallarla üretilir.';
  }

  LegalDocumentData getDocument(String docKey) {
    final docMap = _cachedJson?[docKey] as Map<String, dynamic>?;
    if (docMap != null) {
      final title = docMap['title']?.toString() ?? '';
      final rawSections = (docMap['sections'] as List?) ?? [];
      final sections = rawSections.map((s) {
        final m = Map<String, dynamic>.from(s as Map);
        return LegalSection(
          heading: m['heading']?.toString() ?? '',
          body: LegalConfig.interpolatePlaceholders(
            m['body']?.toString() ?? '',
            _cfg,
          ),
        );
      }).toList();
      if (sections.isNotEmpty) {
        return LegalDocumentData(title: title, sections: sections);
      }
    }
    return _fallbackDocument(docKey);
  }

  List<FaqItemData> getFaqs() {
    final rawList = (_cachedJson?['faqs'] as List?) ?? [];
    if (rawList.isNotEmpty) {
      return rawList.map((item) {
        final m = Map<String, dynamic>.from(item as Map);
        return FaqItemData(
          question: m['question']?.toString() ?? '',
          answer: LegalConfig.interpolatePlaceholders(
            m['answer']?.toString() ?? '',
            _cfg,
          ),
        );
      }).toList();
    }
    return _fallbackFaqs;
  }

  LegalDocumentData _fallbackDocument(String docKey) {
    switch (docKey) {
      case 'kvkk_notice':
        return LegalDocumentData(
          title: 'KVKK Aydınlatma Metni',
          sections: [
            LegalSection(
              heading: '1. Veri Sorumlusunun Kimliği',
              body: LegalConfig.interpolatePlaceholders(
                '6698 sayılı KVKK uyarınca kişisel verileriniz, veri sorumlusu sıfatıyla {{VERI_SORUMLUSU_ADI}} ({{VERI_SORUMLUSU_ILETISIM}}) tarafından işlenmektedir.',
              ),
            ),
            const LegalSection(
              heading: '2. İşlenen Kişisel Veriler ve Yurt Dışı Aktarım',
              body:
                  'Ad-soyad, e-posta, Fernet ile şifrelenmiş telefon numarası, Argon2id/Scrypt şifre özeti, boy, kilo, terleme eğilimi, seçilen şehir/ilçe koordinatları ve geçmiş giyim senaryoları kombin ve seyahat valizi önerisi üretmek amacıyla işlenir. Açık rızanızın bulunması halinde fiziksel profil ve senaryo verileriniz (kimlik ve iletişim verileriniz hariç) Google Gemini API servisine aktarılır.',
            ),
          ],
        );
      case 'terms_of_use':
        return LegalDocumentData(
          title: 'Kullanım Koşulları',
          sections: [
            LegalSection(
              heading: '1. Hizmet Tanımı ve Sorumluluk Reddi',
              body: LegalConfig.interpolatePlaceholders(
                'OptiWear önerileri yapay zeka (Google Gemini) ve meteorolojik tahminlerle üretilir; tıbbi tavsiye yerine geçmez ve hata içerebilir. {{BRAND_STATUS_NOTE}}',
              ),
            ),
          ],
        );
      case 'privacy_policy':
      default:
        return LegalDocumentData(
          title: 'Gizlilik Politikası',
          sections: [
            LegalSection(
              heading: '1. Veri Sorumlusu ve Saklama Süresi',
              body: LegalConfig.interpolatePlaceholders(
                'Veri Sorumlusu: {{VERI_SORUMLUSU_ADI}}\nDestek: {{DESTEK_EPOSTA}}\nSaklama Süresi: {{SAKLAMA_SURESI}}',
              ),
            ),
          ],
        );
    }
  }

  static const List<FaqItemData> _fallbackFaqs = [
    FaqItemData(
      question: '1. OptiWear ne işe yarar?',
      answer:
          'Boyunuzu, kilonuzu, soğukta hareket edince çabuk terleme eğiliminizi, konumunuzun yerel saatini ve geçmiş deneyimlerinizi birleştirerek günlük kombin ve 16 günlük seyahat valizi önerisi üretir.',
    ),
  ];
}
