import 'dart:convert';
import 'package:dio/dio.dart';
import 'package:flutter/material.dart';
import 'package:image_picker/image_picker.dart';
import 'core/background/weather_alert_worker.dart';
import 'core/legal/legal_config.dart';
import 'core/network/api_client.dart';
import 'core/notifications/local_notification_service.dart';
import 'core/storage/secure_storage_service.dart';
import 'core/theme/marble_background_painter.dart';
import 'core/theme/optiwear_theme.dart';
import 'core/widgets/global_location_autocomplete.dart';
import 'core/widgets/weather_animated_background.dart';
import 'features/auth/auth_service.dart';
import 'features/legal/help_and_legal_screen.dart';
import 'features/onboarding/onboarding_screen.dart';
import 'features/routine/routine_service.dart';
import 'features/scenario/scenario_list_screen.dart';

void main() {
  WidgetsFlutterBinding.ensureInitialized();
  runApp(const OptiWearApp());
}

class OptiWearApp extends StatefulWidget {
  const OptiWearApp({super.key});

  @override
  State<OptiWearApp> createState() => _OptiWearAppState();
}

class _OptiWearAppState extends State<OptiWearApp> {
  late final SecureStorageService _storage;
  late final ApiClient _apiClient;
  late final AuthService _authService;
  late final RoutineService _routineService;

  Map<String, dynamic>? _currentUser;
  bool _checkingSession = true;
  bool _showOnboarding = false;

  // Sistem temasını takip eder (Carrara Açık / Oniks Koyu), ayrıca çekmeceden değiştirilebilir
  ThemeMode _themeMode = ThemeMode.system;
  WeatherCategory _activeWeatherCategory = WeatherCategory.sunny;
  // Gece varyantı yalnızca gerçek API verisinden (is_day == false) geldiğinde aktif olur
  bool _isNightFromApi = false;
  bool _lowPerformanceMode = false;

  @override
  void initState() {
    super.initState();
    _storage = SecureStorageService();
    _apiClient = ApiClient(storage: _storage);
    _authService = AuthService(apiClient: _apiClient, storage: _storage);
    _routineService = RoutineService(apiClient: _apiClient);
    _restoreSession();
    _initBackgroundServicesSafely();
  }

  Future<void> _initBackgroundServicesSafely() async {
    try {
      await LegalContentRepository.instance.ensureLoaded();
      await LocalNotificationService.instance.init();
      await WeatherAlertWorker.initializeAndSchedule();
    } catch (_) {}
  }

  String _userOnboardingIdentifier(Map<String, dynamic> user) {
    final id = (user['id'] ?? '').toString().trim();
    if (id.isNotEmpty) return id;
    return (user['email'] ?? 'default').toString().trim();
  }

  Future<void> _applyAuthenticatedUser(Map<String, dynamic> user) async {
    final uidKey = _userOnboardingIdentifier(user);
    final completed = await _storage.hasCompletedOnboarding(uidKey);
    if (mounted) {
      setState(() {
        _currentUser = user;
        _showOnboarding = !completed;
      });
    }
  }

  Future<void> _completeOnboardingForCurrentUser() async {
    final user = _currentUser;
    if (user != null) {
      await _storage.setOnboardingCompleted(
        _userOnboardingIdentifier(user),
        completed: true,
      );
    }
    if (mounted) {
      setState(() => _showOnboarding = false);
    }
  }

  Future<void> _restoreSession() async {
    try {
      final savedUrl = await _storage.getCustomApiBaseUrl();
      if (savedUrl != null && savedUrl.isNotEmpty) {
        _apiClient.updateBaseUrl(savedUrl);
      }
      final token = await _storage.getAccessToken();
      if (token != null && token.isNotEmpty) {
        final profile = await _authService.getMyProfile();
        await _applyAuthenticatedUser(profile);
      }
    } catch (_) {
      await _storage.clearSession();
    } finally {
      if (mounted) {
        setState(() => _checkingSession = false);
      }
    }
  }

  void _handleWeatherStatusChanged(String? status, {bool isNight = false}) {
    final next = WeatherCategory.fromStatus(status);
    if ((next != _activeWeatherCategory || isNight != _isNightFromApi) &&
        mounted) {
      setState(() {
        _activeWeatherCategory = next;
        _isNightFromApi = isNight;
      });
    }
  }

  @override
  Widget build(BuildContext context) {
    final isNight = _isNightFromApi;
    final lightMarble = OptiWearTheme.carrara(
      category: _activeWeatherCategory,
      isNight: isNight,
    ).toThemeData();
    final darkMarble = OptiWearTheme.onyx(
      category: _activeWeatherCategory,
      isNight: isNight,
    ).toThemeData();

    return MaterialApp(
      title: 'OptiWear',
      debugShowCheckedModeBanner: false,
      themeMode: _themeMode,
      theme: lightMarble,
      darkTheme: darkMarble,
      themeAnimationDuration: const Duration(milliseconds: 550),
      themeAnimationCurve: Curves.easeInOutCubic,
      home: _checkingSession
          ? Scaffold(
              body: Center(
                child: CircularProgressIndicator(
                  color: OptiWearTheme.onyx(
                    category: _activeWeatherCategory,
                    isNight: isNight,
                  ).effectiveAccent,
                ),
              ),
            )
          : _currentUser == null
              ? AuthScreen(
                  authService: _authService,
                  onAuthenticated: (user) => _applyAuthenticatedUser(user),
                )
              : _showOnboarding
                  ? OnboardingScreen(
                      onFinished: _completeOnboardingForCurrentUser,
                    )
                  : RoutineDashboardScreen(
                      user: _currentUser!,
                      authService: _authService,
                      routineService: _routineService,
                      storage: _storage,
                      themeMode: _themeMode,
                      lowPerformanceMode: _lowPerformanceMode,
                      onThemeModeChanged: (mode) =>
                          setState(() => _themeMode = mode),
                      onLowPerformanceChanged: (val) =>
                          setState(() => _lowPerformanceMode = val),
                      onWeatherStatusChanged: _handleWeatherStatusChanged,
                      onUserUpdated: (updated) =>
                          setState(() => _currentUser = updated),
                      onLogout: () => setState(() {
                        _currentUser = null;
                        _showOnboarding = false;
                      }),
                    ),
    );
  }
}

Widget buildUserAvatarWidget({
  required BuildContext context,
  required String? avatarBase64,
  double radius = 18,
}) {
  final ow = OptiWearTheme.of(context);
  if (avatarBase64 != null && avatarBase64.trim().isNotEmpty) {
    try {
      final bytes = base64Decode(avatarBase64.trim());
      return CircleAvatar(
        radius: radius,
        backgroundColor: ow.cardSurface,
        backgroundImage: MemoryImage(bytes),
      );
    } catch (_) {}
  }
  return Container(
    decoration: BoxDecoration(
      shape: BoxShape.circle,
      border: Border.all(color: ow.cardBorder, width: 1.0),
    ),
    child: CircleAvatar(
      radius: radius,
      backgroundColor: ow.cardSurface,
      child: Icon(
        Icons.person,
        color: ow.textPrimary,
        size: radius * 1.22,
      ),
    ),
  );
}

class AuthScreen extends StatefulWidget {
  final AuthService authService;
  final ValueChanged<Map<String, dynamic>> onAuthenticated;

  const AuthScreen({
    super.key,
    required this.authService,
    required this.onAuthenticated,
  });

  @override
  State<AuthScreen> createState() => _AuthScreenState();
}

class _AuthScreenState extends State<AuthScreen> {
  bool _isLogin = true;
  bool _awaitingOtp = false;
  bool _loading = false;
  String? _errorMessage;
  String? _infoMessage;
  String _pendingEmail = '';

  String? _nameError;
  String? _phoneError;
  String? _emailError;
  String? _passwordError;
  String? _consentError;

  // Kayıt sırasında önceden işaretli OLMAYAN birbirinden ayrı onay kutuları
  bool _kvkkNoticeAccepted = false;
  bool _aiProcessingConsent = false;

  final _emailCtrl = TextEditingController();
  final _passwordCtrl = TextEditingController();
  final _nameCtrl = TextEditingController();
  final _phoneCtrl = TextEditingController();
  final _otpCtrl = TextEditingController();

  static final RegExp _emailRegex =
      RegExp(r'^[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+$');
  static final RegExp _phoneRegex = RegExp(r'^\+?[0-9]{10,15}$');
  static final RegExp _upperRegex = RegExp(r'[A-ZÇĞİÖŞÜ]');
  static final RegExp _lowerRegex = RegExp(r'[a-zçğıöşü]');
  static final RegExp _digitRegex = RegExp(r'\d');

  @override
  void dispose() {
    _emailCtrl.dispose();
    _passwordCtrl.dispose();
    _nameCtrl.dispose();
    _phoneCtrl.dispose();
    _otpCtrl.dispose();
    super.dispose();
  }

  bool _validateFields() {
    String? nameErr;
    String? phoneErr;
    String? emailErr;
    String? passErr;
    String? consentErr;

    final email = _emailCtrl.text.trim();
    final pass = _passwordCtrl.text;

    if (!_isLogin) {
      final name = _nameCtrl.text.trim();
      final phone = _phoneCtrl.text.replaceAll(RegExp(r'[\s\-\(\)]'), '');

      if (name.length < 2) {
        nameErr = 'Lütfen adınızı ve soyadınızı girin (en az 2 karakter).';
      }
      if (!_phoneRegex.hasMatch(phone)) {
        phoneErr =
            'Telefon 10-15 rakam olmalıdır (Örn: +905551234567 veya 05551234567).';
      }
      if (!_kvkkNoticeAccepted) {
        consentErr =
            "Kayıt olabilmek için KVKK Aydınlatma Metni'ni okuduğunuzu onaylamalısınız.";
      }
    }

    if (email.isEmpty || !_emailRegex.hasMatch(email)) {
      emailErr = 'Geçerli bir e-posta adresi girin (Örn: ad@ornek.com).';
    }

    if (_isLogin) {
      if (pass.isEmpty) {
        passErr = 'Lütfen şifrenizi girin.';
      }
    } else {
      final missing = <String>[];
      if (pass.length < 8) missing.add('en az 8 karakter');
      if (!_upperRegex.hasMatch(pass)) missing.add('1 büyük harf');
      if (!_lowerRegex.hasMatch(pass)) missing.add('1 küçük harf');
      if (!_digitRegex.hasMatch(pass)) missing.add('1 rakam');
      if (missing.isNotEmpty) {
        passErr =
            'Şifre gereksinimi eksik: ${missing.join(", ")} içermelidir.';
      }
    }

    setState(() {
      _nameError = nameErr;
      _phoneError = phoneErr;
      _emailError = emailErr;
      _passwordError = passErr;
      _consentError = consentErr;
    });

    return nameErr == null &&
        phoneErr == null &&
        emailErr == null &&
        passErr == null &&
        consentErr == null;
  }

  String _extractError(Object err) {
    if (err is DioException) {
      final data = err.response?.data;
      if (data is Map && data['detail'] != null) {
        final detail = data['detail'];
        if (detail is List && detail.isNotEmpty) {
          final first = detail.first;
          if (first is Map && first['msg'] != null) {
            return first['msg'].toString();
          }
        }
        return detail.toString();
      }
    }
    return 'İşlem sırasında bir hata oluştu. Lütfen bilgilerinizi kontrol edin.';
  }

  Future<void> _submit() async {
    setState(() {
      _errorMessage = null;
      _infoMessage = null;
    });

    if (!_validateFields()) {
      return;
    }

    setState(() => _loading = true);
    try {
      if (_isLogin) {
        final user = await widget.authService.login(
          email: _emailCtrl.text,
          password: _passwordCtrl.text,
        );
        widget.onAuthenticated(user);
      } else {
        final regRes = await widget.authService.register(
          email: _emailCtrl.text,
          password: _passwordCtrl.text,
          fullName: _nameCtrl.text,
          phoneNumber: _phoneCtrl.text,
          kvkkNoticeAccepted: _kvkkNoticeAccepted,
          aiProcessingConsent: _aiProcessingConsent,
          consentTextVersion: LegalConfig.METIN_SURUMU,
        );
        setState(() {
          _pendingEmail = (regRes['email'] ?? _emailCtrl.text.trim()).toString();
          _awaitingOtp = true;
          _infoMessage = regRes['mesaj']?.toString() ??
              'E-postanıza gelen 6 haneli doğrulama kodunu girin.';
        });
      }
    } catch (e) {
      final errMsg = _extractError(e);
      if (e is DioException &&
          e.response?.statusCode == 403 &&
          errMsg.toLowerCase().contains('doğrulanmamış')) {
        setState(() {
          _pendingEmail = _emailCtrl.text.trim();
          _awaitingOtp = true;
          _infoMessage = errMsg;
        });
      } else {
        setState(() => _errorMessage = errMsg);
      }
    } finally {
      if (mounted) {
        setState(() => _loading = false);
      }
    }
  }

  Future<void> _verifyOtpCode() async {
    final code = _otpCtrl.text.trim();
    if (code.length != 6) {
      setState(
        () => _errorMessage =
            'Lütfen 6 haneli doğrulama kodunu eksiksiz girin.',
      );
      return;
    }

    setState(() {
      _loading = true;
      _errorMessage = null;
    });
    try {
      final user = await widget.authService.verifyEmail(
        email: _pendingEmail,
        otpCode: code,
      );
      widget.onAuthenticated(user);
    } catch (e) {
      setState(() => _errorMessage = _extractError(e));
    } finally {
      if (mounted) {
        setState(() => _loading = false);
      }
    }
  }

  Widget _buildInlineError(String? errorText, OptiWearTheme ow) {
    if (errorText == null || errorText.isEmpty) return const SizedBox.shrink();
    return Padding(
      padding: const EdgeInsets.only(top: 5, left: 4, right: 4),
      child: Text(
        errorText,
        softWrap: true,
        style: TextStyle(
          color: ow.danger,
          fontSize: 11.5,
          height: 1.35,
        ),
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    final ow = OptiWearTheme.of(context);

    return Scaffold(
      body: WeatherAnimatedBackground(
        isNight: ow.isNight,
        child: Center(
          child: SingleChildScrollView(
            padding: const EdgeInsets.all(24),
            child: ConstrainedBox(
              constraints: const BoxConstraints(maxWidth: 420),
              child: MarbleCard(
                padding: const EdgeInsets.all(24),
                borderRadius: 20,
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.stretch,
                  children: [
                    Row(
                      children: [
                        Container(
                          padding: const EdgeInsets.all(4),
                          decoration: BoxDecoration(
                            color: ow.elevatedSurface,
                            borderRadius: BorderRadius.circular(10),
                            border: Border.all(color: ow.cardBorder),
                          ),
                          child: Image.asset(
                            'assets/images/logo.png',
                            height: 28,
                            width: 28,
                            fit: BoxFit.contain,
                          ),
                        ),
                        const SizedBox(width: 10),
                        Text(
                          'OptiWear',
                          style:
                              Theme.of(context).textTheme.headlineSmall?.copyWith(
                                    fontWeight: FontWeight.bold,
                                    color: ow.textPrimary,
                                    letterSpacing: 0.4,
                                  ),
                        ),
                      ],
                    ),
                    const SizedBox(height: 8),
                    Text(
                      _awaitingOtp
                          ? 'E-postanıza gelen 6 haneli kodu girin ($_pendingEmail)'
                          : (_isLogin
                              ? 'Güvenli hesabınıza giriş yapın'
                              : 'Yeni OptiWear hesabı oluşturun'),
                      softWrap: true,
                      style: TextStyle(color: ow.textSecondary, fontSize: 13.5),
                    ),
                    const SizedBox(height: 20),
                    if (_infoMessage != null)
                      Container(
                        padding: const EdgeInsets.all(12),
                        margin: const EdgeInsets.only(bottom: 16),
                        decoration: BoxDecoration(
                          color: ow.effectiveAccent.withOpacity(0.14),
                          borderRadius: BorderRadius.circular(12),
                          border: Border.all(color: ow.effectiveAccent),
                        ),
                        child: Text(
                          _infoMessage!,
                          softWrap: true,
                          style: TextStyle(
                            color: ow.textPrimary,
                            fontSize: 12.5,
                          ),
                        ),
                      ),
                    if (_errorMessage != null)
                      Container(
                        padding: const EdgeInsets.all(12),
                        margin: const EdgeInsets.only(bottom: 16),
                        decoration: BoxDecoration(
                          color: ow.danger.withOpacity(0.14),
                          borderRadius: BorderRadius.circular(12),
                          border: Border.all(color: ow.danger),
                        ),
                        child: Text(
                          _errorMessage!,
                          softWrap: true,
                          style: TextStyle(color: ow.danger, fontSize: 12.5),
                        ),
                      ),
                    if (_awaitingOtp) ...[
                      TextField(
                        controller: _otpCtrl,
                        keyboardType: TextInputType.number,
                        maxLength: 6,
                        textAlign: TextAlign.center,
                        style: TextStyle(
                          fontSize: 22,
                          letterSpacing: 8,
                          fontWeight: FontWeight.bold,
                          color: ow.textPrimary,
                        ),
                        decoration: const InputDecoration(
                          labelText: '6 Haneli Doğrulama Kodu',
                          prefixIcon: Icon(Icons.verified_user_outlined),
                        ),
                      ),
                      const SizedBox(height: 16),
                      FilledButton(
                        onPressed: _loading ? null : _verifyOtpCode,
                        child: Padding(
                          padding: const EdgeInsets.symmetric(vertical: 4),
                          child: Text(
                            _loading
                                ? 'Doğrulanıyor...'
                                : 'Kodu Doğrula ve Giriş Yap',
                          ),
                        ),
                      ),
                      TextButton(
                        onPressed: () => setState(() {
                          _awaitingOtp = false;
                          _errorMessage = null;
                          _infoMessage = null;
                        }),
                        child: const Text('← Bilgileri Düzenle / Geri Dön'),
                      ),
                    ] else ...[
                      if (!_isLogin) ...[
                        TextField(
                          controller: _nameCtrl,
                          onChanged: (_) {
                            if (_nameError != null) {
                              setState(() => _nameError = null);
                            }
                          },
                          decoration: const InputDecoration(
                            labelText: 'Ad Soyad',
                            prefixIcon: Icon(Icons.person_outline),
                          ),
                        ),
                        _buildInlineError(_nameError, ow),
                        const SizedBox(height: 12),
                        TextField(
                          controller: _phoneCtrl,
                          keyboardType: TextInputType.phone,
                          onChanged: (_) {
                            if (_phoneError != null) {
                              setState(() => _phoneError = null);
                            }
                          },
                          decoration: const InputDecoration(
                            labelText: 'Telefon Numarası',
                            hintText: '+905551234567',
                            prefixIcon: Icon(Icons.phone_outlined),
                          ),
                        ),
                        _buildInlineError(_phoneError, ow),
                        const SizedBox(height: 12),
                      ],
                      TextField(
                        controller: _emailCtrl,
                        keyboardType: TextInputType.emailAddress,
                        onChanged: (_) {
                          if (_emailError != null) {
                            setState(() => _emailError = null);
                          }
                        },
                        decoration: const InputDecoration(
                          labelText: 'E-posta Adresi',
                          hintText: 'ornek@eposta.com',
                          prefixIcon: Icon(Icons.email_outlined),
                        ),
                      ),
                      _buildInlineError(_emailError, ow),
                      const SizedBox(height: 12),
                      TextField(
                        controller: _passwordCtrl,
                        obscureText: true,
                        onChanged: (_) {
                          if (_passwordError != null) {
                            setState(() => _passwordError = null);
                          }
                        },
                        decoration: const InputDecoration(
                          labelText: 'Şifre',
                          prefixIcon: Icon(Icons.lock_outline),
                        ),
                      ),
                      if (!_isLogin)
                        Padding(
                          padding:
                              const EdgeInsets.only(top: 6, left: 4, right: 4),
                          child: Text(
                            'Şifreniz en az 8 karakter uzunluğunda olmalı; en az 1 büyük harf, 1 küçük harf ve 1 rakam içermelidir.',
                            softWrap: true,
                            style: TextStyle(
                              color: ow.textSecondary,
                              fontSize: 11.5,
                              height: 1.35,
                            ),
                          ),
                        ),
                      _buildInlineError(_passwordError, ow),
                      if (!_isLogin) ...[
                        const SizedBox(height: 14),
                        Container(
                          padding: const EdgeInsets.symmetric(
                            horizontal: 10,
                            vertical: 8,
                          ),
                          decoration: BoxDecoration(
                            color: ow.elevatedSurface
                                .withOpacity(ow.isDark ? 0.65 : 0.72),
                            borderRadius: BorderRadius.circular(12),
                            border: Border.all(
                              color: _consentError != null
                                  ? ow.danger
                                  : ow.veinLight,
                            ),
                          ),
                          child: Column(
                            crossAxisAlignment: CrossAxisAlignment.start,
                            children: [
                              CheckboxListTile(
                                contentPadding: EdgeInsets.zero,
                                dense: true,
                                controlAffinity:
                                    ListTileControlAffinity.leading,
                                value: _kvkkNoticeAccepted,
                                onChanged: (val) {
                                  setState(() {
                                    _kvkkNoticeAccepted = val ?? false;
                                    if (_kvkkNoticeAccepted) {
                                      _consentError = null;
                                    }
                                  });
                                },
                                title: Text(
                                  '${LegalContentRepository.instance.kvkkCheckboxLabel} (Zorunlu)',
                                  style: TextStyle(
                                    fontSize: 12,
                                    fontWeight: FontWeight.w600,
                                    color: ow.textPrimary,
                                  ),
                                ),
                              ),
                              const Divider(height: 8),
                              CheckboxListTile(
                                contentPadding: EdgeInsets.zero,
                                dense: true,
                                controlAffinity:
                                    ListTileControlAffinity.leading,
                                value: _aiProcessingConsent,
                                onChanged: (val) {
                                  setState(() {
                                    _aiProcessingConsent = val ?? false;
                                  });
                                },
                                title: Text(
                                  LegalContentRepository
                                      .instance.aiCheckboxLabel,
                                  style: TextStyle(
                                    fontSize: 11.5,
                                    height: 1.35,
                                    color: ow.textPrimary,
                                  ),
                                ),
                                subtitle: Padding(
                                  padding: const EdgeInsets.only(top: 4),
                                  child: Text(
                                    'İsteğe bağlıdır: İşaretlemezseniz veya daha sonra Profilim ekranından geri çekerseniz verileriniz Google Gemini servisine aktarılmaz; öneriler sunucudaki yerel kurallarla üretilir.',
                                    style: TextStyle(
                                      fontSize: 10.8,
                                      height: 1.3,
                                      color: ow.textSecondary,
                                    ),
                                  ),
                                ),
                              ),
                            ],
                          ),
                        ),
                        _buildInlineError(_consentError, ow),
                      ],
                      const SizedBox(height: 18),
                      FilledButton(
                        onPressed: _loading ? null : _submit,
                        child: Text(
                          _loading
                              ? 'İşleniyor...'
                              : (_isLogin ? 'Giriş Yap' : 'Kayıt Ol'),
                        ),
                      ),
                      TextButton(
                        onPressed: () => setState(() {
                          _isLogin = !_isLogin;
                          _errorMessage = null;
                          _infoMessage = null;
                          _nameError = null;
                          _phoneError = null;
                          _emailError = null;
                          _passwordError = null;
                          _consentError = null;
                        }),
                        child: Text(
                          _isLogin
                              ? 'Hesabınız yok mu? Kayıt Olun'
                              : 'Zaten hesabınız var mı? Giriş Yapın',
                        ),
                      ),
                      const Divider(height: 16),
                      Wrap(
                        alignment: WrapAlignment.center,
                        spacing: 12,
                        runSpacing: 4,
                        children: [
                          TextButton.icon(
                            onPressed: () {
                              Navigator.of(context).push(
                                MaterialPageRoute(
                                  builder: (_) => const LegalDocumentScreen(
                                    docKey: 'privacy_policy',
                                  ),
                                ),
                              );
                            },
                            icon: const Icon(
                              Icons.privacy_tip_outlined,
                              size: 15,
                            ),
                            label: const Text(
                              'Gizlilik Politikası',
                              style: TextStyle(fontSize: 12),
                            ),
                          ),
                          TextButton.icon(
                            onPressed: () {
                              Navigator.of(context).push(
                                MaterialPageRoute(
                                  builder: (_) => const LegalDocumentScreen(
                                    docKey: 'kvkk_notice',
                                  ),
                                ),
                              );
                            },
                            icon: const Icon(Icons.gavel_rounded, size: 15),
                            label: const Text(
                              'KVKK Aydınlatma Metni',
                              style: TextStyle(fontSize: 12),
                            ),
                          ),
                        ],
                      ),
                    ],
                  ],
                ),
              ),
            ),
          ),
        ),
      ),
    );
  }
}

class RoutineDashboardScreen extends StatefulWidget {
  final Map<String, dynamic> user;
  final AuthService authService;
  final RoutineService routineService;
  final SecureStorageService storage;
  final ThemeMode themeMode;
  final bool lowPerformanceMode;
  final ValueChanged<ThemeMode> onThemeModeChanged;
  final ValueChanged<bool> onLowPerformanceChanged;
  final void Function(String? status, {bool isNight}) onWeatherStatusChanged;
  final ValueChanged<Map<String, dynamic>> onUserUpdated;
  final VoidCallback onLogout;

  const RoutineDashboardScreen({
    super.key,
    required this.user,
    required this.authService,
    required this.routineService,
    required this.storage,
    required this.themeMode,
    required this.lowPerformanceMode,
    required this.onThemeModeChanged,
    required this.onLowPerformanceChanged,
    required this.onWeatherStatusChanged,
    required this.onUserUpdated,
    required this.onLogout,
  });

  @override
  State<RoutineDashboardScreen> createState() => _RoutineDashboardScreenState();
}

class _RoutineDashboardScreenState extends State<RoutineDashboardScreen> {
  final GlobalKey<ScaffoldState> _scaffoldKey = GlobalKey<ScaffoldState>();
  int _selectedTabIndex = 0;

  // Arka plan animasyonunu kilitleyen son hava durumu (`hava_durumu_durumu`) ve gece/gündüz bilgisi
  String? _lockedWeatherStatus;
  bool _lockedIsNight = false;

  // Sekme 1: Kombin & Rutinlerim
  late GlobalLocationSelection _homeLocation;
  final _heightCtrl = TextEditingController(text: '175');
  final _weightCtrl = TextEditingController(text: '75');
  String _sweating = 'Hayır';

  final _customTitleCtrl = TextEditingController(text: 'Sabah Uyanma');
  final _customTimeCtrl = TextEditingController(text: '07:30');
  int _selectedLeadMinutes = 15;
  static const List<int> _leadMinuteOptions = [
    5,
    10,
    15,
    20,
    30,
    45,
    60,
    90,
    120,
  ];
  static const List<String> _dayShortLabels = [
    'P',
    'S',
    'Ç',
    'P',
    'C',
    'C',
    'P',
  ];
  static const List<String> _dayFullCodes = [
    'Pzt',
    'Sal',
    'Çar',
    'Per',
    'Cum',
    'Cmt',
    'Paz',
  ];
  final List<bool> _selectedDays = [true, true, true, true, true, false, false];
  List<Map<String, dynamic>> _customRoutines = [];

  // Termal Hafıza (AI Öğrenme Geçmişi - /scenarios)
  final _scenarioInputCtrl = TextEditingController();
  List<Map<String, dynamic>> _scenarios = [];
  bool _scenarioLoading = false;
  static const List<String> _quickScenarioChips = [
    '12°C yürüyüşte montla terledim',
    'Rüzgarlı havada ince ceketle üşüdüm',
    '15°C\'de fermuarlı sweatshirt çok idealdi',
  ];

  // Sekme 2: Seyahat Valizi Modu
  GlobalLocationSelection _travelLocation = const GlobalLocationSelection(
    name: 'Antalya',
    admin1: 'Antalya',
    country: 'Türkiye',
    latitude: 36.8841,
    longitude: 30.7056,
    displayName: 'Antalya, Türkiye',
  );
  late final TextEditingController _travelStartCtrl;
  late final TextEditingController _travelEndCtrl;
  Map<String, dynamic>? _travelResult;
  bool _travelLoading = false;

  static String _formatIsoDate(DateTime d) =>
      '${d.year}-${d.month.toString().padLeft(2, '0')}-${d.day.toString().padLeft(2, '0')}';

  // Sekme 3: Hızlı Hava Durumu Arama
  GlobalLocationSelection _quickLocation = const GlobalLocationSelection(
    name: 'Ankara',
    admin1: 'Ankara',
    country: 'Türkiye',
    latitude: 39.9208,
    longitude: 32.8541,
    displayName: 'Ankara, Türkiye',
  );
  Map<String, dynamic>? _quickWeatherResult;
  bool _quickLoading = false;

  bool _loading = false;
  String? _statusMessage;
  Map<String, dynamic>? _morningBriefResult;

  @override
  void initState() {
    super.initState();
    final today = DateTime.now();
    _travelStartCtrl = TextEditingController(text: _formatIsoDate(today));
    _travelEndCtrl = TextEditingController(
      text: _formatIsoDate(today.add(const Duration(days: 3))),
    );
    _syncDefaultLocationFromUser(widget.user);
    _loadAllRoutines();
    _checkExistingUserConsentIfNeeded();
  }

  Future<void> _checkExistingUserConsentIfNeeded() async {
    try {
      final res = await widget.authService.getMyConsents();
      if (mounted && res['requires_consent_prompt'] == true) {
        WidgetsBinding.instance.addPostFrameCallback((_) {
          if (mounted) {
            showExistingUserConsentSheet(
              context: context,
              authService: widget.authService,
            );
          }
        });
      }
    } catch (_) {}
  }

  @override
  void dispose() {
    _heightCtrl.dispose();
    _weightCtrl.dispose();
    _customTitleCtrl.dispose();
    _customTimeCtrl.dispose();
    _scenarioInputCtrl.dispose();
    _travelStartCtrl.dispose();
    _travelEndCtrl.dispose();
    super.dispose();
  }

  void _lockWeatherThemeFromStatus(String? status, {dynamic isDayRaw}) {
    if (status == null || status.trim().isEmpty) return;
    final bool isNightVal = isDayRaw == false ||
        isDayRaw?.toString().trim().toLowerCase() == 'false' ||
        isDayRaw == 0;
    setState(() {
      _lockedWeatherStatus = status.trim();
      _lockedIsNight = isNightVal;
    });
    widget.onWeatherStatusChanged(status.trim(), isNight: isNightVal);
  }

  String _resolveWeatherDisplayLabel(Map<String, dynamic> data) {
    final etiket = data['hava_durumu_etiketi']?.toString().trim();
    if (etiket != null && etiket.isNotEmpty) {
      return etiket;
    }
    final status = (data['hava_durumu_durumu'] ?? '').toString().trim();
    final isDayRaw = data['is_day'];
    final isNightVal = isDayRaw == false ||
        isDayRaw?.toString().trim().toLowerCase() == 'false' ||
        isDayRaw == 0;
    if (status == 'Güneşli' && isNightVal) {
      final wmo = (data['wmo_kodu'] as num?)?.toInt() ?? 0;
      return (wmo == 2 || wmo == 3) ? 'Bulutlu Gece' : 'Açık Gece';
    }
    return status;
  }

  void _syncDefaultLocationFromUser(Map<String, dynamic> userMap) {
    final name = (userMap['default_location_name'] ?? 'İstanbul').toString();
    final admin1 = (userMap['default_admin1'] ?? '').toString();
    final country = (userMap['default_country'] ?? 'Türkiye').toString();
    final lat = (userMap['default_lat'] as num?)?.toDouble() ?? 41.0082;
    final lon = (userMap['default_lon'] as num?)?.toDouble() ?? 28.9784;
    final parts = [
      name,
      if (admin1.isNotEmpty && admin1 != name) admin1,
      if (country.isNotEmpty) country,
    ];

    _homeLocation = GlobalLocationSelection(
      name: name,
      admin1: admin1,
      country: country,
      latitude: lat,
      longitude: lon,
      displayName: parts.join(', '),
    );
  }

  String _normalizeSweatingValue(dynamic raw) {
    final s = (raw ?? '').toString().trim().toLowerCase();
    return (s == 'evet' || s == 'true' || s == '1') ? 'Evet' : 'Hayır';
  }

  Future<void> _loadAllRoutines() async {
    try {
      final localPrefs = await widget.storage.getLocalPhysicalPreferences();
      if (mounted) {
        setState(() {
          if (localPrefs['boy'] != null && localPrefs['boy']!.isNotEmpty) {
            _heightCtrl.text = localPrefs['boy']!;
          }
          if (localPrefs['kilo'] != null && localPrefs['kilo']!.isNotEmpty) {
            _weightCtrl.text = localPrefs['kilo']!;
          }
          if (localPrefs['terleme_egilimi'] != null &&
              localPrefs['terleme_egilimi']!.isNotEmpty) {
            _sweating = _normalizeSweatingValue(localPrefs['terleme_egilimi']);
          }
        });
      }
    } catch (_) {}

    try {
      final r = await widget.routineService.getMyRoutine();
      final customList = await widget.routineService.getCustomRoutines();
      final scenarioList = await widget.routineService.getScenarios();
      if (!mounted) return;
      final loadedHeight = (r['boy'] ?? 175).toString();
      final loadedWeight = (r['kilo'] ?? 75).toString();
      final loadedSweating = _normalizeSweatingValue(r['terleme_egilimi']);
      setState(() {
        _heightCtrl.text = loadedHeight;
        _weightCtrl.text = loadedWeight;
        _sweating = loadedSweating;
        _customRoutines = customList;
        _scenarios = scenarioList;
      });
      await widget.storage.saveLocalPhysicalPreferences(
        boy: double.tryParse(loadedHeight) ?? 175.0,
        kilo: double.tryParse(loadedWeight) ?? 75.0,
        terlemeEgilimi: loadedSweating,
      );
      await WeatherAlertWorker.initializeAndSchedule(
        city: _homeLocation.sehir,
        district: _homeLocation.ilce,
      );
    } catch (_) {}
  }

  Future<void> _onSweatingPreferenceChanged(bool sweatsEasily) async {
    final nextVal = sweatsEasily ? 'Evet' : 'Hayır';
    setState(() => _sweating = nextVal);

    final boyVal = double.tryParse(_heightCtrl.text) ?? 175.0;
    final kiloVal = double.tryParse(_weightCtrl.text) ?? 75.0;
    try {
      await widget.storage.saveLocalPhysicalPreferences(
        boy: boyVal,
        kilo: kiloVal,
        terlemeEgilimi: nextVal,
      );
    } catch (_) {}

    try {
      await widget.routineService.updateRoutine(
        wakeUpTime: _customTimeCtrl.text.trim(),
        sehir: _homeLocation.sehir,
        ilce: _homeLocation.ilce,
        lat: _homeLocation.latitude,
        lon: _homeLocation.longitude,
        boy: boyVal,
        kilo: kiloVal,
        terlemeEgilimi: nextVal,
        notificationEnabled: true,
      );
    } catch (_) {}
  }

  Future<void> _addScenarioText(String rawText) async {
    final cleaned = rawText.trim();
    if (cleaned.isEmpty) return;
    setState(() => _scenarioLoading = true);
    try {
      await widget.routineService.addScenario(cleaned);
      _scenarioInputCtrl.clear();
      final updated = await widget.routineService.getScenarios();
      if (mounted) {
        setState(() => _scenarios = updated);
      }
    } catch (_) {
    } finally {
      if (mounted) setState(() => _scenarioLoading = false);
    }
  }

  Future<void> _removeScenarioItem(int id) async {
    try {
      await widget.routineService.deleteScenario(id);
      final updated = await widget.routineService.getScenarios();
      if (mounted) {
        setState(() => _scenarios = updated);
      }
    } catch (_) {}
  }

  Future<void> _openScenarioListScreen() async {
    await Navigator.of(context).push(
      MaterialPageRoute(
        builder: (_) => ScenarioListScreen(
          routineService: widget.routineService,
        ),
      ),
    );
    // Geri dönüldüğünde senaryo sayısını ve listesini senkronize et
    if (mounted) {
      try {
        final updated = await widget.routineService.getScenarios();
        if (mounted) setState(() => _scenarios = updated);
      } catch (_) {}
    }
  }

  Future<void> _searchQuickWeather() async {
    setState(() => _quickLoading = true);
    try {
      final res = await widget.routineService.fetchQuickWeather(
        sehir: _quickLocation.sehir,
        ilce: _quickLocation.ilce,
        lat: _quickLocation.latitude,
        lon: _quickLocation.longitude,
      );
      if (mounted) {
        setState(() => _quickWeatherResult = res);
        _lockWeatherThemeFromStatus(
          res['hava_durumu_durumu']?.toString(),
          isDayRaw: res['is_day'],
        );
      }
    } catch (_) {
      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(
          const SnackBar(content: Text('Konum hava durumu alınamadı.')),
        );
      }
    } finally {
      if (mounted) setState(() => _quickLoading = false);
    }
  }

  Future<void> _pickTravelDateRange() async {
    final now = DateTime.now();
    final today = DateTime(now.year, now.month, now.day);
    final maxDate = today.add(const Duration(days: 15));

    DateTime? initStart = DateTime.tryParse(_travelStartCtrl.text.trim());
    DateTime? initEnd = DateTime.tryParse(_travelEndCtrl.text.trim());
    if (initStart == null || initStart.isBefore(today) || initStart.isAfter(maxDate)) {
      initStart = today;
    }
    if (initEnd == null || initEnd.isBefore(initStart) || initEnd.isAfter(maxDate)) {
      initEnd = initStart.add(const Duration(days: 3));
      if (initEnd.isAfter(maxDate)) initEnd = maxDate;
    }

    final picked = await showDateRangePicker(
      context: context,
      firstDate: today,
      lastDate: maxDate,
      initialDateRange: DateTimeRange(start: initStart, end: initEnd),
    );
    if (picked != null) {
      setState(() {
        _travelStartCtrl.text = _formatIsoDate(picked.start);
        _travelEndCtrl.text = _formatIsoDate(picked.end);
      });
    }
  }

  Future<void> _generateTravelPackingList() async {
    setState(() => _travelLoading = true);
    try {
      final res = await widget.routineService.getTravelPackingRecommendation(
        hedefSehir: _travelLocation.sehir,
        hedefIlce: _travelLocation.ilce,
        lat: _travelLocation.latitude,
        lon: _travelLocation.longitude,
        baslangicTarihi: _travelStartCtrl.text,
        bitisTarihi: _travelEndCtrl.text,
        boy: double.tryParse(_heightCtrl.text) ?? 175.0,
        kilo: double.tryParse(_weightCtrl.text) ?? 75.0,
        terlemeEgilimi: _sweating,
      );
      if (mounted) {
        setState(() => _travelResult = res);
        final forecasts = (res['gunluk_tahminler'] as List?) ?? [];
        if (forecasts.isNotEmpty && forecasts.first is Map) {
          final firstStatus =
              (forecasts.first as Map)['hava_durumu_durumu']?.toString();
          _lockWeatherThemeFromStatus(firstStatus);
        }
      }
    } catch (e) {
      String errMsg = 'Seyahat valizi önerisi alınırken hata oluştu.';
      if (e is DioException) {
        final data = e.response?.data;
        if (data is Map && data['detail'] != null) {
          final detail = data['detail'];
          if (detail is List && detail.isNotEmpty) {
            final first = detail.first;
            if (first is Map && first['msg'] != null) {
              errMsg = first['msg'].toString().replaceFirst('Value error, ', '');
            }
          } else {
            errMsg = detail.toString();
          }
        }
      }
      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(content: Text(errMsg)),
        );
      }
    } finally {
      if (mounted) setState(() => _travelLoading = false);
    }
  }

  Future<void> _pickCustomRoutineTime() async {
    final parts = _customTimeCtrl.text.split(':');
    final initial = TimeOfDay(
      hour: int.tryParse(parts[0]) ?? 7,
      minute: int.tryParse(parts.length > 1 ? parts[1] : '30') ?? 30,
    );
    final picked =
        await showTimePicker(context: context, initialTime: initial);
    if (picked != null) {
      final hh = picked.hour.toString().padLeft(2, '0');
      final mm = picked.minute.toString().padLeft(2, '0');
      setState(() => _customTimeCtrl.text = '$hh:$mm');
    }
  }

  String _getSelectedDaysString() {
    final chosen = <String>[];
    for (int i = 0; i < _selectedDays.length; i++) {
      if (_selectedDays[i]) {
        chosen.add(_dayFullCodes[i]);
      }
    }
    return chosen.isEmpty ? 'Pzt,Sal,Çar,Per,Cum' : chosen.join(',');
  }

  String _shortenTo34Sentences(String rawText) {
    final cleaned = rawText.replaceAll(RegExp(r'\s+'), ' ').trim();
    if (cleaned.isEmpty) return '';
    final sentences = cleaned
        .split(RegExp(r'(?<=[.!?])\s+'))
        .map((s) => s.trim())
        .where((s) => s.isNotEmpty)
        .toList();
    return sentences.take(4).join(' ');
  }

  String _getCurrentSystemCommentSummary([String? fallbackFromRoutine]) {
    if (_morningBriefResult != null && _morningBriefResult!['oneri'] != null) {
      final s =
          _shortenTo34Sentences(_morningBriefResult!['oneri'].toString());
      if (s.isNotEmpty) return s;
    }
    if (fallbackFromRoutine != null && fallbackFromRoutine.trim().isNotEmpty) {
      return _shortenTo34Sentences(fallbackFromRoutine);
    }
    if (_customRoutines.isNotEmpty) {
      final lastMsg =
          _customRoutines.first['notification_message']?.toString() ?? '';
      if (lastMsg.trim().isNotEmpty) return _shortenTo34Sentences(lastMsg);
    }
    final timeReference = _lockedIsNight ? 'bu gece' : 'bugün';
    if (_sweating == 'Evet') {
      return '${_homeLocation.displayName} konumundaki anlık hissedilen sıcaklığa '
          'göre $timeReference terlememek için pamuklu yerine çabuk kuruyan bir iç kat tercih etmelisin. '
          'Üzerine kolayca çıkarıp giyebileceğin fermuarlı bir orta kat almanı öneririm. '
          'Dışarı çıkarken rüzgar ve sıcaklık değişimine karşı koruyucu dış katını yanında bulundur.';
    }
    return '${_homeLocation.displayName} konumundaki anlık hissedilen sıcaklığa '
        'göre $timeReference seni sıcak tutacak rahat bir iç kat ve orta kat tercih edebilirsin. '
        'Dışarı çıkarken rüzgar ve sıcaklık değişimine karşı koruyucu dış katını yanında bulundur.';
  }

  Future<void> _addCustomRoutine() async {
    final title = _customTitleCtrl.text.trim();
    final timeStr = _customTimeCtrl.text.trim();
    if (title.isEmpty || timeStr.isEmpty) return;

    setState(() {
      _loading = true;
      _statusMessage = null;
    });
    try {
      final daysStr = _getSelectedDaysString();
      final created = await widget.routineService.createCustomRoutine(
        routineTitle: title,
        routineTime: timeStr,
        daysOfWeek: daysStr,
        leadMinutes: _selectedLeadMinutes,
      );

      final routineId = created['id'] as int;
      final notifyTime = created['notify_time']?.toString() ?? '';
      final leadMins =
          (created['lead_minutes'] as int?) ?? _selectedLeadMinutes;
      final commentSummary = _getCurrentSystemCommentSummary(
        created['notification_message']?.toString(),
      );

      await LocalNotificationService.instance.scheduleRoutineNotification(
        routineId: routineId,
        routineTitle: title,
        routineTimeHhMm: timeStr,
        leadMinutes: leadMins,
        systemCommentSummary: commentSummary,
      );

      final updatedList = await widget.routineService.getCustomRoutines();
      if (mounted) {
        setState(() {
          _customRoutines = updatedList;
          _statusMessage =
              '✓ "$title" ($timeStr) eklendi! $leadMins dk öncesine ($notifyTime) kişisel kombin bildirimi kuruldu.';
        });
      }
    } catch (_) {
      if (mounted) {
        setState(() => _statusMessage = 'Rutin eklenirken hata oluştu.');
      }
    } finally {
      if (mounted) setState(() => _loading = false);
    }
  }

  Future<void> _toggleRoutineItem(
    Map<String, dynamic> item,
    bool enabled,
  ) async {
    final id = item['id'] as int;
    final title = (item['routine_title'] ?? 'Rutin').toString();
    final timeStr = (item['routine_time'] ?? '08:00').toString();
    final leadMins = (item['lead_minutes'] as int?) ?? _selectedLeadMinutes;
    final commentSummary = _getCurrentSystemCommentSummary(
      item['notification_message']?.toString(),
    );

    setState(() {
      item['is_enabled'] = enabled;
    });

    try {
      await widget.routineService.toggleCustomRoutine(
        routineId: id,
        isEnabled: enabled,
      );
      if (enabled) {
        await LocalNotificationService.instance.scheduleRoutineNotification(
          routineId: id,
          routineTitle: title,
          routineTimeHhMm: timeStr,
          leadMinutes: leadMins,
          systemCommentSummary: commentSummary,
        );
      } else {
        await LocalNotificationService.instance.cancelRoutineNotification(id);
      }
    } catch (_) {}
  }

  Future<void> _removeCustomRoutine(int id) async {
    try {
      await widget.routineService.deleteCustomRoutine(id);
      await LocalNotificationService.instance.cancelRoutineNotification(id);
      final updatedList = await widget.routineService.getCustomRoutines();
      if (mounted) {
        setState(() => _customRoutines = updatedList);
      }
    } catch (_) {}
  }

  Future<void> _getInstantOutfitForSelectedLocation() async {
    setState(() {
      _loading = true;
      _statusMessage = null;
    });
    try {
      final boyVal = double.tryParse(_heightCtrl.text) ?? 175.0;
      final kiloVal = double.tryParse(_weightCtrl.text) ?? 75.0;

      try {
        await widget.storage.saveLocalPhysicalPreferences(
          boy: boyVal,
          kilo: kiloVal,
          terlemeEgilimi: _sweating,
        );
      } catch (_) {}

      try {
        await widget.routineService.updateRoutine(
          wakeUpTime: _customTimeCtrl.text.trim(),
          sehir: _homeLocation.sehir,
          ilce: _homeLocation.ilce,
          lat: _homeLocation.latitude,
          lon: _homeLocation.longitude,
          boy: boyVal,
          kilo: kiloVal,
          terlemeEgilimi: _sweating,
          notificationEnabled: true,
        );
      } catch (_) {}

      final res = await widget.routineService.getOutfitRecommendation(
        sehir: _homeLocation.sehir,
        ilce: _homeLocation.ilce,
        lat: _homeLocation.latitude,
        lon: _homeLocation.longitude,
        boy: boyVal,
        kilo: kiloVal,
        terlemeEgilimi: _sweating,
      );
      if (mounted) {
        setState(() {
          _morningBriefResult = res;
          _statusMessage =
              '✓ Seçilen konum ve fiziksel profiliniz için kombin önerisi hazırlandı.';
        });
        _lockWeatherThemeFromStatus(
          res['hava_durumu_durumu']?.toString(),
          isDayRaw: res['is_day'],
        );
      }
    } catch (_) {
      setState(() => _statusMessage = 'Kombin önerisi alınırken hata oluştu.');
    } finally {
      if (mounted) setState(() => _loading = false);
    }
  }

  Future<void> _testInstantNotificationSound() async {
    final summary = _getCurrentSystemCommentSummary();
    await LocalNotificationService.instance
        .triggerInstantRoutineTestNotification(
      systemCommentSummary: summary,
    );
    if (mounted) {
      setState(
        () => _statusMessage =
            '🔔 Kişisel sistem kombin yorumunun 3-4 cümlelik özetiyle bildirim anında gönderildi!',
      );
    }
  }

  Future<void> _openProfileScreen() async {
    Navigator.of(context).pop(); // endDrawer'ı kapat
    final updatedUser =
        await Navigator.of(context).push<Map<String, dynamic>>(
      MaterialPageRoute(
        builder: (_) => ProfileScreen(
          user: widget.user,
          authService: widget.authService,
          routineService: widget.routineService,
          storage: widget.storage,
          initialHeight: double.tryParse(_heightCtrl.text) ?? 175.0,
          initialWeight: double.tryParse(_weightCtrl.text) ?? 75.0,
          initialSweating: _sweating,
          wakeUpTime: _customTimeCtrl.text.trim(),
          onAccountClosed: () {
            Navigator.of(context).popUntil((route) => route.isFirst);
            widget.onLogout();
          },
        ),
      ),
    );
    if (updatedUser != null && mounted) {
      widget.onUserUpdated(updatedUser);
      setState(() {
        _syncDefaultLocationFromUser(updatedUser);
      });
    }
    if (mounted) {
      await _loadAllRoutines();
    }
  }

  Future<void> _openAccountSettingsScreen() async {
    Navigator.of(context).pop(); // endDrawer'ı kapat
    await Navigator.of(context).push(
      MaterialPageRoute(
        builder: (_) => AccountSettingsScreen(
          authService: widget.authService,
          onAccountClosed: () {
            Navigator.of(context).popUntil((route) => route.isFirst);
            widget.onLogout();
          },
        ),
      ),
    );
  }

  Widget _buildQuickWeatherTab(OptiWearTheme ow) {
    final tempVal =
        (_quickWeatherResult?['sicaklik'] as num?)?.toDouble() ?? 15.0;

    return ListView(
      padding: const EdgeInsets.all(20),
      children: [
        MarbleCard(
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Text(
                '🔍 Uluslararası Hızlı Hava Durumu',
                style: TextStyle(
                  fontSize: 16,
                  fontWeight: FontWeight.bold,
                  color: ow.textPrimary,
                ),
              ),
              const SizedBox(height: 6),
              Text(
                'Dünyadaki herhangi bir ülke, şehir veya ilçeyi aratarak anlık sıcaklığı, rüzgarı ve hava olayını görüntüleyin.',
                style: TextStyle(fontSize: 12, color: ow.textSecondary),
              ),
              const SizedBox(height: 14),
              GlobalLocationAutocomplete(
                routineService: widget.routineService,
                initialLocation: _quickLocation,
                labelText: 'İlçe veya Şehir Ara (Örn: Tekkeköy, Samsun)',
                onLocationSelected: (loc) =>
                    setState(() => _quickLocation = loc),
              ),
              const SizedBox(height: 14),
              SizedBox(
                width: double.infinity,
                child: FilledButton.icon(
                  onPressed: _quickLoading ? null : _searchQuickWeather,
                  icon: const Icon(Icons.search),
                  label: Text(
                    _quickLoading
                        ? 'Sorgulanıyor...'
                        : 'Anlık Hava Durumunu Göster',
                  ),
                ),
              ),
            ],
          ),
        ),
        if (_quickWeatherResult != null) ...[
          const SizedBox(height: 18),
          MarbleCard(
            padding: const EdgeInsets.all(22),
            borderRadius: 20,
            child: Column(
              children: [
                Text(
                  _quickWeatherResult!['sehir'].toString(),
                  style: TextStyle(
                    fontSize: 22,
                    fontWeight: FontWeight.bold,
                    color: ow.textPrimary,
                  ),
                ),
                const SizedBox(height: 8),
                Chip(
                  avatar: Icon(
                    (_quickWeatherResult!['is_day'] == false)
                        ? Icons.nights_stay_rounded
                        : Icons.wb_twilight_rounded,
                    size: 16,
                    color: ow.effectiveAccent,
                  ),
                  label: Text(
                    '${_resolveWeatherDisplayLabel(_quickWeatherResult!)}${_quickWeatherResult!['yerel_saat'] != null ? ' • ${_quickWeatherResult!['yerel_saat']}' : ''} (WMO: ${_quickWeatherResult!['wmo_kodu']})',
                  ),
                ),
                const SizedBox(height: 14),
                Text(
                  '${_quickWeatherResult!['sicaklik']}°C',
                  style: TextStyle(
                    fontSize: 44,
                    fontWeight: FontWeight.w800,
                    color: ow.temperatureColor(tempVal),
                  ),
                ),
                const SizedBox(height: 8),
                Text(
                  'Hissedilen: ${_quickWeatherResult!['hissedilen_sicaklik']}°C  •  Rüzgar: ${_quickWeatherResult!['ruzgar_hizi']} km/s',
                  style: TextStyle(color: ow.textSecondary),
                ),
              ],
            ),
          ),
        ],
      ],
    );
  }

  Widget _buildFormattedTravelRecommendation(String rawText, OptiWearTheme ow) {
    final lines = rawText
        .split('\n')
        .map((l) => l.trim())
        .where((l) => l.isNotEmpty)
        .toList();

    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: lines.map((line) {
        final isSectionTitle = line.endsWith(':') && !line.startsWith('•');
        final isBullet = line.startsWith('•') || line.startsWith('- ');

        if (isSectionTitle) {
          return Padding(
            padding: const EdgeInsets.only(top: 10, bottom: 4),
            child: Text(
              line,
              style: TextStyle(
                fontSize: 13.8,
                fontWeight: FontWeight.w700,
                color: ow.effectiveAccent,
              ),
            ),
          );
        }

        if (isBullet) {
          final cleanItem =
              line.replaceFirst(RegExp(r'^[•\-]\s*'), '').trim();
          return Padding(
            padding: const EdgeInsets.only(top: 3, bottom: 3, left: 4),
            child: Row(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(
                  '• ',
                  style: TextStyle(
                    fontWeight: FontWeight.w700,
                    color: ow.effectiveAccent,
                    height: 1.4,
                  ),
                ),
                Expanded(
                  child: Text(
                    cleanItem,
                    style: TextStyle(
                      height: 1.4,
                      fontSize: 13.5,
                      color: ow.textPrimary,
                    ),
                  ),
                ),
              ],
            ),
          );
        }

        return Padding(
          padding: const EdgeInsets.only(bottom: 6),
          child: Text(
            line,
            style: TextStyle(
              height: 1.45,
              fontSize: 13.8,
              color: ow.textPrimary,
            ),
          ),
        );
      }).toList(),
    );
  }

  Widget _buildTravelForecastRow(Map<String, dynamic> day, OptiWearTheme ow) {
    final maxT = (day['max_sicaklik'] as num?)?.toDouble() ?? 15.0;
    return ListTile(
      dense: true,
      contentPadding: EdgeInsets.zero,
      title: Text(
        '${day['tarih']} • ${day['hava_durumu_durumu']}',
        style: TextStyle(color: ow.textPrimary, fontSize: 13),
      ),
      trailing: Text(
        '${day['min_sicaklik']}°C / ${day['max_sicaklik']}°C  (${day['ruzgar_hizi']} km/s)',
        style: TextStyle(
          color: ow.temperatureColor(maxT),
          fontWeight: FontWeight.w600,
          fontSize: 12.5,
        ),
      ),
    );
  }

  Widget _buildTravelPackingTab(OptiWearTheme ow) {
    final forecasts = ((_travelResult?['gunluk_tahminler'] as List?) ?? [])
        .map((d) => Map<String, dynamic>.from(d as Map))
        .toList();
    final gunSayisi = (_travelResult?['gun_sayisi'] as int?) ?? forecasts.length;
    final tahminNotu = _travelResult?['tahmin_notu']?.toString().trim();
    final initialForecasts = forecasts.take(5).toList();
    final remainingForecasts =
        forecasts.length > 5 ? forecasts.skip(5).toList() : <Map<String, dynamic>>[];

    return ListView(
      padding: const EdgeInsets.all(20),
      children: [
        MarbleCard(
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Text(
                '🧳 Seyahat Valizi & Bavul Hazırlama Modu',
                style: TextStyle(
                  fontSize: 16,
                  fontWeight: FontWeight.bold,
                  color: ow.textPrimary,
                ),
              ),
              const SizedBox(height: 6),
              Text(
                'Gideceğiniz uluslararası veya yerel şehri ve tarih aralığını seçin; fiziksel profilinize uygun bavul listenizi hazırlayalım.',
                style: TextStyle(fontSize: 12, color: ow.textSecondary),
              ),
              const SizedBox(height: 14),
              GlobalLocationAutocomplete(
                routineService: widget.routineService,
                initialLocation: _travelLocation,
                labelText: 'İlçe veya Şehir Ara (Örn: Tekkeköy, Samsun)',
                onLocationSelected: (loc) =>
                    setState(() => _travelLocation = loc),
              ),
              const SizedBox(height: 12),
              Row(
                children: [
                  Expanded(
                    child: TextField(
                      controller: _travelStartCtrl,
                      readOnly: true,
                      onTap: _pickTravelDateRange,
                      decoration: const InputDecoration(
                        labelText: 'Başlangıç Tarihi',
                        prefixIcon: Icon(Icons.date_range),
                      ),
                    ),
                  ),
                  const SizedBox(width: 12),
                  Expanded(
                    child: TextField(
                      controller: _travelEndCtrl,
                      readOnly: true,
                      onTap: _pickTravelDateRange,
                      decoration: const InputDecoration(
                        labelText: 'Bitiş Tarihi',
                        prefixIcon: Icon(Icons.event),
                      ),
                    ),
                  ),
                ],
              ),
              const SizedBox(height: 10),
              Container(
                padding: const EdgeInsets.symmetric(
                  horizontal: 11,
                  vertical: 8,
                ),
                decoration: BoxDecoration(
                  color: ow.elevatedSurface.withOpacity(ow.isDark ? 0.70 : 0.78),
                  borderRadius: BorderRadius.circular(10),
                  border: Border.all(color: ow.cardBorder),
                ),
                child: Row(
                  children: [
                    Icon(
                      Icons.info_outline_rounded,
                      size: 16,
                      color: ow.effectiveAccent,
                    ),
                    const SizedBox(width: 8),
                    Expanded(
                      child: Text(
                        'Anlık hava durumu tahmin verileriyle bugünden itibaren en fazla 16 günlük gezi planı oluşturabilirsiniz.',
                        style: TextStyle(
                          fontSize: 11.5,
                          height: 1.35,
                          color: ow.textSecondary,
                        ),
                      ),
                    ),
                  ],
                ),
              ),
              const SizedBox(height: 14),
              SizedBox(
                width: double.infinity,
                child: FilledButton.icon(
                  onPressed:
                      _travelLoading ? null : _generateTravelPackingList,
                  icon: const Icon(Icons.luggage),
                  label: Text(
                    _travelLoading
                        ? 'Valiz Listesi Hazırlanıyor...'
                        : 'Seyahat Valizi ve Kombin Listesi Oluştur',
                  ),
                ),
              ),
            ],
          ),
        ),
        if (_travelResult != null) ...[
          const SizedBox(height: 16),
          MarbleCard(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(
                  '📍 ${_travelResult!['hedef_sehir']} ($gunSayisi Günlük Valiz Önerisi)',
                  style: TextStyle(
                    fontSize: 16,
                    fontWeight: FontWeight.bold,
                    color: ow.textPrimary,
                  ),
                ),
                if (tahminNotu != null && tahminNotu.isNotEmpty) ...[
                  const SizedBox(height: 8),
                  Container(
                    padding: const EdgeInsets.symmetric(
                      horizontal: 10,
                      vertical: 6,
                    ),
                    decoration: BoxDecoration(
                      color: ow.effectiveAccent.withOpacity(0.14),
                      borderRadius: BorderRadius.circular(9),
                      border: Border.all(
                        color: ow.effectiveAccent.withOpacity(0.45),
                      ),
                    ),
                    child: Row(
                      children: [
                        Icon(
                          Icons.event_note_rounded,
                          size: 15,
                          color: ow.effectiveAccent,
                        ),
                        const SizedBox(width: 6),
                        Expanded(
                          child: Text(
                            tahminNotu,
                            style: TextStyle(
                              fontSize: 11.5,
                              color: ow.textPrimary,
                            ),
                          ),
                        ),
                      ],
                    ),
                  ),
                ],
                const SizedBox(height: 10),
                _buildFormattedTravelRecommendation(
                  (_travelResult!['valiz_onerisi'] ?? '').toString(),
                  ow,
                ),
                const SizedBox(height: 14),
                const Divider(),
                ...initialForecasts
                    .map((day) => _buildTravelForecastRow(day, ow)),
                if (remainingForecasts.isNotEmpty)
                  Theme(
                    data: Theme.of(context).copyWith(
                      dividerColor: Colors.transparent,
                    ),
                    child: ExpansionTile(
                      tilePadding: EdgeInsets.zero,
                      childrenPadding: EdgeInsets.zero,
                      iconColor: ow.effectiveAccent,
                      collapsedIconColor: ow.effectiveAccent,
                      title: Text(
                        'Tüm günleri göster (+${remainingForecasts.length} gün daha, toplam $gunSayisi gün)',
                        style: TextStyle(
                          fontSize: 13,
                          fontWeight: FontWeight.w600,
                          color: ow.effectiveAccent,
                        ),
                      ),
                      children: remainingForecasts
                          .map((day) => _buildTravelForecastRow(day, ow))
                          .toList(),
                    ),
                  ),
              ],
            ),
          ),
        ],
      ],
    );
  }

  Widget _buildRoutinesAndOutfitTab(OptiWearTheme ow) {
    final previewScenarios = _scenarios.take(3).toList();
    final feelsLikeVal =
        (_morningBriefResult?['hissedilen_sicaklik'] as num?)?.toDouble() ??
            15.0;

    return SingleChildScrollView(
      padding: const EdgeInsets.all(20),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          // 1. FİZİKSEL PROFİL & KOMBİN ÖNERİSİ (ANA EKRAN İLK KART)
          MarbleCard(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(
                  '👕 Fiziksel Profil & Kombin Önerisi',
                  style: TextStyle(
                    fontSize: 17,
                    fontWeight: FontWeight.bold,
                    color: ow.textPrimary,
                  ),
                ),
                const SizedBox(height: 4),
                Text(
                  'Varsayılan konumunuz Profilim ekranından otomatik gelir; dilerseniz aşağıdan tek seferlik başka bir konum seçip anlık öneri alabilirsiniz.',
                  style: TextStyle(fontSize: 12, color: ow.textSecondary),
                ),
                const SizedBox(height: 14),
                GlobalLocationAutocomplete(
                  routineService: widget.routineService,
                  initialLocation: _homeLocation,
                  labelText: 'İlçe veya Şehir Ara (Örn: Tekkeköy, Samsun)',
                  onLocationSelected: (loc) =>
                      setState(() => _homeLocation = loc),
                ),
                const SizedBox(height: 12),
                Row(
                  children: [
                    Expanded(
                      child: TextField(
                        controller: _heightCtrl,
                        keyboardType: TextInputType.number,
                        decoration:
                            const InputDecoration(labelText: 'Boy (cm)'),
                      ),
                    ),
                    const SizedBox(width: 12),
                    Expanded(
                      child: TextField(
                        controller: _weightCtrl,
                        keyboardType: TextInputType.number,
                        decoration:
                            const InputDecoration(labelText: 'Kilo (kg)'),
                      ),
                    ),
                  ],
                ),
                const SizedBox(height: 12),
                Container(
                  padding: const EdgeInsets.symmetric(
                    horizontal: 14,
                    vertical: 11,
                  ),
                  decoration: BoxDecoration(
                    color: ow.elevatedSurface.withOpacity(ow.isDark ? 0.65 : 0.72),
                    borderRadius: BorderRadius.circular(13),
                    border: Border.all(color: ow.veinLight),
                  ),
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Row(
                        children: [
                          Expanded(
                            child: Text(
                              'Soğukta hareket edince çabuk terler misin?',
                              style: TextStyle(
                                fontSize: 13.5,
                                fontWeight: FontWeight.w600,
                                color: ow.textPrimary,
                              ),
                            ),
                          ),
                          Switch(
                            value: _sweating == 'Evet',
                            onChanged: _onSweatingPreferenceChanged,
                          ),
                        ],
                      ),
                      Text(
                        'Kalın giyindiğinde yürürken veya hareket ederken çabuk terliyorsan açık bırak. Önerileri buna göre ayarlarız.',
                        style: TextStyle(
                          fontSize: 11.5,
                          height: 1.35,
                          color: ow.textSecondary,
                        ),
                      ),
                      const SizedBox(height: 6),
                      Container(
                        padding: const EdgeInsets.symmetric(
                          horizontal: 8,
                          vertical: 3,
                        ),
                        decoration: BoxDecoration(
                          color: _sweating == 'Evet'
                              ? ow.effectiveAccent.withOpacity(0.18)
                              : ow.cardSurface,
                          borderRadius: BorderRadius.circular(7),
                          border: Border.all(
                            color: _sweating == 'Evet'
                                ? ow.effectiveAccent
                                : ow.cardBorder,
                          ),
                        ),
                        child: Text(
                          'Seçim: $_sweating',
                          style: TextStyle(
                            fontSize: 11,
                            fontWeight: FontWeight.w600,
                            color: _sweating == 'Evet'
                                ? ow.effectiveAccent
                                : ow.textSecondary,
                          ),
                        ),
                      ),
                    ],
                  ),
                ),
                const SizedBox(height: 16),
                SizedBox(
                  width: double.infinity,
                  child: FilledButton.icon(
                    onPressed: _loading
                        ? null
                        : _getInstantOutfitForSelectedLocation,
                    icon: const Icon(Icons.checkroom),
                    label: Text(
                      _loading ? 'Hazırlanıyor...' : 'Kombin Önerisi Al',
                    ),
                  ),
                ),
              ],
            ),
          ),
          if (_morningBriefResult != null) ...[
            const SizedBox(height: 16),
            MarbleCard(
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Row(
                    mainAxisAlignment: MainAxisAlignment.spaceBetween,
                    children: [
                      Expanded(
                        child: Wrap(
                          crossAxisAlignment: WrapCrossAlignment.center,
                          spacing: 6,
                          children: [
                            Text(
                              '${_morningBriefResult!['sehir']} • ${_resolveWeatherDisplayLabel(_morningBriefResult!)}${_morningBriefResult!['yerel_saat'] != null ? ' (${_morningBriefResult!['yerel_saat']})' : ''}',
                              style: TextStyle(
                                fontWeight: FontWeight.bold,
                                color: ow.textPrimary,
                              ),
                            ),
                            Container(
                              padding: const EdgeInsets.symmetric(
                                horizontal: 8,
                                vertical: 2,
                              ),
                              decoration: BoxDecoration(
                                color: ow
                                    .temperatureColor(feelsLikeVal)
                                    .withOpacity(0.16),
                                borderRadius: BorderRadius.circular(8),
                                border: Border.all(
                                  color: ow
                                      .temperatureColor(feelsLikeVal)
                                      .withOpacity(0.45),
                                ),
                              ),
                              child: Text(
                                '${_morningBriefResult!['hissedilen_sicaklik']}°C',
                                style: TextStyle(
                                  fontWeight: FontWeight.w700,
                                  fontSize: 12.5,
                                  color: ow.temperatureColor(feelsLikeVal),
                                ),
                              ),
                            ),
                          ],
                        ),
                      ),
                      Container(
                        padding: const EdgeInsets.symmetric(
                          horizontal: 10,
                          vertical: 4,
                        ),
                        decoration: BoxDecoration(
                          color: ow.effectiveAccent.withOpacity(0.16),
                          borderRadius: BorderRadius.circular(12),
                        ),
                        child: Text(
                          '🧠 ${_morningBriefResult!['kullanilan_senaryo_sayisi'] ?? _scenarios.length} senaryo kullanıldı',
                          style: TextStyle(
                            fontSize: 11,
                            fontWeight: FontWeight.w600,
                            color: ow.effectiveAccent,
                          ),
                        ),
                      ),
                    ],
                  ),
                  const SizedBox(height: 10),
                  Text(
                    _morningBriefResult!['oneri'].toString(),
                    style: TextStyle(color: ow.textPrimary, height: 1.45),
                  ),
                ],
              ),
            ),
          ],
          const SizedBox(height: 16),

          // 2. TERMAL HAFIZA (AI ÖĞRENME GEÇMİŞİ - GET/POST/DELETE /scenarios & SENARYO LİSTESİ SAYFASI)
          MarbleCard(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Row(
                  mainAxisAlignment: MainAxisAlignment.spaceBetween,
                  children: [
                    Expanded(
                      child: Text(
                        '🧠 Termal Hafıza (AI Öğrenme Geçmişi)',
                        style: TextStyle(
                          fontSize: 16.5,
                          fontWeight: FontWeight.bold,
                          color: ow.textPrimary,
                        ),
                      ),
                    ),
                    Container(
                      padding: const EdgeInsets.symmetric(
                        horizontal: 9,
                        vertical: 3,
                      ),
                      decoration: BoxDecoration(
                        color: ow.elevatedSurface,
                        borderRadius: BorderRadius.circular(10),
                        border: Border.all(color: ow.cardBorder),
                      ),
                      child: Text(
                        '${_scenarios.length} kayıt',
                        style: TextStyle(
                          fontSize: 11.5,
                          fontWeight: FontWeight.w600,
                          color: ow.textSecondary,
                        ),
                      ),
                    ),
                  ],
                ),
                const SizedBox(height: 4),
                Text(
                  'Geçmişte hangi sıcaklıkta ne giyip terlediğinizi veya üşüdüğünüzü ekleyin; önerileriniz bu deneyimlere göre kişiselleştirilsin.',
                  style: TextStyle(fontSize: 12, color: ow.textSecondary),
                ),
                const SizedBox(height: 12),
                Row(
                  children: [
                    Expanded(
                      child: TextField(
                        controller: _scenarioInputCtrl,
                        decoration: const InputDecoration(
                          labelText: 'Deneyiminizi Yazın',
                          hintText:
                              'Örn: 10 derecede yürürken kalın montla terledim',
                          prefixIcon: Icon(Icons.psychology_outlined),
                        ),
                      ),
                    ),
                    const SizedBox(width: 10),
                    FilledButton(
                      onPressed: _scenarioLoading
                          ? null
                          : () => _addScenarioText(_scenarioInputCtrl.text),
                      child: const Text('Ekle'),
                    ),
                  ],
                ),
                const SizedBox(height: 10),
                Wrap(
                  spacing: 8,
                  runSpacing: 6,
                  children: _quickScenarioChips
                      .map(
                        (sample) => ActionChip(
                          label: Text(
                            '+ $sample',
                            style: TextStyle(
                              fontSize: 11.5,
                              color: ow.textPrimary,
                            ),
                          ),
                          onPressed: _scenarioLoading
                              ? null
                              : () => _addScenarioText(sample),
                        ),
                      )
                      .toList(),
                ),
                const SizedBox(height: 12),
                SizedBox(
                  width: double.infinity,
                  child: OutlinedButton.icon(
                    onPressed: _openScenarioListScreen,
                    icon: Icon(
                      Icons.format_list_bulleted_rounded,
                      size: 19,
                      color: ow.effectiveAccent,
                    ),
                    label: Text(
                      'Senaryo Listesi (${_scenarios.length})',
                      style: TextStyle(
                        fontWeight: FontWeight.w600,
                        color: ow.textPrimary,
                      ),
                    ),
                  ),
                ),
                if (previewScenarios.isNotEmpty) ...[
                  const SizedBox(height: 8),
                  const Divider(),
                  ...previewScenarios.map((sc) {
                    final scId = sc['id'] as int;
                    final scText = (sc['scenario_text'] ?? '').toString();
                    final relTime =
                        formatRelativeScenarioTime(sc['created_at']);
                    return ListTile(
                      dense: true,
                      contentPadding: EdgeInsets.zero,
                      onTap: _openScenarioListScreen,
                      leading: Icon(
                        Icons.memory,
                        color: ow.effectiveAccent,
                        size: 19,
                      ),
                      title: Text(
                        scText,
                        maxLines: 1,
                        overflow: TextOverflow.ellipsis,
                        style: TextStyle(
                          fontSize: 13,
                          color: ow.textPrimary,
                        ),
                      ),
                      subtitle: relTime.isNotEmpty
                          ? Text(
                              relTime,
                              style: TextStyle(
                                fontSize: 11,
                                color: ow.textSecondary,
                              ),
                            )
                          : null,
                      trailing: IconButton(
                        tooltip: 'Senaryoyu Sil',
                        icon: Icon(
                          Icons.delete_outline,
                          color: ow.danger,
                          size: 20,
                        ),
                        onPressed: () => _removeScenarioItem(scId),
                      ),
                    );
                  }),
                ],
              ],
            ),
          ),
          const SizedBox(height: 16),

          // 3. TEKİL AKILLI YÖNETİM PANELİ: "RUTİNLERİM"
          MarbleCard(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(
                  '⏰ Rutinlerim',
                  style: TextStyle(
                    fontSize: 17,
                    fontWeight: FontWeight.bold,
                    color: ow.textPrimary,
                  ),
                ),
                const SizedBox(height: 4),
                Text(
                  'Sabah uyanma, işe gidiş veya yürüyüş rutinlerinizi ekleyin. Seçtiğiniz süre kadar önce 3-4 cümlelik kişisel kombin yorumunuz sesli bildirim olarak gelir.',
                  style: TextStyle(fontSize: 12, color: ow.textSecondary),
                ),
                const SizedBox(height: 14),
                Row(
                  children: [
                    Expanded(
                      flex: 3,
                      child: TextField(
                        controller: _customTitleCtrl,
                        decoration: const InputDecoration(
                          labelText: 'Rutin Adı',
                          hintText: 'Örn: İşe Gidiş',
                          prefixIcon: Icon(Icons.event_note),
                        ),
                      ),
                    ),
                    const SizedBox(width: 12),
                    Expanded(
                      flex: 2,
                      child: TextField(
                        controller: _customTimeCtrl,
                        readOnly: true,
                        onTap: _pickCustomRoutineTime,
                        decoration: const InputDecoration(
                          labelText: 'Saat',
                          prefixIcon: Icon(Icons.schedule),
                        ),
                      ),
                    ),
                  ],
                ),
                const SizedBox(height: 12),
                DropdownButtonFormField<int>(
                  value: _selectedLeadMinutes,
                  decoration: const InputDecoration(
                    labelText: 'Bildirim Ne Kadar Önce Gelsin?',
                    prefixIcon: Icon(Icons.notifications_active_outlined),
                  ),
                  items: _leadMinuteOptions
                      .map(
                        (mins) => DropdownMenuItem<int>(
                          value: mins,
                          child: Text('Rutinden $mins dakika önce'),
                        ),
                      )
                      .toList(),
                  onChanged: (val) {
                    if (val != null) {
                      setState(() => _selectedLeadMinutes = val);
                    }
                  },
                ),
                const SizedBox(height: 14),
                Text(
                  'Tekrarlanacak Günler',
                  style: TextStyle(fontSize: 12, color: ow.textSecondary),
                ),
                const SizedBox(height: 8),
                Center(
                  child: ToggleButtons(
                    isSelected: _selectedDays,
                    onPressed: (index) {
                      setState(() {
                        _selectedDays[index] = !_selectedDays[index];
                      });
                    },
                    borderRadius: BorderRadius.circular(12),
                    selectedColor: ow.onEffectiveAccent,
                    fillColor: ow.effectiveAccent,
                    color: ow.textPrimary,
                    borderColor: ow.veinLight,
                    selectedBorderColor: ow.effectiveAccent,
                    constraints: const BoxConstraints(
                      minWidth: 40,
                      minHeight: 38,
                    ),
                    children: List.generate(
                      _dayShortLabels.length,
                      (idx) => Tooltip(
                        message: _dayFullCodes[idx],
                        child: Text(
                          _dayShortLabels[idx],
                          style: const TextStyle(fontWeight: FontWeight.bold),
                        ),
                      ),
                    ),
                  ),
                ),
                const SizedBox(height: 14),
                SizedBox(
                  width: double.infinity,
                  child: FilledButton.icon(
                    onPressed: _loading ? null : _addCustomRoutine,
                    icon: const Icon(Icons.add_alarm),
                    label: const Text('Rutin Ekle'),
                  ),
                ),
                const SizedBox(height: 10),
                SizedBox(
                  width: double.infinity,
                  child: OutlinedButton.icon(
                    onPressed: _testInstantNotificationSound,
                    icon: Icon(
                      Icons.volume_up_outlined,
                      color: ow.effectiveAccent,
                    ),
                    label: const Text(
                      'Bildirimi Şimdi Test Et (Kişisel Yorum Özeti)',
                    ),
                  ),
                ),
                const SizedBox(height: 8),
                SizedBox(
                  width: double.infinity,
                  child: OutlinedButton.icon(
                    onPressed: () async {
                      await LocalNotificationService.instance
                          .showWeatherShiftAlert();
                      if (mounted) {
                        setState(
                          () => _statusMessage =
                              '⚡ Ani hava değişimi genel uyarı bildirimi anında gönderildi!',
                        );
                      }
                    },
                    icon: Icon(
                      Icons.thunderstorm_outlined,
                      color: ow.warning,
                    ),
                    label: const Text(
                      'Ani Hava Değişimi Uyarısını Şimdi Test Et',
                    ),
                  ),
                ),
                if (_statusMessage != null)
                  Padding(
                    padding: const EdgeInsets.only(top: 10),
                    child: Text(
                      _statusMessage!,
                      style: TextStyle(
                        color: ow.effectiveAccent,
                        fontSize: 12.5,
                        fontWeight: FontWeight.w600,
                      ),
                    ),
                  ),
                if (_customRoutines.isNotEmpty) ...[
                  const SizedBox(height: 14),
                  const Divider(),
                  ..._customRoutines.map((item) {
                    final isEnabled = (item['is_enabled'] ?? true) == true;
                    final leadMins = item['lead_minutes'] ?? 15;
                    return ListTile(
                      contentPadding: EdgeInsets.zero,
                      leading: Icon(
                        isEnabled
                            ? Icons.notifications_active
                            : Icons.notifications_off_outlined,
                        color: isEnabled
                            ? ow.effectiveAccent
                            : ow.textSecondary,
                      ),
                      title: Text(
                        '${item['routine_title']} • ${item['routine_time']}',
                        style: TextStyle(
                          color:
                              isEnabled ? ow.textPrimary : ow.textSecondary,
                          fontWeight: FontWeight.w600,
                        ),
                      ),
                      subtitle: Text(
                        '${item['days_of_week']}  •  $leadMins dk önce (${item['notify_time']})',
                        style: TextStyle(
                          fontSize: 12,
                          color: ow.textSecondary,
                        ),
                      ),
                      trailing: Row(
                        mainAxisSize: MainAxisSize.min,
                        children: [
                          Switch(
                            value: isEnabled,
                            onChanged: (val) => _toggleRoutineItem(item, val),
                          ),
                          IconButton(
                            tooltip: 'Rutini Sil',
                            icon: Icon(
                              Icons.delete_outline,
                              color: ow.danger,
                            ),
                            onPressed: () =>
                                _removeCustomRoutine(item['id'] as int),
                          ),
                        ],
                      ),
                    );
                  }),
                ],
              ],
            ),
          ),
        ],
      ),
    );
  }

  Widget _buildRightSideDrawer(OptiWearTheme ow) {
    final avatarB64 = widget.user['avatar_base64']?.toString();
    final fullName =
        (widget.user['full_name'] ?? 'OptiWear Kullanıcısı').toString();
    final email = (widget.user['email'] ?? '').toString();

    return Drawer(
      backgroundColor: ow.elevatedSurface,
      child: SafeArea(
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            Container(
              padding:
                  const EdgeInsets.symmetric(horizontal: 20, vertical: 24),
              decoration: BoxDecoration(
                color: ow.cardSurface,
                border: Border(
                  bottom: BorderSide(color: ow.cardBorder),
                ),
              ),
              child: Row(
                children: [
                  buildUserAvatarWidget(
                    context: context,
                    avatarBase64: avatarB64,
                    radius: 26,
                  ),
                  const SizedBox(width: 14),
                  Expanded(
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Text(
                          fullName,
                          style: TextStyle(
                            color: ow.textPrimary,
                            fontWeight: FontWeight.bold,
                            fontSize: 15.5,
                          ),
                          overflow: TextOverflow.ellipsis,
                        ),
                        const SizedBox(height: 2),
                        Text(
                          email,
                          style: TextStyle(
                            color: ow.textSecondary,
                            fontSize: 12,
                          ),
                          overflow: TextOverflow.ellipsis,
                        ),
                      ],
                    ),
                  ),
                ],
              ),
            ),
            const SizedBox(height: 8),
            ListTile(
              leading: Icon(Icons.person_outline, color: ow.textPrimary),
              title: Text(
                'Profilim',
                style: TextStyle(color: ow.textPrimary),
              ),
              onTap: _openProfileScreen,
            ),
            ListTile(
              leading: Icon(
                Icons.manage_accounts_outlined,
                color: ow.textPrimary,
              ),
              title: Text(
                'Hesap Ayarları',
                style: TextStyle(color: ow.textPrimary),
              ),
              onTap: _openAccountSettingsScreen,
            ),
            ListTile(
              leading: Icon(
                Icons.help_outline_rounded,
                color: ow.textPrimary,
              ),
              title: Text(
                'Yardım ve Yasal',
                style: TextStyle(color: ow.textPrimary),
              ),
              onTap: () {
                Navigator.of(context).pop();
                Navigator.of(context).push(
                  MaterialPageRoute(
                    builder: (_) => HelpAndLegalScreen(
                      authService: widget.authService,
                      onOpenAccountSettings: () {
                        Navigator.of(context).push(
                          MaterialPageRoute(
                            builder: (_) => AccountSettingsScreen(
                              authService: widget.authService,
                              onAccountClosed: () {
                                Navigator.of(context)
                                    .popUntil((route) => route.isFirst);
                                widget.onLogout();
                              },
                            ),
                          ),
                        );
                      },
                    ),
                  ),
                );
              },
            ),
            const Divider(height: 24),
            Padding(
              padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 4),
              child: Text(
                'Görünüm & Performans',
                style: TextStyle(
                  fontSize: 11.5,
                  fontWeight: FontWeight.w600,
                  color: ow.textSecondary,
                ),
              ),
            ),
            Padding(
              padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 6),
              child: SegmentedButton<ThemeMode>(
                showSelectedIcon: false,
                segments: const [
                  ButtonSegment(
                    value: ThemeMode.system,
                    label: Text('Sistem', style: TextStyle(fontSize: 11.5)),
                  ),
                  ButtonSegment(
                    value: ThemeMode.light,
                    label: Text('Carrara', style: TextStyle(fontSize: 11.5)),
                  ),
                  ButtonSegment(
                    value: ThemeMode.dark,
                    label: Text('Oniks', style: TextStyle(fontSize: 11.5)),
                  ),
                ],
                selected: {widget.themeMode},
                onSelectionChanged: (set) {
                  if (set.isNotEmpty) {
                    widget.onThemeModeChanged(set.first);
                  }
                },
              ),
            ),
            SwitchListTile(
              dense: true,
              title: Text(
                'Düşük Performans Modu',
                style: TextStyle(color: ow.textPrimary, fontSize: 13),
              ),
              subtitle: Text(
                'Arka plan parçacık sayısını azaltır',
                style: TextStyle(color: ow.textSecondary, fontSize: 11.5),
              ),
              value: widget.lowPerformanceMode,
              onChanged: widget.onLowPerformanceChanged,
            ),
            const Divider(height: 24),
            ListTile(
              leading: Icon(Icons.logout, color: ow.danger),
              title: Text(
                'Çıkış Yap',
                style: TextStyle(color: ow.danger, fontWeight: FontWeight.w600),
              ),
              onTap: () async {
                Navigator.of(context).pop();
                await widget.authService.logout();
                widget.onLogout();
              },
            ),
          ],
        ),
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    final ow = OptiWearTheme.of(context);
    final pages = [
      _buildRoutinesAndOutfitTab(ow),
      _buildTravelPackingTab(ow),
      _buildQuickWeatherTab(ow),
    ];
    final avatarB64 = widget.user['avatar_base64']?.toString();

    return Scaffold(
      key: _scaffoldKey,
      endDrawer: _buildRightSideDrawer(ow),
      appBar: AppBar(
        automaticallyImplyLeading: false,
        title: Row(
          children: [
            Container(
              padding: const EdgeInsets.all(3.5),
              decoration: BoxDecoration(
                color: ow.cardSurface,
                borderRadius: BorderRadius.circular(9),
                border: Border.all(color: ow.cardBorder),
              ),
              child: Image.asset(
                'assets/images/logo.png',
                height: 24,
                width: 24,
                fit: BoxFit.contain,
              ),
            ),
            const SizedBox(width: 10),
            Text(
              'OptiWear',
              style: TextStyle(
                color: ow.textPrimary,
                fontWeight: FontWeight.bold,
                letterSpacing: 0.3,
              ),
            ),
          ],
        ),
        actions: [
          Padding(
            padding: const EdgeInsets.only(right: 14),
            child: InkWell(
              customBorder: const CircleBorder(),
              onTap: () => _scaffoldKey.currentState?.openEndDrawer(),
              child: buildUserAvatarWidget(
                context: context,
                avatarBase64: avatarB64,
                radius: 18,
              ),
            ),
          ),
        ],
      ),
      body: WeatherAnimatedBackground(
        lockedWeatherStatus: _lockedWeatherStatus,
        isNight: _lockedWeatherStatus != null ? _lockedIsNight : false,
        lowPerformanceMode: widget.lowPerformanceMode,
        onActiveCategoryChanged: (cat) {
          if (_lockedWeatherStatus == null) {
            widget.onWeatherStatusChanged(cat.label, isNight: false);
          }
        },
        child: pages[_selectedTabIndex],
      ),
      bottomNavigationBar: NavigationBar(
        selectedIndex: _selectedTabIndex,
        onDestinationSelected: (idx) =>
            setState(() => _selectedTabIndex = idx),
        destinations: const [
          NavigationDestination(
            icon: Icon(Icons.checkroom),
            label: 'Kombin & Rutin',
          ),
          NavigationDestination(
            icon: Icon(Icons.luggage_outlined),
            label: 'Seyahat Valizi',
          ),
          NavigationDestination(
            icon: Icon(Icons.cloud_outlined),
            label: 'Hava Durumu',
          ),
        ],
      ),
    );
  }
}

/// 1. YAN MENÜ EKRANI: PROFİLİM (Fotoğraf Seçimi, Ad Soyad, E-posta, Varsayılan Uluslararası Konum, Fiziksel Profil & Terleme, Eğitimi Tekrar Göster)
class ProfileScreen extends StatefulWidget {
  final Map<String, dynamic> user;
  final AuthService authService;
  final RoutineService routineService;
  final SecureStorageService storage;
  final double initialHeight;
  final double initialWeight;
  final String initialSweating;
  final String wakeUpTime;
  final VoidCallback? onAccountClosed;

  const ProfileScreen({
    super.key,
    required this.user,
    required this.authService,
    required this.routineService,
    required this.storage,
    this.initialHeight = 175.0,
    this.initialWeight = 75.0,
    this.initialSweating = 'Hayır',
    this.wakeUpTime = '07:30',
    this.onAccountClosed,
  });

  @override
  State<ProfileScreen> createState() => _ProfileScreenState();
}

class _ProfileScreenState extends State<ProfileScreen> {
  late final TextEditingController _nameCtrl;
  late final TextEditingController _emailCtrl;
  late final TextEditingController _profileHeightCtrl;
  late final TextEditingController _profileWeightCtrl;
  late String _profileSweating;
  String? _avatarBase64;
  late GlobalLocationSelection _defaultLocation;
  bool _saving = false;
  String? _feedback;

  String get _userIdentifier {
    final id = (widget.user['id'] ?? '').toString().trim();
    if (id.isNotEmpty) return id;
    return (widget.user['email'] ?? 'default').toString().trim();
  }

  Future<void> _reopenOnboarding() async {
    await Navigator.of(context).push(
      MaterialPageRoute(
        builder: (ctx) => OnboardingScreen(
          onFinished: () async {
            await widget.storage.setOnboardingCompleted(
              _userIdentifier,
              completed: true,
            );
            if (ctx.mounted) {
              Navigator.of(ctx).pop();
            }
          },
        ),
      ),
    );
  }

  @override
  void initState() {
    super.initState();
    _nameCtrl = TextEditingController(
      text: (widget.user['full_name'] ?? '').toString(),
    );
    _emailCtrl = TextEditingController(
      text: (widget.user['email'] ?? '').toString(),
    );
    _profileHeightCtrl = TextEditingController(
      text: widget.initialHeight.toString(),
    );
    _profileWeightCtrl = TextEditingController(
      text: widget.initialWeight.toString(),
    );
    _profileSweating = widget.initialSweating == 'Evet' ? 'Evet' : 'Hayır';
    _avatarBase64 = widget.user['avatar_base64']?.toString();

    final name =
        (widget.user['default_location_name'] ?? 'İstanbul').toString();
    final admin1 = (widget.user['default_admin1'] ?? '').toString();
    final country = (widget.user['default_country'] ?? 'Türkiye').toString();
    final lat = (widget.user['default_lat'] as num?)?.toDouble() ?? 41.0082;
    final lon = (widget.user['default_lon'] as num?)?.toDouble() ?? 28.9784;
    final parts = [
      name,
      if (admin1.isNotEmpty && admin1 != name) admin1,
      if (country.isNotEmpty) country,
    ];

    _defaultLocation = GlobalLocationSelection(
      name: name,
      admin1: admin1,
      country: country,
      latitude: lat,
      longitude: lon,
      displayName: parts.join(', '),
    );
  }

  @override
  void dispose() {
    _nameCtrl.dispose();
    _emailCtrl.dispose();
    _profileHeightCtrl.dispose();
    _profileWeightCtrl.dispose();
    super.dispose();
  }

  Future<void> _pickImageFromGallery() async {
    try {
      final picker = ImagePicker();
      final picked = await picker.pickImage(
        source: ImageSource.gallery,
        maxWidth: 360,
        maxHeight: 360,
        imageQuality: 75,
      );
      if (picked != null) {
        final bytes = await picked.readAsBytes();
        setState(() {
          _avatarBase64 = base64Encode(bytes);
        });
      }
    } catch (_) {}
  }

  Future<void> _saveProfile() async {
    setState(() {
      _saving = true;
      _feedback = null;
    });
    final boyVal =
        double.tryParse(_profileHeightCtrl.text) ?? widget.initialHeight;
    final kiloVal =
        double.tryParse(_profileWeightCtrl.text) ?? widget.initialWeight;

    try {
      await widget.storage.saveLocalPhysicalPreferences(
        boy: boyVal,
        kilo: kiloVal,
        terlemeEgilimi: _profileSweating,
      );
    } catch (_) {}

    try {
      await widget.routineService.updateRoutine(
        wakeUpTime: widget.wakeUpTime,
        sehir: _defaultLocation.sehir,
        ilce: _defaultLocation.ilce,
        lat: _defaultLocation.latitude,
        lon: _defaultLocation.longitude,
        boy: boyVal,
        kilo: kiloVal,
        terlemeEgilimi: _profileSweating,
        notificationEnabled: true,
      );
    } catch (_) {}

    try {
      final updated = await widget.authService.updateMyProfile(
        fullName: _nameCtrl.text.trim(),
        email: _emailCtrl.text.trim(),
        avatarBase64: _avatarBase64 ?? '',
        defaultLocationName: _defaultLocation.name,
        defaultAdmin1: _defaultLocation.admin1,
        defaultCountry: _defaultLocation.country,
        defaultLat: _defaultLocation.latitude,
        defaultLon: _defaultLocation.longitude,
      );
      if (mounted) {
        Navigator.of(context).pop(updated);
      }
    } catch (_) {
      if (mounted) {
        setState(() => _feedback = 'Profil güncellenirken bir hata oluştu.');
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
        title: const Text('Profilim'),
      ),
      body: Stack(
        fit: StackFit.expand,
        children: [
          const Positioned.fill(child: MarbleSurfaceBackground()),
          SingleChildScrollView(
            padding: const EdgeInsets.all(20),
            child: MarbleCard(
              padding: const EdgeInsets.all(20),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.stretch,
                children: [
                  Center(
                    child: Stack(
                      alignment: Alignment.bottomRight,
                      children: [
                        buildUserAvatarWidget(
                          context: context,
                          avatarBase64: _avatarBase64,
                          radius: 44,
                        ),
                        IconButton.filled(
                          tooltip: 'Galeriden Fotoğraf Seç',
                          onPressed: _pickImageFromGallery,
                          icon: const Icon(Icons.photo_camera, size: 18),
                        ),
                      ],
                    ),
                  ),
                  if (_avatarBase64 != null && _avatarBase64!.isNotEmpty)
                    TextButton(
                      onPressed: () => setState(() => _avatarBase64 = ''),
                      child: const Text('Fotoğrafı Kaldır'),
                    ),
                  const SizedBox(height: 16),
                  TextField(
                    controller: _nameCtrl,
                    decoration: const InputDecoration(
                      labelText: 'Ad Soyad',
                      prefixIcon: Icon(Icons.person_outline),
                    ),
                  ),
                  const SizedBox(height: 12),
                  TextField(
                    controller: _emailCtrl,
                    keyboardType: TextInputType.emailAddress,
                    decoration: const InputDecoration(
                      labelText: 'E-posta Adresi',
                      prefixIcon: Icon(Icons.email_outlined),
                    ),
                  ),
                  const SizedBox(height: 14),
                  GlobalLocationAutocomplete(
                    routineService: widget.routineService,
                    initialLocation: _defaultLocation,
                    labelText: 'İlçe veya Şehir Ara (Örn: Tekkeköy, Samsun)',
                    onLocationSelected: (loc) =>
                        setState(() => _defaultLocation = loc),
                  ),
                  const SizedBox(height: 8),
                  Text(
                    'Burada kaydettiğiniz varsayılan konum, ana ekrandaki Kombin Önerisi konum alanına otomatik olarak yansır.',
                    style: TextStyle(fontSize: 11.5, color: ow.textSecondary),
                  ),
                  const SizedBox(height: 16),
                  Row(
                    children: [
                      Expanded(
                        child: TextField(
                          controller: _profileHeightCtrl,
                          keyboardType: TextInputType.number,
                          decoration:
                              const InputDecoration(labelText: 'Boy (cm)'),
                        ),
                      ),
                      const SizedBox(width: 12),
                      Expanded(
                        child: TextField(
                          controller: _profileWeightCtrl,
                          keyboardType: TextInputType.number,
                          decoration:
                              const InputDecoration(labelText: 'Kilo (kg)'),
                        ),
                      ),
                    ],
                  ),
                  const SizedBox(height: 12),
                  Container(
                    padding: const EdgeInsets.symmetric(
                      horizontal: 14,
                      vertical: 11,
                    ),
                    decoration: BoxDecoration(
                      color: ow.elevatedSurface
                          .withOpacity(ow.isDark ? 0.65 : 0.72),
                      borderRadius: BorderRadius.circular(13),
                      border: Border.all(color: ow.veinLight),
                    ),
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Row(
                          children: [
                            Expanded(
                              child: Text(
                                'Soğukta hareket edince çabuk terler misin?',
                                style: TextStyle(
                                  fontSize: 13.5,
                                  fontWeight: FontWeight.w600,
                                  color: ow.textPrimary,
                                ),
                              ),
                            ),
                            Switch(
                              value: _profileSweating == 'Evet',
                              onChanged: (val) {
                                setState(() {
                                  _profileSweating = val ? 'Evet' : 'Hayır';
                                });
                              },
                            ),
                          ],
                        ),
                        Text(
                          'Kalın giyindiğinde yürürken veya hareket ederken çabuk terliyorsan açık bırak. Önerileri buna göre ayarlarız.',
                          style: TextStyle(
                            fontSize: 11.5,
                            height: 1.35,
                            color: ow.textSecondary,
                          ),
                        ),
                      ],
                    ),
                  ),
                  if (_feedback != null)
                    Padding(
                      padding: const EdgeInsets.only(top: 12),
                      child: Text(
                        _feedback!,
                        style: TextStyle(color: ow.danger),
                      ),
                    ),
                  const SizedBox(height: 20),
                  FilledButton.icon(
                    onPressed: _saving ? null : _saveProfile,
                    icon: const Icon(Icons.save_outlined),
                    label: Text(
                      _saving
                          ? 'Kaydediliyor...'
                          : 'Profili ve Varsayılan Konumu Kaydet',
                    ),
                  ),
                  const SizedBox(height: 16),
                  const Divider(),
                  Semantics(
                    button: true,
                    label: 'Yardım ve Yasal ekranını aç',
                    child: ListTile(
                      contentPadding: EdgeInsets.zero,
                      leading: Icon(
                        Icons.policy_outlined,
                        color: ow.effectiveAccent,
                      ),
                      title: Text(
                        'Yardım ve Yasal',
                        style: TextStyle(
                          color: ow.textPrimary,
                          fontWeight: FontWeight.w600,
                        ),
                      ),
                      subtitle: Text(
                        'SSS, Bize Ulaşın, Gizlilik Politikası, KVKK Aydınlatma Metni, Kullanım Koşulları, Açık Rıza Tercihlerim, Hakkında ve Hesabımı Sil.',
                        style: TextStyle(
                          fontSize: 12,
                          color: ow.textSecondary,
                        ),
                      ),
                      trailing: Icon(
                        Icons.chevron_right_rounded,
                        color: ow.textSecondary,
                      ),
                      onTap: () {
                        Navigator.of(context).push(
                          MaterialPageRoute(
                            builder: (_) => HelpAndLegalScreen(
                              authService: widget.authService,
                              onOpenAccountSettings: () {
                                Navigator.of(context).push(
                                  MaterialPageRoute(
                                    builder: (_) => AccountSettingsScreen(
                                      authService: widget.authService,
                                      onAccountClosed: () {
                                        if (widget.onAccountClosed != null) {
                                          widget.onAccountClosed!();
                                        } else {
                                          Navigator.of(context).popUntil(
                                            (route) => route.isFirst,
                                          );
                                        }
                                      },
                                    ),
                                  ),
                                );
                              },
                            ),
                          ),
                        );
                      },
                    ),
                  ),
                  const Divider(),
                  Semantics(
                    button: true,
                    label: 'Uygulama tanıtım eğitimini tekrar göster',
                    child: ListTile(
                      contentPadding: EdgeInsets.zero,
                      leading: Icon(
                        Icons.menu_book_rounded,
                        color: ow.effectiveAccent,
                      ),
                      title: Text(
                        'Eğitimi Tekrar Göster',
                        style: TextStyle(
                          color: ow.textPrimary,
                          fontWeight: FontWeight.w600,
                        ),
                      ),
                      subtitle: Text(
                        'Uygulama bölümlerinin nasıl çalıştığını anlatan tanıtım kartlarını yeniden açar.',
                        style: TextStyle(
                          fontSize: 12,
                          color: ow.textSecondary,
                        ),
                      ),
                      trailing: Icon(
                        Icons.chevron_right_rounded,
                        color: ow.textSecondary,
                      ),
                      onTap: _reopenOnboarding,
                    ),
                  ),
                ],
              ),
            ),
          ),
        ],
      ),
    );
  }
}

/// 2. YAN MENÜ EKRANI: HESAP AYARLARI (Hesabı Dondur & Hesabı Kalıcı Sil - KVKK)
class AccountSettingsScreen extends StatefulWidget {
  final AuthService authService;
  final VoidCallback onAccountClosed;

  const AccountSettingsScreen({
    super.key,
    required this.authService,
    required this.onAccountClosed,
  });

  @override
  State<AccountSettingsScreen> createState() => _AccountSettingsScreenState();
}

class _AccountSettingsScreenState extends State<AccountSettingsScreen> {
  Future<void> _confirmAction({required bool permanentDelete}) async {
    final passCtrl = TextEditingController();
    final ow = OptiWearTheme.of(context);

    final confirmed = await showDialog<bool>(
      context: context,
      builder: (ctx) => AlertDialog(
        title: Text(
          permanentDelete ? 'Hesabı Kalıcı Sil (KVKK)' : 'Hesabı Dondur',
        ),
        content: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            Text(
              permanentDelete
                  ? 'Tüm kişisel verileriniz ve hesabınız veritabanından kalıcı olarak silinecektir.'
                  : 'Hesabınız pasife alınacak (is_active=false) ve açık oturumlarınız kapatılacaktır.',
            ),
            const SizedBox(height: 12),
            TextField(
              controller: passCtrl,
              obscureText: true,
              decoration: const InputDecoration(labelText: 'Mevcut Şifreniz'),
            ),
          ],
        ),
        actions: [
          TextButton(
            onPressed: () => Navigator.pop(ctx, false),
            child: const Text('Vazgeç'),
          ),
          FilledButton(
            style: FilledButton.styleFrom(
              backgroundColor: permanentDelete ? ow.danger : ow.warning,
              foregroundColor: const Color(0xFFFAFAF8),
            ),
            onPressed: () => Navigator.pop(ctx, true),
            child: Text(permanentDelete ? 'Kalıcı Olarak Sil' : 'Dondur'),
          ),
        ],
      ),
    );

    if (confirmed == true && passCtrl.text.isNotEmpty) {
      try {
        if (permanentDelete) {
          await widget.authService.deleteAccount(password: passCtrl.text);
        } else {
          await widget.authService.freezeAccount(password: passCtrl.text);
        }
        widget.onAccountClosed();
      } catch (_) {
        if (mounted) {
          ScaffoldMessenger.of(context).showSnackBar(
            const SnackBar(
              content: Text('Şifre doğrulanamadı veya işlem başarısız.'),
            ),
          );
        }
      }
    }
    passCtrl.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final ow = OptiWearTheme.of(context);

    return Scaffold(
      appBar: AppBar(
        title: const Text('Hesap Ayarları'),
      ),
      body: Stack(
        fit: StackFit.expand,
        children: [
          const Positioned.fill(child: MarbleSurfaceBackground()),
          Padding(
            padding: const EdgeInsets.all(20),
            child: MarbleCard(
              padding: const EdgeInsets.all(20),
              child: Column(
                mainAxisSize: MainAxisSize.min,
                crossAxisAlignment: CrossAxisAlignment.stretch,
                children: [
                  Text(
                    'Hesap Güvenliği ve Veri Yönetimi',
                    style: TextStyle(
                      fontSize: 16,
                      fontWeight: FontWeight.bold,
                      color: ow.textPrimary,
                    ),
                  ),
                  const SizedBox(height: 8),
                  Text(
                    'Hesabınızı geçici olarak dondurabilir veya KVKK kapsamında tüm verilerinizle birlikte kalıcı olarak silebilirsiniz.',
                    style: TextStyle(fontSize: 12.5, color: ow.textSecondary),
                  ),
                  const SizedBox(height: 20),
                  OutlinedButton.icon(
                    icon: Icon(
                      Icons.pause_circle_outline,
                      color: ow.warning,
                    ),
                    label: const Text('Hesabı Dondur (Geçici Pasife Al)'),
                    onPressed: () => _confirmAction(permanentDelete: false),
                  ),
                  const SizedBox(height: 12),
                  OutlinedButton.icon(
                    icon: Icon(Icons.delete_forever, color: ow.danger),
                    label: const Text('Hesabı Kalıcı Sil (KVKK)'),
                    onPressed: () => _confirmAction(permanentDelete: true),
                  ),
                ],
              ),
            ),
          ),
        ],
      ),
    );
  }
}
