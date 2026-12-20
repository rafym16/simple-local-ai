# Halaman untuk Pimpinan Kantor: Server AI Pribadi

Dokumen ini menjelaskan manfaat, risiko, biaya, dan hal yang perlu disiapkan
kantor untuk menjalankan server AI pribadi. Penjelasan disusun tanpa istilah
teknis yang rumit.

## 1. Manfaat solusi

- **Dokumen tetap di kantor.** Pertanyaan dan isi dokumen tidak dikirim ke
  layanan AI luar negeri. Semua proses berjalan di komputer kantor sendiri.
- **Jawaban lebih cepat dan bersumber.** Staf bisa bertanya tentang pedoman,
  definisi, atau memo kantor dan langsung mendapat jawaban yang menyebutkan
  dokumen asalnya, sehingga mudah diperiksa.
- **Menghemat biaya langganan.** Tidak ada tagihan bulanan per pengguna atau
  per pertanyaan seperti pada layanan AI awan.
- **Perhitungan indikator lebih konsisten.** Angka capaian dihitung dengan
  program, bukan dikira-kira oleh AI, sehingga hasilnya dapat diuji dan
  diaudit. Data kosong dilaporkan sebagai belum ada data, bukan nol.
- **Jujur saat tidak tahu.** Bila jawabannya tidak ada di dokumen, sistem
  mengatakan tidak tahu daripada mengarang.

## 2. Risiko yang mungkin terjadi

- **Jawaban AI bisa keliru.** Model berukuran kecil masih bisa salah memahami
  kalimat, walaupun sumbernya ditampilkan. Keputusan penting tetap perlu
  diperiksa manusia.
- **Dokumen yang salah atau kedaluwarsa.** Sistem menjawab berdasarkan dokumen
  yang diberikan. Bila dokumen belum diperbarui, jawabannya ikut keliru.
- **Kebocoran kunci akses.** Bila kunci API dibagikan sembarangan atau
  tersimpan tidak aman, pihak lain di jaringan kantor bisa memakai layanan.
- **Gangguan perangkat.** Bila komputer server mati atau rusak, layanan berhenti
  sampai perangkat diperbaiki atau dicadangkan.
- **Instruksi tersembunyi di dokumen.** Dokumen yang diunggah pihak luar bisa
  berisi perintah tersembunyi. Sistem sudah membuang komentar tersembunyi dan
  tidak menyerahkan perhitungan angka kepada model, tetapi dokumen tetap perlu
  ditinjau sebelum dipakai.
- **Ketergantungan pada satu mesin.** Untuk contoh kecil ini layanan berjalan di
  satu komputer; belum ada cadangan otomatis.

## 3. Perkiraan biaya dan waktu pemasangan

**Biaya:**

- **Menggunakan komputer yang sudah ada:** biaya langsung sekitar **Rp0**;
  tambahan utama hanya listrik, kira-kira **Rp50.000–150.000 per bulan**
  tergantung intensitas pemakaian.
- **Bila perlu komputer/server khusus:** sekitar **Rp15–30 juta** untuk
  perangkat tanpa GPU dengan RAM 16–32 GB. Model saat ini tidak membutuhkan
  GPU.
- **Biaya pengembangan awal:** tidak ada lisensi perangkat lunak berbayar;
  model dan pustaka yang dipakai bersifat open-source.

**Waktu pemasangan:**

- **Contoh kecil (seperti saat demo):** sekitar **1–2 hari kerja** untuk
  instalasi, konfigurasi kunci, pengujian 10 pertanyaan, dan pelatihan singkat
  pengguna.
- **Penerapan menyeluruh:** sekitar **1–2 minggu** bila dokumen harus
  dikumpulkan, dirapikan, dan diuji lebih luas.

## 4. Apa yang perlu disiapkan kantor

- **Komputer atau server** dengan RAM minimal 8 GB (disarankan 16 GB bila
  dipakai bersamaan dengan aplikasi lain) dan ruang disk yang cukup.
- **Dokumen resmi terpusat** dalam format digital yang bisa dibaca (misalnya
  Markdown/teks), beserta penanggung jawab yang memperbarui dan menarik dokumen
  lama.
- **Kunci API** yang dibuat acak dan panjang, disimpan aman, serta prosedur
  penggantian kunci bila ada staf keluar.
- **Kebijakan penggunaan AI** di kantor: siapa yang boleh mengakses, untuk
  keperluan apa, dan kapan jawaban harus diverifikasi manusia.
- **Dukungan teknis dasar** untuk menyalakan server, memantau kondisi mesin,
  dan mencadangkan data secara berkala.
- **Penanggung jawab konten** yang memeriksa hasil uji berkala dan menampung
  laporan jawaban yang salah.

## 5. Apa yang tidak bisa dijanjikan oleh sistem

- **Tidak menjamin jawaban 100% benar.** Sistem membantu mencari dan merangkum,
  bukan pengganti penilaian ahli atau keputusan hukum.
- **Tidak bisa menjawab hal di luar dokumen yang tersedia.** Pertanyaan tentang
  data real-time atau dokumen yang belum dimasukkan akan dijawab tidak tahu.
- **Tidak menjamin keamanan mutlak.** Keamanan bergantung juga pada praktik
  kantor: kunci tidak bocor, server tidak diakses sembarangan, dan cadangan
  tersedia.
- **Bukan pengganti keputusan pimpinan.** Untuk kebijakan, keuangan, atau
  keputusan strategis, keluaran sistem hanya bahan pertimbangan.
- **Kualitas model kecil tidak sama dengan layanan AI awan raksasa.** Untuk
  tugas yang sangat kompleks atau kreatif, hasilnya bisa lebih terbatas.
- **Belum ada jaminan ketersediaan 24 jam** pada contoh kecil ini karena
  berjalan di satu komputer tanpa redundansi.
