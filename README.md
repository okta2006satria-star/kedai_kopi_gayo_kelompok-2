# 🌋 Kedai Kopi Gayo — Sistem UMKM dengan AI Agent

> **Aplikasi web full-stack UMKM Kedai Kopi Gayo** (Aceh Tengah) dengan AI Chat Order Agent, katalog interaktif tersinkronisasi 1:1 dengan CMS admin, pelacakan pesanan real-time, dan panel admin spatial yang dioptimalkan untuk perangkat mobile.

[![Python 3.11+](https://img.shields.io/badge/Python-3.11+-blue.svg)](https://www.python.org/downloads/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.115+-green.svg)](https://fastapi.tiangolo.com/)
[![SQLite](https://img.shields.io/badge/SQLite-3-orange.svg)](https://www.sqlite.org/)
[![License](https://img.shields.io/badge/License-Educational-yellow.svg)](LICENSE)

---

## 📋 Daftar Isi

- [Fitur Utama](#-fitur-utama)
- [Arsitektur Sistem](#-arsitektur-sistem)
- [Teknologi](#-teknologi)
- [Prasyarat](#-prasyarat)
- [Instalasi & Setup](#-instalasi--setup)
- [Konfigurasi](#-konfigurasi)
- [Menjalankan Aplikasi](#-menjalankan-aplikasi)
- [Testing](#-testing)
- [Struktur Direktori](#-struktur-direktori)
- [API Endpoints](#-api-endpoints)
- [Deployment](#-deployment)
- [Keamanan](#-keamanan)
- [Tim Pengembang](#-tim-pengembang)

---

## 🎯 Fitur Utama

### 1. **AI Chat Order Agent** 🤖
- **Multi-LLM Fallback**: Prioritas Ollama lokal → Gemini Cloud → LocalFallback SQLite
- **Tool Calling**: 3 tools terverifikasi (`search_products`, `check_stock`, `create_order`)
- **Performance Caching**: In-memory cache dengan TTL (5 min search, 1 min stock) - mengurangi response time 30-50%
- **Natural Language**: Prompt dengan persona barista Gayo yang ramah dan engaging
- **Konfirmasi 2 Langkah**: Draft pesanan + konfirmasi manual untuk keamanan
- **Anti-Halusinasi**: Validasi stok dan harga langsung dari database
- **Rate Limiting**: Proteksi spam dengan batas pesan per sesi

### 2. **Katalog Interaktif** 📚
- **6 Koleksi**: Semua Menu, Alat Seduh, Biji Kopi, Kudapan Aceh, Minuman Kedai, Terbaru
- **Sinkronisasi Real-time**: Polling `/api/products` setiap 15 detik
- **Keranjang Persisten**: Tersimpan di SQLite dengan session cookie
- **Checkout Langsung**: Validasi stok atomik dengan transaksi database

### 3. **Panel Admin Dashboard** 👨‍💼
- **Desain Spatial**: Interface frosted-glass yang responsif
- **Manajemen Pesanan**: Monitor status pesanan (`baru` → `diproses` → `selesai` / `batal`)
- **CMS Produk**: CRUD lengkap dengan upload gambar (max 3MB)
- **CMS Konten**: Edit konten landing page dan FAQ
- **AI Business Analyst**: Analisis penjualan dengan Gemini AI
- **Export CSV**: Download laporan pesanan harian
- **Monitor Stok**: Alert untuk produk dengan stok ≤5 unit

### 4. **Keamanan Berlapis** 🔒
- **HMAC Session**: Cookie admin dengan signature HMAC-SHA256
- **CSRF Protection**: Token CSRF untuk semua form admin
- **Login Lockout**: Kunci 15 menit setelah 5 kali gagal login
- **SQL Injection Guard**: Semua query menggunakan parameterized statements
- **XSS Protection**: Sanitasi input/output dengan `security.py`
- **Server-Side Price Guard**: Harga dan total dihitung 100% di server

---

## 🏗️ Arsitektur Sistem

```
┌─────────────────────────────────────────────────────────────────────┐
│                   CLIENT LAYER (Browser)                             │
│  Jinja2 Templates + Vanilla JS + Canvas + SVG                       │
│  - Public: home.html, katalog_tarrow.html, chat.html                │
│  - Admin: admin_dashboard.html, admin_products.html, ...            │
└──────────────────────────┬──────────────────────────────────────────┘
                           │ HTTP / JSON / Cookie Session
                           ▼
┌─────────────────────────────────────────────────────────────────────┐
│                   WEB LAYER (FastAPI)                                │
│  - Middleware: GZip, SecurityHeaders (CSP, X-Frame, nosniff)        │
│  - routes_public.py: /, /katalog, /chat                             │
│  - routes_api.py: /api/products, /api/cart/*, /api/chat/*           │
│  - routes_admin.py: /admin/* (HMAC Auth + CSRF)                     │
└──────────────────────────┬──────────────────────────────────────────┘
                           │ Python Function Calls
                           ▼
┌─────────────────────────────────────────────────────────────────────┐
│                   CORE LAYER (Business Logic)                        │
│  - agent.py: State machine chat, konfirmasi 2-langkah               │
│  - llm.py: PriorityLLM (Ollama → Gemini → LocalFallback)            │
│  - tools.py: search_products, check_stock, create_order (atomic)    │
│  - security.py: Input sanitization, XSS guard, CSRF                 │
│  - cms.py: CRUD produk, landing page, validasi                      │
│  - reports.py: Statistik penjualan, AI analyst                      │
└──────────────────────────┬──────────────────────────────────────────┘
                           │ Parameterized SQLite Queries (?)
                           ▼
┌─────────────────────────────────────────────────────────────────────┐
│                   DATA LAYER (SQLite)                                │
│  - products, orders, order_items                                     │
│  - customer_sessions, chat_sessions, chat_messages                   │
│  - carts, cart_items, ai_order_drafts                                │
│  - site_content, faq_items, tool_logs, admin_logs                    │
└─────────────────────────────────────────────────────────────────────┘
```

### 🔄 Alur Pemesanan AI

```mermaid
sequenceDiagram
    participant U as User (Browser)
    participant A as Agent (agent.py)
    participant L as LLM (Ollama/Gemini)
    participant T as Tools (tools.py)
    participant D as Database (SQLite)

    U->>A: "Pesan 2 Arabika atas nama Budi"
    A->>L: generate(history, system_prompt)
    L->>A: calls=[{name:"create_order", args:{...}}]
    A->>T: validate_order(customer_name, items)
    T->>D: SELECT price, stock FROM products WHERE id=?
    D->>T: {id:1, price:75000, stock:40}
    T->>A: {draft: {total:150000, items:[...]}}
    A->>U: "Draf: 2x Arabika (Rp150.000). Balas 'ya'?"
    U->>A: "ya"
    A->>T: commit_order(session_id, draft)
    T->>D: BEGIN TRANSACTION
    T->>D: UPDATE products SET stock=stock-2 WHERE id=1
    T->>D: INSERT INTO orders VALUES(...)
    D->>T: OK
    T->>A: {order_id: 42}
    A->>U: "Pesanan #42 tercatat!"
```

---

## 🛠️ Teknologi

| Kategori | Stack |
|----------|-------|
| **Backend** | Python 3.11+, FastAPI, Uvicorn |
| **Frontend** | Jinja2, Vanilla JavaScript, CSS3 |
| **Database** | SQLite 3 (WAL mode, Foreign Keys) |
| **AI/LLM** | Ollama (lokal), Google Gemini API (cloud) |
| **Testing** | pytest, pytest-asyncio |
| **Deployment** | Docker, Uvicorn, Nginx (reverse proxy) |

**Dependencies Utama:**
```
fastapi>=0.115.0
uvicorn[standard]>=0.30.0
jinja2>=3.1.0
google-genai>=0.8.0
httpx>=0.27.0
pytest>=8.0.0
```

---

## 📦 Prasyarat

Sebelum instalasi, pastikan sistem Anda memiliki:

- **Python 3.11 atau lebih tinggi** ([Download](https://www.python.org/downloads/))
- **pip** (package installer untuk Python)
- **Git** (opsional, untuk clone repository)
- **(Opsional)** **Ollama** untuk AI lokal ([Install Ollama](https://ollama.ai/))
- **(Opsional)** **Google Gemini API Key** untuk cloud AI ([Get API Key](https://aistudio.google.com/apikey))

### Verifikasi Python

```bash
python --version
# Output: Python 3.11.x atau lebih tinggi
```

---

## 🚀 Instalasi & Setup

### 1️⃣ Clone atau Download Proyek

```bash
# Clone dengan Git
git clone https://github.com/username/kedai-gayo.git
cd kedai-gayo

# Atau ekstrak ZIP jika download manual
```

### 2️⃣ Buat Virtual Environment (Direkomendasikan)

```bash
# Windows (PowerShell)
python -m venv .venv
.\.venv\Scripts\Activate.ps1

# Windows (Command Prompt)
python -m venv .venv
.venv\Scripts\activate.bat

# Linux / macOS
python3 -m venv .venv
source .venv/bin/activate
```

### 3️⃣ Install Dependencies

```bash
pip install -r requirements.txt
```

Jika ada error, upgrade pip terlebih dahulu:
```bash
python -m pip install --upgrade pip
pip install -r requirements.txt
```

### 4️⃣ Inisialisasi Database

Database akan otomatis dibuat saat aplikasi pertama kali dijalankan. Namun Anda bisa memverifikasi:

```bash
python -c "from core.db import init_db; init_db(); print('✓ Database initialized')"
```

File database akan dibuat di: `data/kedai.db`

---

## ⚙️ Konfigurasi

### File `.env`

Buat atau edit file `.env` di root proyek:

```env
# ═══════════════════════════════════════════════════
#  LLM Backend Configuration
# ═══════════════════════════════════════════════════

# Ollama (Prioritas Utama - Lokal)
OLLAMA_BASE_URL=http://localhost:11434
OLLAMA_MODEL=qwen2.5:3b

# Gemini (Fallback - Cloud)
# Dapatkan API key dari: https://aistudio.google.com/apikey
GEMINI_API_KEY=AIzaSy_your_api_key_here
GEMINI_MODEL=gemini-2.0-flash-exp

# ═══════════════════════════════════════════════════
#  Admin & Security
# ═══════════════════════════════════════════════════

# Password login admin (WAJIB DIGANTI DI PRODUKSI!)
# Minimal 12 karakter
OWNER_PASSWORD=kedaigayoadmin2026

# Secret key untuk HMAC session signing
# Generate dengan: python -c "import secrets; print(secrets.token_hex(32))"
SESSION_SECRET=dev-secret-key-12345

# ═══════════════════════════════════════════════════
#  Database
# ═══════════════════════════════════════════════════

# Path ke file database SQLite
KEDAI_DB=data/kedai.db
```

### Setup Ollama (Opsional - untuk AI Lokal)

Jika ingin menggunakan AI lokal:

1. **Install Ollama**: Download dari [ollama.ai](https://ollama.ai/)
2. **Pull Model**:
   ```bash
   ollama pull qwen2.5:3b
   ```
3. **Jalankan Server**:
   ```bash
   ollama serve
   ```

Tanpa Ollama, aplikasi otomatis beralih ke Gemini atau LocalFallback.

---

## ▶️ Menjalankan Aplikasi

### Mode Development (dengan auto-reload)

```bash
# Pastikan virtual environment aktif
python -m uvicorn web.main:app --host 0.0.0.0 --port 8000 --reload
```

### Mode Production

```bash
python -m uvicorn web.main:app --host 0.0.0.0 --port 8000 --workers 4
```

### Menggunakan Batch File (Windows)

```bash
# Double-click atau jalankan:
run_web.bat
```

### Aplikasi Siap!

Buka browser dan akses:

| URL | Halaman |
|-----|---------|
| `http://localhost:8000/` | 🏠 Beranda & Pesan Langsung |
| `http://localhost:8000/katalog` | 📚 Katalog Koleksi '26 |
| `http://localhost:8000/chat` | 💬 Chat AI Agent (Full Page) |
| `http://localhost:8000/admin/login` | 🔐 Login Admin |
| `http://localhost:8000/admin` | 👨‍💼 Dashboard Admin |

**Default Login Admin:**
- **Password**: `kedaigayoadmin2026`

> ⚠️ **PENTING**: Ganti password di production dengan set environment variable `OWNER_PASSWORD`

---

## 🧪 Testing

Jalankan test suite lengkap:

```bash
# Semua test
python -m pytest tests/ -v

# Test spesifik
python -m pytest tests/test_core.py -v
python -m pytest tests/test_web.py -v

# Test dengan coverage
python -m pytest tests/ --cov=core --cov=web --cov-report=html
```

Test mencakup:
- ✅ 44 unit tests (core logic, security, SQL injection, XSS)
- ✅ Integration tests (API endpoints, chat agent)
- ✅ Security tests (CSRF, rate limiting, login lockout)

---

## 📁 Struktur Direktori

```
kedai-gayo/
├── core/                      # 🧠 Business Logic & Domain Layer
│   ├── agent.py              # State machine AI chat + konfirmasi
│   ├── llm.py                # PriorityLLM (Ollama/Gemini/Fallback)
│   ├── tools.py              # 3 tools: search, check, create_order
│   ├── tool_specs.py         # JSON Schema untuk function calling
│   ├── prompts.py            # System prompts & anti-manipulasi
│   ├── security.py           # Sanitasi, validasi, CSRF
│   ├── cms.py                # CMS CRUD produk & konten
│   ├── reports.py            # Statistik & AI analyst
│   ├── db.py                 # 15 tabel SQLite + migrasi
│   └── config.py             # Konfigurasi & environment vars
│
├── web/                       # 🌐 Web Layer (FastAPI)
│   ├── main.py               # Entrypoint, middleware, lifespan
│   ├── deps.py               # Auth helpers (HMAC, CSRF)
│   ├── routes_public.py      # Routes: /, /katalog, /chat
│   ├── routes_api.py         # API: /api/products, /api/cart, /api/chat
│   ├── routes_admin.py       # Admin: /admin/*, CMS endpoints
│   ├── templates_config.py   # Jinja2 configuration
│   ├── templates/            # 📄 Jinja2 Templates
│   │   ├── base.html         # Base layout
│   │   ├── pages/            # Halaman lengkap
│   │   │   ├── home.html
│   │   │   ├── katalog_tarrow.html
│   │   │   ├── chat.html
│   │   │   ├── admin_*.html
│   │   └── partials/         # Komponen reusable
│   │       ├── _gayo_loader.html
│   │       └── _chat_widget.html
│   └── static/               # 🎨 Assets Statis
│       ├── img/              # Gambar produk & logo
│       └── js/               # JavaScript modules
│
├── data/                      # 🗄️ Database SQLite
│   └── kedai.db              # File database (auto-generated)
│
├── tests/                     # 🧪 Test Suite
│   ├── test_core.py          # Unit tests core logic
│   └── test_web.py           # Integration tests API
│
├── docs/                      # 📚 Dokumentasi
│   └── (checklist, hasil uji, dll)
│
├── .env                       # ⚙️ Environment variables (JANGAN commit!)
├── .gitignore                # Git ignore rules
├── requirements.txt          # Python dependencies
├── Dockerfile                # Docker image definition
├── run_web.bat              # Windows batch script
├── README.md                 # 👈 Anda di sini
└── TRD.md                    # Technical Requirements Document
```

---

## 🌐 API Endpoints

### Public Endpoints

| Method | Endpoint | Deskripsi |
|--------|----------|-----------|
| `GET` | `/` | Halaman beranda |
| `GET` | `/katalog` | Katalog produk interaktif |
| `GET` | `/chat` | Halaman chat AI penuh |
| `GET` | `/api/products` | List semua produk aktif (JSON) |
| `GET` | `/api/cart` | Isi keranjang user (cookie-based) |
| `POST` | `/api/cart/add` | Tambah item ke keranjang |
| `POST` | `/api/cart/checkout` | Checkout keranjang |
| `GET` | `/api/orders/mine` | Pesanan milik session user |
| `POST` | `/api/chat` | Kirim pesan ke AI agent |
| `POST` | `/api/chat/confirm` | Konfirmasi draft pesanan |
| `POST` | `/api/chat/cancel` | Batalkan draft pesanan |

### Admin Endpoints (Require Auth)

| Method | Endpoint | Deskripsi |
|--------|----------|-----------|
| `GET` | `/admin/login` | Halaman login admin |
| `POST` | `/admin/login` | Submit login (CSRF protected) |
| `GET` | `/admin` | Dashboard admin |
| `GET` | `/admin/produk` | CMS Produk |
| `POST` | `/admin/api/products/batch` | Update batch produk |
| `POST` | `/admin/api/products/add` | Tambah produk baru |
| `DELETE` | `/admin/api/products/{id}` | Soft-delete produk |
| `POST` | `/admin/api/products/upload-image` | Upload gambar produk |
| `GET` | `/admin/landing` | CMS Landing Page |
| `GET` | `/admin/ai-analyst` | AI Business Analyst |
| `POST` | `/admin/api/analyze` | Query AI analyst |
| `GET` | `/admin/export/orders.csv` | Export CSV pesanan |

---

## 🐳 Deployment

### Docker

```bash
# Build image
docker build -t kedai-gayo:latest .

# Run container
docker run -d \
  -p 8000:8000 \
  -e OWNER_PASSWORD="ganti_sandi_aman_12_karakter_min" \
  -e GEMINI_API_KEY="AIzaSy..." \
  -e SESSION_SECRET="$(python -c 'import secrets; print(secrets.token_hex(32))')" \
  -v $(pwd)/data:/app/data \
  --name kedai-gayo \
  kedai-gayo:latest
```

### Manual Production Setup

1. **Install Dependencies**:
   ```bash
   pip install -r requirements.txt
   ```

2. **Set Environment Variables**:
   ```bash
   export OWNER_PASSWORD="sandi_kuat_minimal_16_karakter"
   export SESSION_SECRET="$(python -c 'import secrets; print(secrets.token_hex(32))')"
   export GEMINI_API_KEY="AIzaSy..."
   ```

3. **Jalankan dengan Gunicorn**:
   ```bash
   pip install gunicorn
   gunicorn web.main:app -w 4 -k uvicorn.workers.UvicornWorker -b 0.0.0.0:8000
   ```

4. **Setup Nginx Reverse Proxy** (`/etc/nginx/sites-available/kedai-gayo`):
   ```nginx
   server {
       listen 80;
       server_name kedai-gayo.com;

       location / {
           proxy_pass http://127.0.0.1:8000;
           proxy_set_header Host $host;
           proxy_set_header X-Real-IP $remote_addr;
           proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
           proxy_set_header X-Forwarded-Proto $scheme;
       }

       location /static/ {
           alias /path/to/kedai-gayo/web/static/;
           expires 7d;
           add_header Cache-Control "public, immutable";
       }
   }
   ```

5. **Enable HTTPS dengan Let's Encrypt**:
   ```bash
   sudo certbot --nginx -d kedai-gayo.com
   ```

---

## 🔒 Keamanan

### Checklist Keamanan Production

- [ ] Ganti `OWNER_PASSWORD` dengan password kuat (min 16 karakter, campuran huruf/angka/simbol)
- [ ] Generate `SESSION_SECRET` random 64 karakter
- [ ] Jangan commit file `.env` ke Git (sudah ada di `.gitignore`)
- [ ] Set `secure=True` untuk cookie di HTTPS production
- [ ] Aktifkan HTTPS dengan SSL certificate (Let's Encrypt)
- [ ] Rate limiting dengan Nginx atau Cloudflare
- [ ] Backup database `data/kedai.db` secara berkala
- [ ] Monitor log admin (`admin_logs` table)
- [ ] Review `tool_logs` untuk deteksi anomali pesanan
- [ ] Migrasi ke PostgreSQL untuk production skala besar

### Fitur Keamanan Built-in

✅ **SQL Injection Prevention**: Parameterized queries (`?`)  
✅ **XSS Protection**: Output sanitization  
✅ **CSRF Protection**: Token validation  
✅ **Login Lockout**: 5 fails → 15 menit block  
✅ **HMAC Sessions**: Tamper-proof admin cookies  
✅ **Rate Limiting**: Chat spam protection  
✅ **Price Validation**: Server-side calculation only  

---

## 👥 Tim Pengembang

**Kelompok 2 — Tugas Besar AI**  
**Program Studi S1 Ilmu Komputer, Universitas Bina Bangsa Getsempena**  
**Tahun Akademik 2025/2026**

| Nama | NIM | Role |
|------|-----|------|
| **Okta Satria** | 25210005 | Tech Lead, Backend Architecture |
| **Aidila Azkia** | 25210213 | AI Agent & LLM Integration |
| **Safriana** | 25218901 | Frontend UI/UX, Templates |
| **M. Ramadhan Firdaus** | 25210019 | Database Design & Security |
| **Diola Humaira** | 25210055 | CMS & Admin Panel |
| **Embun Ikwana** | 25210015 | Testing & Documentation |

---

## 📄 Lisensi

Proyek ini dibuat untuk keperluan edukasi (Tugas Besar AI). Data produk adalah data simulasi UMKM. Tidak untuk penggunaan komersial tanpa izin.

---

## 📞 Kontak & Support

- **Email**: [kedaikopigayo@ubbg.ac.id](mailto:kedaikopigayo@ubbg.ac.id)
- **GitHub Issues**: [Report Bug](https://github.com/username/kedai-gayo/issues)
- **Documentation**: [TRD.md](TRD.md) untuk detail teknis lengkap

---

## 🙏 Acknowledgments

- **Google Gemini API** - Cloud AI fallback
- **Ollama** - Local AI inference
- **FastAPI** - Modern Python web framework
- **Aceh Tengah Coffee Farmers** - Inspirasi produk kopi Gayo

---

<div align="center">

**Made with ☕ in Takengon, Aceh Tengah**

[⬆ Back to Top](#-kedai-kopi-gayo--sistem-umkm-dengan-ai-agent)

</div>
