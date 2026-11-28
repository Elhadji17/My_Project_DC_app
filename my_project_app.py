from pathlib import Path
import sqlite3
import pandas as pd
import streamlit as st
from scraping.books_scraping import scraper_books
from scraping.gaaraas_scraping import scraper_gaaraas

st.set_page_config(page_title="MY DATA APP", layout="wide")

# Fond / style inspiré de la démo
st.markdown(
    """
    <style>
    .main-title {
        text-align: center;
        font-family: Georgia, serif;
        letter-spacing: 2px;
        margin-bottom: 0.5rem;
    }
    </style>
    """,
    unsafe_allow_html=True,
)


def charger_sql(db_chemins, table_name):
    for chemin in db_chemins:
        p = Path(chemin)
        if p.exists() and p.is_file():
            conn = sqlite3.connect(str(p))
            try:
                return pd.read_sql_query(f"SELECT * FROM {table_name}", conn)
            except Exception:
                return pd.DataFrame()
            finally:
                conn.close()
    return pd.DataFrame()


def charger_csv(csv_chemins):
    for chemin in csv_chemins:
        p = Path(chemin)
        if p.exists() and p.is_file():
            return pd.read_csv(p), p
    return pd.DataFrame(), None


def afficher_bloc_dataframe(df, titre, cle):
    if st.button(titre, key=cle):
        if df.empty:
            st.warning("Aucune donnée disponible.")
            return
        st.subheader("Display data dimension")
        st.write(f"Data dimension: {df.shape[0]} rows and {df.shape[1]} columns.")
        st.dataframe(df, use_container_width=True)


# --- Barre latérale (User Input Features) ---
st.sidebar.header("User Input Features")
pages_index = st.sidebar.selectbox("Pages indexes", list(range(1, 101)), index=1)
option = st.sidebar.selectbox(
    "Options",
    [
        "Scrape data (Selenium)",
        "Download scraped data",
        "Dashbord of the data",
        "Evaluate the App",
    ],
)

# --- En-tête principal ---
st.markdown("<h1 class='main-title'>MY DATA APP</h1>", unsafe_allow_html=True)
st.markdown("""
This app allows you to explore, scrape, and download data over multiple pages.
- **Python libraries:** pandas, streamlit, sqlite3, selenium
- **Data sources:** Books to Scrape, Gaaraas Dakar Auto, and Bulletins PDF
""")

df_books = charger_sql(["Books.db", "database/Books.db"], "Books_table")
df_gaaraas = charger_sql(["Gaaraas.db", "database/Gaaraas.db"], "Gaaraas_table")
df_bulletins = charger_sql(["Bulletins.db", "database/Bulletins.db"], "Bulletins_table")

# --- Logique selon l'option choisie ---
if option == "Scrape data (Selenium)":
    st.subheader(f"Scraping multi-pages (jusqu'à la page {pages_index})")
    c1, c2 = st.columns(2)

    with c1:
        afficher_bloc_dataframe(df_books, "Books data", "btn_books_scrape")
        if st.button("Scrape Books (Selenium)", key="btn_scrape_books_sel"):
            try:
                with st.spinner(f"Scraping Books sur {pages_index} page(s)..."):
                    df_res_b = scraper_books(nb_pages=pages_index)
                st.success(f"Books mis à jour : {len(df_res_b)} lignes dans SQLite.")
                if not df_res_b.empty:
                    st.dataframe(df_res_b, use_container_width=True)
            except Exception as e:
                st.error(f"Erreur scraping Books : {e}")

    with c2:
        afficher_bloc_dataframe(df_gaaraas, "Gaaraas data", "btn_gaaraas_scrape")
        if st.button("Scrape Gaaraas (Selenium)", key="btn_scrape_gaaraas_sel"):
            try:
                with st.spinner(f"Scraping Gaaraas sur {pages_index} page(s)..."):
                    df_res_g = scraper_gaaraas(nb_pages=pages_index)
                st.success(f"Gaaraas mis à jour : {len(df_res_g)} lignes dans SQLite.")
                if not df_res_g.empty:
                    st.dataframe(df_res_g, use_container_width=True)
            except Exception as e:
                st.error(f"Erreur scraping Gaaraas : {e}")

elif option == "Download scraped data":
    st.subheader("Raw data (Web Scraper — non nettoyées) & exports")
    df_b_raw, p_b_raw = charger_csv(["data/books_no_code.csv", "books_no_code.csv"])
    df_g_raw, p_g_raw = charger_csv(["data/gaaraas_no_code.csv", "gaaraas_no_code.csv"])

    col1, col2 = st.columns(2)
    with col1:
        afficher_bloc_dataframe(df_b_raw, "Books raw data", "btn_raw_b")
        if p_b_raw is not None:
            st.download_button(
                "Download Books raw CSV",
                data=p_b_raw.read_bytes(),
                file_name=p_b_raw.name,
                key="dl_b",
            )
    with col2:
        afficher_bloc_dataframe(df_g_raw, "Gaaraas raw data", "btn_raw_g")
        if p_g_raw is not None:
            st.download_button(
                "Download Gaaraas raw CSV",
                data=p_g_raw.read_bytes(),
                file_name=p_g_raw.name,
                key="dl_g",
            )

elif option == "Dashbord of the data":
    st.subheader("Dashboard des données nettoyées")
    g1, g2 = st.columns(2)

    df_g_clean = df_gaaraas.copy()
    if not df_g_clean.empty and "price" in df_g_clean.columns:
        df_g_clean["price_num"] = pd.to_numeric(
            df_g_clean["price"]
            .astype(str)
            .str.replace(r"[^\d]", "", regex=True),
            errors="coerce",
        )
        df_g_clean.loc[df_g_clean["price_num"] <= 0, "price_num"] = pd.NA

    df_b_clean = df_books.copy()
    if not df_b_clean.empty and "price" in df_b_clean.columns:
        df_b_clean["price_num"] = pd.to_numeric(
            df_b_clean["price"]
            .astype(str)
            .str.replace(r"[^\d.]", "", regex=True),
            errors="coerce",
        )

    with g1:
        if not df_g_clean.empty and "brand" in df_g_clean.columns:
            brands_clean = df_g_clean["brand"].astype(str).str.strip()
            top5_brands = brands_clean.value_counts().head(5)
            st.caption("Top marques — Gaaraas")
            st.bar_chart(top5_brands)

            if "price_num" in df_g_clean.columns:
                df_brand_price = df_g_clean.assign(brand_clean=brands_clean).dropna(
                    subset=["price_num"]
                )
                prix_marque = (
                    df_brand_price[df_brand_price["brand_clean"].isin(top5_brands.index)]
                    .groupby("brand_clean")["price_num"]
                    .mean()
                    .reindex(top5_brands.index)
                    .dropna()
                )
                if not prix_marque.empty:
                    st.caption("Courbe du prix moyen par marque (Top 5) — Gaaraas")
                    st.line_chart(prix_marque)

    with g2:
        if not df_g_clean.empty and "speed" in df_g_clean.columns:
            st.caption("Répartition par boîte de vitesses — Gaaraas")
            st.bar_chart(df_g_clean["speed"].astype(str).str.strip().value_counts())

        if not df_g_clean.empty and "price_num" in df_g_clean.columns:
            col_annee_g = (
                "year"
                if "year" in df_g_clean.columns
                else ("annee" if "annee" in df_g_clean.columns else None)
            )
            if col_annee_g:
                df_year_price = df_g_clean.copy()
                df_year_price["annee_num"] = pd.to_numeric(
                    df_year_price[col_annee_g], errors="coerce"
                )
                df_year_price = df_year_price[
                    (df_year_price["annee_num"] >= 1950)
                    & (df_year_price["annee_num"] <= 2026)
                ].dropna(subset=["annee_num", "price_num"])

                if not df_year_price.empty:
                    prix_year = (
                        df_year_price.groupby("annee_num")["price_num"]
                        .mean()
                        .sort_index()
                    )
                    if not prix_year.empty:
                        st.caption("Évolution du prix moyen par année — Gaaraas")
                        st.line_chart(prix_year)

        if not df_b_clean.empty and "price_num" in df_b_clean.columns:
            prix_books_tries = (
                df_b_clean["price_num"].dropna().sort_values().reset_index(drop=True)
            )
            if not prix_books_tries.empty:
                st.caption("Courbe de distribution des prix — Books")
                st.line_chart(prix_books_tries)

    st.markdown("---")
    st.header("🌦️ Bulletins Climatiques PDF (Année & Mois)")

    if not df_bulletins.empty:
        df_b = df_bulletins.copy()
        for col in ["tmax_maxmax", "tmax_minmax", "tmin_maxmin", "tmin_minmin"]:
            if col in df_b.columns:
                df_b[col] = pd.to_numeric(df_b[col], errors="coerce")

        col_btn1, col_btn2, col_btn3 = st.columns(3)
        with col_btn1:
            if st.button("Toutes les années", key="btn_b_all"):
                st.session_state["filtre_annee_b"] = "Toutes"
        with col_btn2:
            if st.button("Année 2020", key="btn_b_2020"):
                st.session_state["filtre_annee_b"] = 2020
        with col_btn3:
            if st.button("Année 2021", key="btn_b_2021"):
                st.session_state["filtre_annee_b"] = 2021

        annee_choisie = st.session_state.get("filtre_annee_b", "Toutes")
        if annee_choisie != "Toutes" and "annee" in df_b.columns:
            df_b = df_b[df_b["annee"] == annee_choisie]

        if "mois" in df_b.columns and not df_b["mois"].dropna().empty:
            mois_dispos = ["Tous"] + sorted(
                df_b["mois"].dropna().astype(str).unique().tolist()
            )
            mois_choisi = st.selectbox("Filtrer par mois", mois_dispos, key="select_mois_b")
            if mois_choisi != "Tous":
                df_b = df_b[df_b["mois"].astype(str) == mois_choisi]

        m1, m2, m3 = st.columns(3)
        m1.metric("Lignes affichées", len(df_b))
        m2.metric("Années", df_b["annee"].nunique() if "annee" in df_b.columns else 0)
        m3.metric("Mois", df_b["mois"].nunique() if "mois" in df_b.columns else 0)

        vars_meteo = [
            c
            for c in ["tmax_maxmax", "tmax_minmax", "tmin_maxmin", "tmin_minmin"]
            if c in df_b.columns and df_b[c].notna().any()
        ]

        if "mois" in df_b.columns and vars_meteo and not df_b.empty:
            st.subheader("Évolution des températures moyennes par mois")
            par_mois = df_b.groupby("mois")[vars_meteo].mean().dropna(how="all")
            st.line_chart(par_mois)

        if "annee" in df_b.columns and vars_meteo and not df_b.empty:
            st.subheader("Moyennes annuelles des températures (Bulletins PDF)")
            par_annee = df_b.groupby("annee")[vars_meteo].mean().dropna(how="all")
            st.bar_chart(par_annee)

        afficher_bloc_dataframe(df_b, "Bulletins data (SQLite)", "btn_load_bulletins")
    else:
        st.warning("Aucune donnée trouvée dans Bulletins_table.")

elif option == "Evaluate the App":
    st.markdown(
        "<h2 style='text-align:center;'>Give your Feedback</h2>", unsafe_allow_html=True
    )
    KOBO_URL = "https://ee.kobotoolbox.org/"
    GFORM_URL = "https://docs.google.com/forms/"

    b_left, b_right = st.columns(2)
    with b_left:
        st.link_button("Kobo Evaluation Form", KOBO_URL, use_container_width=True)
    with b_right:
        st.link_button("Google Forms Evaluation", GFORM_URL, use_container_width=True)
