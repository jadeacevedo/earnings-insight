"""Generate an Excel earnings dashboard from a SEC quarterly dataset."""

from __future__ import annotations

import argparse
import io
from typing import Any

from openpyxl import Workbook
from openpyxl.chart import BarChart, Reference
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

from earnings_insight.analysis import build_report
from earnings_insight.sec_data import (
    fetch_dataset,
    find_q3_filing,
    read_filing_numbers,
    read_submissions,
)


NAVY = "17365D"
BLUE = "4472C4"
LIGHT_BLUE = "D9EAF7"


def _format_money(value: float | None) -> float | str:
    return value if value is not None else "N/A"


def create_workbook(report: dict[str, Any]) -> bytes:
    workbook = Workbook()
    dashboard = workbook.active
    dashboard.title = "Dashboard"
    data = workbook.create_sheet("Quarterly data")
    notes = workbook.create_sheet("Notes")

    dashboard["A1"] = f"Q3 Earnings Insight | {report['company']}"
    dashboard["A1"].font = Font(size=18, bold=True, color="FFFFFF")
    dashboard["A1"].fill = PatternFill("solid", fgColor=NAVY)
    dashboard.merge_cells("A1:D1")
    dashboard["A2"] = (
        f"Fiscal year {report['fiscal_year']} | Period ended {report['period']} "
        f"| Filed {report['filed']}"
    )
    dashboard.merge_cells("A2:D2")
    dashboard["A2"].font = Font(italic=True, color="666666")

    headers = ["Metric", "Q3 current", "Q3 prior year", "YoY change"]
    for column, value in enumerate(headers, 1):
        cell = dashboard.cell(row=4, column=column, value=value)
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = PatternFill("solid", fgColor=BLUE)

    all_metrics = report["metrics"] + report["margins"]
    for row_number, metric in enumerate(all_metrics, 5):
        is_margin = metric in report["margins"]
        dashboard.cell(row_number, 1, metric["metric"])
        current = metric["current"]
        prior_year = metric["prior_year"]
        dashboard.cell(
            row_number,
            2,
            current / 100 if is_margin and current is not None else _format_money(current),
        )
        dashboard.cell(
            row_number,
            3,
            prior_year / 100
            if is_margin and prior_year is not None
            else _format_money(prior_year),
        )
        dashboard.cell(
            row_number,
            4,
            (
                metric["change_pct"]
                if is_margin
                else metric["change_pct"] / 100
            )
            if metric["change_pct"] is not None
            else "N/A",
        )
        if is_margin:
            for column in (2, 3, 4):
                dashboard.cell(row_number, column).number_format = (
                    '0.0 "pp";[Red](0.0) "pp"'
                    if column == 4
                    else "0.0%"
                )
        else:
            for column in (2, 3):
                dashboard.cell(row_number, column).number_format = '$#,##0;[Red]($#,##0)'
            dashboard.cell(row_number, 4).number_format = "0.0%;[Red](0.0%)"

    observation_row = 12
    dashboard.cell(observation_row, 1, "Highlights")
    dashboard.cell(observation_row, 1).font = Font(bold=True, color=NAVY, size=12)
    for offset, observation in enumerate(report["observations"], 1):
        dashboard.cell(observation_row + offset, 1, f"• {observation}")
        dashboard.merge_cells(
            start_row=observation_row + offset,
            start_column=1,
            end_row=observation_row + offset,
            end_column=4,
        )

    data.append(headers)
    for metric in all_metrics:
        data.append(
            [
                metric["metric"],
                _format_money(metric["current"]),
                _format_money(metric["prior_year"]),
                metric["change_pct"]
                if metric["change_pct"] is not None
                else "N/A",
            ]
        )
    for cell in data[1]:
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = PatternFill("solid", fgColor=BLUE)

    chart = BarChart()
    chart.type = "col"
    chart.style = 10
    chart.title = "Q3 revenue and earnings (USD)"
    chart.y_axis.title = "USD"
    chart.x_axis.title = "Metric"
    chart.add_data(Reference(data, min_col=2, max_col=3, min_row=1, max_row=5), titles_from_data=True)
    chart.set_categories(Reference(data, min_col=1, min_row=2, max_row=5))
    chart.height = 8
    chart.width = 16
    dashboard.add_chart(chart, "F4")

    notes["A1"] = "Source and methodology"
    notes["A1"].font = Font(bold=True, color="FFFFFF", size=14)
    notes["A1"].fill = PatternFill("solid", fgColor=NAVY)
    notes["A2"] = "Source"
    notes["B2"] = "SEC Financial Statement Data Sets (SUB.txt and NUM.txt)"
    notes["A3"] = "SEC accession"
    notes["B3"] = report["accession"]
    notes["A4"] = "Revenue and earnings"
    notes["B4"] = (
        "Quarterly duration facts (qtrs=1), in USD, from the selected 10-Q filing."
    )
    notes["A5"] = "Comparison"
    notes["B5"] = "Same tagged metric and quarter end in the prior year."
    notes["A6"] = "Margins"
    notes["B6"] = "Profit metric divided by revenue; change is shown in percentage points."
    notes["A7"] = "Interpretation"
    notes["B7"] = (
        "Highlights are simple arithmetic comparisons, not investment advice."
    )
    notes["A8"] = "Tag used for each reported metric"
    for index, metric in enumerate(report["metrics"], 9):
        notes.cell(index, 1, metric["metric"])
        notes.cell(index, 2, metric["tag"] or "Not reported")
    notes.column_dimensions["A"].width = 28
    notes.column_dimensions["B"].width = 100
    for row in notes.iter_rows():
        for cell in row:
            cell.alignment = Alignment(vertical="top", wrap_text=True)

    for sheet in (dashboard, data):
        sheet.freeze_panes = "A5" if sheet is dashboard else "A2"
        for column, width in enumerate((25, 20, 20, 18), 1):
            sheet.column_dimensions[get_column_letter(column)].width = width
        for row in sheet.iter_rows():
            for cell in row:
                if cell.row > 2 and cell.row % 2 == 0:
                    cell.fill = PatternFill("solid", fgColor=LIGHT_BLUE)

    output = io.BytesIO()
    workbook.save(output)
    return output.getvalue()


def generate_workbook(
    cik: str,
    year: int,
    user_agent: str | None = None,
    dataset_period: str | None = None,
) -> bytes:
    dataset = fetch_dataset(dataset_period or f"{year}q4", user_agent)
    submissions = read_submissions(dataset)
    filing = find_q3_filing(submissions, cik, year)
    numbers = read_filing_numbers(dataset, filing["adsh"])
    return create_workbook(build_report(filing, numbers))


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Create an Excel workbook from an SEC Q3 10-Q filing."
    )
    parser.add_argument("--cik", required=True, help="Company CIK, e.g. 320193")
    parser.add_argument("--year", required=True, type=int, help="Fiscal year")
    parser.add_argument(
        "--dataset-period",
        help="SEC submission package, e.g. 2025q3. Defaults to YEARq4 "
        "for calendar-year companies.",
    )
    parser.add_argument("--output", default="q3_earnings_dashboard.xlsx")
    parser.add_argument(
        "--user-agent",
        help="SEC-identifying User-Agent including a contact email "
        "(or set SEC_USER_AGENT).",
    )
    args = parser.parse_args()
    workbook = generate_workbook(
        args.cik, args.year, args.user_agent, args.dataset_period
    )
    with open(args.output, "wb") as file:
        file.write(workbook)
    print(f"Saved Excel dashboard to {args.output}")


if __name__ == "__main__":
    main()
