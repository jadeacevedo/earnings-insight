import io
import unittest
import zipfile

from openpyxl import load_workbook

from earnings_insight.analysis import build_report
from earnings_insight.excel import create_workbook
from earnings_insight.sec_data import (
    find_q3_filing,
    read_filing_numbers,
    read_submissions,
)


class AnalysisTests(unittest.TestCase):
    def test_reads_lowercase_sec_dataset_filenames(self):
        dataset_buffer = io.BytesIO()
        with zipfile.ZipFile(dataset_buffer, "w") as archive:
            archive.writestr(
                "sub.txt",
                "adsh\tcik\tname\tform\tperiod\tfy\tfp\n"
                "accession\t1\tExample Corp\t10-Q\t20250930\t2025\tQ3\n",
            )
            archive.writestr(
                "num.txt",
                "adsh\ttag\tversion\tcoreg\tddate\tqtrs\tuom\tvalue\n"
                "accession\tRevenues\tus-gaap\t\t20250930\t1\tUSD\t100\n",
            )

        dataset = dataset_buffer.getvalue()
        submissions = read_submissions(dataset)
        numbers = read_filing_numbers(dataset, "accession")

        self.assertEqual(submissions[0]["name"], "Example Corp")
        self.assertEqual(numbers[0]["value"], "100")

    def test_finds_original_q3_filing_and_uses_same_metric_for_comparison(self):
        submissions = [
            {
                "cik": "0000320193",
                "name": "Example Corp",
                "fp": "Q3",
                "fy": "2025",
                "period": "20250927",
                "form": "10-Q",
                "filed": "2025-11-01",
                "accepted": "2025-11-01T10:00:00",
                "adsh": "original",
            },
            {
                "cik": "0000320193",
                "name": "Example Corp",
                "fp": "Q3",
                "fy": "2025",
                "period": "20250927",
                "form": "10-Q/A",
                "filed": "2025-11-10",
                "accepted": "2025-11-10T10:00:00",
                "adsh": "amended",
            },
        ]
        filing = find_q3_filing(submissions, 320193, 2025)
        self.assertEqual(filing["adsh"], "original")

        numbers = [
            {
                "tag": "Revenues",
                "ddate": "20250927",
                "qtrs": "1",
                "uom": "USD",
                "coreg": "",
                "value": "1000",
            },
            {
                "tag": "Revenues",
                "ddate": "20240928",
                "qtrs": "1",
                "uom": "USD",
                "coreg": "",
                "value": "800",
            },
            {
                "tag": "NetIncomeLoss",
                "ddate": "20250927",
                "qtrs": "1",
                "uom": "USD",
                "coreg": "",
                "value": "200",
            },
        ]
        report = build_report(filing, numbers)
        revenue = next(
            item for item in report["metrics"] if item["metric"] == "Revenue"
        )
        self.assertEqual(revenue["current"], 1000)
        self.assertEqual(revenue["prior_year"], 800)
        self.assertEqual(revenue["change_pct"], 25)
        self.assertEqual(
            report["observations"][0], "Revenue increased 25.0% year over year."
        )

    def test_excel_dashboard_formats_margins_and_includes_chart(self):
        filing = {
            "name": "Example Corp",
            "cik": "1",
            "fy": "2025",
            "period": "20250930",
            "filed": "2025-11-01",
            "adsh": "example-accession",
        }
        numbers = []
        for tag, current, previous in (
            ("Revenues", "1000", "900"),
            ("GrossProfit", "400", "300"),
            ("OperatingIncomeLoss", "200", "150"),
            ("NetIncomeLoss", "100", "90"),
        ):
            for period, value in (("20250930", current), ("20240930", previous)):
                numbers.append(
                    {
                        "tag": tag,
                        "ddate": period,
                        "qtrs": "1",
                        "uom": "USD",
                        "coreg": "",
                        "value": value,
                    }
                )
        workbook_bytes = create_workbook(build_report(filing, numbers))
        workbook = load_workbook(io.BytesIO(workbook_bytes))

        dashboard = workbook["Dashboard"]
        self.assertEqual(dashboard["B9"].value, 0.4)
        self.assertAlmostEqual(dashboard["D9"].value, 6.6667, places=3)
        self.assertIn("pp", dashboard["D9"].number_format)
        self.assertEqual(len(dashboard._charts), 1)

    def test_excludes_non_usd_and_company_dimension_facts(self):
        filing = {
            "name": "Example Corp",
            "cik": "1",
            "fy": "2025",
            "period": "20250930",
        }
        numbers = [
            {
                "tag": "Revenues",
                "ddate": "20250930",
                "qtrs": "1",
                "uom": "EUR",
                "coreg": "",
                "value": "99",
            },
            {
                "tag": "Revenues",
                "ddate": "20250930",
                "qtrs": "1",
                "uom": "USD",
                "coreg": "Subsidiary",
                "value": "50",
            },
        ]
        report = build_report(filing, numbers)
        revenue = next(
            item for item in report["metrics"] if item["metric"] == "Revenue"
        )
        self.assertIsNone(revenue["current"])
        self.assertIsNone(revenue["change_pct"])
