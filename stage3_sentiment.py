# -*- coding: utf-8 -*-
"""
stage3_sentiment.py
===================
Her yorumu 3 kategoriye ayırır: olumlu / olumsuz / notr.

Yöntem: cardiffnlp/twitter-xlm-roberta-base-sentiment
  - Çok dilli (bg + ro dahil 100+ dil) hazır transformer modeli.
  - 3 sınıflı çıktı: negative / neutral / positive -> Türkçe'ye eşliyoruz.
  - Eğitim verisi/etiketleme GEREKTİRMEZ; doğrudan çalışır.

Bu "veri madenciliği" adımının sınıflandırma bileşenidir.

Çıktı: config.SENTIMENT_CSV  (yeni kolonlar: sentiment, sentiment_score)

Çalıştırma:  python stage3_sentiment.py
"""

from __future__ import annotations

import pandas as pd

import config
from utils import get_logger, load_df, save_df

log = get_logger("stage3")


def _build_pipeline():
    """HuggingFace sentiment pipeline'ını kurar (GPU varsa otomatik kullanır)."""
    from transformers import (AutoTokenizer,
                              AutoModelForSequenceClassification,
                              pipeline)
    import torch

    device = 0 if torch.cuda.is_available() else -1
    log.info("Duygu modeli yükleniyor: %s (device=%s)",
             config.SENTIMENT_MODEL, "GPU" if device == 0 else "CPU")

    tok = AutoTokenizer.from_pretrained(config.SENTIMENT_MODEL)
    mdl = AutoModelForSequenceClassification.from_pretrained(config.SENTIMENT_MODEL)
    return pipeline("sentiment-analysis", model=mdl, tokenizer=tok,
                    device=device, truncation=True, max_length=512, batch_size=16)


def run() -> pd.DataFrame:
    df = load_df(config.FILTERED_CSV)
    if df.empty:
        log.warning("Girdi boş; duygu analizi atlanıyor.")
        df["sentiment"] = []; df["sentiment_score"] = []
        save_df(df, config.SENTIMENT_CSV)
        return df

    clf = _build_pipeline()
    texts = df["text"].fillna("").astype(str).tolist()

    results = clf(texts)   # [{'label': 'positive'/'neutral'/'negative', 'score': ...}, ...]

    sentiments, scores = [], []
    for r in results:
        raw = r["label"].lower()
        sentiments.append(config.SENTIMENT_LABEL_MAP.get(raw, raw))
        scores.append(round(float(r["score"]), 3))

    df["sentiment"] = sentiments
    df["sentiment_score"] = scores

    dist = df["sentiment"].value_counts().to_dict()
    log.info("Duygu dağılımı: %s", dist)

    save_df(df, config.SENTIMENT_CSV)
    return df


if __name__ == "__main__":
    run()
