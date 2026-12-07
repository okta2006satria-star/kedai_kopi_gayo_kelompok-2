# 🐛 Troubleshooting - Pemesanan Chat AI

## Masalah Umum & Solusi

### 1. ❌ Pesanan Tidak Muncul di Dashboard Admin

**Gejala:**
- Chatbot bilang "pesanan sudah dibuat"
- Tapi tidak ada di `/admin` dashboard
- Status pesanan kosong

**Penyebab:**
- Pesanan hanya sampai tahap DRAFT
- User tidak konfirmasi dengan "ya"
- Bug: AI bilang "sudah dibuat" padahal baru draft

**Solusi:**
1. Pastikan user KONFIRMASI dengan mengetik "ya" atau klik tombol "Ya, Konfirmasi"
2. Jangan percaya jika AI bilang "sudah dibuat" sebelum konfirmasi
3. Cek panel "Tiket Pesanan Aktif" di kanan - jika masih ada draft, berarti belum tersimpan
4. Setelah update (bug fix terbaru), AI akan bilang "DRAF pesanan" bukan "sudah dibuat"

---

### 2. ❌ AI Tidak Minta Nama Pelanggan

**Gejala:**
- User: "Pesan 1 Espresso"
- AI langsung proses tanpa tanya nama
- Atau AI asumsi nama sendiri

**Penyebab:**
- System prompt kurang tegas
- Regex ekstraksi nama tidak match

**Solusi:**
Setelah bug fix:
- AI akan WAJIB tanya: "Pesanan ini atas nama siapa?"
- Jika user sudah sebut nama di awal, AI langsung pakai
- Pattern yang didukung:
  - "atas nama X"
  - "a/n X"  
  - "nama X"
  - "untuk X"
  - "pesanan untuk X"

---

### 3. ❌ Nama Pelanggan Salah/Tidak Ter-capture

**Gejala:**
- User: "Pesan 1 Latte atas nama Budi"
- Tapi di database nama jadi "Budi" atau kosong

**Penyebab:**
- Regex pattern tidak match variasi user input

**Solusi:**
Update regex pattern di `web/routes_api.py`:
```python
m_name = re.search(r"(?:atas\s+nama|a/n|nama\s+|untuk\s+|pesanan\s+untuk\s+)\s*([A-Za-z0-9 .,'-]{2,50})", raw_message, re.I)
```

Didukung:
- ✓ "atas nama Kawan"
- ✓ "a/n Siti"
- ✓ "nama Ahmad"
- ✓ "untuk Dian"
- ✓ "pesanan untuk Andi"

---

### 4. ❌ AI Bilang "Pesanan Sudah Dibuat" Sebelum Konfirmasi

**Gejala:**
- Setelah buat draft, AI bilang "pesanan sudah dibuat dan siap diproses"
- Padahal belum konfirmasi
- Menyesatkan user

**Penyebab:**
- LLM hallucination
- Guard anti-halusinasi belum lengkap

**Solusi:**
Update guard di `web/routes_api.py`:
```python
if any(w in reply_lower for w in ("telah dibuat", "sudah dibuat", "siap untuk di-proses", "siap diproses", "siap untuk pembayaran")):
    reply_obj.text = "Pesanan belum tersimpan karena draf belum dibuat. Ketik format: \"Pesan 1 [Nama Produk] atas nama [Nama Anda]\"."
```

Dan update `core/prompts.py`:
```
Response setelah create_order:
✅ BENAR: "Draf pesanan atas nama X..."
❌ SALAH: "Pesanan sudah dibuat..."
```

---

### 5. ❌ Produk Salah atau Harga Tidak Akurat

**Gejala:**
- User pesan "Espresso" tapi AI cari produk lain
- Harga berbeda dari database

**Penyebab:**
- Product matching tidak akurat
- Harga di-cache (bug lama, sudah diperbaiki)

**Solusi:**
- Harga SELALU dari database (server-side calculation)
- Product matching pakai fuzzy match di `_match_products_from_text()`
- User bisa spesifik: "Espresso Gayo" lebih baik dari "espresso"

---

## Alur Pemesanan yang BENAR

```
┌─────────────────────────────────────────────────────────────┐
│  User: "Pesan 1 Espresso Gayo atas nama Kawan"             │
└──────────────────┬──────────────────────────────────────────┘
                   ▼
         ┌─────────────────────┐
         │  Agent.chat()       │
         │  - Parse message    │
         │  - Extract: produk, │
         │    qty, nama        │
         └─────────┬───────────┘
                   ▼
         ┌─────────────────────┐
         │  tools.validate_    │
         │  order()            │
         │  - Cek stok DB      │
         │  - Hitung total     │
         └─────────┬───────────┘
                   ▼
         ┌─────────────────────┐
         │  Session.pending    │
         │  = draft            │
         │  (BELUM TERSIMPAN!) │
         └─────────┬───────────┘
                   ▼
┌─────────────────────────────────────────────────────────────┐
│  Bot: "Draf pesanan atas nama Kawan: 1x Espresso (Rp18k).  │
│       Balas 'ya' untuk konfirmasi."                         │
└──────────────────┬──────────────────────────────────────────┘
                   ▼
         ┌─────────────────────┐
         │  User: "ya"         │
         └─────────┬───────────┘
                   ▼
         ┌─────────────────────┐
         │  Agent.confirm()    │
         │  - tools.commit_    │
         │    order()          │
         │  - BEGIN TX         │
         │  - UPDATE stock     │
         │  - INSERT orders    │
         │  - COMMIT           │
         └─────────┬───────────┘
                   ▼
┌─────────────────────────────────────────────────────────────┐
│  Bot: "Pesanan #42 tercatat! Total Rp18.000."              │
│  ✅ Pesanan TERSIMPAN di database                           │
│  ✅ Muncul di /admin dashboard                              │
└─────────────────────────────────────────────────────────────┘
```

---

## Debugging Tools

### 1. Cek Database Langsung

```bash
# Windows (PowerShell)
python -c "from core.db import get_conn; conn = get_conn(); rows = conn.execute('SELECT * FROM orders ORDER BY id DESC LIMIT 5').fetchall(); print('\n'.join(str(dict(r)) for r in rows))"

# Output: 5 pesanan terakhir
```

### 2. Cek Chat Session

```bash
python -c "from core.db import get_conn; conn = get_conn(); rows = conn.execute('SELECT * FROM chat_sessions ORDER BY updated_at DESC LIMIT 3').fetchall(); print('\n'.join(str(dict(r)) for r in rows))"
```

### 3. Cek Draft Pending

```bash
python -c "from core.db import get_conn; conn = get_conn(); rows = conn.execute('SELECT * FROM ai_order_drafts').fetchall(); print('Pending drafts:', len(rows)); print('\n'.join(str(dict(r)) for r in rows))"
```

---

## Log Monitoring

Enable logging untuk debug:

```python
# Di web/main.py (tambahkan)
import logging
logging.basicConfig(level=logging.INFO)
```

Lalu cek log saat pemesanan:
- Tool calls: `tool_logs` table
- Admin actions: `admin_logs` table
- Chat messages: `chat_messages` table

---

## Testing Checklist

Sebelum deploy, test scenario berikut:

- [ ] **Happy Path**: "Pesan 1 Arabika atas nama Budi" → "ya" → Muncul di admin
- [ ] **Missing Name**: "Pesan 1 Latte" → AI tanya nama → Jawab nama → "ya" → Muncul di admin
- [ ] **Multiple Items**: "Pesan 2 Arabika 1 Espresso atas nama Siti" → "ya" → Muncul di admin
- [ ] **Cancel**: Buat draft → "batal" → Draft hilang, tidak tersimpan
- [ ] **Stock Check**: "Cek stok Arabika" → Response akurat dari DB
- [ ] **Knowledge**: "Apa itu kopi Gayo?" → Jawaban dari knowledge base
- [ ] **Invalid**: "Pesan 999 Arabika atas nama X" → Error "stok tidak cukup"

---

## Kontak Support

Jika masih ada masalah:
1. Cek log di terminal server
2. Inspect database dengan query di atas
3. Screenshot error + percakapan chat
4. Report ke tim developer

**Made with ☕ in Takengon, Aceh Tengah — 2026**
