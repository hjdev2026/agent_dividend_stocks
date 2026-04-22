from pathlib import Path

from agent.collector import (
    collect_annual_financial_statement,
    extract_latest_investment_metrics,
    save_annual_statement_csv,
)
from agent.loader import load_listed_companies
from agent.scoring import evaluate_growth_filters


def main() -> None:
    data_file = Path("data/raw/상장법인목록.csv")
    companies = load_listed_companies(data_file)

    print(f"loaded companies: {len(companies)}")

    for company in companies[:5]:
        print(company)

    statement = collect_annual_financial_statement(companies[0])
    save_annual_statement_csv(statement)

    latest_metrics = extract_latest_investment_metrics(statement)
    filter_result = evaluate_growth_filters(statement)

    print(f"\nlatest investment metrics for {statement.company.name}:")
    for metric_name, metric in latest_metrics.items():
        print(f"{metric_name}: year={metric.year}, value={metric.value}")

    print(f"\ngrowth filters for {statement.company.name}:")
    print(
        f"revenue_growth: passed={filter_result.revenue_growth.passed}, "
        f"reason={filter_result.revenue_growth.reason}"
    )
    print(
        f"operating_income_growth: passed={filter_result.operating_income_growth.passed}, "
        f"reason={filter_result.operating_income_growth.reason}"
    )
    print(f"overall_passed: {filter_result.passed}")


if __name__ == "__main__":
    main()
