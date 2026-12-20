"""Tes verifikasi hasil pengiriman indikator."""

import contextlib
import copy
import io
import unittest
from unittest.mock import Mock, patch

from src.indicator import engine, verify


def expected_payloads():
    return [engine.to_payload(result) for result in engine.compute_all(engine.DEFAULT_CSV)]


def response(status=200, data=None):
    mock = Mock()
    mock.status_code = status
    mock.json.return_value = data
    return mock


class GroupByCodeTest(unittest.TestCase):
    def test_record_pertama_masuk_groups(self):
        payload = expected_payloads()[0]

        groups, invalid = verify.group_by_code([payload])

        self.assertIn("I1", groups)
        self.assertEqual(invalid, [])

    def test_kode_kosong_invalid(self):
        groups, invalid = verify.group_by_code([{"kode": "  "}])

        self.assertEqual(groups, {})
        self.assertEqual(len(invalid), 1)

    def test_duplikat_terlihat(self):
        payload = expected_payloads()[0]

        groups, invalid = verify.group_by_code([payload, copy.deepcopy(payload)])

        self.assertEqual(len(groups["I1"]), 2)
        self.assertEqual(invalid, [])


class CompareTest(unittest.TestCase):
    def setUp(self):
        self.expected = expected_payloads()
        self.records = copy.deepcopy(self.expected)

    def test_semua_cocok(self):
        report = verify.compare(self.records, self.expected)

        self.assertTrue(report.passed)
        self.assertEqual(report.total_records, 5)
        self.assertEqual(report.unique_codes, 5)
        self.assertEqual(report.expected_count, 5)

    def test_hilang(self):
        self.records = [record for record in self.records if record["kode"] != "I4"]

        report = verify.compare(self.records, self.expected)

        self.assertFalse(report.passed)
        self.assertEqual(report.missing, ["I4"])

    def test_duplikat(self):
        self.records.append(copy.deepcopy(self.records[0]))

        report = verify.compare(self.records, self.expected)

        self.assertFalse(report.passed)
        self.assertEqual(report.duplicates, ["I1"])

    def test_tambahan(self):
        self.records.append(
            {"kode": "I9", "status": "counted", "capaian": 1.0, "sumber": []}
        )

        report = verify.compare(self.records, self.expected)

        self.assertFalse(report.passed)
        self.assertEqual(report.extra, ["I9"])

    def test_invalid(self):
        self.records.append({"foo": "bar"})

        report = verify.compare(self.records, self.expected)

        self.assertFalse(report.passed)
        self.assertEqual(len(report.invalid), 1)

    def test_status_beda(self):
        self.records[0]["status"] = "no_data"

        report = verify.compare(self.records, self.expected)

        self.assertFalse(report.passed)
        self.assertTrue(any("I1: status" in item for item in report.mismatches))

    def test_capaian_beda(self):
        self.records[1]["capaian"] = 100.0

        report = verify.compare(self.records, self.expected)

        self.assertFalse(report.passed)
        self.assertTrue(any("I2: capaian" in item for item in report.mismatches))

    def test_none_vs_nol(self):
        self.records[3]["capaian"] = 0

        report = verify.compare(self.records, self.expected)

        self.assertFalse(report.passed)
        self.assertTrue(any("I4: capaian" in item for item in report.mismatches))

    def test_nol_dan_nol_koma(self):
        self.records[0]["capaian"] = 0
        self.expected[0]["capaian"] = 0.0

        report = verify.compare(self.records, self.expected)

        self.assertTrue(report.passed)

    def test_sumber_urutan_beda(self):
        self.records[0]["sumber"] = list(reversed(self.records[0]["sumber"]))

        report = verify.compare(self.records, self.expected)

        self.assertTrue(report.passed)

    def test_sumber_isi_beda(self):
        self.records[0]["sumber"] = ["D01_pedoman_2025.md"]

        report = verify.compare(self.records, self.expected)

        self.assertFalse(report.passed)
        self.assertTrue(any("I1: sumber" in item for item in report.mismatches))

    def test_expected_duplikat(self):
        self.expected.append(copy.deepcopy(self.expected[0]))

        with self.assertRaises(ValueError):
            verify.compare(self.records, self.expected)

    def test_expected_tanpa_kode(self):
        self.expected.append({"status": "counted"})

        with self.assertRaises(ValueError):
            verify.compare(self.records, self.expected)


class FetchTest(unittest.TestCase):
    @patch("src.indicator.verify.requests.get")
    def test_ok(self, mock_get):
        mock_get.return_value = response(200, [{"kode": "I1"}])

        result = verify.fetch_results("http://127.0.0.1:8099")

        self.assertEqual(result, [{"kode": "I1"}])
        mock_get.assert_called_once_with("http://127.0.0.1:8099/", timeout=5.0)

    @patch("src.indicator.verify.requests.get")
    def test_status_500(self, mock_get):
        mock_get.return_value = response(500, {})

        with self.assertRaises(RuntimeError):
            verify.fetch_results("http://127.0.0.1:8099")

    @patch("src.indicator.verify.requests.get")
    def test_bukan_list(self, mock_get):
        mock_get.return_value = response(200, {"kode": "I1"})

        with self.assertRaises(ValueError):
            verify.fetch_results("http://127.0.0.1:8099")


class ReportTest(unittest.TestCase):
    def test_lulus(self):
        report = verify.compare(expected_payloads(), expected_payloads())

        text = verify.format_report(report)

        self.assertIn("LULUS", text)
        self.assertIn("Hilang", text)

    def test_gagal(self):
        report = verify.compare([], expected_payloads())

        text = verify.format_report(report)

        self.assertIn("GAGAL", text)
        self.assertIn("I1", text)


class MainTest(unittest.TestCase):
    @patch("src.indicator.verify.requests.get")
    def test_main_csv_lulus(self, mock_get):
        mock_get.return_value = response(200, expected_payloads())
        buffer = io.StringIO()

        with contextlib.redirect_stdout(buffer):
            code = verify.main(["--csv", str(engine.DEFAULT_CSV)])

        self.assertEqual(code, 0)
        self.assertIn("LULUS", buffer.getvalue())

    @patch("src.indicator.verify.requests.get")
    def test_main_gagal(self, mock_get):
        mock_get.return_value = response(200, [])
        buffer = io.StringIO()

        with contextlib.redirect_stdout(buffer):
            code = verify.main(["--csv", str(engine.DEFAULT_CSV)])

        self.assertEqual(code, 1)
        self.assertIn("GAGAL", buffer.getvalue())


if __name__ == "__main__":
    unittest.main()
