# İstestrella Sağlık Grubu — Yorum Analizi ve Karar Destek Sistemi
## Yol Haritası (Mimari + Teknoloji Gerekçeleri + Aşamalar)

Bu belge, "web'deki yorumları topla → dile göre süz → duygu ve konuya göre madencilik yap → yöneticiye karar destek sistemi sun" görevinin uçtan uca, modern ve sürdürülebilir bir mimarisini tanımlar. Her aşamada **hangi teknolojiyi neden seçtiğimiz** açıkça yazılıdır.

---

## 0. Büyük Resim: Mimari

Sistem, birbirine CSV dosyalarıyla bağlı **5 bağımsız aşamadan** oluşan bir hat (pipeline) olarak tasarlandı. Her aşama bir öncekinin çıktısını okur, kendi kolonlarını ekler ve bir sonrakine devreder.

```
[Web / API]
    │
    ▼
(1) SCRAPING ───────► 01_raw_reviews.csv        (Scrapling)
    │                     review_id, source, author, rating, date, text
    ▼
(2) DİL FİLTRESİ ───► 02_filtered_reviews.csv   (lingua)
    │                     + lang, lang_confidence         [sadece bg, ro]
    ▼
(3) DUYGU ANALİZİ ──► 03_sentiment_reviews.csv  (XLM-RoBERTa)
    │                     + sentiment {olumlu/olumsuz/notr}, sentiment_score
    ▼
(4) KONU ÇIKARIMI ──► 04_enriched_reviews.csv   (mDeBERTa zero-shot + çeviri)
    │                     + aspects, aspect_primary, aspect_labels, text_tr
    ▼
(5) KARAR DESTEK ───► Streamlit paneli          (Streamlit + Plotly)
                          Yönetici içgörüleri, öneri özeti
```

**Neden bu "aşamalı CSV" tasarımı?**
Bir aşamada hata çıkarsa baştan başlamazsın; ör. scraping bir kez yapılır, sonra modelleri istediğin kadar yeniden çalıştırırsın (`--from 3`). Ayrıca her ara ürün denetlenebilir/açıklanabilir olur — bu, akademik ve kurumsal raporlamada büyük avantajdır.

---

## Aşama 1 — Veri Toplama (Scraping)

**Amaç:** Şirketle ilgili tüm yorumları toplayıp `01_raw_reviews.csv`'ye yazmak.

**Seçilen teknoloji: Scrapling — Neden?**
- **Adaptif ayrıştırma (self-healing):** Yorum siteleri tasarımını sık değiştirir. Scrapling `auto_save=True` + `adaptive=True` ile selektör yollarını öğrenir; site değişince elementi benzerlik algoritmasıyla yeniden bulur. Klasik BeautifulSoup/Selenium kurulumunda her tasarım değişikliğinde kodu elle düzeltmen gerekir — Scrapling bunu ortadan kaldırır.
- **Yerleşik stealth (`StealthyFetcher`):** Gerçek bir tarayıcı parmak izi üretir, Cloudflare Turnstile/Interstitial'ı otomatik geçer, WebRTC/canvas parmak izi sızıntılarını engeller. "Bot olarak algılanmama" ihtiyacının tam karşılığı budur.
- **Hız + oturum + proxy:** HTTP `Fetcher` (hızlı) → `StealthyFetcher` (korumalı siteler) → `DynamicFetcher` (JS ağırlıklı) kademesi; `StealthySession` ile çerez/oturum sürekliliği; yerleşik `ProxyRotator`.

### "Bot olarak algılanmamak" hakkında — önemli ve dürüst not

Senin aktardığın "bot algılanması şirketin Google görünürlüğünü düşürür" bilgisi teknik olarak **yanlış bir aktarımdır**. Sen *başka sitelerdeki* yorumları çekiyorsun; bu, İstestrella'nın *kendi* Google sıralamasını etkilemez. Google sıralaması, senin bir yorum sitesinde bot gibi görünmenden etkilenmez.

Bot olarak algılanmamak yine de **gerçek ve haklı** bir hedeftir, ama sebebi farklıdır:
- Agresif scraping → **IP ban / geçici engel** → veri akışının durması.
- Hedef sitenin **Kullanım Şartları (ToS)** ihlali → hukuki risk.
- Sunucuya aşırı yük → etik dışı ve engellenebilir davranış.

Bu yüzden yaklaşımımız **"gizlenmek" değil, "kibar olmak"tır**:
1. İstekler arası **rastgele 3–7 sn** bekleme (`polite_sleep`).
2. **robots.txt kontrolü** (`RESPECT_ROBOTS`).
3. Sayfa başına **üst sınır** (`SCRAPE_MAX_PAGES`).
4. `StealthyFetcher` ile gerçekçi tarayıcı davranışı (agresif istek seli değil).

### ToS-uyumlu öncelik: Önce resmî API

**En sağlam ve yasal yol, mümkün olan yerde resmî API kullanmaktır.** Kod bunu destekler:
- **Google yorumları:** `GooglePlacesAdapter` — Google Places API üzerinden (ToS-uyumlu, ban riski yok). API tek çağrıda sınırlı yorum döndürür; daha geniş kapsam gerekiyorsa SerpAPI/Bright Data gibi *lisanslı* SERP sağlayıcıları düşünülür.
- **Trustpilot vb.:** Çoğunun resmî API'si vardır; öncelik onlarda olmalı.
- **API'si olmayan yerel yorum siteleri (BG/RO):** Ancak burada `ScraplingGenericAdapter` ile, robots.txt'e ve ToS'a uyarak kibar scraping yapılır.

### KVKK / veri gizliliği (sağlık bağlamı — atlanmamalı)

Yorumlar isim ve sağlıkla ilişkili ifadeler içerebilir; bu **kişisel veri** sayılabilir. Öneriler:
- Yazar adlarını üretimde **anonimleştir/pseudonimize et** (analiz için isim gerekmiyor).
- Ham metni yalnızca analiz süresince tut; raporlarda **toplulaştırılmış** sonuç paylaş.
- Kurumun KVKK sorumlusuyla veri işleme amacını netleştir (meşru menfaat/aydınlatma).

**Çıktı:** `data/01_raw_reviews.csv` → kolonlar: `review_id, source, source_url, author, rating, date, text`

---

## Aşama 2 — Dil Tespiti ve Filtreleme

**Amaç:** Sadece hedef dilleri tutmak. Başlangıç: **Bulgarca (`bg`)** ve **Romence (`ro`)**.

**Seçilen teknoloji: lingua — Neden?**
- Yorumlar **kısa metinlerdir**. `langdetect` gibi klasik araçlar kısa metinde tutarsızdır. lingua, kısa girdilerde olasılık temelli çalışıp çok daha isabetlidir.
- **Karışan dilleri ayırır:** Bulgarca ↔ Rusça/Sırpça (Kiril), Romence ↔ İtalyanca/İspanyolca gibi yakın dilleri güven skoruyla ayırt eder. Bu, "yanlışlıkla Rusça bir yorumu Bulgarca sanmak" hatasını azaltır.
- Güven eşiği (`LANG_MIN_CONFIDENCE`) altındaki tahminleri `unknown` işaretleyip veri kalitesini korur.

**Yeni dil eklemek** = `config.TARGET_LANGUAGES` listesine kod eklemek kadar basit (ör. `"en"`, `"de"`, `"el"`).

**Çıktı:** `data/02_filtered_reviews.csv` → `+ lang, lang_confidence`

---

## Aşama 3 — Duygu Analizi (3 Kategori)

**Amaç:** Her yorumu **olumlu / olumsuz / nötr** olarak sınıflandırmak (veri madenciliğinin sınıflandırma bileşeni).

**Seçilen teknoloji: `cardiffnlp/twitter-xlm-roberta-base-sentiment` — Neden?**
- **Çok dilli (XLM-RoBERTa tabanı):** Bulgarca ve Romence dahil 100+ dilde çalışır. Böylece her dil için ayrı model kurmana gerek kalmaz.
- **Doğrudan 3 sınıf:** Modelin çıktısı zaten negative/neutral/positive — senin istediğin üçlü yapı ile birebir örtüşür.
- **Sıfır eğitim maliyeti:** Etiketli veri toplamana/model eğitmene gerek yok; hazır (pretrained) gelir. Sözlük tabanlı (VADER vb.) yöntemlerden çok daha bağlam-duyarlıdır.
- **Alternatif/geliştirme:** İleride kuruma özel etiketli veri toplarsan bu modeli **fine-tune** edip isabeti artırabilirsin (bkz. Faz 2).

**Çıktı:** `data/03_sentiment_reviews.csv` → `+ sentiment, sentiment_score`

---

## Aşama 4 — Olumsuzluğun Sebebini Çıkarma (Konu/Aspect Madenciliği)

**Amaç:** Olumsuz bir yorumun **neden** olumsuz olduğunu bulmak (ör. "personel ilgisizliği", "uzun bekleme", "temizlik") ve bunu yöneticinin karar alanlarına bağlamak.

**Seçilen teknoloji: `MoritzLaurer/mDeBERTa-v3-base-mnli-xnli` (zero-shot) — Neden?**
- **Etiketli eğitim verisi gerektirmez:** Sen kategorileri (Personel, Altyapı, Konum, Finans, Bekleme, Tedavi, Bilgilendirme…) tanımlarsın; model her yorumu bunlara **eğitimsiz** atar. Bu, hızlı başlangıç için idealdir.
- **Çok dilli (XNLI):** Bulgarca/Romence yorumları doğrudan işler.
- **Çok etiketli (multi-label):** Bir yorum hem "personel" hem "bekleme" olabilir; eşik (`ASPECT_SCORE_THRESHOLD`) geçen tüm konular atanır.
- **Yönetici alanlarına eşleme:** Her kategori `config.ASPECT_CATEGORIES` içinde bir **karar alanına** (`domain`) bağlıdır: fiziki/coğrafi konum, personel, altyapı hizmetleri, finans... Panel bu alanları özetler.

**Neden yalnızca olumsuzlara uygulanıyor?** Yöneticinin eylem alması gereken yer olumsuz yorumlardır; hesaplama olumsuzlara odaklanınca hem anlamlı hem verimli olur. (İstersen olumlulara da "güçlü yön" analizi olarak açabilirsin.)

**Alternatif/geliştirme — BERTopic:** Kategorileri sen önceden bilmiyorsan, `BERTopic` ile **denetimsiz konu keşfi** yapıp ortaya çıkan konuları yönetici kategorilerine eşleyebilirsin (Faz 2). Zero-shot "bildiğin kategorilere ata", BERTopic "yeni kategori keşfet" içindir; ikisi birlikte güçlüdür.

**Opsiyonel çeviri:** `deep-translator` ile bg/ro yorumlar Türkçe'ye çevrilip `text_tr` kolonuna yazılır; böylece yönetici şikâyeti kendi dilinde okur. (`ENABLE_TRANSLATION`)

**Çıktı:** `data/04_enriched_reviews.csv` → `+ aspects, aspect_primary, aspect_labels, aspect_scores, text_tr`

---

## Aşama 5 — Karar Destek Sistemi (Yönetici Paneli)

**Amaç:** "Hangi kategorideki yorumlar hangi alanla ilgili?" sorusuna görsel, eyleme dönük cevap.

**Seçilen teknoloji: Streamlit + Plotly — Neden?**
- **Streamlit:** Saf Python ile, ayrı bir frontend (React vb.) yazmadan interaktif panel. Senin iş akışın Python ağırlıklı; en hızlı ve sürdürülebilir yol budur. Filtreler, tablo, indirme butonu birkaç satırda gelir.
- **Plotly:** İnteraktif (hover, zoom) modern grafikler.

**Panel neyi gösterir?**
- **KPI'lar:** toplam yorum, olumlu/nötr/olumsuz yüzdeleri.
- **Duygu dağılımı** ve **duygu × kaynak** kırılımı.
- **Olumsuzluk hangi konudan/alandan geliyor?** (yönetici için en kritik görsel).
- **Otomatik öneri özeti:** "En çok olumsuzluk *Personel* alanından geliyor; öncelikli iyileştirme burada olmalı."
- Çeviriyle **filtrelenebilir yorum tablosu** ve CSV indirme.

**Geliştirme (Faz 3):** LLM ile her alan için "yönetici brief"i otomatik üretilebilir (kök-neden özeti + öneri).

---

## Kurulum ve Çalıştırma

```bash
# 1) Bağımlılıklar
pip install -r requirements.txt
scrapling install            # Scrapling tarayıcılarını indirir (stealth için şart)

# 2) config.py içinde kaynakları ayarla:
#    - Google için: api_key + place_id gir, enabled=True
#    - Genel site için: selectors doldur, enabled=True
#    (Hiçbiri açık değilse pipeline DEMO verisiyle uçtan uca çalışır.)

# 3) Tüm hattı çalıştır
python run_pipeline.py

# Sadece belli aşamalar (scraping'i tekrarlamadan modelleri yeniden çalıştır):
python run_pipeline.py --from 3

# 4) Karar destek panelini aç
streamlit run stage5_dashboard.py
# veya:
python run_pipeline.py --dashboard
```

> **Performans notu:** 3. ve 4. aşamalar transformer modelleri kullanır. `torch` CUDA sürümünü kurarsan çok hızlanır; CPU'da da çalışır ama yavaştır.

---

## Genişletme Yol Haritası (Fazlar)

**Faz 1 — MVP (bu repo):** Scraping → bg/ro filtre → 3-sınıf duygu → zero-shot konu → Streamlit KDS. Demo veriyle bugün çalışır.

**Faz 2 — İsabet artırma:**
- Kuruma özel küçük etiketli set toplayıp duygu modelini **fine-tune** et.
- **BERTopic** ile denetimsiz konu keşfi ekle; yeni şikâyet temalarını yakala.
- Puan (rating) ile model tahminini çapraz doğrula (kalite kontrol).

**Faz 3 — Operasyonelleştirme:**
- **Zamanlanmış çalıştırma** (cron/Airflow): haftalık otomatik toplama + trend grafiği.
- **Veritabanı** (PostgreSQL) — CSV yerine kalıcı depolama, tarihsel trend.
- **LLM özet katmanı:** her alan için otomatik yönetici brief'i.
- **Uyarı sistemi:** belirli bir alanda olumsuzluk eşiği aşılınca e-posta/Slack bildirimi.

---

## Kalite ve Etik Kontrol Listesi

- [ ] Her kaynak için robots.txt ve ToS kontrol edildi mi?
- [ ] Mümkün olan yerde resmî API tercih edildi mi?
- [ ] Yazar adları anonimleştirildi mi (KVKK)?
- [ ] Dil filtresinin isabeti örneklemle doğrulandı mı?
- [ ] Duygu tahminleri rating ile çapraz kontrol edildi mi?
- [ ] Model isimleri/sürümleri güncel mi (HuggingFace)?
- [ ] Panel sonuçları toplulaştırılmış (kişi ifşa etmeyen) mi?
