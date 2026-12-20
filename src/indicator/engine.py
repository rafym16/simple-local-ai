import argparse
import csv
import json
import sys
from dataclasses import dataclass
from pathlib import Path

from . import rules

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_CSV = ROOT / "data/private-ai-server/indikator.csv"
DEFAULT_OUT = ROOT / "results/indikator_hasil.json"
REQUIRED_COLUMNS = ("kode", "pembilang", "penyebut", "target_persen", "satuan")


# Dataclass for JSON format
@dataclass(frozen=True)
class IndicatorResult:
    code: str
    status: str
    achievement: float | None
    source: list[str]
    raw_value: float | None
    unit: str
    target: float | None
    note: str

# Parse number from text
def parse_number(text: str | None) -> float | None:
    if text is None:
        return None

    text = text.strip()

    if text == "":
        return None

    try:
        return float(text)
    except ValueError as exc:
        raise ValueError(f"Nilai bukan angka: {text!r}") from exc

# Read CSV
def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)

        if reader.fieldnames is None:
            raise ValueError(f"CSV tidak memiliki header: {path}")

        missing = [column for column in REQUIRED_COLUMNS
                   if column not in reader.fieldnames]

        if missing:
            raise ValueError(f"Kolom wajib tidak ditemukan: {', '.join(missing)}")

        return [dict(row) for row in reader]

# Validate rows from CSV
def validate_rows(rows: list[dict[str, str]]) -> None:
    if len(rows) != len(rules.INDICATOR_CODE):
        raise ValueError(
            f"Jumlah baris harus {len(rules.INDICATOR_CODE)}, ditemukan {len(rows)}"
        )

    codes = [(row.get("kode") or "").strip() for row in rows]

    if len(set(codes)) != len(codes):
        raise ValueError("Kode indikator duplikat di CSV")

    if set(codes) != set(rules.INDICATOR_CODE):
        raise ValueError(
            f"Kode indikator harus {rules.INDICATOR_CODE}, ditemukan {codes}"
        )

    for row in rows:
        code = (row.get("kode") or "").strip()
        unit = (row.get("satuan") or "").strip()
        expected_unit = rules.UNIT_BY_CODE.get(code)

        if expected_unit is None:
            raise ValueError(f"Kode indikator tidak dikenal: {code}")

        if unit != expected_unit:
            raise ValueError(
                f"Satuan {unit!r} tidak cocok untuk {code}; "
                f"harus {expected_unit!r}"
            )

# Compute number from CSV
def compute_raw(
        numerator: float | None,
        denominator: float | None,
        unit: str,
) -> float | None:
    if numerator is None or denominator is None or denominator == 0:
        return None

    if unit == "persen":
        return numerator / denominator * 100

    if unit == "per_1000":
        return numerator / denominator * 1000

    return None

# Compute row CSV
def compute_row(row: dict[str, str]) -> IndicatorResult:
    code = (row.get("kode") or "").strip()
    unit = (row.get("satuan") or "").strip()
    numerator = parse_number(row.get("pembilang"))
    denominator = parse_number(row.get("penyebut"))
    target_csv = parse_number(row.get("target_persen"))

    status = rules.initial_status(code, numerator, denominator, unit)
    target, source, note = rules.effective_target(code, target_csv, unit)
    raw = compute_raw(numerator, denominator, unit)

    if status is None:
        achievement = rules.achievement_count(raw, target, unit)

        if achievement is None:
            status = rules.NO_EQUATION_STATUS
        else:
            status = rules.COUNTING_STATUS
    else:
        achievement = None

    return IndicatorResult(
        code=code,
        status=status,
        achievement=achievement,
        source=source,
        raw_value=raw,
        unit=unit,
        target=target,
        note=note,
    )

# Check all computation
def compute_all(path: Path | str) -> list[IndicatorResult]:
    rows = read_csv(Path(path))
    validate_rows(rows)

    return [compute_row(row) for row in rows]

# Convert to JSON Payload
def to_payload(result: IndicatorResult) -> dict:
    return {
        "kode": result.code,
        "status": result.status,
        "capaian": result.achievement,
        "sumber": list(result.source),
        "nilai_mentah": result.raw_value,
        "target": result.target,
        "satuan": result.unit,
        "catatan": result.note,
    }

# Write to JSON
def write_json(path: Path | str, data) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)

    with path.open("w", encoding="utf-8") as handle:
        json.dump(data, handle, ensure_ascii=False, indent=2)
        handle.write("\n")


def print_table(results: list[IndicatorResult]) -> None:
    header = f"{'kode':<5}{'status':<14}{'capaian':>12}{'mentah':>12}{'target':>9}  sumber"
    print(header)
    print("-" * len(header))

    for result in results:
        achievement = "-" if result.achievement is None else f"{result.achievement:.2f}"
        raw = "-" if result.raw_value is None else f"{result.raw_value:.4f}"
        target = "-" if result.target is None else f"{result.target:g}"

        print(
            f"{result.code:<5}{result.status:<14}{achievement:>12}"
            f"{raw:>12}{target:>9}  {', '.join(result.source)}"
        )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Hitung indikator dan tulis payload JSON."
    )
    parser.add_argument("--csv", default=str(DEFAULT_CSV), help="Path CSV indikator")
    parser.add_argument("--out", default=str(DEFAULT_OUT), help="Path JSON hasil")
    args = parser.parse_args(argv)

    try:
        results = compute_all(args.csv)
        write_json(args.out, [to_payload(result) for result in results])
        print_table(results)
        print(f"\nTersimpan: {args.out}")
        return 0
    except (FileNotFoundError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
