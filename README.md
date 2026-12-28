# Altyazı İndirici

Video bağlantısından altyazı indiren program: Windows, macOS, Linux ve Android. Altyazılar açık kaynak
[yt-dlp](https://github.com/yt-dlp/yt-dlp) ile doğrudan kaynak siteden alınır; arada
başka bir sunucu kullanılmaz.

*An app for Windows, macOS, Linux and Android that downloads subtitles from a video link with yt-dlp. The interface
is available in Turkish, Kurdish (Kurmancî) and English and includes a built-in user guide.*

## Kurulum

| Sistem | Dosya | Not |
| --- | --- | --- |
| Windows 10/11 (64 bit) | `AltyaziIndirici_<sürüm>_windows.exe` | WebView2 Runtime gerekir; Windows 11'de hazır gelir, yoksa kurulum sırasında indirilir |
| macOS 10.15 ve sonrası (Apple Silicon ve Intel) | `AltyaziIndirici_<sürüm>_macos.dmg` | Tek dosya iki işlemcide de çalışır (universal). `.dmg`'yi açıp uygulamayı Uygulamalar klasörüne sürükleyin; ilk açılış için aşağıdaki nota bakın |
| Linux (64 bit) | `AltyaziIndirici_<sürüm>_linux.deb` (Debian, Ubuntu, Mint) veya `AltyaziIndirici_<sürüm>_linux.AppImage` (diğer dağıtımlar) | Ubuntu 22.04 ve sonrası, Debian 12 ve sonrası, Mint 21 ve sonrası. `.deb`: `sudo apt install ./dosya.deb`. AppImage: dosyayı çalıştırılabilir yapıp açın |
| Android 7 ve üstü | `AltyaziIndirici_<sürüm>_android.apk` | Telefonda "bilinmeyen kaynaklardan yükleme"ye izin vermek gerekir; Android 10 ve öncesinde depolama izni istenir |

Dosyalar imzalı değildir. Windows SmartScreen uyarı gösterirse "Ek bilgi" ve ardından "Yine de
çalıştır" seçilir. macOS uygulaması Apple geliştirici kimliğiyle imzalanmadığı için ilk açılışta
"doğrulanamadı" uyarısı çıkar: uyarıyı kapatıp **Sistem Ayarları › Gizlilik ve Güvenlik**'te
"AltyaziIndirici" için **Yine de Aç**'ı seçin (macOS 14 ve öncesinde uygulamaya sağ tıklayıp **Aç**
da yeterlidir). "Hasarlı" uyarısı çıkarsa Terminal'de
`xattr -dr com.apple.quarantine /Applications/AltyaziIndirici.app` komutunu bir kez çalıştırın.
Dosyayı güvendiğiniz bir yerden aldığınızdan emin olun ya da programı aşağıdaki adımlarla kaynaktan
kendiniz derleyin.

YouTube için bilgisayarda [Deno](https://deno.com) veya Node.js kurulu olması önerilir; yt-dlp
bazı videolarda bunlardan birine gerek duyar. Android'de bu olanak yoktur, bu yüzden orada bazı
YouTube videolarının altyazısı alınamayabilir.

## Kullanım

Bağlantıyı yapıştırıp **Getir**'e basın ve istediğiniz dilin satırındaki **İndir** düğmesine
tıklayın. Dosyalar varsayılan olarak İndirilenler klasörünün içindeki `AltyaziIndirici` klasörüne
kaydedilir; masaüstünde klasör **Ayarlar**'dan değiştirilebilir. Android'de başka bir uygulamadan
(örneğin YouTube) **Paylaş** ile bağlantı doğrudan programa gönderilebilir. Ayrıntılı anlatım
program içindeki **Kılavuz** sayfasındadır.

## Özellikler

- SRT, VTT, TXT, zaman damgalı TXT ve özgün (RAW) biçimde indirme
- Gerçek altyazılar, otomatik altyazılar ve kaynak sitenin sunduğu otomatik çeviriler
- İki dili tek dosyada birleştiren çift dilli altyazı
- Oynatma listesi ve kanal indirme (en fazla 500 video): dil menüden seçilir, isteğe bağlı ikinci
  dille her video çift dilli indirilir; listeden açılan bir video bağlantısında listenin tamamı
  tek düğmeyle açılır
- YouTube bir makine çevirisini engellerse özgün altyazı Google Çeviri ile çevrilir
- Altyazısı olmayan videolar için sesten altyazı oluşturma (isteğe bağlı): konuşma bilgisayarda
  [faster-whisper](https://github.com/SYSTRAN/faster-whisper), Android'de
  [whisper.cpp](https://github.com/ggml-org/whisper.cpp) ile cihazın kendisinde yazıya dökülür
- Türkçe, Kürtçe (Kurmancî) ve İngilizce arayüz; program içinde adım adım kullanım kılavuzu
- Beş açık ve dört koyu renk teması
- Aranabilir dil listesi; dil adları Türkçe ve İngilizce arayüzde o dilde görünür,
  Kürtçe arayüzde kaynağın verdiği İngilizce adlarla gösterilir
- İndirilenler ekranı: listeden kaldırma (geri alınabilir), çöp kutusuna taşıyarak silme
  (Android'de çöp kutusu olmadığı için dosya kalıcı olarak silinir).
  Yalnızca altyazı dosyaları listelenir; `.txt` dosyaları ancak program yazdıysa görünür,
  video gibi diğer dosyalar hiç listelenmez ve silinmez
- İndirme başarısız olursa dil listesini tazeleyip kendiliğinden bir kez daha deneme,
  yine olmazsa satırda "Yenile ve yeniden dene" düğmesi
- Tüm hata mesajları seçili arayüz dilinde
- Var olan dosyaların üzerine yazmama
- Altyazı motoru (yt-dlp) internete bağlıyken kendiliğinden güncellenir
- Programın yeni sürümü çıkınca uygulama içinde bildirim

## Sesten altyazı oluşturma

Videoda altyazı yoksa **Sesten altyazı oluştur** bölümü konuşmayı yazıya döker. Gereken dosyalar
kurulum dosyasında yoktur; ilk kullanımda indirilir, SHA-256 özetleriyle doğrulanır ve ayar
klasöründeki `speech` klasöründe saklanır. **Ayarlar**'dan silinebilir.

| | Bileşenler | Hızlı | Dengeli | En doğru |
|---|---|---|---|---|
| Bilgisayar | yaklaşık 70-95 MB | 148 MB | 486 MB | 1,6 GB |
| Android | uygulamanın içinde | 60 MB | 190 MB | yok |

- Windows, Linux (x86_64) ve macOS'ta çalışır; Apple Silicon'da macOS 14, Intel Mac'te macOS 11 gerekir.
- Android'de iş, ekran kapansa ya da başka uygulamaya geçilse de sürer; bu sırada bir bildirim görünür.
  Hız telefona bağlıdır. "Hızlı" modelde, özellikle Türkçede, hatalar belirgin biçimde çoktur.
- Canlı yayınlar ve 4 saatten uzun videolar desteklenmez. Kürtçe konuşma Whisper'ın tanıdığı diller
  arasında değildir. Müzikte ve gürültülü seste hatalar çoğalır.
- Bileşenlerin sürümleri `tools/make_speech_files.py` içinde sabittir; betik `src/altyazi/speech_files.py`
  dosyasını üretir.

## Altyazı motorunun güncellenmesi

Kaynak siteler sık değiştiği için program, altyazıları alan yt-dlp'yi kendisi günceller:

- Açılıştan birkaç saniye sonra, günde en fazla bir kez PyPI'de daha yeni bir yt-dlp
  olup olmadığına bakılır. **Ayarlar > Şimdi denetle** ile hemen de denetlenebilir.
- Yeni sürüm (ve YouTube için gerektirdiği yt-dlp-ejs sürümü) indirilir, PyPI'nin verdiği
  SHA-256 özetiyle doğrulanır ve ayar klasöründeki `yt-dlp` klasörüne açılır. Program yeniden
  açılınca kullanılır.
- İndirilen sürüm açılışta yüklenemezse program kendiliğinden gömülü sürüme döner ve o sürümü bir
  daha indirmez. Programın yeni bir sürümü daha yeni bir yt-dlp ile gelirse indirilen eski sürüm
  silinir.
- Programın kendisi kendiliğinden kurulmaz. Bunun yerine açılıştan birkaç saniye sonra, günde en
  fazla bir kez GitHub'daki son sürüme bakılır; yeni sürüm varsa üstte bir bildirim çıkar.
  **İndir** Windows'ta kurulum dosyasını, macOS'ta `.dmg`'yi, Android'de APK'yı indirir, Linux'ta sürüm sayfasını açar.
  Yeni sürüm eskisinin üzerine kurulur, ayarlar korunur. Bildirim **Ayarlar > Yeni sürümleri
  bildir** ile kapatılabilir. (1.0.0 sürümünde bu bildirim yoktur.)

## Gizlilik

- Program kullanım verisi toplamaz, hesap istemez ve hiçbir yere bilgi göndermez.
- İnternete yalnızca şu yerlere bağlanır:
  - yapıştırdığınız bağlantının kaynak sitesi: video bilgisi, küçük resim ve altyazı oradan
    alınır. Kaynak site bu istekleri kendi kurallarına göre görür;
  - altyazı motorunun güncellemesi açıksa (varsayılan) günde en fazla bir kez PyPI
    (`pypi.org`, `files.pythonhosted.org`): yalnızca yt-dlp'nin son sürüm bilgisi istenir ve
    yeni sürüm varsa paket indirilir. İstekte program adı ve sürümünden başka bilgi yoktur.
    **Ayarlar**'dan kapatılabilir;
  - yeni sürüm bildirimi açıksa (varsayılan) günde en fazla bir kez GitHub (`api.github.com`):
    yalnızca programın son sürüm bilgisi istenir. **Ayarlar**'dan kapatılabilir;
  - yalnızca sesten altyazı oluşturma kullanıldığında PyPI (`files.pythonhosted.org`) ve Hugging Face
    (`huggingface.co` ve indirme sunucuları): bilgisayarda bileşenler ve model, Android'de yalnızca
    model indirilir. Ses hiçbir yere gönderilmez;
  - yalnızca YouTube bir makine çevirisini engellediğinde Google Çeviri
    (`translate.googleapis.com`, `clients5.google.com`): çevrilecek altyazı metni gönderilir.
- Arayüz ile motor aynı bilgisayarda, yalnızca `127.0.0.1` üzerinden ve her açılışta yeniden
  üretilen bir anahtarla konuşur; ağdaki başka cihazlar erişemez.
- Ayarlar ve indirilenler listesi yalnızca kendi cihazınızda tutulur: Windows'ta
  `%APPDATA%\AltyaziIndirici`, macOS'ta `~/Library/Application Support/AltyaziIndirici`, Linux'ta `~/.config/AltyaziIndirici`, Android'de uygulamanın kendi
  alanı. Masaüstünde programı kaldırdıktan sonra bu klasörü silebilirsiniz.
- Android uygulaması internet izni ister; Android 11 ve üstünde dosyaları izin istemeden İndirilenler
  klasörüne yazar ve başka dosyalarınıza erişemez.

## Sınırlar

- DRM ile korunan, ücretli veya oturum gerektiren içerikler indirilemez.
- YouTube bazı ağları (çoğunlukla VPN) bot denetimiyle engeller. Program bu durumda altyazıları gömülü
  oynatıcı üzerinden ister; o da olmazsa nedeni bildirir. Böyle bir ağda sesten altyazı oluşturulamaz.
- Kaynak siteler istekleri sınırlayabilir. YouTube makine çevirilerini (Çeviriler sekmesi)
  çoğu zaman ilk istekte bile HTTP 429 ile geri çevirir; bu sık istekten değil YouTube'un
  çeviriye koyduğu kısıtlamadan kaynaklanır ve beklemek genellikle işe yaramaz. Program bu durumda
  çevirinin yapıldığı özgün altyazıyı indirip Google Çeviri ile çevirir: satırlar önce cümlelere
  birleştirilir, çevrilir ve özgün zamanlamaya geri dağıtılır (yöntem MIT lisanslı
  [yt-dual-subs](https://github.com/Gythiro/yt-dual-subs) eklentisinden uyarlanmıştır). Bu sırada
  altyazı metni Google'a gönderilir. Google da yanıt vermezse program bunu bildirir ve özgün dili
  indirmeyi önerir. Diğer altyazılarda 429 alınırsa
  birkaç dakika sonra yeniden denemek veya başka dil seçmek gerekir.
- Siteler değiştikçe yt-dlp'nin güncellenmesi gerekir. Program bunu kendisi yapar (aşağıya
  bakın); kapatıldıysa ya da internet yoksa pakete gömülü sürüm kullanılır. Gömülü sürümü
  yükseltmek için `requirements.txt` içindeki sürümü değiştirip programı yeniden derleyin.
- İndirdiğiniz altyazıların kullanımından ve kaynak sitenin kurallarına uymaktan
  kullanıcı sorumludur.

## Kaynaktan derleme

Her paket kendi sisteminde derlenir. Depodaki GitHub Actions iş akışı
(`.github/workflows/build.yml`) dördünü birden derler: Actions sekmesinden elle başlatılır ya da
`v` ile başlayan bir etiket gönderilince çalışır.

### Windows

Python 3.11, Rust (MSVC araç zinciri) ve Node.js gerekir.

```powershell
powershell -ExecutionPolicy Bypass -File .\build.ps1
```

Betik testleri çalıştırır, Python motorunu `altyazi-server` adlı yan süreç olarak paketler ve
`src-tauri\target\release\altyazi-indirici.exe` ile `bundle\nsis` altındaki kurulum dosyasını
üretir; kurulum dosyası `dist\AltyaziIndirici_<sürüm>_windows.exe` adıyla da kopyalanır. Kurulum dosyası
istenmiyorsa `-NoBundle` eklenir.

### Linux

Python 3.11+, Rust, Node.js ve Tauri'nin sistem kitaplıkları gerekir (liste `build.sh` başındadır).

```bash
./build.sh
```

Paket, derlendiği sistemden eski dağıtımlarda açılmaz (glibc sürümü). Dağıtılacak paketi Ubuntu
22.04'te derleyin; GitHub Actions iş akışı da öyle yapar. Ubuntu 22.04'ün Python'u 3.10 olduğu için
3.11'i kurup `PYTHON=python3.11 ./build.sh` ile verin. Daha yeni bir sistemde derlenirse betik uyarır.

Çıktı `dist` klasöründe `AltyaziIndirici_<sürüm>_linux.deb` ve `AltyaziIndirici_<sürüm>_linux.AppImage`
olarak oluşur.

### macOS

Bir Mac'te (ya da GitHub Actions'ın macOS makinesinde) derlenir. Paket universal'dır: tek `.dmg`
hem Apple Silicon hem Intel Mac'lerde çalışır. Bunun için python.org'daki macOS kurulumuyla gelen
iki mimarili (universal2) Python 3.11, Rust'ın iki hedefi ve Node.js gerekir:

```bash
rustup target add aarch64-apple-darwin x86_64-apple-darwin
PYTHON=/Library/Frameworks/Python.framework/Versions/3.11/bin/python3.11 ./build_macos.sh
```

Betik, derlenmiş kod içeren Python paketlerini universal2 sürümleriyle değiştirir
(`tools/mac_universal_wheels.py`), motoru `--target-arch universal2` ile paketler ve Tauri'yi
`universal-apple-darwin` hedefiyle derler. Çıktı `dist/AltyaziIndirici_<sürüm>_macos.dmg` olur.
Uygulama yerel (ad-hoc) imzalıdır; Apple Developer hesabıyla imzalanıp onaylatılırsa (notarization)
ilk açılış uyarısı kalkar. Mac simgesi (`src-tauri/icons/icon.icns`) `tools/make_mac_icon.py` ile
üretilir (numpy gerekir).

### Android

JDK 17+, Android SDK (platform 35), NDK 29.0.14206865, CMake 3.31.6 ve Python 3.11 gerekir. Python uygulamaya
[Chaquopy](https://chaquo.com/chaquopy/) ile gömülür. whisper.cpp'nin kaynak kodu ilk derlemede
sabit sürümüyle indirilir, özeti doğrulanır ve üç işlemci türü için derlenir.

```bash
cd android
./gradlew assembleDebug        # Windows'ta: gradlew.bat assembleDebug
```

Çıktı `android/app/build/outputs/apk/debug/AltyaziIndirici_<sürüm>_android-debug.apk` olur. Yayın sürümünü kendi anahtarınızla
imzalamak için `android/keystore.properties` dosyasına `storeFile`, `storePassword`, `keyAlias` ve
`keyPassword` yazıp `assembleRelease` çalıştırın; bu dosya ve anahtar depoya girmez.

Yayımlanan APK'lar her zaman aynı anahtarla imzalanmalıdır: Android, farklı anahtarla imzalanmış bir
sürümü kurulu uygulamanın üzerine kurmaz; kullanıcılar uygulamayı kaldırıp yeniden kurmak zorunda kalır.
Bu yüzden yayın APK'sı her zaman `assembleRelease` ile, yayın anahtarının bulunduğu bilgisayarda
derlenir. GitHub Actions'ın ürettiği APK her seferinde başka bir geçici anahtarla imzalanır; yalnızca
derlemenin çalıştığını sınamak içindir, yayımlanmamalıdır. `versionCode` sürüm numarasından hesaplanır
(1.2.3 → 10203); yeni sürümün kodu kurulu olandan büyük olmalıdır.

### Derlemeden deneme

Masaüstü derleme betikleri, derleyicinin programa gömdüğü kaynak yollarındaki kullanıcı klasörünü
`~` ile değiştirir; böylece derleyenin kullanıcı adı dağıtılan dosyalara girmez.

Arayüzü derlemeden denemek için motor tek başına çalıştırılabilir; arayüz varsayılan
tarayıcıda açılır (klasör seçme düğmesi yalnızca masaüstü penceresinde bulunur):

```powershell
python -m venv .venv
.venv\Scripts\pip install -r requirements.txt
.venv\Scripts\python run_app.py
```

Testler: `.venv\Scripts\python -m unittest discover -s tests`

## Yapı

Program iki parçadır: bir kabuk pencereyi açar, Python motoru altyazı işini yapar. Masaüstünde
kabuk Tauri'dir: açılışta motoru yan süreç olarak başlatır, arayüzü ondan yükler ve kapanırken
motoru da kapatır. Android'de kabuk küçük bir uygulamadır; motor uygulamanın içinde çalışır ve
aynı arayüz bir web görünümünde gösterilir.

| Yol | Görev |
| --- | --- |
| `src/altyazi/subtitles.py` | Altyazı ayrıştırma ve dönüştürme |
| `src/altyazi/engine.py` | yt-dlp bağlantısı, indirme ve liste işleri |
| `src/altyazi/updater.py` | yt-dlp'nin PyPI'den kendiliğinden güncellenmesi |
| `src/altyazi/release.py` | Programın yeni sürümünün GitHub'dan denetlenip bildirilmesi |
| `src/altyazi/translate.py` | Engellenen çeviriler için Google Çeviri yedeği |
| `src/altyazi/speech.py` | Sesten altyazı: bileşenlerin indirilmesi, işin yürütülmesi, satırların kurulması |
| `src/altyazi/speech_worker.py` | Bilgisayarda ses tanımanın çalıştığı ayrı süreç |
| `src/altyazi/speech_files.py` | İndirilen bileşenlerin adresleri ve özetleri (betikle üretilir) |
| `src/altyazi/library.py` | İndirilenler listesi, gizleme ve çöp kutusuna taşıma |
| `src/altyazi/system.py` | İşletim sistemine bağlı işler: klasör yerleri, çöp kutusu, dosya yöneticisi |
| `src/altyazi/server.py` | Yalnızca 127.0.0.1'e açık, anahtarlı yerel API |
| `src/altyazi/main.py` | Motorun masaüstü girişi: yerel sunucuyu başlatır |
| `src/altyazi/android.py` | Motorun Android girişi |
| `src-tauri/` | Tauri kabuğu (Windows, macOS, Linux): pencereyi ve klasör seçiciyi sağlar |
| `android/` | Android uygulaması: web görünümü, pano ve "Paylaş" ile gelen bağlantılar |
| `android/app/src/main/cpp/` | Android'de ses tanıma: whisper.cpp bağlantısı |
| `src/altyazi/web/` | Arayüz (Vue 2, Vuetify 2, Vuex, vue-router, vue-i18n, axios) |
| `src/altyazi/web/themes.js` | Renk temaları; yeni tema `server.py` içindeki `THEMES` kümesine de eklenir |
| `src/altyazi/web/i18n.js` | Arayüz ve kılavuz metinleri (tr, ku, en) |
| `tools/make_icon.py` | Program simgesini ve arayüzdeki amblem maskesini (`laurel.svg`) üretir |
| `tools/check_speech.py` | Paketlenmiş motorda sesten altyazıyı baştan sona sınar |
| `tests/` | Ağ gerektirmeyen birim testleri |

Vue 2 ve vue-i18n 8 artık bakım almıyor. Arayüz yalnızca yerel dosyaları yükler ve katı
bir içerik güvenliği politikasıyla çalışır, ama uzun vadede güncel sürümlere geçilmesi
önerilir.

## Katkı

Hata bildirimleri ve düzeltmeler memnuniyetle karşılanır. Yeni bir arayüz metni eklerken üç
dilin de (`tr`, `ku`, `en`) karşılığını ekleyin; Kürtçe metinlerdeki düzeltmeler özellikle
değerlidir.

## Üçüncü taraf bileşenler

Program şu açık kaynak bileşenleri kullanır; her biri kendi lisansına tabidir:

- [yt-dlp](https://github.com/yt-dlp/yt-dlp) (Unlicense) ve yt-dlp-ejs (Unlicense, MIT, ISC)
- [Tauri](https://tauri.app) (MIT veya Apache-2.0)
- [Chaquopy](https://chaquo.com/chaquopy/) (MIT) ve CPython (PSF lisansı); Android uygulamasında
- [whisper.cpp](https://github.com/ggml-org/whisper.cpp) (MIT); Android uygulamasında. Modelleri de MIT
  lisanslıdır ve ilk kullanımda indirilir
- Bilgisayarda sesten altyazı kullanılırsa indirilenler: faster-whisper, CTranslate2 ve Whisper modelleri (MIT),
  tokenizers (Apache-2.0), PyAV (BSD-3-Clause; içindeki FFmpeg kitaplıkları LGPL/GPL), NumPy (BSD-3-Clause),
  tqdm (MPL-2.0 ve MIT)
- Kısaltma denetimi fikri: [vlc-live-subs](https://github.com/erdemozkan/vlc-live-subs) (MIT)
- Vue, Vuex, vue-router, vue-i18n, Vuetify, axios (MIT); `src/altyazi/web/vendor` altında
- Material Icons yazı tipi (Apache-2.0); `src/altyazi/web/vendor/fonts` altında

## Lisans

[MIT](LICENSE). CYBERGAH ekibinin katkılarıyla.
