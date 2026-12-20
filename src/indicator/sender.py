import argparse
import json
import random
import sys
import time
from dataclasses import asdict, dataclass
from pathlib import Path

import requests

from . import engine, verify

MAX_ATTEMPTS = 6
INITIAL_BACKOFF = 0.5
MAX_BACKOFF = 8.0
TIMEOUT = 5.0
ROOT = Path(__file__).resolve().parents[2]
DEFAULT_OUT = ROOT / "results/pengiriman.json"

STATUS_SUCCESS = {200, 201}
STATUS_RETRY = {429, 500, 502, 503, 504}
STATUS_FATAL = {400, 422}


@dataclass(frozen=True)
class SendResult:
    code: str
    key: str
    ok: bool
    attempts: int
    status_http: int | None
    error: str | None
    log: list[dict]


def build_key(code: str, version: str = "v1") -> str:
    return f"indikator-{version}-{code}"


def _backoff(attempt: int) -> float:
    delay = min(MAX_BACKOFF, INITIAL_BACKOFF * (2 ** (attempt - 1)))
    return delay + random.uniform(0, 0.25)


def _error_message(response) -> str | None:
    try:
        body = response.json()
    except (ValueError, TypeError):
        text = getattr(response, "text", "") or ""
        return text[:200] or f"HTTP {response.status_code}"

    if isinstance(body, dict):
        if "galat" in body:
            return str(body["galat"])
        return json.dumps(body, ensure_ascii=False)

    return str(body)


def send_one(
        payload: dict,
        key: str,
        base_url: str,
        *,
        timeout: float = TIMEOUT,
        max_attempts: int = MAX_ATTEMPTS,
        sleep=time.sleep,
        session=None,
) -> SendResult:
    url = base_url.rstrip("/") + "/hasil"
    post = session.post if session is not None else requests.post
    code = payload.get("kode", "")
    log: list[dict] = []

    for attempt in range(1, max_attempts + 1):
        started = time.perf_counter()

        try:
            response = post(
                url,
                json=payload,
                headers={"Idempotency-Key": key},
                timeout=timeout,
            )
        except requests.RequestException as exc:
            elapsed_ms = round((time.perf_counter() - started) * 1000, 2)
            log.append(
                {
                    "attempt": attempt,
                    "status": None,
                    "latency_ms": elapsed_ms,
                    "error": str(exc),
                }
            )

            if attempt == max_attempts:
                return SendResult(
                    code=code,
                    key=key,
                    ok=False,
                    attempts=attempt,
                    status_http=None,
                    error=str(exc),
                    log=log,
                )

            sleep(_backoff(attempt))
            continue

        status = response.status_code
        elapsed_ms = round((time.perf_counter() - started) * 1000, 2)
        error = None if status in STATUS_SUCCESS else _error_message(response)
        log.append(
            {
                "attempt": attempt,
                "status": status,
                "latency_ms": elapsed_ms,
                "error": error,
            }
        )

        # Untuk http code sukses
        if status in STATUS_SUCCESS:
            return SendResult(
                code=code,
                key=key,
                ok=True,
                attempts=attempt,
                status_http=status,
                error=None,
                log=log,
            )

        # Untuk http code gagal
        if status in STATUS_FATAL:
            return SendResult(
                code=code,
                key=key,
                ok=False,
                attempts=attempt,
                status_http=status,
                error=error,
                log=log,
            )

        # Untuk http code yang perlu retry
        if status in STATUS_RETRY or status >= 500:
            if attempt == max_attempts:
                return SendResult(
                    code=code,
                    key=key,
                    ok=False,
                    attempts=attempt,
                    status_http=status,
                    error=error,
                    log=log,
                )

            sleep(_backoff(attempt))
            continue

        # Untuk http code 4xx lain yang tidak retry: misalnya 404
        return SendResult(
            code=code,
            key=key,
            ok=False,
            attempts=attempt,
            status_http=status,
            error=error,
            log=log,
        )

    # Untuk attempt yang sudah mencapai maksimal
    return SendResult(
        code=code,
        key=key,
        ok=False,
        attempts=max_attempts,
        status_http=None,
        error="batas percobaan habis",
        log=log,
    )


def send_all(
        payloads: list[dict],
        base_url: str,
        version: str = "v1",
        *,
        timeout: float = TIMEOUT,
        max_attempts: int = MAX_ATTEMPTS,
        sleep=time.sleep,
        session=None,
) -> list[SendResult]:
    results: list[SendResult] = []

    for payload in payloads:
        code = payload["kode"]
        key = build_key(code, version)
        results.append(
            send_one(
                payload,
                key,
                base_url,
                timeout=timeout,
                max_attempts=max_attempts,
                sleep=sleep,
                session=session,
            )
        )

    return results


def run(
        csv_path: Path | str,
        base_url: str,
        version: str = "v1",
        *,
        timeout: float = TIMEOUT,
        max_attempts: int = MAX_ATTEMPTS,
        sleep=time.sleep,
        session=None,
) -> tuple[list[SendResult], verify.VerificationReport]:
    results = engine.compute_all(csv_path)
    payloads = [engine.to_payload(result) for result in results]

    sends = send_all(
        payloads,
        base_url,
        version,
        timeout=timeout,
        max_attempts=max_attempts,
        sleep=sleep,
        session=session,
    )

    report = verify.verify_all(base_url, payloads, timeout=timeout)

    if report.missing:
        missing_codes = set(report.missing)
        missing_payloads = [
            payload for payload in payloads if payload["kode"] in missing_codes
        ]
        sends.extend(
            send_all(
                missing_payloads,
                base_url,
                version,
                timeout=timeout,
                max_attempts=max_attempts,
                sleep=sleep,
                session=session,
            )
        )
        report = verify.verify_all(base_url, payloads, timeout=timeout)

    return sends, report


def format_summary(
        sends: list[SendResult],
        report: verify.VerificationReport,
) -> str:
    lines = [f"{'kode':<5}{'ok':<7}{'attempt':>8}{'status':>8}  error"]
    lines.append("-" * 48)

    for send in sends:
        status = "-" if send.status_http is None else str(send.status_http)
        error = send.error or "-"
        lines.append(
            f"{send.code:<5}{str(send.ok):<7}{send.attempts:>8}"
            f"{status:>8}  {error}"
        )

    lines.append("")
    lines.append(verify.format_report(report))
    return "\n".join(lines)


def write_report(
        path: Path | str,
        sends: list[SendResult],
        report: verify.VerificationReport,
        *,
        url: str = "",
        version: str = "v1",
) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    data = {
        "url": url,
        "versi": version,
        "hasil": [asdict(send) for send in sends],
        "verifikasi": asdict(report),
    }

    with path.open("w", encoding="utf-8") as handle:
        json.dump(data, handle, ensure_ascii=False, indent=2)
        handle.write("\n")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Kirim hasil indikator ke api_tiruan lalu verifikasi."
    )
    parser.add_argument("--csv", default=str(engine.DEFAULT_CSV))
    parser.add_argument("--url", default=verify.DEFAULT_URL)
    parser.add_argument("--out", default=str(DEFAULT_OUT))
    parser.add_argument("--versi", "--version", dest="version", default="v1")
    parser.add_argument("--timeout", type=float, default=TIMEOUT)
    parser.add_argument("--max-attempts", type=int, default=MAX_ATTEMPTS)
    args = parser.parse_args(argv)

    try:
        sends, report = run(
            args.csv,
            args.url,
            args.version,
            timeout=args.timeout,
            max_attempts=args.max_attempts,
        )
        print(format_summary(sends, report))
        write_report(
            args.out,
            sends,
            report,
            url=args.url,
            version=args.version,
        )
        print(f"\nLaporan: {args.out}")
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
