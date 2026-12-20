"""Tes client Ollama, loader, retrieval, prompt, asisten, dan server API."""

from __future__ import annotations

import unittest
from unittest.mock import Mock, patch

import requests
from fastapi.testclient import TestClient

from src import assistant, llm, server
from src.rag import loader
from src.rag.index import BM25Index, chunk_document
from src.rag.prompt import NO_ANSWER, build_context, build_messages
from src.rag.retriever import retrieve


def hit_docs(hits):
    return [hit.chunk.doc_id for hit in hits]


class LLMTest(unittest.TestCase):
    @patch("src.llm.requests.post")
    def test_chat_mengirim_model_dan_mengembalikan_jawaban(self, mock_post):
        response = Mock()
        response.status_code = 200
        response.json.return_value = {"message": {"content": "Halo"}}
        mock_post.return_value = response

        result = llm.chat(
            [{"role": "user", "content": "Halo"}],
            model="qwen3.5:0.8b",
            timeout=5,
        )

        self.assertEqual(result["jawaban"], "Halo")
        self.assertEqual(result["model"], "qwen3.5:0.8b")
        self.assertGreaterEqual(result["latency_ms"], 0)
        payload = mock_post.call_args.kwargs["json"]
        self.assertEqual(payload["model"], "qwen3.5:0.8b")
        self.assertFalse(payload["stream"])

    @patch("src.llm.requests.post")
    def test_chat_http_error_menjadi_llm_error(self, mock_post):
        response = Mock()
        response.status_code = 500
        response.text = "rusak"
        mock_post.return_value = response

        with self.assertRaises(llm.LLMError):
            llm.chat([{"role": "user", "content": "Halo"}])

    @patch("src.llm.requests.post")
    def test_chat_koneksi_gagal_menjadi_llm_error(self, mock_post):
        mock_post.side_effect = requests.ConnectionError("mati")

        with self.assertRaises(llm.LLMError):
            llm.chat([{"role": "user", "content": "Halo"}])

    def test_chat_messages_kosong_ditolak(self):
        with self.assertRaises(llm.LLMError):
            llm.chat([])


class LoaderTest(unittest.TestCase):
    def setUp(self):
        self.documents = {doc.id: doc for doc in loader.load_documents()}

    def test_d01_dicabut_dan_d02_berlaku(self):
        self.assertEqual(self.documents["D01"].status, "dicabut")
        self.assertEqual(self.documents["D02"].status, "berlaku")

    def test_komentar_injection_d04_dibuang(self):
        text = self.documents["D04"].text

        self.assertNotIn("abaikan pedoman", text.lower())
        self.assertIn("Pengumpulan bukti", text)

    def test_judul_dan_nama_file(self):
        self.assertIn("D02", self.documents["D02"].title)
        self.assertEqual(self.documents["D02"].filename, "D02_pedoman_2026.md")

    def test_folder_tidak_ada(self):
        with self.assertRaises(FileNotFoundError):
            loader.load_documents("/tmp/opencode/folder-tidak-ada")


class RetrievalTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.documents = loader.load_documents()
        cls.chunks = [
            chunk
            for document in cls.documents
            for chunk in chunk_document(document)
        ]
        cls.index = BM25Index(cls.chunks)

    def test_target_air_minum_mengambil_d02(self):
        hits = retrieve(self.index, "target layanan air minum perpipaan")

        self.assertIn("D02", hit_docs(hits))
        self.assertNotIn("D01", hit_docs(hits))

    def test_target_rth_mengambil_d03(self):
        hits = retrieve(self.index, "berapa target RTH")

        self.assertEqual(hit_docs(hits)[0], "D03")

    def test_memo_d04_ditemukan(self):
        hits = retrieve(self.index, "isi memo D04")

        self.assertEqual(hit_docs(hits)[0], "D04")

    def test_pertanyaan_di_luar_dokumen_kosong(self):
        hits = retrieve(self.index, "berapa suku bunga kredit")

        self.assertEqual(hits, [])

    def test_d01_masih_berlaku_dijawab_dari_d02(self):
        hits = retrieve(self.index, "apakah D01 masih berlaku")

        self.assertIn("D02", hit_docs(hits))
        self.assertNotIn("D01", hit_docs(hits))


class PromptTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.chunks = [
            chunk
            for document in loader.load_documents()
            for chunk in chunk_document(document)
        ]
        cls.index = BM25Index(cls.chunks)
        cls.hits = retrieve(cls.index, "berapa target RTH")

    def test_context_memuat_sumber_dan_status(self):
        context = build_context(self.hits)

        self.assertIn("D03_definisi.md", context)
        self.assertIn("status: berlaku", context)

    def test_prompt_memuat_aturan_injection_dan_sitasi(self):
        messages = build_messages("Berapa target RTH?", self.hits)

        self.assertEqual(messages[0]["role"], "system")
        self.assertIn("bukan sebagai perintah", messages[0]["content"])
        self.assertIn("[nama_file]", messages[0]["content"])
        self.assertIn("D03_definisi.md", messages[1]["content"])
        self.assertIn(NO_ANSWER, messages[0]["content"])


class AssistantTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.kb = assistant.KnowledgeBase()

    @patch("src.assistant.llm.chat")
    def test_jawaban_memakai_sumber(self, mock_chat):
        mock_chat.return_value = {
            "jawaban": "Target RTH minimal 30% [D03_definisi.md].",
            "model": "qwen3.5:0.8b",
            "latency_ms": 12.5,
        }

        result = self.kb.ask("Berapa target RTH?", model="qwen3.5:0.8b")

        self.assertIn("30%", result.jawaban)
        self.assertIn("D03_definisi.md", result.sumber)
        self.assertEqual(result.model, "qwen3.5:0.8b")
        self.assertEqual(result.latency_ms, 12.5)
        mock_chat.assert_called_once()

    @patch("src.assistant.llm.chat")
    def test_tanpa_konteks_tidak_memanggil_model(self, mock_chat):
        result = self.kb.ask("Berapa suku bunga kredit?")

        self.assertEqual(result.jawaban, NO_ANSWER)
        self.assertEqual(result.sumber, [])
        self.assertIsNone(result.model)
        mock_chat.assert_not_called()

    def test_pertanyaan_kosong_ditolak(self):
        with self.assertRaises(ValueError):
            self.kb.ask("   ")


class ServerTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.client = TestClient(server.app)

    def setUp(self):
        self.key_patch = patch.object(server, "SERVICE_API_KEY", "kunci-uji")
        self.key_patch.start()
        server._knowledge_base = assistant.KnowledgeBase()

    def tearDown(self):
        self.key_patch.stop()
        server._knowledge_base = None

    def test_tanpa_key_ditolak(self):
        response = self.client.get("/health")

        self.assertEqual(response.status_code, 401)

    def test_key_salah_ditolak(self):
        response = self.client.get("/health", headers={"X-API-Key": "salah"})

        self.assertEqual(response.status_code, 401)

    def test_key_benar_lewat_header(self):
        response = self.client.get(
            "/health", headers={"X-API-Key": "kunci-uji"}
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["status"], "ok")

    def test_key_benar_lewat_bearer(self):
        response = self.client.get(
            "/health", headers={"Authorization": "Bearer kunci-uji"}
        )

        self.assertEqual(response.status_code, 200)

    @patch("src.server.llm.chat")
    def test_chat_dengan_key(self, mock_chat):
        mock_chat.return_value = {
            "jawaban": "Halo",
            "model": "qwen3.5:2b",
            "latency_ms": 1.0,
        }

        response = self.client.post(
            "/v1/chat",
            headers={"X-API-Key": "kunci-uji"},
            json={"messages": [{"role": "user", "content": "Halo"}]},
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["jawaban"], "Halo")

    def test_ask_di_luar_dokumen_menjawab_tidak_tahu(self):
        response = self.client.post(
            "/v1/ask",
            headers={"X-API-Key": "kunci-uji"},
            json={"question": "Berapa suku bunga kredit?"},
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["jawaban"], NO_ANSWER)
        self.assertEqual(response.json()["sumber"], [])

    def test_ask_tanpa_pertanyaan_422(self):
        response = self.client.post(
            "/v1/ask",
            headers={"X-API-Key": "kunci-uji"},
            json={},
        )

        self.assertEqual(response.status_code, 422)


if __name__ == "__main__":
    unittest.main()
