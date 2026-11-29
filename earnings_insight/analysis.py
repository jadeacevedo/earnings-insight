"""Normalize SEC numeric facts into a compact Q3 earnings report."""

from __future__ import annotations

from datetime import date
from typing import Any


FLOW_METRICS: dict[str, tuple[str, ...]] = {
    "Revenue": (
        "RevenueFromContractWithCustomerExcludingAssessedTax",
        "SalesRevenueNet",
        "Revenues",
        "RevenueFromContractWithCustomerIncludingAssessedTax",
    ),
    "Gross profit": ("GrossProfit",),
    "Operating income": ("OperatingIncomeLoss",),
    "Net income": ("NetIncomeLoss", "ProfitLoss"),
}


def _prior_year_date(period: str) -> str:
    try:
        current = date(
            int(period[:4]), int(period[4:6]), int(period[6:8])
        )
    except (ValueError, IndexError) as exc:
        raise ValueError(f"Invalid SEC reporting period: {period!r}.") from exc
    try:
        prior = current.replace(year=current.year - 1)
    except ValueError:
        prior = current.replace(year=current.year - 1, day=28)
    return prior.strftime("%Y%m%d")


def _find_prior_year_fact(
    numbers: list[dict[str, str]], tag: str, period: str
) -> float | None:
    target = date(
        int(_prior_year_date(period)[:4]),
        int(_prior_year_date(period)[4:6]),
        int(_prior_year_date(period)[6:8]),
    )
    matching = []
    for row in numbers:
        if (
            row.get("tag") != tag
            or row.get("qtrs") != "1"
            or row.get("uom") != "USD"
            or row.get("coreg", "").strip()
        ):
            continue
        try:
            row_date = date(
                int(row["ddate"][:4]), int(row["ddate"][4:6]), int(row["ddate"][6:8])
            )
            value = float(row["value"])
        except (KeyError, ValueError):
            continue
        days_apart = abs((row_date - target).days)
        if row_date.year == target.year and days_apart <= 45:
            matching.append((days_apart, value))
    return min(matching, key=lambda item: item[0])[1] if matching else None


def _find_fact(
    numbers: list[dict[str, str]],
    tags: tuple[str, ...],
    period: str,
    qtrs: str,
) -> tuple[float | None, str | None]:
    for tag in tags:
        matching = [
            row
            for row in numbers
            if row.get("tag") == tag
            and row.get("ddate") == period
            and row.get("qtrs") == qtrs
            and row.get("uom") == "USD"
            and not row.get("coreg", "").strip()
        ]
        if matching:
            try:
                return float(matching[0]["value"]), tag
            except (KeyError, ValueError):
                continue
    return None, None


def _metric_row(
    numbers: list[dict[str, str]], name: str, tags: tuple[str, ...], period: str
) -> dict[str, Any]:
    current, tag = _find_fact(numbers, tags, period, "1")
    previous = _find_prior_year_fact(numbers, tag, period) if tag else None
    change_pct = (
        ((current - previous) / abs(previous)) * 100
        if current is not None and previous not in (None, 0)
        else None
    )
    return {
        "metric": name,
        "current": current,
        "prior_year": previous,
        "change_pct": change_pct,
        "tag": tag,
    }


def build_report(
    filing: dict[str, str], numbers: list[dict[str, str]]
) -> dict[str, Any]:
    """Create comparable quarterly metrics and concise, rules-based observations."""
    period = filing.get("period", "")
    if len(period) != 8 or not period.isdigit():
        raise ValueError("The selected filing has no valid eight-digit period.")

    metrics = [
        _metric_row(numbers, name, tags, period)
        for name, tags in FLOW_METRICS.items()
    ]
    by_name = {metric["metric"]: metric for metric in metrics}
    revenue = by_name["Revenue"]
    gross_profit = by_name["Gross profit"]
    operating_income = by_name["Operating income"]
    net_income = by_name["Net income"]

    margins = []
    for name, metric in (
        ("Gross margin", gross_profit),
        ("Operating margin", operating_income),
        ("Net margin", net_income),
    ):
        current_margin = (
            metric["current"] / revenue["current"] * 100
            if metric["current"] is not None
            and revenue["current"] not in (None, 0)
            else None
        )
        prior_margin = (
            metric["prior_year"] / revenue["prior_year"] * 100
            if metric["prior_year"] is not None
            and revenue["prior_year"] not in (None, 0)
            else None
        )
        margins.append(
            {
                "metric": name,
                "current": current_margin,
                "prior_year": prior_margin,
                "change_pct": (
                    current_margin - prior_margin
                    if current_margin is not None and prior_margin is not None
                    else None
                ),
                "tag": None,
            }
        )

    return {
        "company": filing.get("name", "Unknown issuer"),
        "cik": filing.get("cik", ""),
        "fiscal_year": filing.get("fy", ""),
        "period": period,
        "filed": filing.get("filed", ""),
        "accession": filing.get("adsh", ""),
        "metrics": metrics,
        "margins": margins,
        "observations": _observations(revenue, net_income),
    }


def _observations(
    revenue: dict[str, Any], net_income: dict[str, Any]
) -> list[str]:
    notes = []
    revenue_change = revenue["change_pct"]
    income_change = net_income["change_pct"]
    if revenue_change is not None:
        direction = "increased" if revenue_change >= 0 else "decreased"
        notes.append(f"Revenue {direction} {abs(revenue_change):.1f}% year over year.")
    if income_change is not None:
        direction = "increased" if income_change >= 0 else "decreased"
        notes.append(
            f"Net income {direction} {abs(income_change):.1f}% year over year."
        )
    if not notes:
        notes.append(
            "Year-over-year comparisons are unavailable for the selected filing."
        )
    return notes
