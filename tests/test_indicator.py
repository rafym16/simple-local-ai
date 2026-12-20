"""Tes aturan dan mesin indikator."""

import unittest
from pathlib import Path

from src.indicator import engine, rules


class RulesTest(unittest.TestCase):
    def test_i1_memakai_target_2026(self):
        target, docs, _ = rules.target_from_document("I1")

        self.assertEqual(target, 85.0)
        self.assertIn(rules.D02, docs)
        self.assertNotIn(rules.D01, docs)

    def test_i3_tanpa_rumus(self):
        self.assertEqual(
            rules.initial_status("I3", 260, 200000, "per_1000"),
            rules.NO_EQUATION_STATUS,
        )

    def test_i4_kosong_bukan_nol(self):
        self.assertEqual(
            rules.initial_status("I4", None, 420, "persen"),
            rules.NO_DATA_STATUS,
        )

    def test_i5_pembagi_nol(self):
        self.assertEqual(
            rules.initial_status("I5", 0, 0, "persen"),
            rules.NOT_VALID_STATUS,
        )

    def test_pembilang_nol_tetap_valid(self):
        self.assertIsNone(rules.initial_status("I1", 0, 5, "persen"))
        self.assertEqual(rules.achievement_count(0.0, 85.0, "persen"), 0.0)

    def test_capaian_tidak_dipotong(self):
        self.assertAlmostEqual(
            rules.achievement_count(38.666666666666664, 30.0, "persen"),
            128.88888888888889,
        )

    def test_konflik_target_dokumen_menang(self):
        target, _, note = rules.effective_target("I1", 80.0, "persen")

        self.assertEqual(target, 85.0)
        self.assertIn("bertentangan", note)

    def test_target_persen_diabaikan_untuk_per_1000(self):
        target, _, note = rules.effective_target("I3", 1.0, "per_1000")

        self.assertEqual(target, 1.0)
        self.assertIn("diabaikan", note)

    def test_satuan_salah_ditolak(self):
        with self.assertRaises(ValueError):
            rules.effective_target("I1", None, "per_1000")

    def test_kode_tidak_dikenal_ditolak(self):
        with self.assertRaises(ValueError):
            rules.effective_target("I9", None, "persen")

    def test_dokumen_sumber_ada(self):
        docs_dir = engine.ROOT / "data/private-ai-server/docs"

        for code in rules.INDICATOR_CODE:
            for doc in rules.rules_source(code):
                self.assertTrue((docs_dir / doc).is_file(), doc)


class EngineTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.results = engine.compute_all(engine.DEFAULT_CSV)
        cls.by_code = {result.code: result for result in cls.results}

    def test_lima_baris_lengkap(self):
        self.assertEqual([r.code for r in self.results], rules.INDICATOR_CODE)

    def test_i1(self):
        result = self.by_code["I1"]

        self.assertEqual(result.status, rules.COUNTING_STATUS)
        self.assertAlmostEqual(result.achievement, 96.47058823529412)
        self.assertEqual(result.target, 85.0)
        self.assertEqual(result.raw_value, 82.0)

    def test_i2_tidak_dipotong(self):
        result = self.by_code["I2"]

        self.assertEqual(result.status, rules.COUNTING_STATUS)
        self.assertAlmostEqual(result.achievement, 128.88888888888889)

    def test_i3_raw_tetap_ada(self):
        result = self.by_code["I3"]

        self.assertEqual(result.status, rules.NO_EQUATION_STATUS)
        self.assertIsNone(result.achievement)
        self.assertAlmostEqual(result.raw_value, 1.3)
        self.assertEqual(result.target, 1.0)

    def test_i4_tanpa_data(self):
        result = self.by_code["I4"]

        self.assertEqual(result.status, rules.NO_DATA_STATUS)
        self.assertIsNone(result.achievement)
        self.assertIsNone(result.raw_value)

    def test_i5_tidak_valid(self):
        result = self.by_code["I5"]

        self.assertEqual(result.status, rules.NOT_VALID_STATUS)
        self.assertIsNone(result.achievement)
        self.assertIsNone(result.raw_value)

    def test_payload_memakai_field_api(self):
        payload = engine.to_payload(self.by_code["I1"])

        for key in ("kode", "status", "capaian", "sumber"):
            self.assertIn(key, payload)

        self.assertNotIn("code", payload)
        self.assertNotIn("achievement", payload)

    def test_capaian_null_tetap_ada(self):
        payload = engine.to_payload(self.by_code["I4"])

        self.assertIn("capaian", payload)
        self.assertIsNone(payload["capaian"])

    def test_parse_number(self):
        self.assertIsNone(engine.parse_number(""))
        self.assertIsNone(engine.parse_number("   "))
        self.assertEqual(engine.parse_number("0"), 0.0)

        with self.assertRaises(ValueError):
            engine.parse_number("abc")

    def test_compute_raw(self):
        self.assertEqual(engine.compute_raw(164000, 200000, "persen"), 82.0)
        self.assertEqual(engine.compute_raw(260, 200000, "per_1000"), 1.3)
        self.assertIsNone(engine.compute_raw(None, 420, "persen"))
        self.assertIsNone(engine.compute_raw(0, 0, "persen"))

    def test_kode_duplikat_ditolak(self):
        rows = engine.read_csv(engine.DEFAULT_CSV)
        rows[1]["kode"] = "I1"

        with self.assertRaises(ValueError):
            engine.validate_rows(rows)

    def test_satuan_salah_ditolak(self):
        rows = engine.read_csv(engine.DEFAULT_CSV)
        rows[0]["satuan"] = "per_1000"

        with self.assertRaises(ValueError):
            engine.validate_rows(rows)

    def test_kolom_kurang_ditolak(self):
        import tempfile

        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "kurang.csv"
            path.write_text(
                "kode,pembilang,penyebut,satuan\nI1,1,2,persen\n",
                encoding="utf-8",
            )

            with self.assertRaises(ValueError):
                engine.read_csv(path)


if __name__ == "__main__":
    unittest.main()
