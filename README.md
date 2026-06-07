# Swiss System Voli Desa

Aplikasi Streamlit sederhana untuk mengelola turnamen bola voli dengan sistem Swiss.

## Fitur

- Input daftar tim dengan satu nama tim per baris.
- Ronde pertama berdasarkan seed atau urutan daftar tim.
- Ronde berikutnya otomatis memasangkan tim dengan peringkat yang berdekatan.
- Mengusahakan tim tidak bertemu lawan yang sama dua kali.
- Input skor per set, misalnya `25-20, 22-25, 15-10`.
- Klasemen otomatis berdasarkan kemenangan, poin pertandingan, rasio set, dan rasio poin.
- Export klasemen ke CSV.

## Menjalankan Lokal

```bash
pip install -r requirements.txt
streamlit run app.py
```

## Cara Pakai

1. Buka tab `Tim`.
2. Masukkan nama tim, satu tim per baris.
3. Klik `Simpan daftar tim`.
4. Buka tab `Pertandingan`.
5. Klik `Buat ronde 1`.
6. Input skor pertandingan dengan format set, contoh `25-18, 25-21`.
7. Setelah semua skor valid, klik `Buat ronde berikutnya`.
8. Buka tab `Klasemen` untuk melihat peringkat.

## Deploy Streamlit Community Cloud

1. Upload project ini ke GitHub.
2. Buka `https://share.streamlit.io`.
3. Pilih repository.
4. Set main file ke `app.py`.
5. Deploy.

Data turnamen disimpan di `data/tournament.json`. Untuk penggunaan demo atau satu panitia, ini cukup sederhana. Jika nanti dipakai banyak orang secara bersamaan, sebaiknya penyimpanan diganti ke database seperti PostgreSQL.
