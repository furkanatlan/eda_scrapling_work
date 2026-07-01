# İstestrella — Yorum Analizi & Karar Destek Pipeline'ı

Web yorumlarını topla → dile göre süz (bg/ro) → duygu (olumlu/olumsuz/nötr) →
olumsuzluğun sebebini çıkar → yönetici karar destek paneli.

Detaylı mimari ve teknoloji gerekçeleri: **[YOL_HARITASI.md](./YOL_HARITASI.md)**

## Dosya haritası

| Dosya | Görev |
|------|-------|
| `config.py` | Tüm ayarlar (yollar, diller, modeller, kategoriler, kaynaklar) |
| `utils.py` | Ortak yardımcılar (log, CSV, kibar scraping, robots.txt) |
| `stage1_scrape.py` | Scrapling ile toplama (+ Google Places API adapteri) |
| `stage2_language.py` | lingua ile dil tespiti/filtre |
| `stage3_sentiment.py` | XLM-RoBERTa ile 3-sınıf duygu |
| `stage4_aspects.py` | mDeBERTa zero-shot ile konu çıkarımı + çeviri |
| `stage5_dashboard.py` | Streamlit karar destek paneli |
| `run_pipeline.py` | Hepsini sırayla çalıştıran orkestratör |

## Hızlı başlangıç

```bash
pip install -r requirements.txt
scrapling install          # stealth tarayıcıları indir

# config.py'de kaynak ayarlamadıysan bile DEMO veriyle çalışır:
python run_pipeline.py

streamlit run stage5_dashboard.py
```

## Aşamayı tek tek çalıştırma

```bash
python stage1_scrape.py        # veya:  python run_pipeline.py --only 1
python run_pipeline.py --from 3   # scraping'i tekrarlamadan modelleri yeniden çalıştır
```

## Nereyi düzenlemeliyim?
`config.py` içinde `# >>> DÜZENLE` ile işaretli yerler:
- **Kaynaklar** (`SOURCES`): Google `api_key`+`place_id`, ya da genel sitenin `selectors`'ı.
- **Diller** (`TARGET_LANGUAGES`): yeni dil eklemek için.
- **Kategoriler** (`ASPECT_CATEGORIES`): şikâyet konularını kurumuna göre uyarla.
