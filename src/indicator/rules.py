import math

# DOCS
D01 = "D01_pedoman_2025.md"
D02 = "D02_pedoman_2026.md"
D03 = "D03_definisi.md"
D04 = "D04_memo.md"

# STATUS
COUNTING_STATUS = "counted"
NO_DATA_STATUS = "no_data"
NOT_VALID_STATUS = "not_valid"
NO_EQUATION_STATUS = "no_equation"

# CODE
INDICATOR_CODE = ["I1", "I2", "I3", "I4", "I5"]
UNIT_BY_CODE = {
    "I1": "persen",
    "I2": "persen",
    "I3": "per_1000",
    "I4": "persen",
    "I5": "persen",
}

# TARGET
TARGET_I1_PERCENT = 85.0
TARGET_I2_PERCENT = 30.0
TARGET_I3_PER_1000 = 1.0
TARGET_I4_PERCENT = 85.0
TARGET_I5_PERCENT = 30.0

TARGET_MAPPING = {
    "I1": (TARGET_I1_PERCENT, "target 85% dari D02 (D01 dicabut)"),
    "I2": (TARGET_I2_PERCENT, "target 30% dari D03"),
    "I3": (
        TARGET_I3_PER_1000,
        "target maksimal 1 per 1000 dari D03; rumus capaian belum disahkan",
    ),
    "I4": (TARGET_I4_PERCENT, "target 85% dari D03"),
    "I5": (TARGET_I5_PERCENT, "target 30% dari D03"),
}

# SOURCE
SOURCE_BY_CODE = {
    "I1": [D02, D03],
    "I2": [D02, D03],
    "I3": [D03],
    "I4": [D02, D03],
    "I5": [D02, D03],
}

# EQUATION
APPROVED_EQUATION = {
    "I1": True,
    "I2": True,
    "I3": False,
    "I4": True,
    "I5": True,
}


def rules_source(code: str) -> list[str]:
    return list(SOURCE_BY_CODE.get(code, []))


def target_from_document(code: str) -> tuple[float | None, list[str], str]:
    result = TARGET_MAPPING.get(code)

    if result is None:
        return None, [], ""

    target, note = result

    return target, rules_source(code), note


def effective_target(
        code: str,
        target_csv: float | None,
        unit: str,
) -> tuple[float | None, list[str], str]:
    expected_unit = UNIT_BY_CODE.get(code)

    if expected_unit is None:
        raise ValueError(f"Kode indikator tidak dikenal: {code}")

    if unit != expected_unit:
        raise ValueError(
            f"Satuan {unit!r} tidak cocok untuk {code}; harus {expected_unit!r}"
        )

    doc_target, docs, note = target_from_document(code)

    if unit == "per_1000":
        if target_csv is not None:
            note += "; target CSV (persen) diabaikan untuk satuan per 1000"
        return doc_target, docs, note

    if target_csv is None:
        return doc_target, docs, note

    if doc_target is None:
        return target_csv, docs, note

    if math.isclose(target_csv, doc_target):
        return doc_target, docs, note

    return doc_target, docs, f"{note}; target CSV diabaikan karena bertentangan"


def initial_status(
        code: str,
        numerator: float | None,
        denominator: float | None,
        unit: str,
) -> str | None:
    expected_unit = UNIT_BY_CODE.get(code)

    if numerator is None or denominator is None:
        return NO_DATA_STATUS

    if denominator == 0:
        return NOT_VALID_STATUS

    if expected_unit is None or unit != expected_unit:
        return NOT_VALID_STATUS

    if not APPROVED_EQUATION.get(code):
        return NO_EQUATION_STATUS

    return None


def achievement_count(
        raw_value: float | None,
        target: float | None,
        unit: str,
) -> float | None:
    if raw_value is None or target is None or target == 0:
        return None

    if unit == "persen":
        return raw_value / target * 100

    return None
