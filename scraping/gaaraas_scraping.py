from pathlib import Path
import sqlite3
import pandas as pd
from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.by import By


def _creer_driver(headless=True):
    options = Options()
    if headless:
        options.add_argument("--headless=new")
    options.add_argument("--no-sandbox")
    options.add_argument("--disable-dev-shm-usage")
    return webdriver.Chrome(options=options)


def scraper_gaaraas(
    nb_pages=2,
    db_path="database/Gaaraas.db",
    table_name="Gaaraas_table",
    if_exists="replace",
):
    driver = _creer_driver(headless=True)
    df = pd.DataFrame()

    try:
        for index_page in range(1, int(nb_pages) + 1):
            url = f"https://www.gaaraas.com/fr/users/dakar-auto?page={index_page}"
            driver.get(url)
            containers = driver.find_elements(By.CSS_SELECTOR, "a.common-ad-card")
            if not containers:
                break

            data = []
            for container in containers:
                try:
                    spec_parts = container.find_element(
                        By.CSS_SELECTOR, "div.specification-section h4"
                    ).text.split()
                    year = spec_parts[0]
                    brand = spec_parts[1]
                    model = spec_parts[2]

                    price = container.find_element(By.CSS_SELECTOR, ".price").text
                    mileage = container.find_element(
                        By.CSS_SELECTOR, ".ad-vehicle-mileage .value"
                    ).text
                    speed = container.find_element(
                        By.CSS_SELECTOR, "div.transmission span"
                    ).text
                    region = container.find_element(By.CSS_SELECTOR, "div.location").text

                    data.append(
                        {
                            "brand": brand,
                            "model": model,
                            "year": year,
                            "price": price,
                            "mileage": mileage,
                            "speed": speed,
                            "region": region,
                        }
                    )
                except Exception:
                    pass

            DF = pd.DataFrame(data)
            df = pd.concat([df, DF], axis=0).reset_index(drop=True)
    finally:
        driver.quit()

    if not df.empty:
        df.drop_duplicates(inplace=True)

        df["year"] = pd.to_numeric(df["year"], errors="coerce").astype("Int64")

        df["price"] = (
            df["price"]
            .astype(str)
            .str.replace(" ", "", regex=False)
            .str.replace("\u00a0", "", regex=False)
        )
        df["price"] = pd.to_numeric(df["price"], errors="coerce").astype("Int64")

        df["mileage"] = (
            df["mileage"]
            .astype(str)
            .str.replace(" KM", "", regex=False)
            .str.replace(" ", "", regex=False)
            .str.replace("\u00a0", "", regex=False)
        )
        df["mileage"] = pd.to_numeric(df["mileage"], errors="coerce").astype("Int64")

        for col in ["brand", "model", "speed", "region"]:
            df[col] = df[col].astype(str).str.strip()

        p = Path(db_path)
        p.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(str(p))
        try:
            c = conn.cursor()
            c.execute(
                f"""
                CREATE TABLE IF NOT EXISTS {table_name} (
                    brand TEXT,
                    model TEXT,
                    year INTEGER,
                    price INTEGER,
                    mileage INTEGER,
                    speed TEXT,
                    region TEXT
                )
                """
            )
            df.to_sql(table_name, conn, if_exists=if_exists, index=False)
            conn.commit()
        finally:
            conn.close()

    return df