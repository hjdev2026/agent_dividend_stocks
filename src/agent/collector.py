from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import pandas as pd
from bs4 import BeautifulSoup
from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait

from agent.loader import ListedCompany

WISE_REPORT_URL = "https://navercomp.wisereport.co.kr/v2/company/c1010001.aspx?cmp_cd="


@dataclass(slots=True)
class AnnualFinancialStatement:
    company: ListedCompany
    years: list[str]
    rows: dict[str, list[str]]


@dataclass(slots=True)
class LatestMetric:
    label: str
    year: str | None
    value: str | None


def create_webdriver() -> webdriver.Chrome:
    """Create a headless Chrome driver for WiseReport crawling."""
    options = Options()
    options.add_argument("--headless=new")
    options.add_argument("--disable-gpu")
    options.add_argument("--no-sandbox")
    return webdriver.Chrome(options=options)


def extract_years(soup: BeautifulSoup) -> list[str]:
    """Extract visible annual table column labels like 2023/12."""
    years: list[str] = []

    for th in soup.find_all("th"):
        text_parts = list(th.stripped_strings)
        if text_parts and "/" in text_parts[0]:
            years.append(text_parts[0])

    return years[10:18]


def extract_financial_rows(soup: BeautifulSoup) -> dict[str, list[str]]:
    """Extract all visible annual statement rows from the WiseReport table."""
    results: dict[str, list[str]] = {}

    for row in soup.find_all("tr"):
        title_cell = row.find("th", class_="bg txt title")
        if title_cell is None:
            continue

        title = title_cell.get_text(strip=True)
        values = [cell.get_text(strip=True) for cell in row.find_all("td")]
        results[title] = values

    stock_count_title = soup.find("th", class_="bg txt title line-bottom")
    if stock_count_title is not None and stock_count_title.parent is not None:
        stock_values = [
            cell.get_text(strip=True) for cell in stock_count_title.parent.find_all("td")
        ]
        results["발행주식수(보통주)"] = stock_values

    return results


def collect_annual_financial_statement(
    company: ListedCompany,
    *,
    driver: webdriver.Chrome | None = None,
    timeout: int = 10,
) -> AnnualFinancialStatement:
    """Visit WiseReport and collect the annual financial statement table for one company."""
    created_driver = driver is None
    browser = driver or create_webdriver()

    try:
        browser.get(f"{WISE_REPORT_URL}{company.code}")

        wait = WebDriverWait(browser, timeout)
        annual_tab = wait.until(EC.element_to_be_clickable((By.ID, "cns_Tab21")))
        annual_tab.click()
        wait.until(EC.presence_of_element_located((By.CSS_SELECTOR, "table.gHead01")))

        soup = BeautifulSoup(browser.page_source, "html.parser")
        years = extract_years(soup)
        rows = extract_financial_rows(soup)

        return AnnualFinancialStatement(company=company, years=years, rows=rows)
    finally:
        if created_driver:
            browser.quit()


def annual_statement_to_dataframe(statement: AnnualFinancialStatement) -> pd.DataFrame:
    """Convert the crawled financial statement into a DataFrame."""
    return pd.DataFrame.from_dict(statement.rows, orient="index", columns=statement.years)


def extract_latest_metric(statement: AnnualFinancialStatement, row_name: str) -> LatestMetric:
    """
    Return the most recent non-empty value for a given row in the annual statement.

    WiseReport often includes future estimate columns, so this scans from right to left
    and picks the latest column that already has a value.
    """
    values = statement.rows.get(row_name)
    if values is None:
        return LatestMetric(label=row_name, year=None, value=None)

    for year, value in reversed(list(zip(statement.years, values, strict=False))):
        cleaned_value = value.strip()
        if cleaned_value:
            return LatestMetric(label=row_name, year=year, value=cleaned_value)

    return LatestMetric(label=row_name, year=None, value=None)


def extract_latest_investment_metrics(
    statement: AnnualFinancialStatement,
) -> dict[str, LatestMetric]:
    """Extract the latest available values for the five screening metrics."""
    metric_rows = {
        "dividend_yield": "현금배당수익률",
        "per": "PER(배)",
        "pbr": "PBR(배)",
        "payout_ratio": "현금배당성향(%)",
        "debt_ratio": "부채비율",
    }

    return {
        metric_key: extract_latest_metric(statement, row_name)
        for metric_key, row_name in metric_rows.items()
    }


def save_annual_statement_csv(
    statement: AnnualFinancialStatement,
    output_dir: str | Path = "data/processed",
) -> Path:
    """Save one company's annual statement as a CSV file."""
    target_dir = Path(output_dir)
    target_dir.mkdir(parents=True, exist_ok=True)

    file_name = f"annual_statement_{statement.company.code}_{statement.company.name}.csv"
    output_path = target_dir / file_name

    dataframe = annual_statement_to_dataframe(statement)
    dataframe.to_csv(output_path, encoding="utf-8-sig")

    return output_path
