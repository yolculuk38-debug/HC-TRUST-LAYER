# HC çevrimdışı kanıt paketi · Adım 1

**Tasarım kararı.** Bir gazeteci dosyalarını tek komutla imzalar. Küçük bir arşiv paketi ve önceden güvendiği yayın anahtarını kullanarak sonradan, internetsiz doğrular. Başarı, teslim edilen dosyalar ve manifest beyanları için o anahtarla geçerli bir imza bulunduğu anlamına gelir. Haberin, kimliğin, çekim zamanının ve tanıklığın doğruluğu ayrı inceleme gerektirir.

Bu belge ve [manifest-v2.schema.json](../schema/manifest-v2.schema.json), V2’nin birlikte uygulanacak kurallarıdır. **Durum: tasarım ve uyumluluk vektörü doğrulandı.** Adım 2 Python komutlarını bu sürüme ekler. Pages aracı Adım 3 kapsamındadır.

## 1. Mevcut kaynak ile yeni sözleşme arasındaki sınır

5 Aralık 2026 kontrolünde varsayılan dal `main`, uç commit `bc0dd2bbefe3dfc40c30bd8182cbdfb79db2bbdb`. Açık PR bulunmadı. Bu commit’e ait beş push iş akışı başarılı görünüyor. Kapsanan testlerin sayısı tek başına bu sonuçtan çıkmaz. [Sabit kaynak ağacı](https://github.com/yolculuk38-debug/HC-TRUST-LAYER/tree/bc0dd2bbefe3dfc40c30bd8182cbdfb79db2bbdb) · [CI](https://github.com/yolculuk38-debug/HC-TRUST-LAYER/actions/runs/47203728055)

| Mevcut davranış | V2 için karar |
|---|---|
| Kayıt doğrulaması `record["content"]` alanını özetliyor. | Bir kayıt JSON’u paketlenirse **dosyanın bütün özgün baytları** iki özetle korunur. Manifest içindeki tüm beyanlar da imzaya girer. Eski kaydın kendi `content_hash` anlamı geriye dönük değiştirilmez. |
| Yerel V1 paketinde SHA-256 denetimleri başarılıyken `VERIFIED` ve `authentication: NOT_PERFORMED` birlikte çıkabiliyor. | V1’in geçerli bütünlük sonucu en çok `INTEGRITY_ONLY` olabilir. Paketi bugün yeni anahtarla imzalamak, ancak bugünkü paketlemeye ilişkin yeni bir beyan üretir. |
| GET `/verify/{record_id}` kayıt aramadan olumlu bir süreklilik olayı yazıyor. Demo dışı QR yolu kaynakta genel bir doğrulama sayfasına bağlanmıyor. | Çevrimdışı doğrulama dosya ve anahtar alır. Adım 2’de bu GET’in yer tutucu davranışı ve ona benzer işlevsiz QR hedeflerinin üretimi kaldırılır. Ayrı POST ve gerçek yerel kontroller kendi sözleşmelerinde değerlendirilir. |
| CLI’da `verify` kayıt özeti denetimine, `verify-package` paket denetimine ait. | Paket için açık `verify --package` kullanılır. Mevcut kayıt çağrısı ile paket doğrulaması birbirine düşmez. |

[Kaydın özet kapsamı](https://github.com/yolculuk38-debug/HC-TRUST-LAYER/blob/bc0dd2bbefe3dfc40c30bd8182cbdfb79db2bbdb/src/hc_trust/hashing.py) · [Paket sonuç kodu](https://github.com/yolculuk38-debug/HC-TRUST-LAYER/blob/bc0dd2bbefe3dfc40c30bd8182cbdfb79db2bbdb/src/hc_trust/verification_package.py) · [GET ve POST](https://github.com/yolculuk38-debug/HC-TRUST-LAYER/blob/bc0dd2bbefe3dfc40c30bd8182cbdfb79db2bbdb/src/hc_runtime/routes/verify.py#L244) · [QR üretimi](https://github.com/yolculuk38-debug/HC-TRUST-LAYER/blob/bc0dd2bbefe3dfc40c30bd8182cbdfb79db2bbdb/src/hc_trust/qr_tools.py) · [CLI](https://github.com/yolculuk38-debug/HC-TRUST-LAYER/blob/bc0dd2bbefe3dfc40c30bd8182cbdfb79db2bbdb/src/hc_trust/cli.py)

## 2. Paket ve imzalanan baytlar

Mantıksal paket, yerel dizin veya tek bir taşınabilir `.hcpkg` dosyası olarak sunulur. İki biçimde de aynı manifest ve dosya baytları doğrulanır. Kök yalnızca düzenli dosya `manifest.json` ve `payload/` dizinini içerir. Tek dosya girdisi kendi taban adıyla, klasör girdisi seçilen kökün altındaki göreli yollarıyla `payload/` içine kopyalanır. Dosya içerikleri bayt bayt korunur. JSON kayıtları dahil hiçbir kanıt dosyası yeniden serileştirilmez. Boş dosya geçerlidir. Boş klasör ve boş paket bu sürümde temsil edilmez ve üreticide açık hatadır.

| Alan | Kesin anlamı |
|---|---|
| `schema_version` | Sabit `HC-LOCAL-VERIFICATION-MANIFEST-V2`. JCS, iki özet, yol kuralları ve imza çerçevesi bu sürüme bağlıdır. |
| `package_id` | Üreticide rastgele UUIDv4, küçük harfli standart yazım. Takip etiketi olarak kullanılır. Tek başına bir içeriğe, kişiye veya en yeni sürüme güven sağlamaz. |
| `metadata` | Zorunlu nesne, boş olabilir. İsteğe bağlı `record_id, author, title, source, created_at, witnesses, status` paketleyenin beyanlarıdır. `status` sonuç motorunu beslemez. `created_at` kullanılırsa gerçek takvim tarihi, UTC, saniye hassasiyetinde `YYYY-MM-DDTHH:MM:SSZ`, 0001–9999, saniye 00–59 olmalıdır. Oluşturucu isim, konum veya tanık bilgisini kendiliğinden toplamaz. |
| `files[]` | Her dosya için `path, size, sha256, blake3`. Boyut bayt cinsinden. Her iki özet **aynı özgün dosya akışına ayrı ayrı** uygulanır. BLAKE3 anahtarsız ve 32 bayt çıkışlıdır. İki alan da 64 küçük harfli onaltılık karakterdir. |
| `signer` | İmzalı pakette `{alg, kid}`; bu nesnenin tamamı imzalanır. `kid = "sha256:" + hex_lower(SHA-256(raw_public_key_32_bytes))`. PEM metni ve SPKI kapsayıcısı parmak izinin girdisi değildir. |
| `signature` | İmzalı pakette `{alg, value}`. V2’de her iki `alg` değeri tam olarak `Ed25519`. `value`, 64 bayt imzanın dolgusu olmayan kanonik base64url kodlamasıdır. İmzasız pakette hem `signer` hem `signature` açıkça `null` olmalıdır. Eksik alan, yarım çift ve bilinmeyen alan reddedilir. |

**İmza girdisi**, aşağıdaki üç bayt dizisinin sırayla birleşimidir. Ortadaki değer tek bir sıfır baytıdır.

```text
ASCII("HC-LOCAL-VERIFICATION-MANIFEST-V2") || 0x00 ||
RFC8785_UTF8(manifest with only the top-level member "signature" removed)
```

Üretici bu mesajın kendisine RFC 8032 saf Ed25519 uygular. Harici bir ön özet, hex metni, Ed25519ph veya Ed25519ctx kullanılmaz. Doğrulayıcı aynı mesajı kurar. Böylece sürüm, anahtar parmak izi, algoritma, tüm beyanlar ve sıralı dosya listesi birlikte bağlanır. Yalnızca manifestteki boşluk, girinti ve nesne anahtarı sırasındaki biçim farkları imzayı değiştirmez. İç içe alanları isim benzerliğine göre silme veya imzalanacak alanları elle seçme yoktur. V2’de algoritma müzakeresi yapılmaz. ML-DSA için ileride yeni bir sürüm, yeni parametre/anahtar kodlaması ve kendi kabul vektörleri gerekir. [RFC 8785](https://www.rfc-editor.org/rfc/rfc8785) · [RFC 8032](https://www.rfc-editor.org/rfc/rfc8032) · [BLAKE3](https://github.com/BLAKE3-team/BLAKE3) · [RFC 4648](https://www.rfc-editor.org/rfc/rfc4648) · [FIPS 204](https://doi.org/10.6028/NIST.FIPS.204)

### Şemaya ek zorunlu doğrulamalar

1. **Ayrıştırma.** Manifest UTF-8, BOM’suz, en çok 16 MiB. Yinelenen JSON üyesi her düzeyde, eşsiz karşılığı olmayan Unicode surrogate, geçersiz UTF-8 ve JSON dışı sayılar reddedilir. Tek sayısal alan `size` için ham sayı yazımı `0` veya sıfırla başlamayan pozitif ondalık tam sayıdır; aralık `0..2^53-1`. Kesir, üs ve `-0` kabul edilmez. Tarayıcıda yalnızca `JSON.parse` ile yinelenen alan veya kayıplı sayı denetlenemez. Ayrıştırma sırasında boyut ve iç içelik sınırı uygulanır; V2’de kök dahil en çok dört nesne/dizi düzeyi yeterlidir. Şema yerelde çözülür. Takvim tarihi ve base64url çöz–yeniden kodla eşitliği açıkça denetlenir.
2. **Yollar.** `path`, `payload/` köküne göredir. Ayraç yalnızca `/`. Bileşenler NFC biçiminde verilir; girdi sessizce düzeltilmez. Mutlak/UNC/sürücü yolları, boş bileşen, `.`, `..`, ters eğik çizgi, Windows’un `< > : " | ? *` karakterleri, C0/C1 kontrolleri ve DEL, sonu boşluk/nokta olan bileşenler ve Windows aygıt adları (uzantılı biçimler dahil) reddedilir. Bileşen en çok 255, göreli yol 1.024 UTF-8 baytıdır. Üretici tekrar üretilebilirlik için listeyi göreli yolun UTF-8 baytlarına göre artan sırada yazar. Doğrulayıcı listede bu sırayı şart koşar; JCS dizileri sıralamaz.
3. **Envanter.** 1–10.000 dosya. Aynı yol, dosya/dizin ön eki çatışması ve kardeş dosya **veya dizinlerde** `NFC(full_casefold(NFC(name)))` çakışması reddedilir. Profilin Unicode tabloları 16.0.0’dır. Platformun yerel diline göre sıralama veya küçük harfe çevirme kullanılmaz. Dizinler tam olarak dosyalardan türeyen ön ekler olmalıdır. Gizli dosyalar da envantere dahildir. Her dosya için boyut ve **iki** özet eşleşmeli, envanter bire bir aynı olmalıdır. Harici anahtar paket köküne eklenmez.
4. **Dosya sistemi ve kaynak bütçesi.** Manifest dahil girdilerde sembolik bağ, bağ içeren yol bileşeni, reparse point, özel dosya ve birden fazla sabit bağlantılı düzenli dosya reddedilir. Açık, güvenilir kök tanıtıcısı altında bileşenleri bağ izlemeden aç; türü açık tanıtıcı üzerinden denetle. Üretimde aynı okumadan kopyala ve iki özeti hesapla. Doğrulamada aynı okumadan iki özeti ve boyutu hesapla. Başlangıç ve bitiş dosya kimliği, boyut, değişim bilgileri ve envanteri kontrol et. Çakışan çıkış/girdi, girişteki imza anahtarı ve işlem sırasında fark edilen değişiklik işlemi durdurur. Geçici çıktı kullanıcıya özel alanda hazırlanır ve var olmayan hedefe atomik olarak yayımlanır. Denetlenemeyen platformda güvenli özellik varmış gibi devam edilmez. Kullanıcının güvenilir ve sabit girdisi ya da dosya sistemi anlık görüntüsü, eşzamanlı kötü niyetli yazara karşı varsayımdır. Büyük dosyalar parçalı okunur; kaynak bütçesinin dolması eksik kontrol üretir.
5. **İmza ve anahtar.** Güvenilen açık anahtar paketten bağımsız seçilir. Ed25519 SPKI biçimi doğrulanır, ham anahtar 32 bayttır; `kid` ile tam eşleşme gerekir. İmza kanonik, dolgususuz ve tam 64 bayta çözülebilir olmalıdır. Denetlenmiş uygulama ile imzayı doğrula. Küçük mertebeli/geçersiz anahtar veya R, kanonik olmayan nokta ve `S >= L` kabul edilmez. Python ve Web Crypto için aynı kabul/ret vektörleri sürüm kapısıdır. Anahtar kaydı indirme, paket içinden otomatik anahtara güvenme veya algoritma geri dönüşü yoktur. [RFC 8410](https://www.rfc-editor.org/rfc/rfc8410) · [Web Cryptography Level 2, §25](https://www.w3.org/TR/webcrypto-2/#ed25519)

## 3. Sonuç, çıkış kodu ve tehdit modeli

Bunlar **paket doğrulama** komutunun sonuçlarıdır. Makine çıktısında `status`, `verified`, `human_review_required`, `truth_guarantee`, `profile`, `checks` ve `reasons` bulunur. `verified` yalnız `VERIFIED` için doğrudur. `truth_guarantee` her zaman yanlıştır. Bu tasarımda `human_review_required` her sonuçta doğrudur; yayın veya kanıt kabulü insan kararıdır. Her kontrol için `PASS`, `FAIL`, `NOT_CHECKED` veya `NOT_APPLICABLE` yazılır. `checks` en az şema, dosya envanteri, boyut, SHA-256, BLAKE3, anahtar eşleşmesi ve imzayı içerir. Kimlik, tanıklık, güvenilir zaman ve içeriğin doğruluğu için doğrulanmış işareti üretilmez.

| Sonuç | Çıkış | Karar kuralı |
|---|---:|---|
| `VERIFIED` | 0 | Desteklenen imzalı V2 paketi, eksiksiz envanter, bütün dosyalarda iki özet ve boyut, bağımsız anahtarla geçerli imza. |
| `INTEGRITY_ONLY` | 3 | Açıkça imzasız V2’de bütün dosyalar manifestle tutarlı. V1’de yalnız eski profilin **tüm** kontrolleri başarılıysa aynı etiket verilir. V1 raporunda BLAKE3 ve imza uygulanmadı olarak görünür. Anahtar verilmesi imzasız sonucu yükseltmez. |
| `INVALID` | 1 | Bilinen biçimde şema/yol ihlali, envanter veya özet farkı, kırık imza çifti ya da eşleşen anahtarla geçersiz imza. Sonuç imzasız olarak tekrar denenmez. |
| `UNVERIFIED` | 4 | Gerekli anahtar sağlanmadı/eşleşmedi, profil tanınmıyor, uygulama gerekli işlemi desteklemiyor, okuma tamamlanamadı veya tam envanter gözlenemedi. Neden ayrı yazılır. |
| CLI kullanım hatası | 2 | Çelişen seçenek, gerekli argüman eksikliği gibi durumlarda paket hakkında hüküm üretilmez. |

Birden fazla durum varsa saptanmış kesin ihlal `INVALID` önceliğini alır. Aksi halde değerlendirme için eksik koşul `UNVERIFIED` getirir. İmzasızlık ancak açık imzasız biçimde ve başarılı bütünlük denetimlerinden sonra `INTEGRITY_ONLY` getirir. Katı alıcı yalnız 0 kabul eder. `verify-package` için eskiden geçerli imzasız V1’in 0 vermesi **bilinçli uyumluluk değişikliğidir** ve geçişte sürüm notuna girer.

| Tehdit / güven sınırı | Denetim ve sonucun sınırı |
|---|---|
| Birisi yazar adını, başlığı, tarih beyanını, tanıkları veya dosya adını değiştirir. | İmza bütün bu değerleri kapsar. Paketlenmiş JSON kaydının içindeki bir değişiklik ayrıca dosya özetlerini bozar. |
| Birisi dosyayı, iki özeti ve manifesti birlikte değiştirir veya kendi anahtarıyla yeniden imzalar. | Alıcının bağımsız anahtarı olmadan o imzacının `VERIFIED` sonucu alınamaz. İmzasız bir paket baştan yazılıp kendi içinde tutarlı kalabilir; bu durumda yalnız sunulan baytların manifestle eşleşmesi kanıtlanır. |
| İmza çıkarılır veya biçim sürümü düşürülür. | Tek taraflı silinen zorunlu alan ya da yarım imza çifti geçersizdir. Her iki alanı null yapan kişi biçimsel olarak imzasız paket sunabilir, ancak 0 alamaz. V1’e dönüş de en fazla 3 verir. |
| Gerçek imzacı yanlış tarih, yazar veya tanık beyan eder. Eski ama geçerli paket yeniden sunulur. | İmzanın kapsadığı beyan okunabilir. Gerçek olay, güncellik, çekim zamanı, tanığın katılımı, eksiksiz teslim geçmişi ve hukuki geçerlilik ayrıca kanıt gerektirir. |
| Uç cihaz, doğrulayıcı yazılımı, imza anahtarı veya anahtarın iletim kanalı ele geçirilir. | Yanlış dosya imzalanabilir veya alıcı yanlış anahtara güvenebilir. Alıcı ilk parmak izini bağımsız kanaldan teyit eder. Anahtar değişimi yine bağımsız teyit gerektirir. Çevrimdışı sonuç, güncel iptal durumunu garanti etmez. |
| Dosya yolu paket dışına taşar, bağlantı/değişim sırasında okunan dosya farklılaşır, dosya eklenir veya kaynak tükenir. | Güvenli açma, tam envanter, tek akıştan çift özet ve hata durumları uygulanır. Sonuç okunan baytlar içindir; işletim sistemi ve yerel saat güvenilir adli kökler değildir. |
| Kaynağın kimliği açığa çıkar veya paket içeriği görüntüleyicide çalıştırılır. | İmza şifreleme sağlamaz. Dosya adları, özgün dosya içi EXIF ve bilerek girilen beyanlar okunabilir. Doğrulayıcı içeriği çalıştırmaz, bağlantıları takip etmez, zararlı yazılım analizi iddiasında bulunmaz. |

## 4. Çevrimdışı CLI sözleşmesi

Aşağıdaki sözdizimi Adım 2’nin kabul arayüzüdür. Anahtar üretimi bir kez yapılır. Editör açık anahtarı ayrı kanaldan alıp tam parmak izini teyit eder. Haber dosyası ve klasör aynı oluşturma komutuna girdi olabilir.

```sh
hc-trust keygen --private-key yayin-imza.pem --public-key yayin-acik.pem
hc-trust create-package saha-kayitlari --out teslim.hcpkg --signing-key yayin-imza.pem
hc-trust verify --package teslim.hcpkg --trusted-key yayin-acik.pem
```

- `keygen` işletim sisteminin güvenli rastgelelik kaynağından Ed25519 üretir. Özel anahtar interaktif parola ile korunan PKCS#8 PEM, açık anahtar SPKI PEM olarak ayrı dosyalara yazılır. Parola komut satırında veya logda bulunmaz. Özel dosya erişimi yalnız kullanıcıyla sınırlanır; iki çıktı aynı yol olamaz, mevcut dosya değiştirilmez. Başarılı çıktıda yalnız anahtar parmak izi ve gerekli dosya bilgisi yer alır.
- `create-package INPUT --out OUTPUT` tam olarak bir seçenek ister: `--signing-key KEY` veya `--unsigned`. Çıktı adı küçük harfli `.hcpkg` ile biterse tek dosyalık kap, aksi halde yeni bir dizin üretilir. Kaynak biçime sığmazsa açık hata verilir. Anahtar okunamaması, parola hatası veya desteklenmeyen algoritma imzasız üretime dönüşmez. İsteğe bağlı `--metadata FILE` yalnız şemadaki metadata nesnesini kabul eder; bilinmeyen alanı atmaz, reddeder. Meta veri ve anahtar dosyalarını seçilen girdi ağacının dışında tut. Girdi kaybolursa ya da çıktı oluşumu kesilirse yarım paket başarılı teslim sayılmaz. Komutun 0 sonucu paketin başarıyla oluşturulduğunu bildirir.
- `verify --package PATH [--trusted-key PUB]` diskte değişiklik yapmaz. Standart çıktısı JSON, `--summary` aynı kararı kısa metinle sunar. `verify-package PATH` aynı uygulamaya bağlanır. Mevcut `verify PATH [--repo-root ROOT]` eski kayıt özeti anlamını korur ve kapsamı açıkça gösterir. Paket girişi eski kayıt tarayıcısına, bozuk bir V2 manifesti de V1’e otomatik aktarılmaz. Tanımsız/eksik sürümde geçerli bir profil tahmin edilmez.
- Örnek kullanımda `VERIFIED` alan editör “teslim edilen dosyalar ve beyanlar önceden teyit ettiğim yayın anahtarıyla imzalanmış” diyebilir. Görselin tarif edilen yerde çekildiği veya metindeki kişinin gerçek yazar olduğu için ayrı kaynak ister.

### Pages ve eski kayıtlar için kabul sınırı

Adım 3’te sayfanın güvenilir yerel kopyası çevrimdışı açılmalı; JS ve gerekli BLAKE3 kodu birlikte dağıtılmalıdır. Ağ, CDN, telemetri, anahtar araması veya dosya yüklemesi doğrulamaya katılmaz. Ed25519 Web Crypto üzerinden özellik denetimiyle çalışır. BLAKE3 Web Crypto’nun standart özet listesinde yer almaz. `subtle.digest` tek seferde bellek ister; büyük dosyalarda denetlenmiş, beraber dağıtılan artımlı uygulama veya açık bir kaynak sınırı gerekir. Zorunlu algoritma eksikken tek özetle başarı üretilmez. [Web Crypto algoritmaları](https://www.w3.org/TR/webcrypto-2/) · [SubtleCrypto.digest bellek davranışı](https://developer.mozilla.org/en-US/docs/Web/API/SubtleCrypto/digest)

**Taşınabilir kap sözleşmesi.** Gazeteci ve arşiv arasındaki varsayılan taşıma dosyası `.hcpkg` uzantılı, sıkıştırmasız klasik ZIP’tir (STORE). Fiziksel kökte yalnız `manifest.json` ve `payload/` ile başlayan dosya girdileri bulunur. Dizin girdisi üretilmez; dizinler yollardan türetilir. İçerik arşivden diske çıkarılmadan okunur. Merkez dizini ve yerel başlıkları bire bir eşleştir; isim, yöntem, bayraklar, CRC-32 ve iki boyut alanını karşılaştır. Boyutlar aynı, yöntem 0, isimler UTF-8 (ASCII isimlerde UTF-8 bayrağı isteğe bağlı), izin verilen tek genel amaç bayrağı UTF-8’dir. Üretici Unix düzenli dosya türü yazar. Başka dosya türü, dış öznitelikte reparse veya dizin işareti, örtüşen bölge, gizli/indekssiz girdi, ek alan, yorum, şifreleme, veri tanımlayıcısı, çok parçalı arşiv ve ZIP64 reddedilir. Başlangıçtan merkez dizinine kadar tüm yerel girdiler boşluksuz yer kaplar; merkez dizini ve tek bitiş kaydı dosyanın tam sonunda yer alır. Açık boyut sınırı kap dosyasının **4 GiB’tan küçük** olmasıdır. Daha büyük dosyalar için yerel dizin profili geçerlidir. CRC-32 yalnız kabın iç tutarlılığına hizmet eder. Kriptografik kabul manifest, iki özet ve bağımsız açık anahtarla belirlenir. Aynı mantıksal paketin yeniden kaplanması imzayı değiştirmez. ZIP başlık zamanları ve fiziksel dizin izinleri imza kapsamı dışındadır. [PKWARE ZIP biçimi](https://pkware.cachefly.net/webdocs/casestudies/APPNOTE.TXT)

Tarayıcı, bir `.hcpkg` dosyasını ve bağımsız açık anahtarı seçerek bu profilin bütün girdilerini sayabilir ve tam `VERIFIED` üretebilir. Yalın bir kanıt dosyası seçimi en fazla o girdinin manifestteki üyeliğini denetler. Tarayıcıya dosya seçici üzerinden sunulan liste, diskte görünmeyen bir dosyanın veya bağlantının yokluğunu kanıtlamaz. Tam paket envanteri ve kap türleri gerçekten denetlenemiyorsa paket sonucu `UNVERIFIED`, nedeni `inventory_incomplete` olur. Okunabilen dosyaların özet eşleşmeleri ayrıca gösterilebilir.

## 5. Uygulama için kabul örnekleri

| Girdi / işlem | Beklenen karar |
|---|---|
| Aşağıdaki vektör, tek dosyası ve belirtilen bağımsız açık anahtar | `VERIFIED`, 0 |
| Manifest farklı girintili veya nesne alan sırası farklı | İmza geçerli kalır |
| Aynı dosyayla `author`, `title`, `created_at`, `witnesses`, `status`, `source`, `signer.kid` veya dosya listesi değiştirilir | 0 alınamaz; aynı uygun anahtarla imza uyuşmazlığı `INVALID`, bağımsız anahtar parmak izi uyuşmazlığı `UNVERIFIED` |
| Yalnız bir özet veya dosya boyutu farklı, dosya eksik veya fazladan eklenmiş | `INVALID`, 1 |
| İmzasız, iki özeti doğru; imzasız ve bir özeti bozuk | Sırasıyla `INTEGRITY_ONLY`, 3 ve `INVALID`, 1 |
| İmza mevcut, güvenilen anahtar sağlanmamış; eşleşen anahtarla imza yanlış | Sırasıyla `UNVERIFIED`, 4 ve `INVALID`, 1 |
| Geçerli V1 paketi; V2’de yarım imza çifti; tanınmayan yeni şema sürümü | Sırasıyla `INTEGRITY_ONLY`, 3; `INVALID`, 1; `UNVERIFIED`, 4 |
| Aynı isimli iki JSON üyesi, çakışan yollar, bağlantı, geçersiz tarih veya sayısal sınır aşımı | `INVALID`, 1 |
| Geçerli imza ama tanık ve tarih yalnız beyan | İmza doğrulanabilir; her iki beyanın gerçekliği kontrol edilmedi olarak görünür |

### Doğrulanmış uyumluluk vektörü

`payload/örnek.bin` tam olarak **bir adet 0x00 baytı** içerir. BLAKE3 değeri resmî tek bayt test vektörünün ilk 32 baytıdır. Aşağıdaki açık anahtar yalnız bu örneğin doğrulanması içindir. UTF-8 dosya adında ve başlıkta NFC karakterleri kullanılır. [Resmî BLAKE3 vektörleri](https://github.com/BLAKE3-team/BLAKE3/blob/master/test_vectors/test_vectors.json)

```json
{
  "schema_version": "HC-LOCAL-VERIFICATION-MANIFEST-V2",
  "package_id": "dcef86e7-a7a9-4b29-bc3c-8aa3e1ff230d",
  "metadata": {
    "title": "Örnek kayıt"
  },
  "files": [
    {
      "path": "örnek.bin",
      "size": 1,
      "sha256": "6e340b9cffb37a989ca544e6bb780a2c78901d3fb33738768511a30617afa01d",
      "blake3": "2d3adedff11b61f14c886e35afa036736dcd87a74d27b5c1510225d0f592e213"
    }
  ],
  "signer": {
    "alg": "Ed25519",
    "kid": "sha256:341fca2383d4e8f81a8c91a80848d4b2d218db63b14b71781317e40192107851"
  },
  "signature": {
    "alg": "Ed25519",
    "value": "KP54Qoi-OlAKZ6Rp5soeAcToBfZYmFCsM5g-5RNDYeLQloCitpK2SFOg4HqAYYP8cWXHXdOoaAiJVTEA2cIKDw"
  }
}
```

```text
-----BEGIN PUBLIC KEY-----
MCowBQYDK2VwAyEAqZKHbHv1gPe+nz7lnl1p/EddZw022+4dWdhd+pbYVLY=
-----END PUBLIC KEY-----
```

Çerçevelenmiş imza girdisinin SHA-256 değeri `5369f91a8a9f6ae8297056d53064787c0e0fa07e2d661ee44f5d695ce94c37d5`. Bu değer test vektörünü karşılaştırmak içindir. Ed25519 girdisi tam mesajdır.
