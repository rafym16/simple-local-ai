"""Tes pengiriman hasil indikator ke api_tiruan."""

import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

import requests

from src.indicator import engine, sender, verify


def payload(code="I1"):
    return {
        "kode": code,
        "status": "counted",
        "capaian": 96.47,
        "sumber": ["D02_pedoman_2026.md", "D03_definisi.md"],
    }


def all_payloads():
    return [
        engine.to_payload(result)
        for result in engine.compute_all(engine.DEFAULT_CSV)
    ]


def response(status=201, body=None, text=""):
    mock = Mock()
    mock.status_code = status
    mock.text = text
    if body is None:
        mock.json.side_effect = ValueError("bukan json")
    else:
        mock.json.return_value = body
    return mock


class FakeSession:
    """Session palsu; item responses boleh berupa exception."""

    def __init__(self, responses):
        self.responses = list(responses)
        self.calls = []

    def post(self, url, json=None, headers=None, timeout=None):
        self.calls.append(
            {"url": url, "json": json, "headers": headers, "timeout": timeout}
        )
        item = self.responses.pop(0)
        if isinstance(item, Exception):
            raise item
        return item


class BuildKeyTest(unittest.TestCase):
    def test_key_stabil(self):
        self.assertEqual(sender.build_key("I1", "v1"), "indikator-v1-I1")
        self.assertEqual(sender.build_key("I2"), "indikator-v1-I2")


class SendOneTest(unittest.TestCase):
    def setUp(self):
        self.payload = payload("I1")
        self.key = sender.build_key("I1", "v1")
        self.url = "http://127.0.0.1:8099"

    def test_201_sukses_tanpa_retry(self):
        session = FakeSession([response(201, {"ok": True})])
        sleeps = []

        result = sender.send_one(
            self.payload, self.key, self.url,
            session=session, sleep=sleeps.append,
        )

        self.assertTrue(result.ok)
        self.assertEqual(result.attempts, 1)
        self.assertEqual(result.status_http, 201)
        self.assertEqual(result.code, "I1")
        self.assertEqual(result.key, self.key)
        self.assertEqual(len(session.calls), 1)
        self.assertEqual(sleeps, [])
        self.assertEqual(
            session.calls[0]["headers"], {"Idempotency-Key": self.key}
        )
        self.assertEqual(
            session.calls[0]["url"], "http://127.0.0.1:8099/hasil"
        )

    def test_200_sukses_tidak_dianggap_gagal(self):
        session = FakeSession([response(200, {"ok": True})])

        result = sender.send_one(
            self.payload, self.key, self.url,
            session=session, sleep=lambda _: None,
        )

        self.assertTrue(result.ok)
        self.assertEqual(result.attempts, 1)
        self.assertEqual(result.status_http, 200)

    def test_503_lalu_201_key_sama(self):
        session = FakeSession([
            response(503, {"galat": "sibuk"}),
            response(201, {"ok": True}),
        ])
        sleeps = []

        result = sender.send_one(
            self.payload, self.key, self.url,
            session=session, sleep=sleeps.append,
        )

        self.assertTrue(result.ok)
        self.assertEqual(result.attempts, 2)
        self.assertEqual(len(sleeps), 1)
        self.assertEqual(len(session.calls), 2)
        self.assertEqual(
            session.calls[0]["headers"]["Idempotency-Key"],
            session.calls[1]["headers"]["Idempotency-Key"],
        )
        self.assertEqual(result.log[0]["status"], 503)
        self.assertEqual(result.log[0]["error"], "sibuk")
        self.assertEqual(result.log[1]["status"], 201)
        self.assertIsNone(result.log[1]["error"])

    def test_503_terus_habis_percobaan(self):
        session = FakeSession([response(503, {"galat": "sibuk"})] * 3)
        sleeps = []

        result = sender.send_one(
            self.payload, self.key, self.url,
            max_attempts=3, session=session, sleep=sleeps.append,
        )

        self.assertFalse(result.ok)
        self.assertEqual(result.attempts, 3)
        self.assertEqual(result.status_http, 503)
        self.assertEqual(len(session.calls), 3)
        self.assertEqual(len(sleeps), 2)

    def test_422_fatal_tanpa_retry(self):
        session = FakeSession([response(422, {"galat": "body kurang"})])
        sleeps = []

        result = sender.send_one(
            self.payload, self.key, self.url,
            session=session, sleep=sleeps.append,
        )

        self.assertFalse(result.ok)
        self.assertEqual(result.attempts, 1)
        self.assertEqual(result.status_http, 422)
        self.assertEqual(result.error, "body kurang")
        self.assertEqual(len(session.calls), 1)
        self.assertEqual(sleeps, [])

    def test_400_fatal_tanpa_retry(self):
        session = FakeSession([response(400, {"galat": "path salah"})])

        result = sender.send_one(
            self.payload, self.key, self.url,
            session=session, sleep=lambda _: None,
        )

        self.assertFalse(result.ok)
        self.assertEqual(result.attempts, 1)
        self.assertEqual(result.status_http, 400)

    def test_404_fatal_tanpa_retry(self):
        session = FakeSession([response(404, text="not found")])

        result = sender.send_one(
            self.payload, self.key, self.url,
            session=session, sleep=lambda _: None,
        )

        self.assertFalse(result.ok)
        self.assertEqual(result.attempts, 1)
        self.assertEqual(result.status_http, 404)
        self.assertEqual(result.error, "not found")

    def test_timeout_lalu_201_key_sama(self):
        session = FakeSession([
            requests.Timeout("habis waktu"),
            response(201, {"ok": True}),
        ])

        result = sender.send_one(
            self.payload, self.key, self.url,
            session=session, sleep=lambda _: None,
        )

        self.assertTrue(result.ok)
        self.assertEqual(result.attempts, 2)
        self.assertIsNone(result.log[0]["status"])
        self.assertIn("habis waktu", result.log[0]["error"])
        self.assertEqual(
            session.calls[0]["headers"]["Idempotency-Key"],
            session.calls[1]["headers"]["Idempotency-Key"],
        )

    def test_error_bukan_json_pakai_text(self):
        session = FakeSession([response(422, body=None, text="body bukan json")])

        result = sender.send_one(
            self.payload, self.key, self.url,
            session=session, sleep=lambda _: None,
        )

        self.assertFalse(result.ok)
        self.assertEqual(result.error, "body bukan json")


class SendAllTest(unittest.TestCase):
    def test_satu_gagal_baris_lain_tetap_dikirim(self):
        payloads = all_payloads()
        responses = [
            response(422, {"galat": "ditolak"}),
            response(201, {"ok": True}),
            response(201, {"ok": True}),
            response(201, {"ok": True}),
            response(201, {"ok": True}),
        ]
        session = FakeSession(responses)

        results = sender.send_all(
            payloads, "http://127.0.0.1:8099", "v1",
            session=session, sleep=lambda _: None,
        )

        self.assertEqual(len(results), 5)
        self.assertFalse(results[0].ok)
        self.assertTrue(all(item.ok for item in results[1:]))
        self.assertEqual(len(session.calls), 5)
        keys = [call["headers"]["Idempotency-Key"] for call in session.calls]
        self.assertEqual(
            keys, [f"indikator-v1-{item['kode']}" for item in payloads]
        )


class RunTest(unittest.TestCase):
    def setUp(self):
        self.payloads = all_payloads()
        self.url = "http://127.0.0.1:8099"

    def test_semua_cocok_tanpa_kirim_ulang(self):
        session = FakeSession([response(201, {"ok": True})] * 5)
        ok_report = verify.VerificationReport(
            passed=True,
            total_records=5,
            unique_codes=5,
            expected_count=5,
            missing=[], duplicates=[], extra=[], invalid=[], mismatches=[],
        )

        with patch.object(verify, "verify_all", return_value=ok_report) as mock_verify:
            sends, report = sender.run(
                engine.DEFAULT_CSV, self.url, "v1",
                session=session, sleep=lambda _: None,
            )

        self.assertEqual(len(sends), 5)
        self.assertTrue(report.passed)
        self.assertEqual(len(session.calls), 5)
        mock_verify.assert_called_once()

    def test_hanya_kode_missing_yang_dikirim_ulang(self):
        session = FakeSession([response(201, {"ok": True})] * 6)
        missing_report = verify.VerificationReport(
            passed=False,
            total_records=4,
            unique_codes=4,
            expected_count=5,
            missing=["I4"], duplicates=[], extra=[], invalid=[], mismatches=[],
        )
        ok_report = verify.VerificationReport(
            passed=True,
            total_records=5,
            unique_codes=5,
            expected_count=5,
            missing=[], duplicates=[], extra=[], invalid=[], mismatches=[],
        )

        with patch.object(
            verify, "verify_all", side_effect=[missing_report, ok_report]
        ):
            sends, report = sender.run(
                engine.DEFAULT_CSV, self.url, "v1",
                session=session, sleep=lambda _: None,
            )

        self.assertEqual(len(sends), 6)
        self.assertTrue(report.passed)
        self.assertEqual(len(session.calls), 6)
        self.assertEqual(session.calls[-1]["json"]["kode"], "I4")
        self.assertEqual(
            session.calls[-1]["headers"]["Idempotency-Key"],
            session.calls[3]["headers"]["Idempotency-Key"],
        )


class ReportTest(unittest.TestCase):
    def test_format_summary_dan_write_report(self):
        send = sender.SendResult(
            code="I1", key="indikator-v1-I1", ok=True, attempts=2,
            status_http=201, error=None,
            log=[{"attempt": 1, "status": 503, "latency_ms": 1.0, "error": "sibuk"}],
        )
        report = verify.VerificationReport(
            passed=True,
            total_records=1,
            unique_codes=1,
            expected_count=1,
            missing=[], duplicates=[], extra=[], invalid=[], mismatches=[],
        )

        text = sender.format_summary([send], report)
        self.assertIn("I1", text)
        self.assertIn("201", text)
        self.assertIn("LULUS", text)

        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "kirim" / "pengiriman.json"
            sender.write_report(
                out, [send], report, url="http://127.0.0.1:8099", version="v1"
            )
            data = json.loads(out.read_text(encoding="utf-8"))

        self.assertEqual(data["url"], "http://127.0.0.1:8099")
        self.assertEqual(data["versi"], "v1")
        self.assertEqual(len(data["hasil"]), 1)
        self.assertEqual(data["hasil"][0]["code"], "I1")
        self.assertTrue(data["verifikasi"]["passed"])


class MainTest(unittest.TestCase):
    def test_main_sukses_exit_0(self):
        send = sender.SendResult(
            code="I1", key="indikator-v1-I1", ok=True, attempts=1,
            status_http=201, error=None, log=[],
        )
        report = verify.VerificationReport(
            passed=True,
            total_records=5,
            unique_codes=5,
            expected_count=5,
            missing=[], duplicates=[], extra=[], invalid=[], mismatches=[],
        )

        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "pengiriman.json"
            with patch.object(sender, "run", return_value=([send], report)):
                with patch("builtins.print"):
                    code = sender.main(["--out", str(out)])

            self.assertEqual(code, 0)
            self.assertTrue(out.exists())

    def test_main_gagal_exit_1(self):
        report = verify.VerificationReport(
            passed=False,
            total_records=0,
            unique_codes=0,
            expected_count=5,
            missing=["I1", "I2", "I3", "I4", "I5"],
            duplicates=[], extra=[], invalid=[], mismatches=[],
        )

        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "pengiriman.json"
            with patch.object(sender, "run", return_value=([], report)):
                with patch("builtins.print"):
                    code = sender.main(["--out", str(out)])

        self.assertEqual(code, 1)


if __name__ == "__main__":
    unittest.main()
