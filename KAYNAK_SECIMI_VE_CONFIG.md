# Veri Kaynağı Seçimi ve `config.py` Düzenleme Rehberi

Bu belge, yorumların web'de nerede olduğunu ve `config.py` içindeki `SOURCES`
listesini bu kaynaklara göre **nereden, nasıl** düzenleyeceğini anlatır.
Değiştirilen **tek dosya `config.py`, tek yer `SOURCES` listesidir.**
`stage1_scrape.py` bu ayarları okuyup çalışır; ona dokunmana gerek yok.

---

## 1. İstestrella'nın yorumları web'de fiilen nerede?

İstestrella bir **sağlık turizmi / estetik-diş kliniğidir** ve uluslararası
hasta kabul eder (TR, BG, US, PL, RO, MD, IT, FR, DE). Bulgar ve Romen hastalar
tam da hedef kitle olduğu için **bg/ro** dil tercihi mantıklıdır.

Yorumların bulunduğu üç yer:

| Kaynak | Dil | Durum |
|--------|-----|-------|
| **Google Haritalar / Google İşletme** | Uluslararası (bg/ro var) | Asıl kaynak. Scrape ToS'a aykırı → **resmî API** ile çekilir. |
| **Trustpilot** | Uluslararası, çok dilli (bg/ro var) | Scraping/API'ye uygun. |
| **Şikayetvar** (`sikayetvar.com/istestrella-clinic`) | Türkçe | bg/ro filtresinden geçmez → **şimdilik kapsam dışı**. |

**Sonuç:** bg/ro için iki gerçekçi kaynak → **Google (API ile)** ve
**Trustpilot (scraping ile)**.

## 2. Hangi alanları çekiyoruz?

Şemadaki beş alan:

- `text` — yorum metni (analizin asıl girdisi)
- `author` — yazar
- `rating` — puan
- `date` — tarih
- `source_url` — yorumun/işletmenin adresi

---

## Yol 1 — Google yorumları (Places API, ÖNERİLEN)

Burada **selektör yok**; sadece iki değer girersin. `config.py` içinde şu bloğu bul:

```python
    {
        "name": "google",
        "adapter": "google_places_api",
        "enabled": False,                  # >>> API anahtarını girince True yap
        "api_key": "GOOGLE_MAPS_API_KEY",  # >>> DÜZENLE
        "place_id": "ChIJ....",            # >>> İşletmenin Google Place ID'si
    },
```

Şununla değiştir:

```python
    {
        "name": "google",
        "adapter": "google_places_api",
        "enabled": True,                                   # açtık
        "api_key": "AIzaSy...senin-gerçek-anahtarın...",   # Google Cloud'dan
        "place_id": "ChIJ...istestrella'nın-id'si...",     # aşağıdan bulunur
    },
```

**`api_key` nereden:** [Google Cloud Console](https://console.cloud.google.com/)
→ yeni proje → **Places API**'yi etkinleştir → "Kimlik Bilgileri" →
"API anahtarı oluştur". (Aylık ücretsiz kotası var; kliniğin faturalandırma
hesabı gerekebilir.)

**`place_id` nereden:**
[Place ID Finder](https://developers.google.com/maps/documentation/places/web-service/place-id)
sayfasında haritada **"İstestrella"** ara → çıkan `ChIJ...` kodunu kopyala.

Çalıştır ve kontrol et:
```bash
python stage1_scrape.py
```
`data/01_raw_reviews.csv` oluşur.

> **Sınır:** Places API tek çağrıda ~5 yorum döndürür. Daha geniş kapsam için
> Trustpilot'a veya lisanslı bir SERP sağlayıcısına (SerpAPI vb.) geç.

---

## Yol 2 — Trustpilot (Scrapling ile scraping)

Burada selektör girersin. `config.py` içinde şu örnek bloğu bul:

```python
    {
        "name": "ornek_yorum_sitesi",
        "adapter": "scrapling_generic",
        "enabled": False,
        "list_url_template": "https://ornek-site.com/isletme/istestrella?page={page}",
        "start_page": 1,
        "selectors": {
            "review_container": "div.review-card",
            "text":   ".review-text::text",
            "author": ".review-author::text",
            "rating": ".review-stars::attr(data-rating)",
            "date":   ".review-date::attr(datetime)",
            "next_page": "a.pagination-next::attr(href)",
        },
    },
```

Şununla değiştir (Trustpilot'un `data-*` attribute'ları class isimlerinden
daha kararlıdır, o yüzden onları kullanıyoruz):

```python
    {
        "name": "trustpilot",
        "adapter": "scrapling_generic",
        "enabled": True,
        # İşletmenin Trustpilot URL'ini kendi sayfasıyla değiştir:
        "list_url_template": "https://www.trustpilot.com/review/istestrella.com?page={page}",
        "start_page": 1,
        "selectors": {
            "review_container": "article[data-service-review-card-paper]",
            "text":   "[data-service-review-text-typography]::text",
            "author": "[data-consumer-name-typography]::text",
            "rating": "[data-service-review-rating] img::attr(alt)",
            "date":   "time::attr(datetime)",
        },
    },
```

### ÖNEMLİ: Selektörleri DevTools ile doğrula

Bu selektörler güçlü bir başlangıç noktasıdır, ama Trustpilot yapısını zaman
zaman değiştirir. Gerçek sayfada mutlaka doğrula:

1. İşletmenin Trustpilot sayfasını Chrome'da aç.
2. Bir yorumun üzerine sağ tıkla → **İncele** (Inspect).
3. Yorumu saran **en dış kutuyu** bul (genelde bir `<article>`). Üstüne
   geldiğinde tüm yorum kartı vurgulanıyorsa doğru kutudur → `review_container`.
4. Aynı kart içinde metin, yazar, yıldız ve tarih elementlerini tek tek bul;
   her birinin `data-...` attribute'unu veya class'ını `selectors`'a yaz.

### Notlar

- `rating` selektöründeki `img::attr(alt)` sana `"Rated 2 out of 5 stars"` gibi
  bir metin getirir. Puanı sayıya çevirmek ileride küçük bir ayrıştırma ister;
  şimdilik ham hâliyle CSV'ye düşmesi yeterli — analizin asıl girdisi `text`.
- Trustpilot JS ile render edilir; `StealthyFetcher` bunu zaten hallediyor.
- Sayfalama `?page=2`, `?page=3` şeklinde ilerler; `{page}` bunu otomatik yapar.

Çalıştır ve kontrol et:
```bash
python stage1_scrape.py
head -n 3 data/01_raw_reviews.csv
```

---

## Özet

- **Tek düzenleme dosyası:** `config.py` → **`SOURCES`** listesi.
- **Google:** iki değer (`api_key` + `place_id`), `enabled: True`.
- **Trustpilot:** beş selektör + `list_url_template`, `enabled: True`.
- İkisini birden açarsan Scrapling ikisini de toplar; `review_id` ile tekrarları
  otomatik temizler.

## ToS / erişim hatırlatması

Klinikte çalıştığın için kurumun muhtemelen **kendi Google İşletme Profili** ve
**Trustpilot Business** hesabı vardır. Bu hesaplardan resmî API / dışa aktarma
erişimi istersen hem selektörle uğraşmazsın hem de tamamen ToS-uyumlu olursun.
Scraping'i yalnızca bu erişimlerin olmadığı kaynaklar için sakla.
