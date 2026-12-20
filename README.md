# Private AI Server

Contoh kecil server AI pribadi untuk kantor konsultan: model bahasa open-source
berjalan lokal lewat Ollama, dibungkus API ber-kunci, dilengkapi asisten dokumen
(RAG) dengan sitasi, dan pipeline indikator yang dihitung dengan kode Python
lalu dikirim secara idempoten ke API tiruan.

## Prasyarat

- Python 3.12 (virtualenv di `.venv`)
- Ollama lokal dengan model `qwen3.5:2b` (lihat panduan di bawah)
- Tidak ada akses ke layanan AI luar; semua inferensi berjalan di komputer ini

## Install dan penggunaan Ollama

Ollama dipakai untuk menjalankan model `qwen3.5:2b` secara lokal. Internet hanya
dibutuhkan saat instalasi dan mengunduh model; setelah itu server bisa berjalan
offline.

### 1. Install Ollama (Linux)

```bash
curl -fsSL https://ollama.com/install.sh | sh
```

Alternatif: unduh installer dari <https://ollama.com/download> (tersedia untuk
Linux, macOS, dan Windows).

### 2. Jalankan layanan Ollama

Biasanya installer sudah memasang service systemd. Cek statusnya:

```bash
systemctl status ollama
```

Bila ingin menjalankan manual, pastikan hanya mendengarkan di localhost:

```bash
OLLAMA_HOST=127.0.0.1:11434 ollama serve
```

Jika memakai systemd dan ingin memastikan bind ke localhost, tambahkan override:

```bash
sudo systemctl edit ollama
```

Isi:

```ini
[Service]
Environment="OLLAMA_HOST=127.0.0.1:11434"
```

Lalu jalankan ulang:

```bash
sudo systemctl restart ollama
```

Cek layanan aktif:

```bash
curl http://127.0.0.1:11434/api/tags
```

### 3. Unduh model

```bash
ollama pull qwen3.5:2b
ollama list
```

Model akan tersimpan di cache lokal (`~/.ollama/models`). Setelah ini tidak
diperlukan koneksi internet untuk inferensi.

### 4. Coba model langsung

Chat interaktif (keluar dengan `/bye`):

```bash
ollama run qwen3.5:2b
```

Atau lewat API lokal:

```bash
curl http://127.0.0.1:11434/api/chat \
  -H "Content-Type: application/json" \
  -d '{
    "model": "qwen3.5:2b",
    "messages": [{"role": "user", "content": "Halo, jawab singkat."}],
    "stream": false
  }'
```

Atau lewat wrapper project:

```bash
.venv/bin/python -m src.main
```

### 5. Hubungkan dengan project

Pastikan `.env` berisi:

```dotenv
OLLAMA_MODEL=qwen3.5:2b
OLLAMA_URL=http://localhost:11434
OLLAMA_TIMEOUT=120
```

Lalu jalankan server project seperti di bagian berikut. Untuk berhenti memakai
model, hentikan service Ollama atau tekan `Ctrl+C` bila dijalankan manual.

## Instalasi

```bash
python -m venv .venv
.venv/bin/pip install -r requirements.txt
cp .env.example .env
```

Sesuaikan `.env`, terutama `SERVICE_API_KEY` (ganti dengan kunci acak panjang).
Tanpa `SERVICE_API_KEY`, seluruh endpoint menolak request (401).

## Menjalankan server

```bash
.venv/bin/python -m src.server
```

Endpoint:

- `GET /health` — cek kesehatan (wajib kunci)
- `POST /v1/chat` — chat umum ke model lokal (wajib kunci)
- `POST /v1/ask` — tanya jawab dokumen dengan sumber (wajib kunci)

Kunci dapat dikirim lewat header `X-API-Key: <kunci>` atau
`Authorization: Bearer <kunci>`.

Contoh:

```bash
curl -s -H "X-API-Key: $SERVICE_API_KEY" http://127.0.0.1:8080/health

curl -s -H "X-API-Key: $SERVICE_API_KEY" \
  -H "Content-Type: application/json" \
  -d '{"question":"Berapa target layanan air minum perpipaan yang berlaku?"}' \
  http://127.0.0.1:8080/v1/ask
```

## Indikator

Hitung indikator dari CSV dan tulis hasil JSON:

```bash
.venv/bin/python -m src.indicator.engine
# default: data/private-ai-server/indikator.csv -> results/indikator_hasil.json
```

### Mengirim ke API tiruan dan verifikasi (panduan)

Jalankan API tiruan di terminal terpisah:

```bash
.venv/bin/python data/private-ai-server/api_tiruan.py
# mendengarkan di http://127.0.0.1:8099
```

Di terminal lain, kirim hasil indikator lalu verifikasi:

```bash
.venv/bin/python -m src.indicator.sender \
  --url http://127.0.0.1:8099 \
  --out results/pengiriman.json

.venv/bin/python -m src.indicator.verify \
  --url http://127.0.0.1:8099
```

Catatan perilaku pengiriman:

- Setiap baris memakai `Idempotency-Key` stabil (`indikator-v1-<kode>`), sehingga
  retry tidak membuat data ganda.
- HTTP 503/timeout di-retry dengan exponential backoff dan jitter; HTTP 200
  (sudah tersimpan) dan 201 dianggap sukses; HTTP 400/422 tidak di-retry.
- Setelah mengirim, `sender` memverifikasi `GET /` berisi tepat 5 kode unik dan
  mengirim ulang hanya kode yang hilang.
- Laporan pengiriman ditulis ke `results/pengiriman.json`.

## Pengujian

```bash
.venv/bin/python -m unittest discover -s tests -v
```

Cek cepat koneksi ke model Ollama:

```bash
.venv/bin/python -m src.main
```

Uji asisten dokumen (server harus sedang berjalan):

```bash
.venv/bin/python scripts/uji_asisten.py \
  --url http://127.0.0.1:8080 \
  --out results/uji_asisten.json
```

Hasil dan catatan kejujuran ada di `results/uji_asisten.md`.

CI (`.github/workflows/ci.yml`) menjalankan kompilasi dan seluruh unit test di
setiap push dan pull request.

## Struktur proyek

```text
src/
  server.py            FastAPI + API key + endpoint RAG/chat
  assistant.py         Orkestrasi RAG
  llm.py               Client Ollama lokal
  main.py              Cek cepat koneksi Ollama
  ollama/client.py     Kompatibilitas wrapper ke src.llm
  rag/
    loader.py          Muat dokumen, buang komentar HTML, tandai dicabut
    index.py           Chunking + BM25
    retriever.py       Ambil potongan relevan
    prompt.py          System prompt, sitasi, anti-injection
  indicator/
    rules.py           Target, satuan, status, rumus capaian
    engine.py          Baca CSV, hitung, tulis JSON
    sender.py          Kirim idempoten + retry + laporan
    verify.py          Verifikasi GET / terhadap hasil
scripts/uji_asisten.py Uji 10 pertanyaan
tests/                 Unit test (88 test)
docs/
  Halaman_Teknis.md    Penjelasan teknis
  Halaman_Pimpinan.md  Penjelasan untuk pimpinan
results/               Hasil pengujian dan pengiriman
data/private-ai-server Dokumen, CSV, dan API tiruan
.github/workflows/ci.yml  CI: compile + 88 unit test
```

## Hasil pengukuran

- Model: `qwen3.5:2b` (Ollama lokal, CPU-only)
- Memori saat model dimuat: ±2,4 GB (`ollama ps`), 100% CPU
- Perangkat uji: Intel Core i3-12100, 8 core, RAM 7,6 GB, tanpa GPU
- Rata-rata latency 9 pertanyaan yang memanggil LLM: ±7,5 detik
  (rentang 4,1–20,5 detik; pertanyaan pertama lebih lama saat memuat model)
- Pertanyaan tanpa dasar dokumen dijawab tanpa memanggil LLM (±2 ms)
- Uji asisten terakhir: 10/10 pertanyaan benar
- Unit test: 88 test lulus

## Demo offline

1. Pastikan Ollama berjalan dan model `qwen3.5:2b` sudah ada (`ollama list`).
2. Pastikan `.env` sudah berisi `SERVICE_API_KEY`.
3. Jalankan `.venv/bin/python -m src.server`.
4. Tunjukkan akses tanpa kunci ditolak (401).
5. Tanyakan pertanyaan baru lewat `/v1/ask` atau `scripts/uji_asisten.py`.
6. Bila perlu, jalankan `api_tiruan.py` dan `src.indicator.sender` seperti
   panduan di atas.

## Dokumen penjelasan

- [Halaman Teknis](docs/Halaman_Teknis.md)
- [Halaman untuk Pimpinan Kantor](docs/Halaman_Pimpinan.md)
