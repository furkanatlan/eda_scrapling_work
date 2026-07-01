# -*- coding: utf-8 -*-
"""
config.py
=========
Tüm pipeline'ın tek merkezî ayar dosyası. Her aşama (stage1..stage5) yollarını,
model isimlerini ve kategorileri BURADAN okur. Böylece bir şeyi değiştirmek
istediğinde tek dosyaya dokunman yeterli olur.

Değiştirmen gereken kritik yerler "# >>> DÜZENLE" ile işaretlendi.
"""

from pathlib import Path

# ----------------------------------------------------------------------------
# 1) YOL AYARLARI
# ----------------------------------------------------------------------------
BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
CACHE_DIR = BASE_DIR / ".scrapling_cache"   # adaptive selektör önbelleği
LOG_DIR = BASE_DIR / "logs"

for _d in (DATA_DIR, CACHE_DIR, LOG_DIR):
    _d.mkdir(parents=True, exist_ok=True)

# Aşamalar arası veri dosyaları (her aşama bir öncekini okur, kolon ekleyip yazar)
RAW_CSV       = DATA_DIR / "01_raw_reviews.csv"        # stage1 çıktısı
FILTERED_CSV  = DATA_DIR / "02_filtered_reviews.csv"   # stage2 çıktısı (dil filtresi)
SENTIMENT_CSV = DATA_DIR / "03_sentiment_reviews.csv"  # stage3 çıktısı (duygu)
ENRICHED_CSV  = DATA_DIR / "04_enriched_reviews.csv"   # stage4 çıktısı (konu + çeviri)

# CSV'leri Excel Türkçe karakterleri düzgün açsın diye utf-8-sig kullanıyoruz
CSV_ENCODING = "utf-8-sig"

# Aşamalar arasında taşınan standart kolon şeması
SCHEMA = [
    "review_id",     # kaynak+içerikten üretilen benzersiz hash
    "source",        # örn. "google", "trustpilot", "sikayetvar"
    "source_url",    # yorumun/işletmenin URL'i
    "author",        # yorumu yazan (varsa)
    "rating",        # kaynaktaki yıldız/puan (varsa, 1-5)
    "date",          # yorum tarihi (ISO string, varsa)
    "text",          # yorum metni (ham)
]

# ----------------------------------------------------------------------------
# 2) DİL AYARLARI (STAGE 2)
# ----------------------------------------------------------------------------
# lingua dil kodları. Başlangıç: Bulgarca + Romence. İleride "en","de","el" ekle.
TARGET_LANGUAGES = ["bg", "ro"]     # >>> DÜZENLE (yeni dil eklemek için)
LANG_MIN_CONFIDENCE = 0.55          # bu güvenin altındaki tahminleri "belirsiz" say
MIN_TEXT_LEN = 12                   # bu karakter sayısından kısa yorumları at

# ----------------------------------------------------------------------------
# 3) DUYGU ANALİZİ AYARLARI (STAGE 3)
# ----------------------------------------------------------------------------
# Çok dilli, 3 sınıflı (negative/neutral/positive) hazır model — bg ve ro dahil
# 100+ dilde çalışır. Eğitim verisi hazırlamana gerek yok.
SENTIMENT_MODEL = "cardiffnlp/twitter-xlm-roberta-base-sentiment"

# Modelin ham etiketlerini bizim Türkçe kategorilere eşliyoruz
SENTIMENT_LABEL_MAP = {
    "negative": "olumsuz",
    "neutral":  "notr",
    "positive": "olumlu",
}

# ----------------------------------------------------------------------------
# 4) KONU / SEBEP ÇIKARIMI AYARLARI (STAGE 4)
# ----------------------------------------------------------------------------
# Olumsuz yorumların NEDEN olumsuz olduğunu bulmak için "zero-shot" sınıflandırma.
# Çok dilli NLI modeli; etiket için eğitim verisi gerektirmez.
ZEROSHOT_MODEL = "MoritzLaurer/mDeBERTa-v3-base-mnli-xnli"

# Yöneticinin karar destek panelinde göreceği ANA ALANLAR ve alt konuları.
# key: makine-dostu kod | "label": panelde görünen Türkçe ad
# | "domain": yöneticinin karar alanı | "hypothesis_labels": modele verilecek ipuçları
ASPECT_CATEGORIES = {
    "personel_ilgi": {
        "label": "Personel ilgisi ve iletişimi",
        "domain": "Personel",
        "hypothesis_labels": ["staff", "nurse", "doctor attitude", "rudeness", "communication"],
    },
    "bekleme_randevu": {
        "label": "Bekleme süresi ve randevu",
        "domain": "Süreç / Operasyon",
        "hypothesis_labels": ["waiting time", "appointment", "delay", "queue"],
    },
    "temizlik_hijyen": {
        "label": "Temizlik ve hijyen",
        "domain": "Altyapı / Tesis",
        "hypothesis_labels": ["cleanliness", "hygiene", "dirty rooms", "sanitation"],
    },
    "fiziki_altyapi": {
        "label": "Fiziki mekân ve altyapı",
        "domain": "Altyapı / Tesis",
        "hypothesis_labels": ["building condition", "equipment", "rooms", "facilities", "infrastructure"],
    },
    "konum_ulasim": {
        "label": "Konum ve ulaşım",
        "domain": "Coğrafi konum",
        "hypothesis_labels": ["location", "parking", "transportation", "hard to reach"],
    },
    "fiyat_fatura": {
        "label": "Fiyat ve faturalandırma",
        "domain": "Finans",
        "hypothesis_labels": ["price", "billing", "expensive", "overcharged", "cost"],
    },
    "tedavi_sonuc": {
        "label": "Tedavi kalitesi ve sonuç",
        "domain": "Klinik / Tıbbi",
        "hypothesis_labels": ["treatment quality", "medical outcome", "misdiagnosis", "care quality"],
    },
    "bilgilendirme": {
        "label": "Bilgilendirme ve şeffaflık",
        "domain": "Süreç / Operasyon",
        "hypothesis_labels": ["information", "transparency", "not informed", "confusing process"],
    },
}

# Zero-shot NLI için hipotez şablonu (İngilizce etiketlerle çapraz-dil çalışır)
ZEROSHOT_HYPOTHESIS_TEMPLATE = "This review is about {}."
# Bir yoruma birden fazla konu atanabilsin (multi-label) ve bu eşiği geçenler alınır
ASPECT_SCORE_THRESHOLD = 0.60

# ----------------------------------------------------------------------------
# 5) OPSİYONEL ÇEVİRİ (STAGE 4) — yönetici bg/ro yorumları Türkçe okusun diye
# ----------------------------------------------------------------------------
ENABLE_TRANSLATION = True           # >>> DÜZENLE (kapatmak için False)
TRANSLATION_TARGET = "tr"           # hedef dil

# ----------------------------------------------------------------------------
# 6) SCRAPING / KİBAR TOPLAMA AYARLARI (STAGE 1)
# ----------------------------------------------------------------------------
# "Bot gibi algılanmamak" = agresif değil, KİBAR ve gerçekçi davranmak demektir.
SCRAPE_MIN_DELAY = 3.0   # istekler arası minimum saniye
SCRAPE_MAX_DELAY = 7.0   # istekler arası maksimum saniye (aralıkta rastgele beklenir)
SCRAPE_MAX_PAGES = 25    # kaynak başına maksimum sayfa (güvenlik sınırı)
SCRAPE_RETRIES = 3       # başarısız istekte deneme sayısı
SCRAPE_HEADLESS = True   # StealthyFetcher gizli modda çalışsın
RESPECT_ROBOTS = True    # robots.txt'i kontrol et ve uyarı ver

# Proxy kullanacaksan buraya ekle (residential proxy önerilir). Boşsa proxy yok.
PROXIES: list[str] = [
    # "http://kullanici:parola@host:port",
]

# --- KAYNAK TANIMLARI -------------------------------------------------------
# Her kaynak bir "adapter" tipi ve o siteye özel selektörlerle tanımlanır.
# NOT: Selektörleri gerçek siteyi tarayıcının "İncele" aracıyla açıp DOLDURACAKSIN.
SOURCES = [
    # --- Örnek 1: Google yorumları (ToS-uyumlu, ÖNERİLEN yol: resmî API) ------
    {
        "name": "google",
        "adapter": "google_places_api",   # aşağıdaki GooglePlacesAdapter'ı kullanır
        "enabled": False,                  # >>> API anahtarını girince True yap
        "api_key": "GOOGLE_MAPS_API_KEY",  # >>> DÜZENLE
        "place_id": "ChIJ....",            # >>> İşletmenin Google Place ID'si
    },

    # --- Örnek 2: Genel bir yorum sitesi (Scrapling ile kibar scraping) ------
    {
        "name": "ornek_yorum_sitesi",
        "adapter": "scrapling_generic",
        "enabled": False,                  # >>> selektörleri doldurunca True yap
        # {page} sayfa numarasıyla değiştirilir:
        "list_url_template": "https://ornek-site.com/isletme/istestrella?page={page}",
        "start_page": 1,
        # Site yapısına göre DOLDUR (tarayıcıda İncele > Copy selector):
        "selectors": {
            "review_container": "div.review-card",        # her yorumu saran kutu
            "text":   ".review-text::text",               # yorum metni
            "author": ".review-author::text",             # yazar
            "rating": ".review-stars::attr(data-rating)", # puan
            "date":   ".review-date::attr(datetime)",     # tarih
            "next_page": "a.pagination-next::attr(href)", # sonraki sayfa (varsa)
        },
    },
]
