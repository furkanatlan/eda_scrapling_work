# -*- coding: utf-8 -*-
"""
stage5_dashboard.py
===================
Karar Destek Sistemi (KDS) — yönetici paneli.
Zenginleştirilmiş veriyi (config.ENRICHED_CSV) okuyup yöneticiye şu soruların
cevabını görsel olarak verir:
  - Yorumların genel duygu dağılımı nedir? (olumlu/olumsuz/notr)
  - Olumsuzluk hangi ALANLARDAN geliyor? (Personel, Altyapı, Konum, Finans...)
  - Hangi konu en çok şikâyet üretiyor? Nereye müdahale etmeli?
  - Kaynak ve dil bazında durum nasıl?

Çalıştırma:
    streamlit run stage5_dashboard.py
"""

from __future__ import annotations

import json

import pandas as pd
import plotly.express as px
import streamlit as st

import config

st.set_page_config(page_title="İstestrella | Yorum Karar Destek Sistemi",
                   layout="wide", page_icon="🏥")

SENT_COLORS = {"olumlu": "#2e9e5b", "notr": "#9aa0a6", "olumsuz": "#d64545"}


@st.cache_data
def load_data() -> pd.DataFrame:
    df = pd.read_csv(config.ENRICHED_CSV, encoding=config.CSV_ENCODING)
    # Kategori kodunu okunur ada ve karar alanına çevir
    key_to_label = {k: v["label"] for k, v in config.ASPECT_CATEGORIES.items()}
    key_to_domain = {k: v["domain"] for k, v in config.ASPECT_CATEGORIES.items()}
    df["aspect_primary_label"] = df["aspect_primary"].map(key_to_label).fillna("")
    df["aspect_domain"] = df["aspect_primary"].map(key_to_domain).fillna("")
    return df


def kpi_row(df: pd.DataFrame) -> None:
    total = len(df)
    counts = df["sentiment"].value_counts()
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Toplam yorum", f"{total:,}")
    c2.metric("Olumlu", f"{counts.get('olumlu', 0)}",
              f"%{100*counts.get('olumlu',0)/max(total,1):.0f}")
    c3.metric("Nötr", f"{counts.get('notr', 0)}",
              f"%{100*counts.get('notr',0)/max(total,1):.0f}")
    c4.metric("Olumsuz", f"{counts.get('olumsuz', 0)}",
              f"%{100*counts.get('olumsuz',0)/max(total,1):.0f}", delta_color="inverse")


def main():
    st.title("🏥 İstestrella — Yorum Karar Destek Sistemi")
    st.caption("Web yorumlarının duygu ve konu analizinden yönetici içgörüleri")

    try:
        df = load_data()
    except FileNotFoundError:
        st.error("Veri bulunamadı. Önce pipeline'ı çalıştır: `python run_pipeline.py`")
        st.stop()

    # ---------------- Kenar çubuğu filtreleri ----------------
    with st.sidebar:
        st.header("Filtreler")
        langs = sorted(df["lang"].dropna().unique().tolist())
        sel_langs = st.multiselect("Dil", langs, default=langs)
        sources = sorted(df["source"].dropna().unique().tolist())
        sel_sources = st.multiselect("Kaynak", sources, default=sources)
        sents = ["olumlu", "notr", "olumsuz"]
        sel_sents = st.multiselect("Duygu", sents, default=sents)

    f = df[df["lang"].isin(sel_langs) &
           df["source"].isin(sel_sources) &
           df["sentiment"].isin(sel_sents)].copy()

    kpi_row(f)
    st.divider()

    # ---------------- 1. Duygu dağılımı ----------------
    col1, col2 = st.columns(2)
    with col1:
        st.subheader("Duygu dağılımı")
        sc = f["sentiment"].value_counts().reset_index()
        sc.columns = ["Duygu", "Adet"]
        fig = px.pie(sc, names="Duygu", values="Adet", hole=0.5,
                     color="Duygu", color_discrete_map=SENT_COLORS)
        st.plotly_chart(fig, use_container_width=True)

    with col2:
        st.subheader("Duygu × Kaynak")
        cross = f.groupby(["source", "sentiment"]).size().reset_index(name="Adet")
        fig = px.bar(cross, x="source", y="Adet", color="sentiment",
                     color_discrete_map=SENT_COLORS, barmode="stack")
        st.plotly_chart(fig, use_container_width=True)

    st.divider()

    # ---------------- 2. OLUMSUZLUK NEDEN? (karar için en kritik kısım) ------
    st.subheader("🔴 Olumsuz yorumlar hangi konudan kaynaklanıyor?")
    neg = f[f["sentiment"] == "olumsuz"].copy()

    if neg.empty or neg["aspect_primary_label"].eq("").all():
        st.info("Filtrede olumsuz yorum yok ya da konu çıkarımı yapılmamış.")
    else:
        col3, col4 = st.columns(2)
        with col3:
            st.markdown("**Konu bazında** (birincil sebep)")
            ac = (neg[neg["aspect_primary_label"] != ""]["aspect_primary_label"]
                  .value_counts().reset_index())
            ac.columns = ["Konu", "Adet"]
            fig = px.bar(ac, x="Adet", y="Konu", orientation="h", color="Adet",
                         color_continuous_scale="Reds")
            fig.update_layout(yaxis={"categoryorder": "total ascending"})
            st.plotly_chart(fig, use_container_width=True)

        with col4:
            st.markdown("**Karar alanı bazında** (yönetim domaini)")
            dc = (neg[neg["aspect_domain"] != ""]["aspect_domain"]
                  .value_counts().reset_index())
            dc.columns = ["Alan", "Adet"]
            fig = px.bar(dc, x="Alan", y="Adet", color="Adet",
                         color_continuous_scale="Reds")
            st.plotly_chart(fig, use_container_width=True)

        # Otomatik yönetici özeti
        st.markdown("### 📌 Yöneticiye öneri özeti")
        top_domain = neg[neg["aspect_domain"] != ""]["aspect_domain"].value_counts()
        top_topic = neg[neg["aspect_primary_label"] != ""]["aspect_primary_label"].value_counts()
        if not top_domain.empty:
            st.warning(
                f"En çok olumsuzluk **{top_domain.index[0]}** alanından geliyor "
                f"({top_domain.iloc[0]} yorum). En sık tekil şikâyet konusu: "
                f"**{top_topic.index[0]}** ({top_topic.iloc[0]} yorum). "
                f"Öncelikli iyileştirme bu alana yönlendirilmeli."
            )

    st.divider()

    # ---------------- 3. Yorum tablosu (çeviriyle) ----------------
    st.subheader("Yorum kayıtları")
    show_cols = ["source", "lang", "sentiment", "sentiment_score",
                 "aspect_primary_label", "text"]
    if "text_tr" in f.columns:
        show_cols.insert(-1, "text_tr")
    show_cols = [c for c in show_cols if c in f.columns]
    st.dataframe(f[show_cols], use_container_width=True, height=380)

    st.download_button("Filtrelenmiş veriyi indir (CSV)",
                       f.to_csv(index=False).encode("utf-8-sig"),
                       "istestrella_filtered.csv", "text/csv")


if __name__ == "__main__":
    main()
