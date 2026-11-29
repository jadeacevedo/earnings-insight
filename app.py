"""Streamlit Q3 earnings dashboard backed by SEC filing datasets."""

from __future__ import annotations

import streamlit as st

from earnings_insight.analysis import build_report
from earnings_insight.excel import create_workbook
from earnings_insight.sec_data import (
    fetch_dataset,
    find_q3_filing,
    read_filing_numbers,
    read_submissions,
)


@st.cache_data(show_spinner=False)
def _get_dataset(period: str, contact: str) -> bytes:
    return fetch_dataset(period, f"Earnings Insight Dashboard contact={contact}")


def _money(value: float | None) -> str:
    return f"${value:,.0f}" if value is not None else "N/A"


def _growth(value: float | None) -> str:
    return f"{value:+.1f}%" if value is not None else "N/A"


def _metric(report: dict, name: str) -> dict:
    return next(row for row in report["metrics"] + report["margins"] if row["metric"] == name)


def _overview(report: dict) -> list[str]:
    highlights = []
    for name in ("Revenue", "Net income"):
        metric = _metric(report, name)
        change = metric["change_pct"]
        if change is None:
            highlights.append(f"{name} year-over-year comparison is unavailable.")
        elif change > 0:
            highlights.append(f"{name} increased {change:.1f}% year over year.")
        elif change < 0:
            highlights.append(f"{name} decreased {abs(change):.1f}% year over year.")
        else:
            highlights.append(f"{name} was unchanged year over year.")

    margin = _metric(report, "Operating margin")
    if margin["change_pct"] is not None:
        direction = "expanded" if margin["change_pct"] > 0 else "contracted"
        if margin["change_pct"] == 0:
            highlights.append("Operating margin was unchanged from the prior-year quarter.")
        else:
            highlights.append(
                f"Operating margin {direction} {abs(margin['change_pct']):.1f} percentage points."
            )
    return highlights


st.set_page_config(
    page_title="Q3 Earnings Insight",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="collapsed",
)

st.markdown(
    """
    <style>
    :root {
        --ink: #172b4d;
        --blue: #1769aa;
        --muted: #64748b;
        --line: #dce5ef;
        --wash: #f3f7fb;
    }
    .stApp { background: #f7f9fc; color: var(--ink); }
    .block-container { max-width: 1280px; padding-top: 1.5rem; }
    .report-masthead {
        background: linear-gradient(115deg, #102d50 0%, #1769aa 100%);
        border-radius: 12px;
        color: white;
        padding: 1.7rem 2rem 1.5rem;
        margin-bottom: 1.25rem;
    }
    .report-kicker {
        color: #b9d8f1;
        font-size: .78rem;
        font-weight: 700;
        letter-spacing: .13em;
        text-transform: uppercase;
    }
    .report-masthead h1 {
        color: white;
        font-size: 2rem;
        margin: .35rem 0 .25rem;
    }
    .report-masthead p { color: #e3edf7; margin: 0; }
    h2, h3 { color: #17365d; }
    div[data-testid="stMetric"] {
        background: white;
        border: 1px solid var(--line);
        border-top: 3px solid var(--blue);
        border-radius: 8px;
        padding: 1rem 1.1rem;
        min-height: 120px;
    }
    div[data-testid="stMetricLabel"] { color: var(--muted); }
    div[data-testid="stMetricValue"] { color: var(--ink); }
    div[data-testid="stVerticalBlockBorderWrapper"] {
        background: white;
        border-color: var(--line);
        border-radius: 9px;
    }
    .section-note { color: var(--muted); font-size: .9rem; }
    </style>
    """,
    unsafe_allow_html=True,
)

st.markdown(
    """
    <header class="report-masthead">
      <div class="report-kicker">Company earnings report · SEC filings</div>
      <h1>Q3 Earnings Insight</h1>
      <p>Reported quarterly performance, year-over-year growth, and profitability.</p>
    </header>
    """,
    unsafe_allow_html=True,
)

with st.container(border=True):
    st.subheader("Select a filing")
    with st.form("company_selection"):
        company_col, period_col, contact_col = st.columns([1, 1, 1.3])
        with company_col:
            cik = st.text_input(
                "Company CIK",
                value="320193",
                help="SEC Central Index Key. Example: Apple is 320193.",
            )
            fiscal_year = st.number_input(
                "Fiscal year", min_value=2009, max_value=2035, value=2025
            )
        with period_col:
            dataset_period = st.text_input(
                "SEC dataset period",
                value="2025q3",
                help="Calendar quarter the filing was submitted, e.g. 2025q3.",
            )
        with contact_col:
            contact = st.text_input(
                "Contact email",
                help="Used in the identifying User-Agent requested by the SEC.",
            )
        submitted = st.form_submit_button(
            "Load Q3 report", type="primary", width="stretch"
        )

if submitted:
    if not cik.strip().isdigit():
        st.error("Enter a numeric SEC CIK.")
    elif "@" not in contact:
        st.error("Enter a contact email for the SEC User-Agent.")
    else:
        try:
            with st.spinner("Loading SEC filing data and preparing the report..."):
                dataset = _get_dataset(dataset_period.strip(), contact.strip())
                submissions = read_submissions(dataset)
                filing = find_q3_filing(submissions, cik.strip(), int(fiscal_year))
                numbers = read_filing_numbers(dataset, filing["adsh"])
                report = build_report(filing, numbers)
                workbook = create_workbook(report)
            st.session_state["report"] = report
            st.session_state["workbook"] = workbook
        except (ValueError, RuntimeError) as exc:
            st.error(str(exc))

if "report" not in st.session_state:
    st.info(
        "Load a Q3 10-Q to see the earnings overview, reported-results scorecard, "
        "growth comparisons, and filing notes."
    )
else:
    report = st.session_state["report"]
    st.markdown(
        f"## {report['company']}",
    )
    st.caption(
        f"Fiscal year {report['fiscal_year']} · Period ended {report['period']} · "
        f"10-Q filed {report['filed']} · CIK {report['cik']}"
    )

    st.subheader("Key metrics")
    revenue = _metric(report, "Revenue")
    operating_income = _metric(report, "Operating income")
    net_income = _metric(report, "Net income")
    operating_margin = _metric(report, "Operating margin")
    cards = st.columns(4)
    cards[0].metric(
        "Q3 revenue",
        _money(revenue["current"]),
        f"{_growth(revenue['change_pct'])} YoY" if revenue["change_pct"] is not None else "YoY unavailable",
    )
    cards[1].metric(
        "Q3 operating income",
        _money(operating_income["current"]),
        f"{_growth(operating_income['change_pct'])} YoY"
        if operating_income["change_pct"] is not None
        else "YoY unavailable",
    )
    cards[2].metric(
        "Q3 net income",
        _money(net_income["current"]),
        f"{_growth(net_income['change_pct'])} YoY"
        if net_income["change_pct"] is not None
        else "YoY unavailable",
    )
    margin_delta = operating_margin["change_pct"]
    cards[3].metric(
        "Operating margin",
        f"{operating_margin['current']:.1f}%"
        if operating_margin["current"] is not None
        else "N/A",
        f"{margin_delta:+.1f} pp YoY" if margin_delta is not None else "YoY unavailable",
    )

    st.divider()
    st.subheader("Earnings overview")
    st.caption("A concise read-through based on reported SEC figures.")
    with st.container(border=True):
        for item in _overview(report):
            st.markdown(f"- {item}")
        st.caption(
            "These comparisons describe reported results; they do not measure "
            "performance against analyst expectations."
        )

    st.divider()
    st.subheader("Q3 reported-results scorecard")
    st.caption(
        "Quarterly SEC-reported figures compared with the same tagged metric "
        "from the prior-year quarter."
    )
    scorecard = []
    for metric in report["metrics"]:
        scorecard.append(
            {
                "Measure": metric["metric"],
                "Q3 reported": _money(metric["current"]),
                "Prior-year Q3": _money(metric["prior_year"]),
                "Year-over-year": _growth(metric["change_pct"]),
            }
        )
    for metric in report["margins"]:
        scorecard.append(
            {
                "Measure": metric["metric"],
                "Q3 reported": f"{metric['current']:.1f}%"
                if metric["current"] is not None
                else "N/A",
                "Prior-year Q3": f"{metric['prior_year']:.1f}%"
                if metric["prior_year"] is not None
                else "N/A",
                "Year-over-year": f"{metric['change_pct']:+.1f} pp"
                if metric["change_pct"] is not None
                else "N/A",
            }
        )
    st.dataframe(scorecard, hide_index=True, width="stretch")

    st.divider()
    st.subheader("Quarterly growth")
    st.caption("Reported Q3 amounts in USD. Charts use separate scales for readability.")
    revenue_chart, earnings_chart = st.columns(2)
    with revenue_chart:
        st.markdown("#### Revenue")
        st.bar_chart(
            {
                "Quarter": ["Prior-year Q3", "Current Q3"],
                "Revenue": [revenue["prior_year"], revenue["current"]],
            },
            x="Quarter",
            y="Revenue",
            y_label="USD",
        )
    with earnings_chart:
        st.markdown("#### Profit measures")
        profit_metrics = [
            _metric(report, name)
            for name in ("Gross profit", "Operating income", "Net income")
        ]
        st.bar_chart(
            {
                "Measure": [metric["metric"] for metric in profit_metrics],
                "Prior-year Q3": [metric["prior_year"] for metric in profit_metrics],
                "Current Q3": [metric["current"] for metric in profit_metrics],
            },
            x="Measure",
            y=["Prior-year Q3", "Current Q3"],
            y_label="USD",
        )

    st.divider()
    notes_col, download_col = st.columns([2, 1])
    with notes_col:
        st.subheader("Source & methodology")
        st.markdown(
            f"""
            - **Source:** SEC Financial Statement Data Sets (`SUB.txt` and `NUM.txt`)
            - **Filing:** Form 10-Q, accession `{report['accession']}`
            - **Quarterly values:** USD facts reported for the filing's period.
            - **Year-over-year:** Same reported metric compared with a date within
              45 days of the prior-year quarter-end.
            - **Availability:** SEC filings do not provide analyst consensus,
              earnings surprises, forward estimates, or valuation multiples.
              Those items in the reference report require a separate estimates
              and market-data source.
            """
        )
    with download_col:
        st.subheader("Export")
        st.download_button(
            "Download Excel report",
            data=st.session_state["workbook"],
            file_name=f"q3_earnings_{report['cik']}_{report['fiscal_year']}.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            type="primary",
            width="stretch",
        )
