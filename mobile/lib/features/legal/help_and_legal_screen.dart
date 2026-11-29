// [HUKUKİ İNCELEME GEREKLİ]
// Yardım ve Yasal Ekranları:
// 1) Yardım ve Yasal Ana Menüsü (HelpAndLegalScreen)
// 2) Çevrimdışı Yasal Metin Okuyucu (LegalDocumentScreen: Gizlilik, KVKK, Kullanım Koşulları)
// 3) Akordeon SSS Ekranı (FaqAccordionScreen - 13 gerçek özellik sorusu)
// 4) Bize Ulaşın & Hata Bildir Ekranı (ContactSupportScreen - düzenlenebilir önizlemeli)
// 5) Hakkında Ekranı (AboutOptiWearScreen - sürüm, sorumluluk reddi, veri kaynakları, showLicensePage)
// 6) Açık Rıza ve Veri Tercihleri Yönetim Ekranı (ConsentManagementScreen)
// 7) Mevcut Kullanıcı İlk Giriş Rıza Güncelleme Diyaloğu (showExistingUserConsentSheet)

import 'dart:io' show Platform;
import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import '../../core/legal/legal_config.dart';
import '../../core/theme/marble_background_painter.dart';
import '../../core/theme/optiwear_theme.dart';
import '../auth/auth_service.dart';

class HelpAndLegalScreen extends StatefulWidget {
  final AuthService authService;
  final VoidCallback onOpenAccountSettings;

  const HelpAndLegalScreen({
    super.key,
    required this.authService,
    required this.onOpenAccountSettings,
  });

  @override
  State<HelpAndLegalScreen> createState() => _HelpAndLegalScreenState();
}

class _HelpAndLegalScreenState extends State<HelpAndLegalScreen> {
  @override
  void initState() {
    super.initState();
    LegalContentRepository.instance.ensureLoaded().then((_) {
      if (mounted) setState(() {});
    });
  }

  void _openDoc(String docKey) {
    Navigator.of(context).push(
      MaterialPageRoute(
        builder: (_) => LegalDocumentScreen(docKey: docKey),
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    final ow = OptiWearTheme.of(context);

    return Scaffold(
      appBar: AppBar(
        title: const Text('Yardım ve Yasal'),
      ),
      body: Stack(
        fit: StackFit.expand,
        children: [
          const Positioned.fill(child: MarbleSurfaceBackground()),
          ListView(
            padding: const EdgeInsets.all(20),
            children: [
              MarbleCard(
                padding: const EdgeInsets.all(18),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(
                      'Destek, Rehber ve Yasal Bilgilendirme',
                      style: TextStyle(
                        fontSize: 16.5,
                        fontWeight: FontWeight.bold,
                        color: ow.textPrimary,
                      ),
                    ),
                    const SizedBox(height: 6),
                    Text(
                      'Tüm yasal metinler ve sıkça sorulan sorular internet bağlantısı olmadan da (çevrimdışı) görüntülenebilir. Metin Sürümü: v${LegalConfig.METIN_SURUMU}',
                      style: TextStyle(
                        fontSize: 12.2,
                        height: 1.4,
                        color: ow.textSecondary,
                      ),
                    ),
                  ],
                ),
              ),
              const SizedBox(height: 14),
              MarbleCard(
                padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 6),
                child: Column(
                  children: [
                    _buildMenuTile(
                      ow: ow,
                      icon: Icons.verified_user_outlined,
                      title: 'Açık Rıza ve Veri Tercihlerim',
                      subtitle:
                          'KVKK beyanınızı ve Google Gemini yapay zeka veri aktarımı açık rızanızı görüntüleyin veya geri çekin',
                      onTap: () {
                        Navigator.of(context).push(
                          MaterialPageRoute(
                            builder: (_) => ConsentManagementScreen(
                              authService: widget.authService,
                            ),
                          ),
                        );
                      },
                    ),
                    const Divider(height: 1),
                    _buildMenuTile(
                      ow: ow,
                      icon: Icons.quiz_outlined,
                      title: 'Sıkça Sorulan Sorular (SSS)',
                      subtitle:
                          'Terleme eğilimi, seyahat valizi, gece modu, bildirimler ve veri güvenliği hakkında 13 soru ve yanıt',
                      onTap: () {
                        Navigator.of(context).push(
                          MaterialPageRoute(
                            builder: (_) => const FaqAccordionScreen(),
                          ),
                        );
                      },
                    ),
                    const Divider(height: 1),
                    _buildMenuTile(
                      ow: ow,
                      icon: Icons.support_agent_rounded,
                      title: 'Bize Ulaşın / Destek & Hata Bildir',
                      subtitle:
                          'Destek e-postası gönderin veya düzenlenebilir cihaz/sürüm önizlemesiyle hata bildirin',
                      onTap: () {
                        Navigator.of(context).push(
                          MaterialPageRoute(
                            builder: (_) => const ContactSupportScreen(),
                          ),
                        );
                      },
                    ),
                    const Divider(height: 1),
                    _buildMenuTile(
                      ow: ow,
                      icon: Icons.privacy_tip_outlined,
                      title: 'Gizlilik Politikası',
                      subtitle:
                          'Toplanan veriler, şifreleme, dış servisler ve yerel depolama kullanımı',
                      onTap: () => _openDoc('privacy_policy'),
                    ),
                    const Divider(height: 1),
                    _buildMenuTile(
                      ow: ow,
                      icon: Icons.gavel_rounded,
                      title: 'KVKK Aydınlatma Metni',
                      subtitle:
                          'Veri sorumlusu, işleme amaçları, yurt dışı aktarım ve KVKK md. 11 haklarınız',
                      onTap: () => _openDoc('kvkk_notice'),
                    ),
                    const Divider(height: 1),
                    _buildMenuTile(
                      ow: ow,
                      icon: Icons.description_outlined,
                      title: 'Kullanım Koşulları',
                      subtitle:
                          'Hizmet kapsamı, yapay zeka sorumluluk reddi ve hesap kuralları',
                      onTap: () => _openDoc('terms_of_use'),
                    ),
                    const Divider(height: 1),
                    _buildMenuTile(
                      ow: ow,
                      icon: Icons.info_outline_rounded,
                      title: 'Hakkında & Açık Kaynak Lisansları',
                      subtitle:
                          'Sürüm ${LegalConfig.APP_VERSION}+${LegalConfig.APP_BUILD_NUMBER}, meteoroloji/AI kaynakları ve lisanslar',
                      onTap: () {
                        Navigator.of(context).push(
                          MaterialPageRoute(
                            builder: (_) => const AboutOptiWearScreen(),
                          ),
                        );
                      },
                    ),
                    const Divider(height: 1),
                    _buildMenuTile(
                      ow: ow,
                      icon: Icons.delete_forever_outlined,
                      iconColor: ow.danger,
                      title: 'Hesabımı Sil / Hesap Ayarları',
                      subtitle:
                          'Hesabınızı geçici olarak dondurun veya tüm verilerinizle birlikte kalıcı olarak silin',
                      onTap: widget.onOpenAccountSettings,
                    ),
                  ],
                ),
              ),
            ],
          ),
        ],
      ),
    );
  }

  Widget _buildMenuTile({
    required OptiWearTheme ow,
    required IconData icon,
    required String title,
    required String subtitle,
    required VoidCallback onTap,
    Color? iconColor,
  }) {
    return ListTile(
      leading: Icon(icon, color: iconColor ?? ow.effectiveAccent),
      title: Text(
        title,
        style: TextStyle(
          fontWeight: FontWeight.w600,
          fontSize: 14.2,
          color: iconColor ?? ow.textPrimary,
        ),
      ),
      subtitle: Text(
        subtitle,
        style: TextStyle(
          fontSize: 12,
          height: 1.35,
          color: ow.textSecondary,
        ),
      ),
      trailing: Icon(Icons.chevron_right_rounded, color: ow.textSecondary),
      onTap: onTap,
    );
  }
}

/// Çevrimdışı Yasal Metin Okuyucu (Gizlilik Politikası, KVKK Aydınlatma Metni, Kullanım Koşulları)
class LegalDocumentScreen extends StatefulWidget {
  final String docKey;

  const LegalDocumentScreen({
    super.key,
    required this.docKey,
  });

  @override
  State<LegalDocumentScreen> createState() => _LegalDocumentScreenState();
}

class _LegalDocumentScreenState extends State<LegalDocumentScreen> {
  @override
  void initState() {
    super.initState();
    LegalContentRepository.instance.ensureLoaded().then((_) {
      if (mounted) setState(() {});
    });
  }

  @override
  Widget build(BuildContext context) {
    final ow = OptiWearTheme.of(context);
    final doc = LegalContentRepository.instance.getDocument(widget.docKey);

    return Scaffold(
      appBar: AppBar(
        title: Text(doc.title),
      ),
      body: Stack(
        fit: StackFit.expand,
        children: [
          const Positioned.fill(child: MarbleSurfaceBackground()),
          ListView(
            padding: const EdgeInsets.all(20),
            children: [
              MarbleCard(
                padding: const EdgeInsets.all(20),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Row(
                      mainAxisAlignment: MainAxisAlignment.spaceBetween,
                      children: [
                        Expanded(
                          child: Text(
                            doc.title,
                            style: TextStyle(
                              fontSize: 19,
                              fontWeight: FontWeight.bold,
                              color: ow.textPrimary,
                            ),
                          ),
                        ),
                        Container(
                          padding: const EdgeInsets.symmetric(
                            horizontal: 9,
                            vertical: 4,
                          ),
                          decoration: BoxDecoration(
                            color: ow.effectiveAccent.withOpacity(0.14),
                            borderRadius: BorderRadius.circular(8),
                            border: Border.all(
                              color: ow.effectiveAccent.withOpacity(0.45),
                            ),
                          ),
                          child: Text(
                            'Sürüm ${LegalConfig.METIN_SURUMU}',
                            style: TextStyle(
                              fontSize: 11.5,
                              fontWeight: FontWeight.w600,
                              color: ow.effectiveAccent,
                            ),
                          ),
                        ),
                      ],
                    ),
                    const SizedBox(height: 4),
                    Text(
                      'Son Güncelleme: ${LegalConfig.SON_GUNCELLEME_TARIHI}',
                      style: TextStyle(
                        fontSize: 12,
                        color: ow.textSecondary,
                      ),
                    ),
                    const SizedBox(height: 16),
                    const Divider(),
                    ...doc.sections.map(
                      (sec) => Padding(
                        padding: const EdgeInsets.only(top: 14, bottom: 6),
                        child: Column(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            Text(
                              sec.heading,
                              style: TextStyle(
                                fontSize: 15,
                                fontWeight: FontWeight.w700,
                                color: ow.effectiveAccent,
                              ),
                            ),
                            const SizedBox(height: 8),
                            SelectableText(
                              sec.body,
                              style: TextStyle(
                                fontSize: 13.5,
                                height: 1.52,
                                color: ow.textPrimary,
                              ),
                            ),
                          ],
                        ),
                      ),
                    ),
                  ],
                ),
              ),
            ],
          ),
        ],
      ),
    );
  }
}

/// Akordeon SSS Ekranı (13 Gerçek Özellik Sorusu)
class FaqAccordionScreen extends StatefulWidget {
  const FaqAccordionScreen({super.key});

  @override
  State<FaqAccordionScreen> createState() => _FaqAccordionScreenState();
}

class _FaqAccordionScreenState extends State<FaqAccordionScreen> {
  @override
  void initState() {
    super.initState();
    LegalContentRepository.instance.ensureLoaded().then((_) {
      if (mounted) setState(() {});
    });
  }

  @override
  Widget build(BuildContext context) {
    final ow = OptiWearTheme.of(context);
    final faqs = LegalContentRepository.instance.getFaqs();

    return Scaffold(
      appBar: AppBar(
        title: const Text('Sıkça Sorulan Sorular (SSS)'),
      ),
      body: Stack(
        fit: StackFit.expand,
        children: [
          const Positioned.fill(child: MarbleSurfaceBackground()),
          ListView.separated(
            padding: const EdgeInsets.all(20),
            itemCount: faqs.length,
            separatorBuilder: (_, __) => const SizedBox(height: 10),
            itemBuilder: (context, idx) {
              final item = faqs[idx];
              return MarbleCard(
                padding:
                    const EdgeInsets.symmetric(horizontal: 14, vertical: 4),
                child: Theme(
                  data: Theme.of(context).copyWith(
                    dividerColor: Colors.transparent,
                  ),
                  child: ExpansionTile(
                    tilePadding: EdgeInsets.zero,
                    childrenPadding:
                        const EdgeInsets.only(bottom: 12, left: 2, right: 2),
                    iconColor: ow.effectiveAccent,
                    collapsedIconColor: ow.textSecondary,
                    title: Text(
                      item.question,
                      style: TextStyle(
                        fontSize: 14,
                        fontWeight: FontWeight.w600,
                        color: ow.textPrimary,
                      ),
                    ),
                    children: [
                      Align(
                        alignment: Alignment.centerLeft,
                        child: Text(
                          item.answer,
                          style: TextStyle(
                            fontSize: 13.2,
                            height: 1.48,
                            color: ow.textSecondary,
                          ),
                        ),
                      ),
                    ],
                  ),
                ),
              );
            },
          ),
        ],
      ),
    );
  }
}

/// Bize Ulaşın / Destek & Düzenlenebilir Hata Bildirimi Ekranı
class ContactSupportScreen extends StatefulWidget {
  const ContactSupportScreen({super.key});

  @override
  State<ContactSupportScreen> createState() => _ContactSupportScreenState();
}

class _ContactSupportScreenState extends State<ContactSupportScreen> {
  bool _includeDeviceDiagnostics = true;
  late final TextEditingController _subjectCtrl;
  late final TextEditingController _bodyCtrl;
  String? _statusFeedback;

  @override
  void initState() {
    super.initState();
    _subjectCtrl = TextEditingController(
      text:
          'OptiWear v${LegalConfig.APP_VERSION}+${LegalConfig.APP_BUILD_NUMBER} - Destek / Hata Bildirimi',
    );
    _bodyCtrl = TextEditingController(text: _buildTemplateBody(true));
  }

  @override
  void dispose() {
    _subjectCtrl.dispose();
    _bodyCtrl.dispose();
    super.dispose();
  }

  String _buildTemplateBody(bool withDiagnostics) {
    final diagBlock = withDiagnostics
        ? '\n\n--- Teknik Tanılama Özeti (Düzenleyebilirsiniz) ---\n'
            '• Uygulama Sürümü: v${LegalConfig.APP_VERSION} (Derleme ${LegalConfig.APP_BUILD_NUMBER})\n'
            '• İşletim Sistemi: ${Platform.operatingSystem} (${Platform.operatingSystemVersion})\n'
            '• Cihaz / Model: [İsteğe bağlı cihaz modelinizi yazabilirsiniz]\n'
            '*(Not: E-posta, telefon veya konum gibi kişisel veriler otomatik eklenmez)*'
        : '';

    return 'Merhaba OptiWear Destek Ekibi,\n\n'
        'Yaşadığım durumu veya önerimi aşağıda paylaşıyorum:\n'
        '- [Lütfen buraya mesajınızı veya karşılaştığınız hatayı yazın]'
        '$diagBlock';
  }

  void _toggleDiagnostics(bool val) {
    setState(() {
      _includeDeviceDiagnostics = val;
      _bodyCtrl.text = _buildTemplateBody(val);
    });
  }

  Future<void> _copyMailDraftToClipboard() async {
    final fullDraft = 'Alıcı: ${LegalConfig.DESTEK_EPOSTA}\n'
        'Konu: ${_subjectCtrl.text.trim()}\n\n'
        '${_bodyCtrl.text.trim()}';
    await Clipboard.setData(ClipboardData(text: fullDraft));
    if (mounted) {
      setState(() {
        _statusFeedback =
            '✓ E-posta taslağı ve alıcı adresi (${LegalConfig.DESTEK_EPOSTA}) panoya kopyalandı. E-posta uygulamanıza yapıştırarak gönderebilirsiniz.';
      });
    }
  }

  Future<void> _copyGithubIssuesUrl() async {
    await Clipboard.setData(
      const ClipboardData(text: LegalConfig.GITHUB_ISSUES_URL),
    );
    if (mounted) {
      setState(() {
        _statusFeedback =
            '✓ GitHub Issues bağlantısı (${LegalConfig.GITHUB_ISSUES_URL}) panoya kopyalandı. Tarayıcınızda açarak bildirim oluşturabilirsiniz.';
      });
    }
  }

  @override
  Widget build(BuildContext context) {
    final ow = OptiWearTheme.of(context);

    return Scaffold(
      appBar: AppBar(
        title: const Text('Bize Ulaşın & Hata Bildir'),
      ),
      body: Stack(
        fit: StackFit.expand,
        children: [
          const Positioned.fill(child: MarbleSurfaceBackground()),
          ListView(
            padding: const EdgeInsets.all(20),
            children: [
              MarbleCard(
                padding: const EdgeInsets.all(18),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Row(
                      children: [
                        Icon(
                          Icons.mail_outline_rounded,
                          color: ow.effectiveAccent,
                        ),
                        const SizedBox(width: 10),
                        Expanded(
                          child: Text(
                            'Destek E-postası: ${LegalConfig.valueOrPlaceholder(LegalConfig.DESTEK_EPOSTA, "DESTEK_EPOSTA")}',
                            style: TextStyle(
                              fontSize: 15,
                              fontWeight: FontWeight.bold,
                              color: ow.textPrimary,
                            ),
                          ),
                        ),
                      ],
                    ),
                    const SizedBox(height: 8),
                    Text(
                      'Tahmini Yanıt Süresi: Test ve geliştirme aşamasında destek taleplerine genellikle 2-5 iş günü içerisinde dönüş yapılmaktadır [DOLDURULACAK: Resmi Yanıt Süresi].',
                      style: TextStyle(
                        fontSize: 12.2,
                        height: 1.4,
                        color: ow.textSecondary,
                      ),
                    ),
                  ],
                ),
              ),
              const SizedBox(height: 14),
              MarbleCard(
                padding: const EdgeInsets.all(18),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(
                      '🐞 Hata Bildir / Destek Mesajı Önizlemesi',
                      style: TextStyle(
                        fontSize: 15.5,
                        fontWeight: FontWeight.bold,
                        color: ow.textPrimary,
                      ),
                    ),
                    const SizedBox(height: 6),
                    Text(
                      'Aşağıdaki mesaj taslağını göndermeden önce istediğiniz gibi düzenleyebilirsiniz. Hiçbir kişisel veriniz (e-posta, telefon, konum) otomatik olarak eklenmez veya arka planda gönderilmez.',
                      style: TextStyle(
                        fontSize: 12,
                        height: 1.38,
                        color: ow.textSecondary,
                      ),
                    ),
                    const SizedBox(height: 12),
                    SwitchListTile(
                      contentPadding: EdgeInsets.zero,
                      dense: true,
                      title: Text(
                        'Sürüm ve işletim sistemi bilgisini mesaja ekle',
                        style: TextStyle(
                          fontSize: 13,
                          fontWeight: FontWeight.w600,
                          color: ow.textPrimary,
                        ),
                      ),
                      subtitle: Text(
                        'v${LegalConfig.APP_VERSION}+${LegalConfig.APP_BUILD_NUMBER} • ${Platform.operatingSystem}',
                        style: TextStyle(
                          fontSize: 11.5,
                          color: ow.textSecondary,
                        ),
                      ),
                      value: _includeDeviceDiagnostics,
                      onChanged: _toggleDiagnostics,
                    ),
                    const SizedBox(height: 8),
                    TextField(
                      controller: _subjectCtrl,
                      decoration: const InputDecoration(
                        labelText: 'E-posta Konusu (Sürüm Otomatik Eklendi)',
                        prefixIcon: Icon(Icons.subject_rounded),
                      ),
                    ),
                    const SizedBox(height: 12),
                    TextField(
                      controller: _bodyCtrl,
                      maxLines: 9,
                      decoration: const InputDecoration(
                        labelText: 'Mesajınız & Düzenlenebilir Önizleme',
                        alignLabelWithHint: true,
                      ),
                    ),
                    const SizedBox(height: 16),
                    SizedBox(
                      width: double.infinity,
                      child: FilledButton.icon(
                        onPressed: _copyMailDraftToClipboard,
                        icon: const Icon(Icons.send_outlined),
                        label: Text(
                          'Bize Ulaşın (${LegalConfig.DESTEK_EPOSTA} Taslağını Kopyala)',
                        ),
                      ),
                    ),
                    const SizedBox(height: 10),
                    SizedBox(
                      width: double.infinity,
                      child: OutlinedButton.icon(
                        onPressed: _copyGithubIssuesUrl,
                        icon: Icon(
                          Icons.bug_report_outlined,
                          color: ow.effectiveAccent,
                        ),
                        label: const Text(
                          'GitHub Issues Bağlantısını Kopyala',
                        ),
                      ),
                    ),
                    if (_statusFeedback != null) ...[
                      const SizedBox(height: 12),
                      Container(
                        padding: const EdgeInsets.all(11),
                        decoration: BoxDecoration(
                          color: ow.effectiveAccent.withOpacity(0.14),
                          borderRadius: BorderRadius.circular(10),
                          border: Border.all(color: ow.effectiveAccent),
                        ),
                        child: Text(
                          _statusFeedback!,
                          style: TextStyle(
                            fontSize: 12.2,
                            color: ow.textPrimary,
                            height: 1.38,
                          ),
                        ),
                      ),
                    ],
                  ],
                ),
              ),
            ],
          ),
        ],
      ),
    );
  }
}

/// Hakkında Ekranı (Sürüm, Sorumluluk Reddi, Veri Kaynakları, Açık Kaynak Lisansları)
class AboutOptiWearScreen extends StatelessWidget {
  const AboutOptiWearScreen({super.key});

  @override
  Widget build(BuildContext context) {
    final ow = OptiWearTheme.of(context);

    return Scaffold(
      appBar: AppBar(
        title: const Text('Hakkında'),
      ),
      body: Stack(
        fit: StackFit.expand,
        children: [
          const Positioned.fill(child: MarbleSurfaceBackground()),
          ListView(
            padding: const EdgeInsets.all(20),
            children: [
              MarbleCard(
                padding: const EdgeInsets.all(20),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Row(
                      children: [
                        Container(
                          padding: const EdgeInsets.all(6),
                          decoration: BoxDecoration(
                            color: ow.elevatedSurface,
                            borderRadius: BorderRadius.circular(12),
                            border: Border.all(color: ow.cardBorder),
                          ),
                          child: Image.asset(
                            'assets/images/logo.png',
                            height: 36,
                            width: 36,
                            fit: BoxFit.contain,
                          ),
                        ),
                        const SizedBox(width: 14),
                        Expanded(
                          child: Column(
                            crossAxisAlignment: CrossAxisAlignment.start,
                            children: [
                              Text(
                                'OptiWear',
                                style: TextStyle(
                                  fontSize: 20,
                                  fontWeight: FontWeight.bold,
                                  color: ow.textPrimary,
                                ),
                              ),
                              Text(
                                'Sürüm ${LegalConfig.APP_VERSION} (Derleme No: ${LegalConfig.APP_BUILD_NUMBER})',
                                style: TextStyle(
                                  fontSize: 12.5,
                                  color: ow.textSecondary,
                                ),
                              ),
                            ],
                          ),
                        ),
                      ],
                    ),
                    const SizedBox(height: 14),
                    Text(
                      LegalConfig.BRAND_STATUS_NOTE,
                      style: TextStyle(
                        fontSize: 12,
                        fontStyle: FontStyle.italic,
                        color: ow.textSecondary,
                      ),
                    ),
                    const SizedBox(height: 16),
                    Container(
                      padding: const EdgeInsets.all(14),
                      decoration: BoxDecoration(
                        color: ow.warning.withOpacity(0.14),
                        borderRadius: BorderRadius.circular(12),
                        border: Border.all(color: ow.warning.withOpacity(0.55)),
                      ),
                      child: Row(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          Icon(
                            Icons.warning_amber_rounded,
                            color: ow.warning,
                            size: 22,
                          ),
                          const SizedBox(width: 10),
                          Expanded(
                            child: Text(
                              'Sorumluluk Reddi: Öneriler yapay zeka ile üretilir ve tıbbi tavsiye yerine geçmez, hata içerebilir. Hava durumu tahminleri anlık olarak değişebilir; nihai giyim ve güvenlik kararı kullanıcıya aittir.',
                              style: TextStyle(
                                fontSize: 12.8,
                                height: 1.42,
                                fontWeight: FontWeight.w600,
                                color: ow.textPrimary,
                              ),
                            ),
                          ),
                        ],
                      ),
                    ),
                    const SizedBox(height: 18),
                    Text(
                      'Kullanılan Hava Veri Kaynakları ve Yapay Zeka Servisi',
                      style: TextStyle(
                        fontSize: 14.5,
                        fontWeight: FontWeight.bold,
                        color: ow.effectiveAccent,
                      ),
                    ),
                    const SizedBox(height: 8),
                    Text(
                      '• Yapay Zeka Öneri Motoru: Google Gemini API (gemini-flash-lite / gemini-2.5-flash)\n'
                      '• Birincil Hava Durumu ve Tahmin Servisi: Open-Meteo Forecast & Geocoding API\n'
                      '• Yedek Hava Durumu Servisleri: Norwegian Meteorological Institute (MET Norway - api.met.no) ve OpenWeatherMap API\n'
                      '• İlçe ve Konum Çözümleme: OpenStreetMap Nominatim & Open-Meteo Geocoding',
                      style: TextStyle(
                        fontSize: 13,
                        height: 1.5,
                        color: ow.textPrimary,
                      ),
                    ),
                    const SizedBox(height: 18),
                    const Divider(),
                    ListTile(
                      contentPadding: EdgeInsets.zero,
                      leading: Icon(
                        Icons.privacy_tip_outlined,
                        color: ow.effectiveAccent,
                      ),
                      title: Text(
                        'Gizlilik Politikası',
                        style: TextStyle(color: ow.textPrimary),
                      ),
                      trailing: Icon(
                        Icons.chevron_right_rounded,
                        color: ow.textSecondary,
                      ),
                      onTap: () {
                        Navigator.of(context).push(
                          MaterialPageRoute(
                            builder: (_) => const LegalDocumentScreen(
                              docKey: 'privacy_policy',
                            ),
                          ),
                        );
                      },
                    ),
                    ListTile(
                      contentPadding: EdgeInsets.zero,
                      leading: Icon(
                        Icons.gavel_rounded,
                        color: ow.effectiveAccent,
                      ),
                      title: Text(
                        'KVKK Aydınlatma Metni',
                        style: TextStyle(color: ow.textPrimary),
                      ),
                      trailing: Icon(
                        Icons.chevron_right_rounded,
                        color: ow.textSecondary,
                      ),
                      onTap: () {
                        Navigator.of(context).push(
                          MaterialPageRoute(
                            builder: (_) => const LegalDocumentScreen(
                              docKey: 'kvkk_notice',
                            ),
                          ),
                        );
                      },
                    ),
                    ListTile(
                      contentPadding: EdgeInsets.zero,
                      leading: Icon(
                        Icons.code_rounded,
                        color: ow.effectiveAccent,
                      ),
                      title: Text(
                        'Açık Kaynak Lisansları',
                        style: TextStyle(color: ow.textPrimary),
                      ),
                      subtitle: Text(
                        'Flutter ve kullanılan paketlerin lisans bildirimleri',
                        style: TextStyle(fontSize: 12, color: ow.textSecondary),
                      ),
                      trailing: Icon(
                        Icons.chevron_right_rounded,
                        color: ow.textSecondary,
                      ),
                      onTap: () {
                        showLicensePage(
                          context: context,
                          applicationName: 'OptiWear',
                          applicationVersion:
                              '${LegalConfig.APP_VERSION}+${LegalConfig.APP_BUILD_NUMBER}',
                        );
                      },
                    ),
                  ],
                ),
              ),
            ],
          ),
        ],
      ),
    );
  }
}

/// Açık Rıza ve Veri Tercihlerim Yönetim Ekranı (Profil > Yardım ve Yasal içinden)
class ConsentManagementScreen extends StatefulWidget {
  final AuthService authService;

  const ConsentManagementScreen({
    super.key,
    required this.authService,
  });

  @override
  State<ConsentManagementScreen> createState() =>
      _ConsentManagementScreenState();
}

class _ConsentManagementScreenState extends State<ConsentManagementScreen> {
  bool _loading = true;
  bool _saving = false;
  bool _kvkkAck = true;
  bool _aiConsent = true;
  String _effectNote = '';
  String? _feedback;

  @override
  void initState() {
    super.initState();
    _fetchStatus();
  }

  Future<void> _fetchStatus() async {
    setState(() => _loading = true);
    try {
      final res = await widget.authService.getMyConsents();
      if (mounted) {
        setState(() {
          _kvkkAck = (res['kvkk_notice_ack'] as bool?) ?? true;
          _aiConsent = (res['ai_thermal_processing'] as bool?) ?? true;
          _effectNote = (res['effect_note'] ?? '').toString();
        });
      }
    } catch (_) {
      if (mounted) {
        setState(() {
          _effectNote =
              LegalContentRepository.instance.withdrawalEffectNotice;
        });
      }
    } finally {
      if (mounted) setState(() => _loading = false);
    }
  }

  Future<void> _updateAiConsent(bool nextVal) async {
    setState(() {
      _saving = true;
      _aiConsent = nextVal;
      _feedback = null;
    });
    try {
      final res = await widget.authService.updateMyConsents(
        kvkkNoticeAck: true,
        aiThermalProcessing: nextVal,
        textVersion: LegalConfig.METIN_SURUMU,
      );
      if (mounted) {
        setState(() {
          _kvkkAck = (res['kvkk_notice_ack'] as bool?) ?? true;
          _aiConsent = (res['ai_thermal_processing'] as bool?) ?? nextVal;
          _effectNote = (res['effect_note'] ?? '').toString();
          _feedback = nextVal
              ? '✓ Açık rızanız kaydedildi. Kombin ve valiz önerilerinde Google Gemini yapay zeka analizi aktif.'
              : '✓ Açık rızanız geri çekildi. Fiziksel profiliniz ve senaryolarınız Google Gemini servisine aktarılmayacak; öneriler sunucu üzerindeki yerel kurallarla üretilecek.';
        });
      }
    } catch (_) {
      if (mounted) {
        setState(() {
          _feedback = 'Rıza tercihiniz güncellenirken bir hata oluştu.';
        });
      }
    } finally {
      if (mounted) setState(() => _saving = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final ow = OptiWearTheme.of(context);

    return Scaffold(
      appBar: AppBar(
        title: const Text('Açık Rıza ve Veri Tercihlerim'),
      ),
      body: Stack(
        fit: StackFit.expand,
        children: [
          const Positioned.fill(child: MarbleSurfaceBackground()),
          _loading
              ? const Center(child: CircularProgressIndicator())
              : ListView(
                  padding: const EdgeInsets.all(20),
                  children: [
                    MarbleCard(
                      padding: const EdgeInsets.all(18),
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          Text(
                            'KVKK ve Yapay Zeka Açık Rıza Yönetimi',
                            style: TextStyle(
                              fontSize: 16.5,
                              fontWeight: FontWeight.bold,
                              color: ow.textPrimary,
                            ),
                          ),
                          const SizedBox(height: 6),
                          Text(
                            'Metin Sürümü: v${LegalConfig.METIN_SURUMU} • Son Güncelleme: ${LegalConfig.SON_GUNCELLEME_TARIHI}',
                            style: TextStyle(
                              fontSize: 12,
                              color: ow.textSecondary,
                            ),
                          ),
                          const SizedBox(height: 14),
                          ListTile(
                            contentPadding: EdgeInsets.zero,
                            leading: Icon(
                              Icons.check_circle_rounded,
                              color: _kvkkAck ? ow.success : ow.warning,
                            ),
                            title: Text(
                              'KVKK Aydınlatma Metni Beyanı',
                              style: TextStyle(
                                fontWeight: FontWeight.w600,
                                color: ow.textPrimary,
                              ),
                            ),
                            subtitle: Text(
                              _kvkkAck
                                  ? 'Aydınlatma Metni okundu olarak onaylanmış.'
                                  : 'Henüz güncel sürüm için onaylanmamış.',
                              style: TextStyle(
                                fontSize: 12,
                                color: ow.textSecondary,
                              ),
                            ),
                          ),
                          const Divider(),
                          SwitchListTile(
                            contentPadding: EdgeInsets.zero,
                            title: Text(
                              'Google Gemini Yapay Zeka Veri Aktarımı Açık Rızası',
                              style: TextStyle(
                                fontWeight: FontWeight.w600,
                                fontSize: 14,
                                color: ow.textPrimary,
                              ),
                            ),
                            subtitle: Padding(
                              padding: const EdgeInsets.only(top: 4),
                              child: Text(
                                LegalContentRepository.instance.aiCheckboxLabel,
                                style: TextStyle(
                                  fontSize: 12,
                                  height: 1.38,
                                  color: ow.textSecondary,
                                ),
                              ),
                            ),
                            value: _aiConsent,
                            onChanged: _saving ? null : _updateAiConsent,
                          ),
                          const SizedBox(height: 12),
                          Container(
                            padding: const EdgeInsets.all(12),
                            decoration: BoxDecoration(
                              color: (_aiConsent
                                      ? ow.effectiveAccent
                                      : ow.warning)
                                  .withOpacity(0.14),
                              borderRadius: BorderRadius.circular(11),
                              border: Border.all(
                                color: (_aiConsent
                                        ? ow.effectiveAccent
                                        : ow.warning)
                                    .withOpacity(0.55),
                              ),
                            ),
                            child: Text(
                              _effectNote.isNotEmpty
                                  ? _effectNote
                                  : LegalContentRepository
                                      .instance.withdrawalEffectNotice,
                              style: TextStyle(
                                fontSize: 12.4,
                                height: 1.42,
                                color: ow.textPrimary,
                              ),
                            ),
                          ),
                          if (_feedback != null) ...[
                            const SizedBox(height: 12),
                            Text(
                              _feedback!,
                              style: TextStyle(
                                fontSize: 12.5,
                                fontWeight: FontWeight.w600,
                                color: ow.effectiveAccent,
                              ),
                            ),
                          ],
                        ],
                      ),
                    ),
                  ],
                ),
        ],
      ),
    );
  }
}

/// Mevcut (eski) kullanıcılar ilk giriş yaptığında onları kilitlemeden
/// güncel Aydınlatma Metni ve açık rıza tercihlerini onaylamalarını isteyen alt pencere.
Future<void> showExistingUserConsentSheet({
  required BuildContext context,
  required AuthService authService,
}) async {
  bool kvkkChecked = false;
  bool aiChecked = false;
  bool saving = false;
  String? errorText;

  await showModalBottomSheet<void>(
    context: context,
    isScrollControlled: true,
    backgroundColor: Colors.transparent,
    builder: (ctx) {
      final ow = OptiWearTheme.of(ctx);
      return StatefulBuilder(
        builder: (ctx, setSheetState) {
          return Padding(
            padding: EdgeInsets.only(
              left: 16,
              right: 16,
              bottom: MediaQuery.of(ctx).viewInsets.bottom + 16,
            ),
            child: MarbleCard(
              padding: const EdgeInsets.all(20),
              borderRadius: 22,
              child: SingleChildScrollView(
                child: Column(
                  mainAxisSize: MainAxisSize.min,
                  crossAxisAlignment: CrossAxisAlignment.stretch,
                  children: [
                    Row(
                      mainAxisAlignment: MainAxisAlignment.spaceBetween,
                      children: [
                        Expanded(
                          child: Text(
                            'Güncel Aydınlatma Metni ve Açık Rıza Tercihi',
                            style: TextStyle(
                              fontSize: 16.5,
                              fontWeight: FontWeight.bold,
                              color: ow.textPrimary,
                            ),
                          ),
                        ),
                        IconButton(
                          tooltip: 'Daha Sonra',
                          onPressed: () => Navigator.of(ctx).pop(),
                          icon: Icon(Icons.close, color: ow.textSecondary),
                        ),
                      ],
                    ),
                    Text(
                      'Hesabınızı kullanmaya kesintisiz devam edebilirsiniz. Lütfen güncel KVKK Aydınlatma Metni beyanınızı ve yapay zeka veri aktarımı tercihinizi kaydedin.',
                      style: TextStyle(
                        fontSize: 12.2,
                        height: 1.38,
                        color: ow.textSecondary,
                      ),
                    ),
                    const SizedBox(height: 8),
                    Wrap(
                      spacing: 8,
                      children: [
                        TextButton.icon(
                          onPressed: () {
                            Navigator.of(ctx).push(
                              MaterialPageRoute(
                                builder: (_) => const LegalDocumentScreen(
                                  docKey: 'kvkk_notice',
                                ),
                              ),
                            );
                          },
                          icon: const Icon(Icons.gavel_rounded, size: 16),
                          label: const Text('KVKK Aydınlatma Metni'),
                        ),
                        TextButton.icon(
                          onPressed: () {
                            Navigator.of(ctx).push(
                              MaterialPageRoute(
                                builder: (_) => const LegalDocumentScreen(
                                  docKey: 'privacy_policy',
                                ),
                              ),
                            );
                          },
                          icon:
                              const Icon(Icons.privacy_tip_outlined, size: 16),
                          label: const Text('Gizlilik Politikası'),
                        ),
                      ],
                    ),
                    CheckboxListTile(
                      contentPadding: EdgeInsets.zero,
                      controlAffinity: ListTileControlAffinity.leading,
                      value: kvkkChecked,
                      onChanged: (v) {
                        setSheetState(() {
                          kvkkChecked = v ?? false;
                          errorText = null;
                        });
                      },
                      title: Text(
                        LegalContentRepository.instance.kvkkCheckboxLabel,
                        style: TextStyle(
                          fontSize: 12.5,
                          color: ow.textPrimary,
                        ),
                      ),
                    ),
                    CheckboxListTile(
                      contentPadding: EdgeInsets.zero,
                      controlAffinity: ListTileControlAffinity.leading,
                      value: aiChecked,
                      onChanged: (v) {
                        setSheetState(() {
                          aiChecked = v ?? false;
                        });
                      },
                      title: Text(
                        '${LegalContentRepository.instance.aiCheckboxLabel} (İsteğe Bağlı - İşaretlemezseniz yerel öneri motoru kullanılır)',
                        style: TextStyle(
                          fontSize: 12,
                          height: 1.35,
                          color: ow.textPrimary,
                        ),
                      ),
                    ),
                    if (errorText != null)
                      Padding(
                        padding: const EdgeInsets.only(bottom: 8),
                        child: Text(
                          errorText!,
                          style: TextStyle(color: ow.danger, fontSize: 12),
                        ),
                      ),
                    const SizedBox(height: 8),
                    Row(
                      children: [
                        Expanded(
                          child: OutlinedButton(
                            onPressed: () => Navigator.of(ctx).pop(),
                            child: const Text('Daha Sonra'),
                          ),
                        ),
                        const SizedBox(width: 10),
                        Expanded(
                          flex: 2,
                          child: FilledButton(
                            onPressed: saving
                                ? null
                                : () async {
                                    if (!kvkkChecked) {
                                      setSheetState(() {
                                        errorText =
                                            "Kaydetmek için Aydınlatma Metni'ni okuduğunuzu işaretlemelisiniz.";
                                      });
                                      return;
                                    }
                                    setSheetState(() => saving = true);
                                    try {
                                      await authService.updateMyConsents(
                                        kvkkNoticeAck: true,
                                        aiThermalProcessing: aiChecked,
                                        textVersion: LegalConfig.METIN_SURUMU,
                                      );
                                      if (ctx.mounted) {
                                        Navigator.of(ctx).pop();
                                      }
                                    } catch (_) {
                                      setSheetState(() {
                                        saving = false;
                                        errorText =
                                            'Tercihiniz kaydedilirken hata oluştu.';
                                      });
                                    }
                                  },
                            child: Text(
                              saving ? 'Kaydediliyor...' : 'Tercihimi Kaydet',
                            ),
                          ),
                        ),
                      ],
                    ),
                  ],
                ),
              ),
            ),
          );
        },
      );
    },
  );
}
