# -*- coding: utf-8 -*-
"""
stage2_language.py
==================
Ham yorumların dilini tespit eder ve SADECE hedef dilleri (config.TARGET_LANGUAGES,
başlangıçta Bulgarca 'bg' ve Romence 'ro') bırakır.

Neden 'lingua'?
  - Kısa metinlerde (yorumlar genelde kısadır) langdetect'ten çok daha isabetli.
  - Bulgarca (Kiril) ile Rusça/Sırpça, Romence ile İtalyanca/İspanyolca karışmasını
    olasılık temelli olarak daha iyi ayırır.

Çıktı: config.FILTERED_CSV  (yeni kolonlar: lang, lang_confidence)

Çalıştırma:  python stage2_language.py
"""

from __future__ import annotations

import pandas as pd
from lingua import Language, LanguageDetectorBuilder

import config
from utils import get_logger, load_df, save_df

log = get_logger("stage2")

# lingua kodları -> ISO 639-1 kısa kod eşlemesi (ihtiyaç oldukça genişlet)
_LINGUA_MAP = {
    Language.BULGARIAN: "bg",
    Language.ROMANIAN:  "ro",
    Language.ENGLISH:   "en",
    Language.RUSSIAN:   "ru",
    Language.TURKISH:   "tr",
    Language.GERMAN:    "de",
    Language.GREEK:     "el",
    Language.ITALIAN:   "it",
    Language.SPANISH:   "es",
    Language.SERBIAN:   "sr",
    Language.UKRAINIAN: "uk",
}


def _build_detector() -> LanguageDetectorBuilder:
    # Karışma olasılığı olan dilleri de dahil ediyoruz ki ayrım isabetli olsun,
    # ama SONUÇTA sadece TARGET_LANGUAGES'ı tutacağız.
    langs = list(_LINGUA_MAP.keys())
    return (LanguageDetectorBuilder
            .from_languages(*langs)
            .with_preloaded_language_models()
            .build())


def run() -> pd.DataFrame:
    df = load_df(config.RAW_CSV)
    detector = _build_detector()

    langs, confs = [], []
    for text in df["text"].fillna(""):
        text = str(text)
        if len(text) < config.MIN_TEXT_LEN:
            langs.append("unknown"); confs.append(0.0); continue

        best = detector.compute_language_confidence_values(text)
        if not best:
            langs.append("unknown"); confs.append(0.0); continue

        top = best[0]
        code = _LINGUA_MAP.get(top.language, "other")
        conf = float(top.value)
        # Güven düşükse "belirsiz" işaretle (yanlış dile düşmesin)
        if conf < config.LANG_MIN_CONFIDENCE:
            langs.append("unknown")
        else:
            langs.append(code)
        confs.append(round(conf, 3))

    df["lang"] = langs
    df["lang_confidence"] = confs

    # Dağılımı raporla
    dist = df["lang"].value_counts().to_dict()
    log.info("Dil dağılımı (filtre öncesi): %s", dist)

    # Sadece hedef dilleri tut
    filtered = df[df["lang"].isin(config.TARGET_LANGUAGES)].reset_index(drop=True)
    log.info("Hedef diller %s -> %d / %d yorum tutuldu.",
             config.TARGET_LANGUAGES, len(filtered), len(df))

    if filtered.empty:
        log.warning("Hedef dillerde hiç yorum kalmadı. TARGET_LANGUAGES doğru mu?")

    save_df(filtered, config.FILTERED_CSV)
    return filtered


if __name__ == "__main__":
    run()
