# Terminalde Baştan Sona Çalıştırma Sırası

Projeyi bir klasörde açtıktan sonra, terminali **o klasörde** aç ve komutları
**sırayla** çalıştır. WSL/Ubuntu içindir (senin ortamın).

---

## BÖLÜM 0 — Bir kereye mahsus kurulum

Bu bölümü **sadece ilk kez** yaparsın. Sonraki çalıştırmalarda atlarsın.

### 0.1 Sanal ortam oluştur ve aktifleştir
```bash
python3 -m venv .venv
source .venv/bin/activate
```
> Başarılıysa satır başında `(.venv)` görürsün.

### 0.2 Python bağımlılıklarını kur
```bash
pip install -r requirements.txt
```

### 0.3 (SADECE canlı scraping yapacaksan) stealth tarayıcıları indir
Google'ı **API** ile çekeceksen bu adıma GEREK YOK. Trustpilot gibi bir siteyi
**scrape** edeceksen gerekir:
```bash
scrapling install
```
> `[sudo] password for ...` sorarsa WSL kullanıcı parolanı yaz (ekranda görünmez,
> normaldir). DNS uyarısı (`W: Failed to fetch ...`) çıkarsa önemli değildir;
> tarayıcı yine kurulur.

### 0.4 (SADECE scraping yapacaksan) stealth tarayıcı testi
```bash
python -c "from scrapling.fetchers import StealthyFetcher; p = StealthyFetcher.fetch('https://example.com'); print('Basarili:', p.css('h1::text').get())"
```
> `Basarili: Example Domain` görürsen tarayıcı hazır demektir.

---

## BÖLÜM 1 — Her çalıştırmada yapılacaklar

### 1.1 Ortamı aktifleştir (yeni terminal açtıysan)
```bash
source .venv/bin/activate
```

### 1.2 Veri kaynağını ayarla (opsiyonel ama gerçek veri için şart)
`config.py` içindeki `SOURCES` listesini düzenle.
Detaylar: **KAYNAK_SECIMI_VE_CONFIG.md**
- Google için: `api_key` + `place_id` gir, `enabled: True`.
- Trustpilot için: selektörleri doldur, `enabled: True`.

> Hiçbir kaynağı açmazsan pipeline **DEMO veriyle** çalışır (akışı test etmek için).

---

## BÖLÜM 2 — Pipeline'ı çalıştır

### Seçenek A — Hepsini tek komutla (en pratik)
```bash
python run_pipeline.py
```
Bu, 1→4 aşamalarını sırayla çalıştırır ve `data/` içine 4 CSV üretir.

> **İlk çalıştırmada** stage3 ve stage4 transformer modellerini indirir
> (internet + birkaç dakika + ~1-2 GB). Bu tek seferliktir; sonraki
> çalıştırmalarda önbellekten gelir.

### Seçenek B — Aşama aşama (her adımı ayrı görmek istersen)
```bash
python stage1_scrape.py      # -> data/01_raw_reviews.csv     (toplama)
python stage2_language.py    # -> data/02_filtered_reviews.csv (bg/ro filtre)
python stage3_sentiment.py   # -> data/03_sentiment_reviews.csv (duygu)
python stage4_aspects.py     # -> data/04_enriched_reviews.csv (konu + çeviri)
```
> **Sırayı bozma:** her aşama bir öncekinin CSV'sini okur.

---

## BÖLÜM 3 — Karar destek panelini aç
```bash
streamlit run stage5_dashboard.py
```
> Tarayıcıda otomatik açılır (genelde http://localhost:8501).
> **Dikkat:** paneli `python` ile DEĞİL, `streamlit run` ile başlat.

Alternatif — pipeline bitince paneli otomatik aç:
```bash
python run_pipeline.py --dashboard
```

---

## Sık kullanılan kısayollar

```bash
# Scraping'i tekrarlamadan sadece modelleri yeniden çalıştır
# (ör. config.ASPECT_CATEGORIES'i değiştirdiysen):
python run_pipeline.py --from 3

# Sadece tek bir aşamayı çalıştır:
python run_pipeline.py --only 4

# Toplanan ham veriye hızlı bak:
head -n 5 data/01_raw_reviews.csv

# Kaç yorum toplandı / filtrelendi (satır sayısı):
wc -l data/*.csv
```

---

## Tipik ilk kullanım (kopyala-yapıştır sıralı)

İlk kez, DEMO veriyle akışı görmek için:
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python run_pipeline.py
streamlit run stage5_dashboard.py
```

Gerçek Trustpilot verisiyle:
```bash
source .venv/bin/activate
scrapling install                 # (ilk kez, bir defa)
# ... config.py'de trustpilot kaynağını doldur (enabled: True) ...
python run_pipeline.py
streamlit run stage5_dashboard.py
```

---

## Sorun giderme

| Belirti | Çözüm |
|--------|-------|
| `source: command not found` | Windows PowerShell'desin. WSL'e geç ya da `.venv\Scripts\Activate.ps1` kullan. |
| `Python bulunamadı` (Windows) | `python3` yerine `python` kullan ya da python.org'dan "Add to PATH" ile kur. |
| `css_first' object has no attribute` | Güncel `stage1_scrape.py`'yi kullandığından emin ol (0.4.9 uyumlu). |
| `Beklenen girdi bulunamadı` | Önceki aşamayı çalıştırmadın. Sırayı takip et ya da `run_pipeline.py` kullan. |
| Model indirme çok yavaş | İlk seferdir, normaldir. GPU'da `torch` CUDA sürümü hızlandırır. |
| Hiç yorum toplanmadı | `config.py`'de kaynak `enabled: True` mi? Selektörler doğru mu? (DevTools ile doğrula) |
