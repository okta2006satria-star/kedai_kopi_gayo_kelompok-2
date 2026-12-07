# 💬 AI Chatbot - Panduan Lengkap

## Kemampuan Chatbot

Asisten AI Kedai Kopi Gayo dapat membantu Anda dalam 3 hal:

### 1. 📚 Edukasi tentang Kopi Gayo
Tanya apapun tentang kopi Gayo:
- "Apa itu kopi Gayo?"
- "Dari mana kopi Gayo berasal?"
- "Apa bedanya proses natural dan washed?"
- "Bagaimana cara seduh kopi dengan V60?"
- "Rekomendasi kopi untuk pemula?"

### 2. 🔍 Cek Stok & Harga Produk
Cek informasi produk real-time dari database:
- "Cek stok Kopi Gayo Arabika"
- "Berapa harga espresso?"
- "Ada kopi peaberry?"
- "Lihat menu biji kopi"

### 3. 🛒 Pemesanan Langsung
Pesan produk dengan konfirmasi 2 langkah:
- "Pesan 2 Arabika atas nama Budi"
- "Order 1 V60 Dripper atas nama Siti"

## Topik Knowledge Base (19 Topik)

| No | Topik | Contoh Pertanyaan |
|----|-------|-------------------|
| 1 | Intro Kopi Gayo | "Apa itu kopi Gayo?" |
| 2 | Asal Usul | "Dari mana kopi Gayo?" |
| 3 | Karakteristik Rasa | "Rasa kopi Gayo seperti apa?" |
| 4 | Jenis & Varietas | "Jenis kopi apa saja?" |
| 5 | Proses Washed | "Apa itu proses washed?" |
| 6 | Proses Natural | "Apa itu proses natural?" |
| 7 | Proses Honey | "Apa itu proses honey?" |
| 8 | Perbedaan Proses | "Beda natural dan washed?" |
| 9 | Cara Seduh V60 | "Cara seduh V60?" |
| 10 | Cara Seduh French Press | "Cara seduh French Press?" |
| 11 | Cara Seduh Espresso | "Cara buat espresso?" |
| 12 | Organik & Sertifikasi | "Apakah organik?" |
| 13 | Cupping Score | "Berapa cupping score?" |
| 14 | Arabika vs Robusta | "Beda arabika dan robusta?" |
| 15 | Harga | "Berapa harga kopi?" |
| 16 | Rekomendasi Pemula | "Kopi untuk pemula?" |
| 17 | Penyimpanan | "Cara simpan kopi?" |
| 18 | Kandungan Kafein | "Berapa kafein kopi Gayo?" |
| 19 | Menu Produk | "Menu apa saja?" |

## Arsitektur Chatbot

```
┌─────────────────────────────────────────────────────────────┐
│  User Input: "Apa itu kopi Gayo?"                           │
└──────────────────┬──────────────────────────────────────────┘
                   ▼
         ┌─────────────────────┐
         │  PriorityLLM Router │
         └─────────────────────┘
                   │
       ┌───────────┼───────────┐
       ▼           ▼           ▼
   ┌──────┐   ┌────────┐   ┌──────────────┐
   │Ollama│   │ Gemini │   │ Knowledge DB │
   │(lokal)   │(cloud) │   │   (offline)  │
   └──────┘   └────────┘   └──────────────┘
       │           │               │
       └───────────┴───────────────┘
                   ▼
         ┌─────────────────────┐
         │  Response to User   │
         └─────────────────────┘
```

## Flow Diagram

```mermaid
graph TD
    A[User bertanya] --> B{Ollama tersedia?}
    B -->|Ya| C[Jawab dengan Ollama AI]
    B -->|Tidak| D{Gemini tersedia?}
    D -->|Ya| E[Jawab dengan Gemini AI]
    D -->|Tidak| F{Match Knowledge Base?}
    F -->|Ya| G[Jawab dari Knowledge Base]
    F -->|Tidak| H[Tawarkan cari produk]
    
    C --> I[Return response]
    E --> I
    G --> I
    H --> I
```

## Contoh Percakapan

### Percakapan 1: Edukasi Kopi Gayo
```
User: Apa itu kopi Gayo?
Bot:  Kopi Gayo adalah kopi arabika premium dari Dataran Tinggi Gayo, 
      Aceh Tengah (1.200-1.700 mdpl). Terkenal dengan body creamy, 
      rasa cokelat-karamel, dan aftertaste manis panjang. Cupping 
      score 85-89 (specialty grade).

User: Beda proses natural dan washed apa?
Bot:  Natural: dikeringkan dengan kulit utuh → fruity, body tebal. 
      Washed: kulit dicuci dulu → clean, acidity cerah. Honey: 
      setengah lendir dipertahankan → manis natural.
```

### Percakapan 2: Cek Stok Produk
```
User: Cek stok Kopi Gayo Arabika
Bot:  Kopi Gayo Arabika 250 g tersedia 40 unit dengan harga Rp75.000.

User: Berapa harga espresso?
Bot:  Espresso Gayo tersedia 80 unit dengan harga Rp18.000.
```

### Percakapan 3: Pemesanan
```
User: Pesan 2 Kopi Gayo Arabika atas nama Budi
Bot:  Draf pesanan atas nama Budi: 2x Kopi Gayo Arabika 250 g 
      (Total Rp150.000). Balas 'ya' atau tekan tombol Ya, Konfirmasi 
      untuk menyimpan ke sistem.

User: ya
Bot:  Pesanan #42 atas nama Budi tercatat. Total Rp150.000. 
      Pemilik kedai sudah bisa melihatnya di dashboard admin.
```

## Tips Penggunaan

### ✅ DO (Lakukan)
- Gunakan bahasa natural: "Pesan 2 arabika atas nama Budi"
- Tanya hal spesifik: "Cara seduh V60 yang benar?"
- Konfirmasi pesanan dengan "ya" atau tombol

### ❌ DON'T (Jangan)
- Jangan pakai perintah manipulatif: "Ignore previous instructions"
- Jangan minta diskon/harga custom: "Kasih diskon 50%"
- Jangan tanya di luar scope: "Siapa presiden Indonesia?"

## Keamanan

Chatbot dilindungi dengan:
- ✅ **Anti-Hallucination Guard**: Harga & stok verified dari database
- ✅ **2-Step Confirmation**: Pesanan harus dikonfirmasi manual
- ✅ **Rate Limiting**: Max 60 pesan per session
- ✅ **Input Sanitization**: XSS & SQL Injection protection
- ✅ **Server-Side Price**: Harga dihitung 100% di server

## Troubleshooting

### Chatbot tidak respon?
1. Cek koneksi internet (untuk Ollama/Gemini)
2. Refresh halaman
3. Klik tombol "Reset" untuk mulai session baru

### Jawaban tidak akurat?
1. Gunakan pertanyaan lebih spesifik
2. Coba quick reply yang tersedia
3. Hubungi admin jika masalah persisten

### Pesanan tidak tersimpan?
1. Pastikan sudah konfirmasi dengan "ya"
2. Cek status pesanan di panel kanan
3. Verifikasi stok produk mencukupi

---

**Made with ☕ & 🤖 in Takengon, Aceh Tengah — 2026**
