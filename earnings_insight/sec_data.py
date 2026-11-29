"""Download and read SEC Financial Statement Data Sets."""

from __future__ import annotations

import csv
import io
import os
import re
import urllib.request
import zipfile


SEC_DATASET_URL = (
    "https://www.sec.gov/files/dera/data/financial-statement-data-sets/{period}.zip"
)


def fetch_dataset(period: str, user_agent: str | None = None) -> bytes:
    """Fetch a quarterly SEC dataset ZIP using the SEC-required identifying header."""
    if not re.fullmatch(r"\d{4}q[1-4]", period.lower()):
        raise ValueError("Dataset period must look like 2025q4.")

    identity = user_agent or os.environ.get("SEC_USER_AGENT")
    if not identity or "@" not in identity:
        raise ValueError(
            "Set SEC_USER_AGENT to an identifying value with a contact email, "
            "or provide one when downloading."
        )

    request = urllib.request.Request(
        SEC_DATASET_URL.format(period=period.lower()),
        headers={"User-Agent": identity, "Accept-Encoding": "gzip, deflate"},
    )
    try:
        with urllib.request.urlopen(request, timeout=90) as response:
            return response.read()
    except Exception as exc:
        raise RuntimeError(
            f"Could not download SEC dataset {period}: {exc}"
        ) from exc


def _read_tsv(archive: zipfile.ZipFile, filename: str):
    member = next(
        (
            name
            for name in archive.namelist()
            if name.rsplit("/", 1)[-1].casefold() == filename.casefold()
        ),
        None,
    )
    if member is None:
        raise ValueError(f"SEC dataset is missing {filename}.")
    content = archive.read(member)
    text = io.TextIOWrapper(io.BytesIO(content), encoding="latin-1", newline="")
    yield from csv.DictReader(text, delimiter="\t")


def read_submissions(dataset: bytes) -> list[dict[str, str]]:
    """Return submission rows needed to identify an issuer's Q3 filing."""
    with zipfile.ZipFile(io.BytesIO(dataset)) as archive:
        return list(_read_tsv(archive, "SUB.txt"))


def find_q3_filing(
    submissions: list[dict[str, str]], cik: str | int, year: int
) -> dict[str, str]:
    """Find the original 10-Q for fiscal Q3, preferring amendments only as fallback."""
    normalized_cik = str(cik).strip().lstrip("0") or "0"
    matches = [
        row
        for row in submissions
        if (row.get("cik", "").strip().lstrip("0") or "0") == normalized_cik
        and row.get("fp", "").strip().upper() == "Q3"
        and (
            row.get("fy", "").strip() == str(year)
            or row.get("period", "").startswith(str(year))
        )
        and row.get("form", "").strip().upper() in {"10-Q", "10-Q/A"}
    ]
    originals = [row for row in matches if row.get("form", "").strip().upper() == "10-Q"]
    candidates = originals or matches
    if not candidates:
        raise ValueError(
            f"No Q3 10-Q filing found for CIK {cik} in fiscal year {year}. "
            "Check the CIK, fiscal year, and SEC dataset period."
        )
    return max(
        candidates,
        key=lambda row: (row.get("accepted", ""), row.get("filed", "")),
    )


def read_filing_numbers(dataset: bytes, accession: str) -> list[dict[str, str]]:
    """Read only the numeric facts belonging to one SEC accession number."""
    with zipfile.ZipFile(io.BytesIO(dataset)) as archive:
        return [
            row
            for row in _read_tsv(archive, "NUM.txt")
            if row.get("adsh") == accession
        ]
