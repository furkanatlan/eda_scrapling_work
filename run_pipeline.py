# -*- coding: utf-8 -*-
"""
run_pipeline.py
===============
Tüm aşamaları TEK komutla, doğru sırayla çalıştıran orkestratör.
Her aşama bir öncekinin CSV çıktısını okuyup kolon ekleyerek yenisini üretir.

Kullanım:
    python run_pipeline.py               # tüm aşamalar (1->4)
    python run_pipeline.py --from 3      # 3. aşamadan itibaren (scraping'i tekrar etme)
    python run_pipeline.py --only 4      # sadece 4. aşama
    python run_pipeline.py --dashboard   # bitince Streamlit panelini aç

Not: Stage 5 (dashboard) ayrı bir süreç olduğu için --dashboard ile başlatılır.
"""

from __future__ import annotations

import argparse
import subprocess
import sys
import time

from utils import get_logger

log = get_logger("runner")

STAGES = {
    1: ("Veri toplama (scraping)",       "stage1_scrape"),
    2: ("Dil filtreleme (bg/ro)",        "stage2_language"),
    3: ("Duygu analizi (3 kategori)",    "stage3_sentiment"),
    4: ("Konu çıkarımı + çeviri",        "stage4_aspects"),
}


def run_stage(num: int) -> None:
    title, module_name = STAGES[num]
    log.info("=" * 70)
    log.info("AŞAMA %d — %s", num, title)
    log.info("=" * 70)
    t0 = time.time()
    module = __import__(module_name)
    module.run()
    log.info("Aşama %d bitti (%.1f sn).", num, time.time() - t0)


def main():
    ap = argparse.ArgumentParser(description="İstestrella yorum analiz pipeline'ı")
    ap.add_argument("--from", dest="start", type=int, default=1,
                    help="Bu aşamadan itibaren çalıştır (1-4)")
    ap.add_argument("--only", type=int, default=None,
                    help="Sadece bu aşamayı çalıştır")
    ap.add_argument("--dashboard", action="store_true",
                    help="Bittiğinde Streamlit panelini başlat")
    args = ap.parse_args()

    if args.only:
        run_stage(args.only)
    else:
        for num in sorted(STAGES):
            if num >= args.start:
                run_stage(num)

    log.info("Pipeline tamamlandı. Zenginleştirilmiş veri: data/04_enriched_reviews.csv")

    if args.dashboard:
        log.info("Streamlit karar destek paneli başlatılıyor...")
        subprocess.run([sys.executable, "-m", "streamlit", "run", "stage5_dashboard.py"])


if __name__ == "__main__":
    main()
