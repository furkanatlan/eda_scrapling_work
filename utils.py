# -*- coding: utf-8 -*-
"""
utils.py
========
Tüm aşamaların paylaştığı yardımcı fonksiyonlar: loglama, CSV oku/yaz,
metin temizleme, benzersiz id üretimi, robots.txt kontrolü ve kibar bekleme.
"""

from __future__ import annotations

import hashlib
import logging
import random
import re
import time
from pathlib import Path
from urllib.parse import urlparse
from urllib import robotparser

import pandas as pd

import config


# ----------------------------------------------------------------------------
# Loglama
# ----------------------------------------------------------------------------
def get_logger(name: str) -> logging.Logger:
    """Hem ekrana hem logs/ klasörüne yazan bir logger döndürür."""
    logger = logging.getLogger(name)
    if logger.handlers:          # tekrar kurulmasını engelle
        return logger
    logger.setLevel(logging.INFO)
    fmt = logging.Formatter("%(asctime)s | %(name)-14s | %(levelname)-7s | %(message)s",
                            datefmt="%H:%M:%S")

    sh = logging.StreamHandler()
    sh.setFormatter(fmt)
    logger.addHandler(sh)

    fh = logging.FileHandler(config.LOG_DIR / "pipeline.log", encoding="utf-8")
    fh.setFormatter(fmt)
    logger.addHandler(fh)
    return logger


log = get_logger("utils")


# ----------------------------------------------------------------------------
# CSV oku / yaz  (utf-8-sig => Excel Türkçe karakterleri düzgün gösterir)
# ----------------------------------------------------------------------------
def save_df(df: pd.DataFrame, path: Path) -> None:
    df.to_csv(path, index=False, encoding=config.CSV_ENCODING)
    log.info("Kaydedildi: %s  (%d satır, %d kolon)", path.name, len(df), len(df.columns))


def load_df(path: Path) -> pd.DataFrame:
    if not Path(path).exists():
        raise FileNotFoundError(
            f"Beklenen girdi bulunamadı: {path}\n"
            f"Önceki aşamayı çalıştırdığından emin ol."
        )
    df = pd.read_csv(path, encoding=config.CSV_ENCODING)
    log.info("Okundu: %s  (%d satır)", Path(path).name, len(df))
    return df


# ----------------------------------------------------------------------------
# Metin temizleme ve benzersiz id
# ----------------------------------------------------------------------------
_WS_RE = re.compile(r"\s+")

def clean_text(text: str | None) -> str:
    """Fazla boşlukları ve görünmez karakterleri temizler."""
    if not isinstance(text, str):
        return ""
    text = text.replace("\u200b", " ").replace("\xa0", " ")
    return _WS_RE.sub(" ", text).strip()


def make_review_id(source: str, text: str, author: str = "") -> str:
    """Aynı yorumun tekrar tekrar eklenmesini engelleyen deterministik hash."""
    raw = f"{source}|{author}|{text}".encode("utf-8")
    return hashlib.sha1(raw).hexdigest()[:16]


# ----------------------------------------------------------------------------
# Kibar scraping yardımcıları
# ----------------------------------------------------------------------------
def polite_sleep() -> None:
    """İstekler arasında insan-benzeri rastgele bekleme. Sunucuyu yormaz."""
    delay = random.uniform(config.SCRAPE_MIN_DELAY, config.SCRAPE_MAX_DELAY)
    time.sleep(delay)


def robots_allows(url: str, user_agent: str = "*") -> bool:
    """
    Hedef sitenin robots.txt'ine göre bu URL'in çekilmesine izin var mı?
    RESPECT_ROBOTS=True ise izin yoksa uyarır. (Karar senin sorumluluğunda.)
    """
    if not config.RESPECT_ROBOTS:
        return True
    try:
        parsed = urlparse(url)
        robots_url = f"{parsed.scheme}://{parsed.netloc}/robots.txt"
        rp = robotparser.RobotFileParser()
        rp.set_url(robots_url)
        rp.read()
        allowed = rp.can_fetch(user_agent, url)
        if not allowed:
            log.warning("robots.txt bu URL'i ENGELLIYOR: %s", url)
        return allowed
    except Exception as e:          # robots.txt yoksa/okunamıyorsa engelleme
        log.info("robots.txt kontrol edilemedi (%s), devam ediliyor.", e)
        return True


def dedupe(df: pd.DataFrame, key: str = "review_id") -> pd.DataFrame:
    before = len(df)
    df = df.drop_duplicates(subset=[key]).reset_index(drop=True)
    removed = before - len(df)
    if removed:
        log.info("Tekrarlanan %d yorum çıkarıldı.", removed)
    return df
