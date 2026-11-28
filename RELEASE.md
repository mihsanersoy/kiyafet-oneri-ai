# OptiWear Android Release Rehberi

Bu belge, OptiWear Android uygulamasının GitHub Actions üzerinden imzalı Release APK ve AAB (Android App Bundle) olarak derlenmesi ve yayınlanması için gereken adımları içerir.

## 1. Gerekli GitHub Secrets Listesi

Derleme iş akışının (`.github/workflows/build-safe-apk.yml`) çalışabilmesi için GitHub deposunda **Settings → Secrets and variables → Actions → New repository secret** bölümüne aşağıdaki 4 secret tanımlanmalıdır:

| Secret Adı | Açıklama |
| :--- | :--- |
| `KEYSTORE_BASE64` | Release/Upload keystore (`.jks`) dosyasının tek satır Base64 kodlanmış hali |
| `KEYSTORE_PASSWORD` | Keystore dosyasının (`storePassword`) parolası |
| `KEY_ALIAS` | Keystore içindeki imzalama anahtarının (`keyAlias`) takma adı |
| `KEY_PASSWORD` | İmzalama anahtarının (`keyPassword`) parolası |

> **Güvenlik Notu:** Keystore dosyaları (`*.jks`, `*.keystore`) ve `key.properties` dosyası `.gitignore` ile engellenmiştir; asla git deposuna eklenmemelidir.

## 2. Yeni Sürüm Çıkma Adımları

1. **Sürüm Numarasını Güncelleyin:**
   `mobile/pubspec.yaml` dosyasındaki `version:` alanını yeni sürümle güncelleyin (ör. `version: 1.5.0+7`).
   - `+` işaretinden önceki kısım (`1.5.0`) `versionName` olarak kullanılır ve çıktı dosyalarına (`OptiWear-1.5.0.apk`, `OptiWear-1.5.0.aab`) adını verir.
   - `versionCode` değeri GitHub Actions tarafından her çalışmada otomatik olarak artırılır (`github.run_number + 10`, en az `5`).

2. **Değişiklikleri `main` Dalına Gönderin:**
   Sürüm güncellemesini commit edip `main` dalına pushlayın. Her `main` push işleminde imzalı `OptiWear-<sürüm>.apk` ve `OptiWear-<sürüm>.aab` dosyaları derlenir, `apksigner` ile imzası doğrulanır ve **Actions → Artifacts** altında 30 gün süreyle saklanır.

3. **GitHub Release Oluşturmak İçin Tag Atın:**
   `mobile/pubspec.yaml` içindeki sürümle eşleşen bir `v*` etiketi (ör. `v1.5.0`) oluşturup uzak depoya gönderin:
   ```bash
   git tag v1.5.0
   git push origin v1.5.0
   ```
   Etiket pushlandığında iş akışı otomatik olarak bir **GitHub Release** oluşturur, sürüm notlarını derler ve hem `OptiWear-<sürüm>.apk` hem de `OptiWear-<sürüm>.aab` dosyalarını yayına ekler.
