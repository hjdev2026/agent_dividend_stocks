from __future__ import annotations

from dataclasses import dataclass

from agent.collector import AnnualFinancialStatement


@dataclass(slots=True)
class YearValue:
    year: str
    value: float


@dataclass(slots=True)
class FilterCheck:
    name: str
    passed: bool
    reason: str
    values: list[YearValue]


@dataclass(slots=True)
class FilterResult:
    revenue_growth: FilterCheck
    operating_income_growth: FilterCheck

    @property
    def passed(self) -> bool:
        return self.revenue_growth.passed and self.operating_income_growth.passed


def parse_numeric_value(raw_value: str) -> float | None:
    """Convert a WiseReport table cell into a float when possible."""
    cleaned = raw_value.strip().replace(",", "").replace("%", "")
    if not cleaned or cleaned in {"-", "N/A"}:
        return None

    try:
        return float(cleaned)
    except ValueError:
        return None


def extract_actual_year_values(
    statement: AnnualFinancialStatement,
    row_name: str,
) -> list[YearValue]:
    """
    Return actual annual values for a given row, excluding estimate columns and blanks.
    """
    raw_values = statement.rows.get(row_name, [])
    year_values: list[YearValue] = []

    for year, raw_value in zip(statement.years, raw_values, strict=False):
        if "(E)" in year:
            continue

        numeric_value = parse_numeric_value(raw_value)
        if numeric_value is None:
            continue

        year_values.append(YearValue(year=year, value=numeric_value))

    return year_values


def has_non_negative_growth_for_three_years(values: list[YearValue]) -> bool:
    """Check whether the latest 4 values imply 3 consecutive non-negative growth periods."""
    if len(values) < 4:
        return False

    recent_values = values[-4:]
    for previous, current in zip(recent_values, recent_values[1:], strict=False):
        if current.value < previous.value:
            return False

    return True


def evaluate_revenue_growth_filter(statement: AnnualFinancialStatement) -> FilterCheck:
    """Require revenue to grow or stay flat for the latest 3 year-over-year periods."""
    values = extract_actual_year_values(statement, "매출액")

    if len(values) < 4:
        return FilterCheck(
            name="revenue_growth",
            passed=False,
            reason="매출액 데이터가 4개 연도보다 적어서 3년 연속 성장 여부를 판단할 수 없습니다.",
            values=values,
        )

    recent_values = values[-4:]
    passed = has_non_negative_growth_for_three_years(values)
    reason = (
        "최근 3개 연속 연간 구간에서 매출액이 감소하지 않았습니다."
        if passed
        else "최근 3개 연속 연간 구간 중 매출액이 감소한 해가 있습니다."
    )

    return FilterCheck(
        name="revenue_growth",
        passed=passed,
        reason=reason,
        values=recent_values,
    )


def evaluate_operating_income_growth_filter(
    statement: AnnualFinancialStatement,
) -> FilterCheck:
    """
    Require operating income to stay positive and grow or stay flat
    for the latest 3 year-over-year periods.
    """
    values = extract_actual_year_values(statement, "영업이익")

    if len(values) < 4:
        return FilterCheck(
            name="operating_income_growth",
            passed=False,
            reason="영업이익 데이터가 4개 연도보다 적어서 3년 연속 성장 여부를 판단할 수 없습니다.",
            values=values,
        )

    recent_values = values[-4:]
    all_positive = all(value.value > 0 for value in recent_values)
    non_negative_growth = has_non_negative_growth_for_three_years(values)
    passed = all_positive and non_negative_growth

    if not all_positive:
        reason = "최근 4개 연도 중 적자이거나 0인 영업이익이 있습니다."
    elif not non_negative_growth:
        reason = "최근 3개 연속 연간 구간 중 영업이익이 감소한 해가 있습니다."
    else:
        reason = "최근 3개 연속 연간 구간에서 영업이익이 흑자를 유지하며 감소하지 않았습니다."

    return FilterCheck(
        name="operating_income_growth",
        passed=passed,
        reason=reason,
        values=recent_values,
    )


def evaluate_growth_filters(statement: AnnualFinancialStatement) -> FilterResult:
    """Evaluate the current first-pass growth filters for one company."""
    return FilterResult(
        revenue_growth=evaluate_revenue_growth_filter(statement),
        operating_income_growth=evaluate_operating_income_growth_filter(statement),
    )
