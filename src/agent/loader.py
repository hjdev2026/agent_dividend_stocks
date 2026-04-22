from __future__ import annotations

from csv import DictReader
from dataclasses import dataclass
from pathlib import Path
from typing import TextIO


@dataclass(slots=True)
class ListedCompany:
    name: str
    market: str
    code: str


def normalize_stock_code(value: str) -> str:
    """Return a cleaned stock code string from the raw CSV value."""
    return str(value).strip().upper()


def open_csv_with_fallback(csv_path: Path) -> TextIO:
    """Open a CSV file using common encodings for Korean stock data files."""
    last_error: UnicodeDecodeError | None = None

    for encoding in ("utf-8-sig", "cp949", "euc-kr", "utf-8"):
        file = csv_path.open(mode="r", encoding=encoding, newline="")
        try:
            file.read(1)
            file.seek(0)
            return file
        except UnicodeDecodeError as error:
            last_error = error
            file.close()

    if last_error is None:
        raise UnicodeDecodeError("unknown", b"", 0, 1, "failed to decode CSV")

    raise UnicodeDecodeError(
        last_error.encoding,
        last_error.object,
        last_error.start,
        last_error.end,
        "failed to decode CSV with supported encodings",
    )


def load_listed_companies(file_path: str | Path) -> list[ListedCompany]:
    """
    Load listed companies from the KRX company list CSV file.

    The first version keeps only the fields we need for the next crawl step:
    company name, market, and stock code.
    """
    csv_path = Path(file_path)

    if not csv_path.exists():
        raise FileNotFoundError(f"CSV file not found: {csv_path}")

    companies: list[ListedCompany] = []

    with open_csv_with_fallback(csv_path) as file:
        reader = DictReader(file)

        for row in reader:
            name = str(row.get("회사명", "")).strip()
            market = str(row.get("시장구분", "")).strip()
            code = normalize_stock_code(row.get("종목코드", ""))

            if not name or not market or not code:
                continue

            companies.append(ListedCompany(name=name, market=market, code=code))

    return companies
