from pathlib import Path
import sqlite3
import pandas as pd
from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.by import By

DICT_CHIFFRES = {"One": 1, "Two": 2, "Three": 3, "Four": 4, "Five": 5}


def _creer_driver(headless=True):
    options = Options()
    if headless:
        options.add_argument("--headless=new")
    options.add_argument("--no-sandbox")
    options.add_argument("--disable-dev-shm-usage")
    return webdriver.Chrome(options=options)


def scraper_books(
    nb_pages=2,
    db_path="database/Books.db",
    table_name="Books_table",
    if_exists="replace",
):
    driver = _creer_driver(headless=True)
    df = pd.DataFrame()

    try:
        for index_page in range(1, int(nb_pages) + 1):
            url = f"https://books.toscrape.com/catalogue/page-{index_page}.html"
            driver.get(url)

            containers = driver.find_elements(By.CSS_SELECTOR, "article.product_pod")
            if not containers:
                break

            number_per_page = len(containers)
            liste_fiches = []

            for container in containers:
                try:
                    title = container.find_element(By.CSS_SELECTOR, "h3 a").get_attribute("title")
                    price = container.find_element(By.CSS_SELECTOR, "p.price_color").text
                    available = container.find_element(By.CSS_SELECTOR, ".availability").text
                    note_txt = (
                        container.find_element(By.CSS_SELECTOR, ".star-rating")
                        .get_attribute("class")
                        .split()[-1]
                    )
                    note = DICT_CHIFFRES.get(note_txt, None)
                    url_fiche = container.find_element(By.CSS_SELECTOR, "h3 a").get_attribute("href")

                    liste_fiches.append(
                        {
                            "title": title,
                            "price": price,
                            "available": available,
                            "number_per_page": number_per_page,
                            "note": note,
                            "url_fiche": url_fiche,
                        }
                    )
                except Exception as e:
                    print("Erreur sur une carte catalogue :", e)

            data = []
            for fiche in liste_fiches:
                try:
                    driver.get(fiche["url_fiche"])

                    try:
                        description = driver.find_element(
                            By.CSS_SELECTOR, "#product_description + p"
                        ).text
                    except Exception:
                        description = None

                    product_infos = driver.find_elements(
                        By.CSS_SELECTOR, "table.table.table-striped tr"
                    )
                    infos = {}
                    for ligne in product_infos:
                        cle = ligne.find_element(By.TAG_NAME, "th").text
                        valeur = ligne.find_element(By.TAG_NAME, "td").text
                        infos[cle] = valeur

                    data.append(
                        {
                            "title": fiche["title"],
                            "price": fiche["price"],
                            "availability": fiche["available"],
                            "number_per_page": fiche["number_per_page"],
                            "rating": fiche["note"],
                            "description": description,
                            "reviews": infos.get("Number of reviews"),
                            "category": infos.get("Product Type"),
                            "tax": infos.get("Tax"),
                        }
                    )
                except Exception as e:
                    print("Erreur sur une fiche livre :", e)

            DF = pd.DataFrame(data)
            df = pd.concat([df, DF], axis=0).reset_index(drop=True)
    finally:
        driver.quit()

    if not df.empty:
        df["description"] = df["description"].fillna("Non renseigné")
        df.drop_duplicates(inplace=True)

        df["price"] = df["price"].astype(str).str.replace("£", "", regex=False).str.strip()
        df["price"] = pd.to_numeric(df["price"], errors="coerce").astype("float64")

        df["reviews"] = pd.to_numeric(df["reviews"], errors="coerce").fillna(0).astype("int64")

        df["tax"] = df["tax"].astype(str).str.replace("£", "", regex=False).str.strip()
        df["tax"] = pd.to_numeric(df["tax"], errors="coerce").astype("float64")

        df["number_per_page"] = pd.to_numeric(df["number_per_page"], errors="coerce").astype("int64")
        df["rating"] = pd.to_numeric(df["rating"], errors="coerce").astype("Int64")

        for col in ["title", "availability", "description", "category"]:
            df[col] = df[col].astype(str).str.strip()

        p = Path(db_path)
        p.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(str(p))
        try:
            c = conn.cursor()
            c.execute(
                f"""
                CREATE TABLE IF NOT EXISTS {table_name} (
                    title TEXT,
                    price REAL,
                    availability TEXT,
                    number_per_page INTEGER,
                    rating INTEGER,
                    description TEXT,
                    reviews INTEGER,
                    category TEXT,
                    tax REAL
                )
                """
            )
            df.to_sql(table_name, conn, if_exists=if_exists, index=False)
            conn.commit()
        finally:
            conn.close()

    return df