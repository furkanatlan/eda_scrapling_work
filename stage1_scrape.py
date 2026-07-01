# -*- coding: utf-8 -*-
"""
stage1_scrape.py
================
Yorumları toplar ve config.RAW_CSV dosyasına yazar.

İki adapter içerir:
  1) GooglePlacesAdapter  -> Google yorumları için RESMÎ API (ToS-uyumlu, ÖNERİLEN)
  2) ScraplingGenericAdapter -> Genel yorum siteleri için Scrapling (kibar scraping)

"Bot olarak algılanmamak" burada agresiflik DEĞİL, KİBARLIK ile sağlanır:
  - StealthyFetcher gerçek bir tarayıcı parmak izi kullanır (Cloudflare/Turnstile bypass)
  - İstekler arası rastgele 3-7 sn bekleme (polite_sleep)
  - robots.txt kontrolü
  - Sayfa başına üst sınır (SCRAPE_MAX_PAGES)
  - Adaptive selektörler: site tasarımı değişince selektörler kendini onarır

Çalıştırma:  python stage1_scrape.py
"""

from __future__ import annotations

import pandas as pd

import config
from utils import (get_logger, save_df, dedupe, clean_text,
                   make_review_id, polite_sleep, robots_allows)

log = get_logger("stage1")


# ============================================================================
# ADAPTER 1: Google Places API  (Google yorumları için DOĞRU yol)
# ============================================================================
class GooglePlacesAdapter:
    """
    Google Maps yorumlarını RESMÎ API üzerinden çeker. Bu yol ToS'a uygundur ve
    IP banlanma / bot algılanma riski yoktur. (API tek çağrıda ~5 yorum döndürür;
    daha fazlası için Places API 'reviews' alanı + sıralama parametreleri kullanılır.)
    """

    def __init__(self, source_cfg: dict):
        self.cfg = source_cfg
        self.name = source_cfg["name"]

    def collect(self) -> list[dict]:
        import requests  # sadece bu adapter kullanılırsa gerekir

        api_key = self.cfg["api_key"]
        place_id = self.cfg["place_id"]
        url = "https://maps.googleapis.com/maps/api/place/details/json"
        params = {
            "place_id": place_id,
            "fields": "reviews",
            "reviews_sort": "newest",
            "language": "",          # dil filtresi Stage 2'de yapılır
            "key": api_key,
        }
        rows: list[dict] = []
        try:
            resp = requests.get(url, params=params, timeout=20)
            resp.raise_for_status()
            reviews = resp.json().get("result", {}).get("reviews", [])
            for r in reviews:
                text = clean_text(r.get("text", ""))
                if not text:
                    continue
                rows.append({
                    "source": self.name,
                    "source_url": f"https://www.google.com/maps/place/?q=place_id:{place_id}",
                    "author": r.get("author_name", ""),
                    "rating": r.get("rating", ""),
                    "date": r.get("relative_time_description", ""),
                    "text": text,
                })
            log.info("[google] %d yorum alındı (API).", len(rows))
        except Exception as e:
            log.error("[google] API hatası: %s", e)
        return rows


# ============================================================================
# ADAPTER 2: Scrapling Generic  (genel yorum siteleri için kibar scraping)
# ============================================================================
class ScraplingGenericAdapter:
    """
    Selektör tabanlı, sayfalı bir yorum sitesini Scrapling StealthySession ile
    kibarca tarar. Selektörleri config.SOURCES içindeki 'selectors' bölümünden alır.
    """

    def __init__(self, source_cfg: dict):
        self.cfg = source_cfg
        self.name = source_cfg["name"]
        self.sel = source_cfg["selectors"]

    def _extract_field(self, review_el, selector: str) -> str:
        """
        Bir yorum elementinden tek bir alanı güvenli şekilde çıkarır.
        Scrapling 0.4.x'te 'css_first' YOKTUR; css(...).get() kullanılır.
        Selektör ::text veya ::attr(...) içermeli (config'te öyle tanımlı).
        """
        if not selector:
            return ""
        try:
            val = review_el.css(selector).get()   # ilk eşleşmenin metni/attr değeri
            return clean_text(val) if val else ""
        except Exception:
            return ""

    def collect(self) -> list[dict]:
        # Scrapling'i sadece bu adapter kullanılırsa import et
        from scrapling.fetchers import StealthySession

        rows: list[dict] = []
        # Adaptive selektörleri aç: site tasarımı değişirse selektörler onarılır
        first_url = self.cfg["list_url_template"].format(page=self.cfg.get("start_page", 1))
        if not robots_allows(first_url):
            log.warning("[%s] robots.txt izin vermiyor; bu kaynağı atlıyorum.", self.name)
            return rows

        proxy = config.PROXIES[0] if config.PROXIES else None

        with StealthySession(headless=config.SCRAPE_HEADLESS,
                             solve_cloudflare=True) as session:
            page_no = self.cfg.get("start_page", 1)
            pages_done = 0

            while pages_done < config.SCRAPE_MAX_PAGES:
                url = self.cfg["list_url_template"].format(page=page_no)
                log.info("[%s] Sayfa %d çekiliyor: %s", self.name, page_no, url)
                try:
                    page = session.fetch(
                        url,
                        network_idle=True,
                        proxy=proxy,
                        retries=config.SCRAPE_RETRIES,
                    )
                except Exception as e:
                    log.error("[%s] Sayfa çekilemedi (%s). Duruyorum.", self.name, e)
                    break

                # auto_save=True ilk çalıştırmada selektör yolunu önbelleğe kaydeder.
                # Selektör tutmazsa (site tasarımı değişmişse) adaptive=True ile
                # elementi benzerlik algoritmasıyla yeniden bulmayı dener.
                containers = page.css(self.sel["review_container"], auto_save=True)
                if not containers:
                    containers = page.css(self.sel["review_container"], adaptive=True)
                if not containers:
                    log.info("[%s] Sayfa %d'de yorum bulunamadı, bitiriyorum.", self.name, page_no)
                    break

                for el in containers:
                    text = self._extract_field(el, self.sel.get("text", ""))
                    if not text:
                        continue
                    rows.append({
                        "source": self.name,
                        "source_url": url,
                        "author": self._extract_field(el, self.sel.get("author", "")),
                        "rating": self._extract_field(el, self.sel.get("rating", "")),
                        "date":   self._extract_field(el, self.sel.get("date", "")),
                        "text":   text,
                    })

                pages_done += 1
                page_no += 1
                polite_sleep()   # <-- kibarlık: sunucuyu yormadan bekle

        log.info("[%s] Toplam %d yorum toplandı.", self.name, len(rows))
        return rows


# ============================================================================
# ADAPTER SEÇİCİ
# ============================================================================
ADAPTERS = {
    "google_places_api": GooglePlacesAdapter,
    "scrapling_generic": ScraplingGenericAdapter,
}


def run() -> pd.DataFrame:
    all_rows: list[dict] = []

    active_sources = [s for s in config.SOURCES if s.get("enabled")]
    if not active_sources:
        log.warning(
            "config.SOURCES içinde 'enabled': True olan kaynak yok!\n"
            "  -> Google için API anahtarı+place_id gir ve enabled=True yap, VEYA\n"
            "  -> scrapling_generic kaynağının selektörlerini doldurup enabled=True yap.\n"
            "Test amaçlı, örnek bir yorum seti üretiyorum (data akışını görebilesin diye)."
        )
        all_rows = _demo_rows()
    else:
        for src in active_sources:
            adapter_cls = ADAPTERS.get(src["adapter"])
            if adapter_cls is None:
                log.error("Bilinmeyen adapter: %s", src["adapter"])
                continue
            all_rows.extend(adapter_cls(src).collect())

    # DataFrame'e çevir, id üret, tekrarları temizle, şemaya oturt
    df = pd.DataFrame(all_rows)
    if df.empty:
        log.error("Hiç yorum toplanamadı.")
        return df

    df["text"] = df["text"].map(clean_text)
    df = df[df["text"].str.len() >= config.MIN_TEXT_LEN].copy()
    df["review_id"] = df.apply(
        lambda r: make_review_id(r["source"], r["text"], str(r.get("author", ""))), axis=1)
    df = dedupe(df, key="review_id")

    # Şemadaki kolonların hepsini garanti et
    for col in config.SCHEMA:
        if col not in df.columns:
            df[col] = ""
    df = df[config.SCHEMA]

    save_df(df, config.RAW_CSV)
    return df


def _demo_rows() -> list[dict]:
    """Kaynak yokken pipeline'ı uçtan uca test etmen için küçük çok dilli set."""
    demo = [
        # (source, author, rating, text)  -- bg = Bulgarca, ro = Romence, +gürültü
        ("demo", "Ivan",   "2", "Персоналът беше груб и не ни обърнаха внимание."),
        ("demo", "Maria",  "5", "Много чисто и модерно, лекарите бяха страхотни!"),
        ("demo", "Georgi", "1", "Чакахме три часа за час, а после сметката беше огромна."),
        ("demo", "Andrei", "2", "Personalul a fost nepoliticos, nimeni nu ne-a ajutat."),
        ("demo", "Elena",  "4", "Locatie buna, usor de gasit, dar parcarea e mica."),
        ("demo", "Radu",   "1", "Cladirea era veche si camerele nu erau curate."),
        ("demo", "Ana",    "3", "A fost ok, dar timpul de asteptare a fost lung."),
        ("demo", "John",   "5", "Great hospital, very clean and professional staff."),  # en -> stage2 eler
    ]
    rows = []
    for source, author, rating, text in demo:
        rows.append({"source": source, "source_url": "https://demo.local",
                     "author": author, "rating": rating, "date": "", "text": text})
    return rows


if __name__ == "__main__":
    run()
