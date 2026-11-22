[English](README.md) | Türkçe

# Kayıt Haftası Rezervasyon Sunucusu

## 1. Genel Bakış

Üniversite kayıt haftalarında derslik, laboratuvar ve GPU kümesi gibi paylaşılan kaynaklara eşzamanlı rezervasyon, paket ve iptal talepleri ulaşır. Sınırlı sayıda işçi birimiyle çalışan bir sunucuda zamanlama politikası, hem bekleme sürelerini hem de hangi talebin slotu alacağını belirler. Çok iş parçacıklı canlı yürütmede ise kullanıcı kota kilitleri ve slot kilitleri sabit bir sıra olmadan alındığında yarış koşulları veya kilitlenme riski oluşur.

Bu proje, harici paket (`pip` veya `npm`) kullanmadan yalnızca Python 3.11+ standart kütüphanesi (`threading`, `queue`, `heapq`, `http.server`, `json`, `dataclasses`, `unittest`) ve saf HTML, CSS ve Vanilla JavaScript ile geliştirilmiştir. Tüm zamanlama ve rezervasyon kuralları sunucu çekirdek katmanında ([rezervasyon/](rezervasyon/)) çalışır. Tarayıcı katmanı ([web/static/](web/static/)) iş kuralı barındırmaz; yalnızca JSON REST uç noktalarıyla haberleşip çıktıları görselleştirir.

Sistem iki kipte çalışır:

1. **Deterministik Simülasyon Kipi (`K1-K8`):** Dört zamanlama politikasını (`FCFS`, `SJF`, yaşlanmalı `ONCELIK`, `RR`) olay anları üzerinden milisaniye çözünürlüğünde yürütür. 8 taleplik referans senaryoda ([ornekler/ornek/](ornekler/ornek/)) çıktılar `beklenen_sonuclar.jsonl` dosyasıyla bayt düzeyinde eşleşir.
2. **Eşzamanlı Canlı Kip (`K9`):** İşçileri işletim sistemi iş parçacıkları (`threading.Thread`) olarak çalıştırır, kullanıcı ve slot kilitlerini kanonik sırayla edinir ve bitişte tek iş parçacıklı tekrar oynatma doğrulaması (`K9-5`) uygular. `test_canli.py` içindeki 50 ardışık stres koşusunun tamamı replay denetiminden geçer.

---

## 2. Sistem Mimarisi

Uygulama alan kuralları, HTTP sunumu ve tarayıcı arayüzünü üç katmanda ayırır (Şekil 1).

```mermaid
flowchart TD
    subgraph UI["Sunum Katmanı (web/static/)"]
        SIM["Simülasyon ve Zaman Çizelgesi (cizelge.js, gezinme.js, tablo.js)"]
        CMP["Politika Karşılaştırması (karsilastir.js)"]
        LIV["Canlı Mod ve Günlük İzleme (canli.js)"]
        APP["Durum ve Tema Yönetimi (durum.js, api.js)"]
    end

    subgraph API["HTTP ve API Katmanı (web/sunucu.py)"]
        HTTP["ThreadingHTTPServer JSON REST Uç Noktaları"]
    end

    subgraph CORE["Çekirdek Motor (rezervasyon/)"]
        MDL["Veri Modeli ve Denetim (model.py)"]
        KRL["Rezervasyon ve Kota Kuralları (kurallar.py)"]
        POL["Zamanlama Politikaları (politikalar.py)"]
        DES["Ayrık Olay Simülatörü (simulasyon.py)"]
        CNL["İnce Taneli Kilitli İşçiler (canli.py)"]
        RPL["Tek İş Parçacıklı Replay Doğrulayıcı (replay.py)"]
        OUT["JSONL Çıktı ve CLI (cikti.py, __main__.py)"]
    end

    UI -->|"JSON / HTTP"| API
    API --> DES
    API --> CNL
    API --> RPL
    API --> OUT
    DES --> POL
    DES --> KRL
    CNL --> KRL
    RPL --> KRL
    KRL --> MDL
```

*Şekil 1. İş kurallarını çekirdek Python paketinde toplayan üç katmanlı sistem mimarisi.*

### Modül Sorumlulukları

- **`rezervasyon/model.py`:** Başlangıç JSON ayarlarını ve JSON Lines talep akışlarını değişmez `@dataclass` yapılarına (`Rol`, `Ayarlar`, `Talep`) dönüştürür. `K1` parametre sınırlarını (`isci_sayisi` için `[1, 256]`, `kuantum_ms >= 1`, `baglam_ms >= 0`, `yaslanma_ms >= 1`) ve girdi tiplerini denetler.
- **`rezervasyon/kurallar.py`:** `RezervasyonDurumu` ve `statik_denetim` ile `K7` slot sahipliği, rol kotası, 2 veya 3 kalemli atomik paket ve `K8` hata öncelik sırasını (`GECERSIZ_PAKET`, `BULUNAMADI`, `SLOT_DOLU`, `KOTA_DOLU`, `SAHIP_DEGIL`) uygular.
- **`rezervasyon/politikalar.py`:** `FCFS`, `SJF`, yaşlanmalı `ONCELIK` ve `RR` politikaları için hazır kuyruk seçim kurallarını (`K3`) içerir.
- **`rezervasyon/simulasyon.py`:** `K2` olay anı döngüsünü, `K4` bağlam değişimini, `K5` bitiş anı sonuçlandırmasını ve `K6` özet ölçülerini işletir; zaman çizelgesi gezgini için anlık sistem görünümlerini üretir.
- **`rezervasyon/canli.py`:** Ortak `queue.Queue` kuyruğundan talep çeken iş parçacıklarını yönetir, kullanıcı ve slot kilitlerini kanonik sırada alır (`K9`) ve kilitler bırakılmadan önce günlük `sira` numarasını atar.
- **`rezervasyon/replay.py`:** Üretilen `gunluk.jsonl` satırlarını `sira` sırasıyla boş bir `RezervasyonDurumu` üzerinde yeniden işleyerek tüm `durum` ve `kod` değerlerini doğrular (`K9-5`).
- **`web/sunucu.py`:** `10 MiB` gövde sınırı ve dizin aşımı korumasıyla `ThreadingHTTPServer` çalıştırır. Sağlanan uç noktalar: `GET /api/ornekler`, `GET /api/ornek/<ad>`, `GET /api/canli/durum?id=...`, `POST /api/parametreler`, `POST /api/simule`, `POST /api/an`, `POST /api/karsilastir` ve `POST /api/canli/baslat`.

---

## 3. Çekirdek Zamanlama, Eşzamanlılık ve Kurallar

### Deterministik Olay Döngüsü (`K2-K6`)

Simülatör, min-heap yığını (`heapq`) üzerinden zamanı `t = min(siradaki_parca_bitisi, siradaki_varis)` anına ilerletir. Her `t` olay anında [rezervasyon/simulasyon.py](rezervasyon/simulasyon.py) dört adımı sırasıyla yürütür:

```text
while (t := sonraki_olay_ani()) is not None:
    bitenler = sorted(biten_parcalar(t), key=lambda p: p["no"])
    ayrilanlar = []
    for p in bitenler:
        if kalan[p["no"]] == 0:
            durum.uygula(talepler[p["no"]])         # K5: etki bitis_ms anında
        else:
            ayrilanlar.append(talepler[p["no"]])    # RR'de işi bitmeyen parça
    hazir_kuyruk.extend(varis_anindakiler(t))       # artan no sırasıyla
    hazir_kuyruk.extend(ayrilanlar)                 # ayrılan RR'ler yeni gelenlerden sonra
    for isci in isciler:                            # küçük işçi numarasından 1..W
        if isci.parca is not None or not hazir_kuyruk:
            continue
        talep = hazir_kuyruk.pop(politika.sec(ayarlar, hazir_kuyruk, t))
        degisim = ayarlar.baglam_ms if isci.son_talep not in (None, talep.no) else 0
        sure = parca_suresi(ayarlar, kalan[talep.no])
        isci.son_talep = talep.no
        bitis_yigini_ekle(t + degisim + sure, isci.no)
```

[testler/test_simulasyon.py](testler/test_simulasyon.py) tarafından doğrulanan kurallar:

- **Bağlam Değişimi (`K4`):** Yalnızca bir işçi önceki çalıştırdığı talepten farklı bir talebi aldığında uygulanır. İşçinin ilk talebinde veya aynı RR talebinin devam eden parçalarında uygulanmaz. Bağlam değişimi varsa `baslama_ms` ilk bağlam süresinin bittiği andır (`t + baglam_ms`). `bekleme_ms` değeri toplam geçen süreden `islem_ms` çıkarılarak bulunduğundan bağlam değişimi sürelerini de kapsar.
- **Politika Seçim Sıraları (`K3`):**
  - `FCFS`: En erken varış `(varis_ms, no)`.
  - `SJF`: En kısa işlem süresi `(islem_ms, varis_ms, no)`.
  - `RR`: Kuyruk başındaki ilk talebe `min(kalan_ms, kuantum_ms)` ms süre tanınır.
  - `ONCELIK`: Etkin öncelik aşağıdaki formülle hesaplanır ve `(-P_etkin(t), varis_ms, no)` anahtarıyla seçim yapılır (tanımsız kullanıcı için `P_rol = 0` alınır):

$$P_{\text{etkin}}(t) = P_{\text{rol}} + \left\lfloor \frac{t - t_{\text{varış}}}{\Delta_{\text{yaş}}} \right\rfloor$$

- **Rezervasyon ve Hata Önceliği (`K7-K8`):** Paket talepleri tekrarsız 2 veya 3 `{kaynak, slot}` öğesinden oluşur ve hep ya da hiç ilkesiyle uygulanır. Denetim bitiş anında `GECERSIZ_PAKET` ardından `BULUNAMADI` sırasını izler; `iptal` için `SAHIP_DEGIL`, `rezervasyon`/`paket` için ise `SLOT_DOLU` her zaman `KOTA_DOLU` kodundan önce kontrol edilir. `TAMAM` satırlarında `kod` alanı yer almaz.

### İnce Taneli Kilitleme ve Kilitlenme Önleme (`K9`)

Canlı kipte işçi iş parçacıkları `talep.islem_ms / 1000` saniyelik bekleme süresince hiçbir kilit tutmaz. Uyku bittikten sonra `statik_denetim` çağrılarak tanımsız kullanıcı veya geçersiz paketler kilit tablosuna dokunulmadan `RED` olarak günlüğe yazılır.

Geçerli taleplerde [rezervasyon/canli.py](rezervasyon/canli.py) tek bir genel kilit kullanmaz; başlangıçta kullanıcı kotaları için `user_locks[u]`, slot sahipliği için `slot_locks[(kaynak, slot)]` oluşturur. Tüm kilitler tamsayı önekli kanonik sırayla alınır ve ters sırayla bırakılır:

$$\kappa(k) = \begin{cases} (0, \text{kullanici}) & \text{kullanıcı kotası kilidi} \\ (1, \text{kaynak}, \text{slot}) & \text{slot sahipliği kilidi} \end{cases}$$

`(0, u) < (1, r, s)` sıralaması tüm kaynaklar üzerinde tam sıralama kurduğundan döngüsel bekleme oluşmaz. Bellek durumu güncellendikten hemen sonra, veri kilitleri henüz bırakılmadan kısa süreli `log_lock` alınır ve atomik `sira` numarası atanır. Böylece günlükteki `sira` dizilimi gerçek durum geçiş sırasını yansıtır ve [rezervasyon/replay.py](rezervasyon/replay.py) denetimi aynı `durum` ve `kod` sonuçlarını üretir.

---

## 4. Web Arayüzü

[web/static/index.html](web/static/index.html) içindeki tek sayfalık web arayüzü `Ctrl+B` ile daraltılabilen sol kenar çubuğu, kompakt üst kontrol çubuğu ve Açık/Koyu tema anahtarı (`#btn-tema-degistir`) ile üç görünüm sunar:

1. **Simülasyon Görünümü:** HTML5 Canvas üzerinde yakınlaştırma destekli işçi zaman çizelgesi (bağlam değişimi için 45 derecelik tarama, `TAMAM` için yeşil düz kenarlık, `RED` için kırmızı kesikli kenarlık), olay adımlı zaman gezgini, sağ durum paneli (`[Anlık Durum | K2 Adımları]`) ve zaman çizelgesiyle çift yönlü bağlı talep tablosu. Üst çubuk yalnızca seçili politikaya ait parametreyi gösterir (`RR` için `kuantum_ms`, `ONCELIK` için `yaslanma_ms`).
2. **Politikalar Görünümü:** Dört politikanın özet kartlarını ve talep bazlı `(bekleme/bitiş)` karşılaştırma matrisini listeler; sonucu politikaya göre değişen talepler filtrelenebilir.
3. **Canlı Mod Görünümü:** `POST /api/canli/baslat` ile eşzamanlı işçileri çalıştırır, yarış koşuluna bağlı kabul sayısı değişimini görmek için `5 Kez Art Arda Çalıştır` düğmesi sunar, `gunluk.jsonl` satırlarını `sira` düzeninde gösterir ve `K9-5` replay doğrulama durumunu (`Geçti (X/Y)`) raporlar.

Sağdan açılan düzenleme çekmecesi (`Başlangıç / JSON Belgesini Gör`), `baslangic.json` ve `talepler.jsonl` dosyalarını tarayıcı içinden düzenlemeye veya yüklemeye olanak tanır.

---

## 5. Başlangıç Adımları

### Gereksinimler

- **Python:** Sürüm 3.11 veya üzeri.
- **Bağımlılıklar:** Harici kütüphane gerektirmez (`pip install` veya `npm install` gerekmez).

### Adım 1: Komut Satırından (CLI) Çalıştırma

Linux / macOS / Git Bash:
```bash
chmod +x calistir.sh arayuz.sh
./calistir.sh ornekler/ornek/baslangic.json ornekler/ornek/talepler.jsonl > sonuclar.jsonl
./calistir.sh ornekler/ornek/baslangic.json ornekler/ornek/talepler.jsonl --canli > gunluk.jsonl
```

Windows Komut İstemi (`cmd.exe`):
```bat
calistir.bat ornekler\ornek\baslangic.json ornekler\ornek\talepler.jsonl > sonuclar.jsonl
calistir.bat ornekler\ornek\baslangic.json ornekler\ornek\talepler.jsonl --canli > gunluk.jsonl
```

Windows PowerShell (yönlendirmede UTF-16LE yerine UTF-8 kullanmak için `cmd /c` ile çalıştırın):
```powershell
cmd /c "calistir.bat ornekler\ornek\baslangic.json ornekler\ornek\talepler.jsonl > sonuclar.jsonl"
cmd /c "calistir.bat ornekler\ornek\baslangic.json ornekler\ornek\talepler.jsonl --canli > gunluk.jsonl"
```

Doğrudan Python modülü üzerinden çağırma:
```bash
python -m rezervasyon ornekler/ornek/baslangic.json ornekler/ornek/talepler.jsonl > sonuclar.jsonl
python -m rezervasyon ornekler/ornek/baslangic.json ornekler/ornek/talepler.jsonl --canli > gunluk.jsonl
```

JSON dosyalarını düzenlemeden parametreleri geçersiz kılmak için `--politika RR --isci 4 --kuantum 20 --baglam 5 --yaslanma 50` bayrakları kullanılabilir.

### Adım 2: Web Arayüzünü Başlatma

```bash
# Linux / macOS
./arayuz.sh 8000

# Windows
arayuz.bat 8000

# Doğrudan Python ile başlatma
python -m web.sunucu 8000
```

Ardından tarayıcıda `http://127.0.0.1:8000` adresini açın. Adres ve port `HOST` / `PORT` ortam değişkenleriyle, konsol istek günlükleri ise `REZ_HTTP_LOG=1` ile ayarlanabilir.

---

## 6. Doğrulama ve Yardımcı Adımlar

### Otomatik Testler ve Doğrulama Betikleri

Tüm 72 birim, entegrasyon, HTTP API, CLI, canlı mod ve temiz kod denetimini çalıştırın:
```bash
python -m unittest discover -s testler -v
```

Deterministik simülasyon çıktısını alan adı ve veri tipi (`int`, `bool`, `str`) bazında [dogrula.py](dogrula.py) ile karşılaştırın:
```bash
python dogrula.py ornekler/ornek/beklenen_sonuclar.jsonl sonuclar.jsonl
```

Canlı modda üretilen `gunluk.jsonl` dosyasını tek iş parçacıklı replay ile doğrulayın (`K9-5`):
```bash
python dogrula.py --canli ornekler/ornek/baslangic.json ornekler/ornek/talepler.jsonl gunluk.jsonl
```

Özel test senaryolarından birini doğrudan doğrulamak için:
```bash
python -m rezervasyon testler/senaryolar/yogun_yuk/baslangic.json testler/senaryolar/yogun_yuk/talepler.jsonl > sonuclar_yogun.jsonl
python dogrula.py testler/senaryolar/yogun_yuk/beklenen_sonuclar.jsonl sonuclar_yogun.jsonl
```

### Ölçülen Deney Sonuçları

8 taleplik örnek senaryoda (`isci_sayisi=2`, `kuantum_ms=20`, `baglam_ms=5`, `yaslanma_ms=50`) etkiler `bitis_ms` anında işlendiği için politika seçimi 4 talebin (`#1`, `#3`, `#4`, `#5`) sonucunu değiştirmiştir:

| Politika | Toplam Süre (ms) | Toplam Bekleme (ms) | En Uzun Bekleme (ms) | Bağlam Değişimi | Kabul (`TAMAM`) | Red (`RED`) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| `FCFS` | 105 | 195 | 40 | 6 | 5 | 3 |
| `SJF` | 100 | 140 | 60 | 6 | 4 | 4 |
| `ONCELIK` | 100 | 210 | 50 | 6 | 5 | 3 |
| `RR` | 105 | 225 | 55 | 9 | 5 | 3 |

[testler/senaryolar/](testler/senaryolar/) dizinindeki dört ek test senaryosunda elde edilen sonuçlar:

| Senaryo | Talep | `FCFS` Bekleme / `TAMAM` | `SJF` Bekleme / `TAMAM` | `ONCELIK` Bekleme / `TAMAM` | `RR` Bekleme / `TAMAM` | Değişen | Replay Durumu |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `yaslanma_ve_oncelik` | 4 | 315 ms / 2 | 110 ms / 2 | 320 ms / 2 | 160 ms / 2 | 0 / 4 | Geçti |
| `paket_ve_hatalar` | 8 | 115 ms / 3 | 88 ms / 3 | 115 ms / 3 | 133 ms / 3 | 0 / 8 | Geçti |
| `canli_yaris` | 12 | 67 ms / 3 | 67 ms / 3 | 67 ms / 3 | 67 ms / 3 | 0 / 12 | Geçti (canlıda 3-9 `TAMAM`) |
| `yogun_yuk` | 25 | 1108 ms / 13 | 919 ms / 11 | 1213 ms / 11 | 1395 ms / 15 | 13 / 25 | Geçti |

---

## 7. Depo Yapısı

| Yol | Açıklama |
| :--- | :--- |
| [rezervasyon/](rezervasyon/) | Çekirdek simülasyon ve canlı eşzamanlılık paketi (`model.py`, `kurallar.py`, `politikalar.py`, `simulasyon.py`, `canli.py`, `replay.py`, `cikti.py`, `__main__.py`) |
| [web/](web/) | `ThreadingHTTPServer` REST API (`sunucu.py`) ve tarayıcı statik dosyaları (`static/index.html`, `static/css/app.css`, `static/js/`) |
| [calistir.sh](calistir.sh) / [calistir.bat](calistir.bat) | Linux/macOS ve Windows CLI çalıştırma betikleri |
| [arayuz.sh](arayuz.sh) / [arayuz.bat](arayuz.bat) | Linux/macOS ve Windows web sunucusu başlatma betikleri |
| [dogrula.py](dogrula.py) | Özyinelemeli JSONL karşılaştırıcı ve `K9-5` replay doğrulayıcısı |
| [ornekler/ornek/](ornekler/ornek/) | 8 taleplik referans senaryo dosyaları (`baslangic.json`, `talepler.jsonl`, `beklenen_sonuclar.jsonl`) |
| [testler/](testler/) | 72 otomatik test (`test_kurallar.py`, `test_simulasyon.py`, `test_ornek.py`, `test_canli.py`, `test_api.py`, `yardimci.py`) ve `senaryolar/` altındaki 4 özel test senaryosu |
| [README.md](README.md) / [README.tr.md](README.tr.md) | İngilizce ve Türkçe proje belgeleri |
