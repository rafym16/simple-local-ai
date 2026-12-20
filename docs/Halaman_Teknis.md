# Halaman Teknis: Server AI Pribadi

Dokumen ini menjelaskan keputusan teknis di balik server AI pribadi untuk kantor
konsultan berukuran 30 orang. Fokus utamanya: data tetap di kantor, jawaban
dapat ditelusuri, dan sistem bisa dijalankan tanpa GPU.

## 1. Alasan memilih model dan perangkat keras

**Model: `qwen3.5:2b` (open-source, kuantisasi Q8_0, ±2,7 GB di disk).**

- Ukuran 2 miliar parameter cukup untuk bahasa Indonesia dan tugas ringkas
  (tanya-jawab dokumen, ringkasan, klasifikasi sederhana).
- Tidak membutuhkan GPU. Pada komputer uji (Intel Core i3-12100, 8 core,
  7,6 GB RAM, tanpa GPU), model menggunakan sekitar **2,4 GB RAM** saat dimuat
  dan berjalan 100% di CPU.
- Latensi rata-rata 9 pertanyaan RAG yang memanggil LLM sekitar **7,5 detik**
  (rentang 4,1–20,5 detik; pertanyaan pertama lebih lama saat memuat model,
  suhu model 0.0); pertanyaan yang tidak punya dasar dokumen dijawab tanpa
  memanggil model (~2 ms) sehingga tidak boros waktu dan tidak berhalusinasi.
- Tersedia model lebih kecil (`qwen3.5:0.8b`) sebagai cadangan cepat bila
  kualitas jawaban boleh diturunkan demi latensi.

**Perangkat keras.** Spesifikasi di atas sudah memadai untuk contoh kecil
dengan beberapa pengguna bersamaan. Tidak ada permintaan ke layanan AI di luar
komputer: Ollama hanya mendengarkan di `127.0.0.1:11434`, dan seluruh proses
retrieval berjalan lokal.

## 2. Kapan memakai RAG, fine-tuning, atau cara lain

| Kebutuhan | Pendekatan yang dipilih | Alasan |
|---|---|---|
| Menjawab dari dokumen kantor yang berubah | **RAG** (retrieval + LLM) | Dokumen cukup diperbarui tanpa melatih ulang model; sumber jawaban bisa ditunjukkan |
| Menghitung angka indikator | **Kode Python deterministik** | Hasil harus konsisten, dapat diuji, dan tidak boleh dikarang model |
| Gaya jawaban atau format keluaran khusus yang konsisten | **Fine-tuning / LoRA** | Berguna bila ada banyak contoh terlabel dan prompt saja tidak cukup; butuh data, waktu, dan evaluasi tambahan |
| Aturan sederhana (validasi, penolakan, sitasi) | **Prompt + kode pengaman** | Lebih murah dan mudah diaudit daripada fine-tuning |
| Dokumen skala besar atau banyak parafrase | **Embedding retrieval (vektor)** | Saat ini memakai BM25 murni Python agar tidak perlu unduhan model embedding; vektor bisa ditambahkan nanti |

Prinsipnya: mulai dari yang paling sederhana dan dapat diaudit (kode + RAG).
Fine-tuning baru dipertimbangkan bila RAG dan prompt sudah stabil tetapi masih
kurang pada gaya atau domain yang sangat spesifik.

## 3. Menjaga keamanan dan data tetap di kantor

- **Tidak ada panggilan ke layanan AI luar.** Semua inferensi lewat Ollama
  lokal (`localhost:11434`); tidak ada API cloud atau unduhan saat runtime.
- **Gerbang API ber-kunci.** `src/server.py` mewajibkan `X-API-Key` atau
  `Authorization: Bearer <kunci>`. Tanpa kunci atau kunci salah, layanan
  mengembalikan 401. Perbandingan kunci memakai `secrets.compare_digest`.
- **Ollama hanya lokal.** Pastikan Ollama bind ke `127.0.0.1`, bukan `0.0.0.0`,
  agar aplikasi lain tidak bisa melewati gerbang ber-kunci.
- **Rahasia tidak masuk repositori.** `SERVICE_API_KEY` disimpan di `.env`
  yang di-ignore; `.env.example` hanya berisi contoh.
- **Dokumen diperlakukan sebagai data, bukan perintah.** Komentar HTML
  (termasuk instruksi tersembunyi) dibuang saat indexing; dokumen yang dicabut
  tidak diindeks sebagai aturan berlaku.
- **Validasi input dan output.** Pertanyaan kosong ditolak; jawaban tanpa dasar
  dokumen mengembalikan pesan "tidak tahu"; perhitungan indikator memakai kode
  dan diverifikasi setelah dikirim.
- **Rekomendasi operasional:** batasi akses jaringan ke server, gunakan firewall
  lokal, rotasi kunci API secara berkala, cadangkan dokumen dan konfigurasi,
  serta jalankan layanan dengan akun pengguna khusus (least privilege).

## 4. Yang akan dipantau setelah sistem dipasang

- **Kinerja:** latensi p50/p95 tiap endpoint, waktu tunggu Ollama, penggunaan
  CPU dan RAM, serta ketersediaan model.
- **Keandalan:** tingkat error HTTP (4xx/5xx), jumlah retry pengiriman
  indikator ke `api_tiruan`, dan verifikasi akhir bahwa tersimpan tepat 5
  kode unik tanpa duplikat.
- **Keamanan:** jumlah percobaan akses tanpa kunci atau kunci salah (401),
  perubahan konfigurasi bind alamat, dan rotasi kunci.
- **Kualitas jawaban:** proporsi jawaban "tidak tahu", hasil uji berkala dengan
  pertanyaan baru, dan tinjauan sampel jawaban untuk mendeteksi kesalahan
  sitasi atau halusinasi.
- **Dokumen:** perubahan/versi dokumen, dokumen yang dicabut, dan jadwal
  pembaruan indeks.
- **Biaya:** konsumsi listrik dan utilisasi perangkat untuk menentukan kapan
  perlu peningkatan RAM/CPU.

## 5. Batasan yang perlu diketahui

Model kecil dan retrieval BM25 punya keterbatasan: parafrase yang jauh dari
kata dokumen bisa tidak terambil, dan model dapat mencampur istilah mirip.
Karena itu hasil pengujian dilaporkan apa adanya, jawaban selalu menyertakan
sumber, dan perhitungan indikator tidak diserahkan kepada model.
