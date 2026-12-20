"""Verifikasi hasil pengiriman indikator ke api_tiruan."""

from __future__ import annotations

import argparse
import json
import math
import sys
from dataclasses import dataclass
from pathlib import Path

import requests

DEFAULT_URL = "http://127.0.0.1:8099"
DEFAULT_EXPECTED = Path(__file__).resolve().parents[2] / "results/indikator_hasil.json"


@dataclass(frozen=True)
class VerificationReport:
    passed: bool
    total_records: int
    unique_codes: int
    expected_count: int
    missing: list[str]
    duplicates: list[str]
    extra: list[str]
    invalid: list[str]
    mismatches: list[str]


def fetch_results(base_url: str, timeout: float = 5.0) -> list[dict]:
    url = base_url.rstrip("/") + "/"
    response = requests.get(url, timeout=timeout)

    if response.status_code != 200:
        raise RuntimeError(
            f"GET {url} mengembalikan status code {response.status_code}"
        )

    data = response.json()

    if not isinstance(data, list):
        raise ValueError("Response GET bukan list")

    return data


def group_by_code(
        records: list[dict],
) -> tuple[dict[str, list[dict]], list[str]]:
    groups: dict[str, list[dict]] = {}
    invalid: list[str] = []

    for record in records:

        code = record.get("kode")

        if not isinstance(code, str) or not code.strip():
            invalid.append(json.dumps(record, ensure_ascii=False)[:120])
            continue

        groups.setdefault(code.strip(), []).append(record)

    return groups, invalid


def same_number(a, b) -> bool:
    if a is None or b is None:
        return a is None and b is None

    try:
        return math.isclose(float(a), float(b), rel_tol=1e-09, abs_tol=1e-09)
    except (TypeError, ValueError):
        return False


def same_sources(a, b) -> bool:
    if not isinstance(a, list) or not isinstance(b, list):
        return False

    try:
        return set(a) == set(b)
    except TypeError:
        return False


def compare(records: list[dict], expected: list[dict]) -> VerificationReport:
    if not isinstance(records, list):
        raise ValueError("Records bukan list")
    if not isinstance(expected, list):
        raise ValueError("Expected bukan list")

    expected_by_code: dict[str, dict] = {}

    for item in expected:
        code = item.get("kode") if isinstance(item, dict) else None

        if not isinstance(code, str) or not code.strip():
            raise ValueError(f"Payload expected tanpa kode valid: {item!r}")

        code = code.strip()

        if code in expected_by_code:
            raise ValueError(f"Kode duplikat di expected: {code}")

        expected_by_code[code] = item

    groups, invalid = group_by_code(records)
    missing = sorted(set(expected_by_code) - set(groups))
    extra = sorted(set(groups) - set(expected_by_code))
    duplicates = sorted(
        code for code, items in groups.items() if len(items) > 1
    )
    mismatches: list[str] = []

    for code in sorted(set(expected_by_code) & set(groups)):
        if len(groups[code]) != 1:
            continue

        actual = groups[code][0]
        expected_item = expected_by_code[code]

        actual_status = actual.get("status")
        expected_status = expected_item.get("status")

        if actual_status != expected_status:
            mismatches.append(
                f"{code}: status {actual_status!r} != {expected_status!r}"
            )

        actual_achievement = actual.get("capaian")
        expected_achievement = expected_item.get("capaian")

        if not same_number(actual_achievement, expected_achievement):
            mismatches.append(
                f"{code}: capaian {actual_achievement!r} "
                f"!= {expected_achievement!r}"
            )

        actual_sources = actual.get("sumber")
        expected_sources = expected_item.get("sumber")

        if not same_sources(actual_sources, expected_sources):
            mismatches.append(
                f"{code}: sumber {actual_sources!r} != {expected_sources!r}"
            )

    passed = (
        len(records) == len(expected)
        and len(groups) == len(expected)
        and not missing
        and not duplicates
        and not extra
        and not invalid
        and not mismatches
    )

    return VerificationReport(
        passed=passed,
        total_records=len(records),
        unique_codes=len(groups),
        expected_count=len(expected),
        missing=missing,
        duplicates=duplicates,
        extra=extra,
        invalid=invalid,
        mismatches=mismatches,
    )


def verify_all(
        base_url: str,
        expected: list[dict],
        timeout: float = 5.0,
) -> VerificationReport:
    return compare(fetch_results(base_url, timeout), expected)


def format_report(report: VerificationReport) -> str:
    status = "LULUS" if report.passed else "GAGAL"

    lines = [
        f"Verifikasi: {status}",
        (
            f"Record: {report.total_records}, "
            f"kode unik: {report.unique_codes}, "
            f"expected: {report.expected_count}"
        ),
        f"Hilang     : {', '.join(report.missing) or '-'}",
        f"Duplikat   : {', '.join(report.duplicates) or '-'}",
        f"Tambahan   : {', '.join(report.extra) or '-'}",
        f"Tidak valid: {', '.join(report.invalid) or '-'}",
        f"Selisih    : {'; '.join(report.mismatches) or '-'}",
    ]

    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Verifikasi hasil pengiriman indikator ke api_tiruan."
    )
    parser.add_argument("--url", default=DEFAULT_URL)
    parser.add_argument("--expected", default=str(DEFAULT_EXPECTED))
    parser.add_argument("--csv", help="Hitung expected dari CSV, bukan JSON")
    parser.add_argument("--timeout", type=float, default=5.0)
    args = parser.parse_args(argv)

    try:
        if args.csv:
            from .engine import compute_all, to_payload

            expected = [to_payload(result) for result in compute_all(args.csv)]
        else:
            expected = json.loads(
                Path(args.expected).read_text(encoding="utf-8")
            )

        report = verify_all(args.url, expected, args.timeout)
        print(format_report(report))
        return 0 if report.passed else 1
    except (
        OSError,
        ValueError,
        RuntimeError,
        requests.RequestException,
    ) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
