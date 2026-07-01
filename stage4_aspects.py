# -*- coding: utf-8 -*-
"""
stage4_aspects.py
=================
İki iş yapar:
  A) OLUMSUZ yorumların NEDEN olumsuz olduğunu bulur (konu/sebep çıkarımı).
     Örn: olumsuz + "personel ilgisizliği", "uzun bekleme", "temizlik" ...
  B) (Opsiyonel) Bulgarca/Romence yorumları yöneticinin okuyabilmesi için
     Türkçe'ye çevirir (text_tr kolonu).

Yöntem (A): Zero-shot sınıflandırma — MoritzLaurer/mDeBERTa-v3-base-mnli-xnli
  - Çok dilli NLI modeli; etiketli eğitim verisi GEREKTİRMEZ.
  - config.ASPECT_CATEGORIES içindeki her ana alanın alt-etiketlerini modele verir,
    kategorinin skoru = alt-etiketlerinin en yükseği. Eşiği geçenler atanır (multi-label).

Çıktı: config.ENRICHED_CSV
  Yeni kolonlar: aspects (olumsuzlar için ; ile ayrılmış kategori kodları),
                 aspect_primary, aspect_labels (Türkçe okunur ad),
                 text_tr (çeviri açıksa)

Çalıştırma:  python stage4_aspects.py
"""

from __future__ import annotations

import json

import pandas as pd

import config
from utils import get_logger, load_df, save_df

log = get_logger("stage4")


# ----- Zero-shot: config'ten alt-etiket -> kategori eşlemesini kur ----------
def _build_label_maps():
    sublabel_to_cat = {}
    all_sublabels = []
    for cat_key, meta in config.ASPECT_CATEGORIES.items():
        for sub in meta["hypothesis_labels"]:
            sublabel_to_cat[sub] = cat_key
            all_sublabels.append(sub)
    # tekrarları koru (aynı alt etiket iki kategoride olmasın; config'te ayrık tuttuk)
    return sublabel_to_cat, list(dict.fromkeys(all_sublabels))


def _build_zeroshot():
    from transformers import pipeline
    import torch
    device = 0 if torch.cuda.is_available() else -1
    log.info("Zero-shot modeli yükleniyor: %s (device=%s)",
             config.ZEROSHOT_MODEL, "GPU" if device == 0 else "CPU")
    return pipeline("zero-shot-classification", model=config.ZEROSHOT_MODEL,
                    device=device)


def _assign_aspects(zshot, texts: list[str]) -> list[dict]:
    sublabel_to_cat, candidate_labels = _build_label_maps()
    out = []
    results = zshot(
        texts,
        candidate_labels=candidate_labels,
        hypothesis_template=config.ZEROSHOT_HYPOTHESIS_TEMPLATE,
        multi_label=True,
    )
    if isinstance(results, dict):   # tek eleman verilirse liste yapılmaz
        results = [results]

    for res in results:
        # alt-etiket skorlarını kategori bazında en yükseğe indir
        cat_scores: dict[str, float] = {}
        for lbl, sc in zip(res["labels"], res["scores"]):
            cat = sublabel_to_cat[lbl]
            cat_scores[cat] = max(cat_scores.get(cat, 0.0), float(sc))

        assigned = [c for c, s in cat_scores.items() if s >= config.ASPECT_SCORE_THRESHOLD]
        primary = max(cat_scores, key=cat_scores.get) if cat_scores else ""
        out.append({
            "aspects": ";".join(assigned),
            "aspect_primary": primary,
            "aspect_labels": ";".join(config.ASPECT_CATEGORIES[c]["label"] for c in assigned),
            "aspect_scores": json.dumps({c: round(s, 3) for c, s in cat_scores.items()},
                                        ensure_ascii=False),
        })
    return out


# ----- Opsiyonel çeviri -----------------------------------------------------
def _translate_column(texts: list[str]) -> list[str]:
    try:
        from deep_translator import GoogleTranslator
    except ImportError:
        log.warning("deep-translator kurulu değil; çeviri atlanıyor. "
                    "Kurmak için: pip install deep-translator")
        return [""] * len(texts)

    translator = GoogleTranslator(source="auto", target=config.TRANSLATION_TARGET)
    out = []
    for t in texts:
        try:
            out.append(translator.translate(t[:4900]) if t else "")
        except Exception as e:
            log.info("Çeviri hatası (atlanıyor): %s", e)
            out.append("")
    return out


def run() -> pd.DataFrame:
    df = load_df(config.SENTIMENT_CSV)

    # Yeni kolonları boş başlat
    for col in ("aspects", "aspect_primary", "aspect_labels", "aspect_scores"):
        df[col] = ""

    # (A) Sadece OLUMSUZ yorumlar için konu çıkarımı (verimlilik + anlamlılık)
    neg_mask = df["sentiment"] == config.SENTIMENT_LABEL_MAP["negative"]
    neg_texts = df.loc[neg_mask, "text"].fillna("").astype(str).tolist()

    if neg_texts:
        zshot = _build_zeroshot()
        aspect_rows = _assign_aspects(zshot, neg_texts)
        adf = pd.DataFrame(aspect_rows, index=df.loc[neg_mask].index)
        for col in adf.columns:
            df.loc[neg_mask, col] = adf[col]
        log.info("Konu çıkarımı %d olumsuz yorum için yapıldı.", len(neg_texts))

        # En sık olumsuz sebepleri raporla
        top = (df.loc[neg_mask, "aspect_primary"]
               .map(lambda k: config.ASPECT_CATEGORIES.get(k, {}).get("label", k))
               .value_counts().to_dict())
        log.info("En sık olumsuzluk sebepleri: %s", top)
    else:
        log.info("Olumsuz yorum yok; konu çıkarımı atlandı.")

    # (B) Opsiyonel çeviri (tüm hedef-dil yorumları için)
    if config.ENABLE_TRANSLATION:
        log.info("Yorumlar %s diline çevriliyor (opsiyonel)...", config.TRANSLATION_TARGET)
        df["text_tr"] = _translate_column(df["text"].fillna("").astype(str).tolist())

    save_df(df, config.ENRICHED_CSV)
    return df


if __name__ == "__main__":
    run()
