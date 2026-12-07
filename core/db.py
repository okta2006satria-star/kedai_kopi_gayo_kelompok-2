"""SQLite: skema, koneksi, seed, dan migrasi. Semua query memakai parameter (?)."""
import sqlite3
from contextlib import contextmanager
from datetime import datetime
from zoneinfo import ZoneInfo

from . import config

SCHEMA = """
CREATE TABLE IF NOT EXISTS products (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  name TEXT NOT NULL UNIQUE,
  category TEXT NOT NULL,
  description TEXT NOT NULL DEFAULT '',
  price INTEGER NOT NULL CHECK (price >= 0),
  stock INTEGER NOT NULL CHECK (stock >= 0),
  is_active INTEGER NOT NULL DEFAULT 1,
  sku TEXT DEFAULT '',
  image_url TEXT DEFAULT '',
  origin TEXT DEFAULT 'Tanah Gayo, Aceh Tengah',
  process TEXT DEFAULT 'Washed',
  elevation_masl TEXT DEFAULT '1400-1600',
  cupping_score TEXT DEFAULT '86.5',
  tasting_notes TEXT DEFAULT '',
  ai_context TEXT DEFAULT '',
  badge TEXT DEFAULT '',
  lot_label TEXT DEFAULT '',
  updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS orders (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  customer_name TEXT NOT NULL,
  total INTEGER NOT NULL,
  status TEXT NOT NULL DEFAULT 'baru',
  session_id TEXT NOT NULL DEFAULT '',
  created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS order_items (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  order_id INTEGER NOT NULL REFERENCES orders(id),
  product_id INTEGER NOT NULL REFERENCES products(id),
  product_name TEXT NOT NULL,
  qty INTEGER NOT NULL CHECK (qty > 0),
  unit_price INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS tool_logs (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  session_id TEXT NOT NULL,
  tool TEXT NOT NULL,
  args TEXT NOT NULL,
  result TEXT NOT NULL,
  ok INTEGER NOT NULL,
  created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS admin_logs (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  action TEXT NOT NULL,
  detail TEXT NOT NULL,
  created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS login_attempts (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  ok INTEGER NOT NULL,
  created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS site_content (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  key TEXT NOT NULL UNIQUE,
  value_draft TEXT NOT NULL,
  value_published TEXT NOT NULL,
  updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS faq_items (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  position INTEGER NOT NULL DEFAULT 0,
  question TEXT NOT NULL,
  answer TEXT NOT NULL,
  is_active INTEGER NOT NULL DEFAULT 1
);
CREATE TABLE IF NOT EXISTS settings (
  key TEXT PRIMARY KEY,
  value TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS customer_sessions (
  id TEXT PRIMARY KEY,
  created_at TEXT NOT NULL,
  last_seen TEXT NOT NULL,
  expires_at TEXT NOT NULL,
  is_active INTEGER NOT NULL DEFAULT 1
);
CREATE TABLE IF NOT EXISTS chat_sessions (
  id TEXT PRIMARY KEY,
  customer_session_id TEXT NOT NULL REFERENCES customer_sessions(id),
  msg_count INTEGER NOT NULL DEFAULT 0,
  orders_made INTEGER NOT NULL DEFAULT 0,
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS chat_messages (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  chat_session_id TEXT NOT NULL REFERENCES chat_sessions(id),
  role TEXT NOT NULL CHECK (role IN ('user','model','tool')),
  content TEXT NOT NULL,
  tool_name TEXT DEFAULT NULL,
  created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS ai_order_drafts (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  chat_session_id TEXT NOT NULL UNIQUE,
  customer_name TEXT NOT NULL,
  items_json TEXT NOT NULL,
  total INTEGER NOT NULL,
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS carts (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  customer_session_id TEXT NOT NULL UNIQUE REFERENCES customer_sessions(id),
  updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS cart_items (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  cart_id INTEGER NOT NULL REFERENCES carts(id),
  product_id INTEGER NOT NULL REFERENCES products(id),
  qty INTEGER NOT NULL CHECK (qty > 0),
  UNIQUE(cart_id, product_id)
);
CREATE INDEX IF NOT EXISTS idx_orders_created ON orders(created_at);
CREATE INDEX IF NOT EXISTS idx_orders_session ON orders(session_id);
CREATE INDEX IF NOT EXISTS idx_items_order ON order_items(order_id);
CREATE INDEX IF NOT EXISTS idx_chat_messages_session ON chat_messages(chat_session_id);
CREATE INDEX IF NOT EXISTS idx_chat_sessions_customer ON chat_sessions(customer_session_id);
CREATE INDEX IF NOT EXISTS idx_cart_items_cart ON cart_items(cart_id);
"""

# 20 Produk Realistis sesuai desain Stitch & UMKM Kopi Gayo
SEED_PRODUCTS = [
    # name, category, description, price, stock, sku, image_url, origin, process, elevation, cupping, tasting_notes, ai_context, badge, lot_label
    ("Kopi Gayo Arabika 250 g", "Biji", "Sangrai medium, aroma karamel dan cokelat dengan keasaman seimbang.", 75000, 40, "GYO-ARB-01", "/static/img/img_02_b2befc514992.jpg", "Aceh Tengah", "Full Washed", "1400-1600m", "87.0", "Karamel, Dark Chocolate, Spices", "Produk signature terlaris kami, sangat cocok untuk manual brew dan espresso.", "Terlaris", "Lot #12 Gayo High"),
    ("Kopi Gayo Peaberry 250 g", "Biji", "Biji bulat tunggal terpilih dengan konsentrasi rasa manis lebih pekat.", 85000, 18, "GYO-PEA-02", "/static/img/img_03_965d6eef419b.jpg", "Bener Meriah", "Semi Washed", "1500m", "88.2", "Brown Sugar, Hazelnut, Tangerine", "Biji kopi lanang langka dengan body padat dan aftertaste manis panjang.", "Pilihan Barista", "Lot #08 Monovarietal"),
    ("Kopi Gayo Natural 250 g", "Biji", "Proses fermentasi kering alami menghadirkan nada buah berry eksotis.", 90000, 15, "GYO-NAT-03", "/static/img/img_04_527109eb8239.jpg", "Atu Lintang", "Natural", "1600m", "89.0", "Ripe Berry, Winey, Plum", "Kopi proses natural yang harum buah matang, favorit penggemar pour-over filter.", "Limited", "Lot #04 Reserve"),
    ("Kopi Gayo Honey 250 g", "Biji", "Proses honey mempertahankan lendir manis untuk keasaman buah tropis yang lembut.", 88000, 12, "GYO-HNY-04", "/static/img/img_05_8e05b8f2be57.jpg", "Jagong Jeget", "Yellow Honey", "1550m", "88.0", "Honey, Peach, Floral", "Rasa manis alami bagai madu hutan dengan aroma bunga kopi mekar.", "Spesial", "Lot #09 Sweet"),
    ("Kopi Gayo Dark Roast 250 g", "Biji", "Sangrai gelap mantap tanpa rasa gosong berlebihan, pas untuk kopi susu.", 72000, 25, "GYO-DRK-05", "/static/img/img_06_95e307b9279a.jpg", "Aceh Tengah", "Washed", "1300m", "85.5", "Dark Cocoa, Roasted Nut, Smoky", "Pilihan tepat bagi yang menyukai kopi pahit tebal beraroma cokelat pekat.", "", "Lot #15 Classic"),
    ("Espresso Gayo", "Minuman", "Ekstraksi tunggal 30ml bertekanan tinggi dengan krema tebal emas gelap.", 18000, 80, "MNM-ESP-01", "/static/img/img_07_b960b5ee260f.jpg", "Gayo Blend", "House Blend", "-", "-", "Bold, Syrupy, Dark Cocoa", "Single shot espresso murni dari biji arabika sangrai medium-dark.", "", ""),
    ("Americano Gayo", "Minuman", "Espresso intens yang diencerkan dengan air panas bersuhu presisi.", 20000, 80, "MNM-AME-02", "/static/img/img_08_79545e9cef75.jpg", "Gayo Blend", "Washed", "-", "-", "Clean, Crisp, Citrus", "Kopi hitam ringan tanpa ampas, bisa disajikan panas maupun dingin.", "", ""),
    ("Kopi Susu Gayo", "Minuman", "Perpaduan harmonis espresso gayo, susu pasteurisasi murni, dan gula aren organik.", 22000, 60, "MNM-KSG-03", "/static/img/img_09_1bbceab7b8c1.jpg", "Gayo Blend", "House Blend", "-", "-", "Creamy, Sweet Aren, Nutty", "Menu favorit harian para pelanggan setia kami, creamy dan menyegarkan.", "Favorit", ""),
    ("Latte Gayo", "Minuman", "Susu steam sutra lembut dipadukan dengan tembakan espresso gayo aromatik.", 28000, 50, "MNM-LAT-04", "/static/img/img_10_1b482b2b5b1b.jpg", "Gayo Blend", "Washed", "-", "-", "Velvety, Vanilla, Toffee", "Latte hangat berbusa tipis yang nyaman di lidah kapan saja.", "", ""),
    ("Cappuccino Gayo", "Minuman", "Keseimbangan sempurna 1/3 espresso, 1/3 steamed milk, dan 1/3 busa susu tebal.", 28000, 50, "MNM-CAP-05", "/static/img/img_11_3e69474937dc.jpg", "Gayo Blend", "Washed", "-", "-", "Frothy, Rich Cocoa, Cinnamon", "Cappuccino klasik dengan taburan bubuk cokelat premium di atasnya.", "", ""),
    ("V60 Single Origin", "Minuman", "Seduhan manual pour-over dengan rasio 1:15 mengungkap spektrum rasa biji kopi.", 30000, 40, "MNM-V60-06", "/static/img/img_12_19f3d641f68c.jpg", "Gayo Single Origin", "Washed/Natural", "-", "-", "Complex, Fruity, Tea-like", "Diseduh tangan oleh barista dengan pilihan biji harian segar.", "Artisan", ""),
    ("Es Kopi Gula Aren", "Minuman", "Kopi dingin dengan es batu kristal, susu gurih dan lelehan gula aren Takengon.", 24000, 70, "MNM-ARE-07", "/static/img/img_13_87ad24c27505.jpg", "Gayo Blend", "Blend", "-", "-", "Cold, Sweet, Molasses", "Penyegar siang hari dengan rasa manis aren yang khas dan legit.", "", ""),
    ("Teh Tarik Aceh", "Minuman", "Teh hitam pilihan ditarik berulang kali hingga menghasilkan buih lembut.", 18000, 40, "MNM-TRK-08", "/static/img/img_14_acc11b83cfac.jpg", "Tanah Rencong", "Tea Blend", "-", "-", "Spiced Tea, Creamy, Smooth", "Minuman legendaris khas Aceh pengiring santai sore hari.", "", ""),
    ("Pisang Goreng Keju", "Makanan", "Pisang raja kepok manis digoreng krispi dengan parutan keju cheddar tebal.", 15000, 25, "MKN-PSG-01", "/static/img/img_15_2bfac3352559.jpg", "Lokal", "-", "-", "-", "Crispy, Salty Cheese, Sweet Banana", "Camilan gurih manis yang paling pas dipadukan dengan segelas kopi hitam.", "", ""),
    ("Kue Timphan", "Makanan", "Kue tradisional khas Aceh dari adonan labu kukus dibungkus daun pisang muda.", 12000, 4, "MKN-TMP-02", "/static/img/img_16_9eeb841fd550.jpg", "Khas Aceh", "-", "-", "-", "Pandan, Coconut Srikaya, Chewy", "Kue langka bertekstur kenyal lembut dengan isian srikaya kelapa harum.", "Khas Tradisional", ""),
    ("Roti Bakar Cokelat", "Makanan", "Roti gandum tebal panggang renyah berlumur selai cokelat Belgia leleh.", 17000, 30, "MKN-ROB-03", "/static/img/img_17_f71749064d97.jpg", "Bakery", "-", "-", "-", "Warm, Chocolatey, Crunchy Crust", "Pilihan sarapan dan santap sore hangat pengganjal lapar.", "", ""),
    ("Mie Aceh Goreng", "Makanan", "Mie kuning basah tebal dimasak dengan 16 jenis rempah kari Aceh dan telur.", 32000, 20, "MKN-MIE-04", "/static/img/img_18_ec7fe74d9e8e.jpg", "Aceh Heritage", "-", "-", "-", "Spicy Curry, Savory, Aromatic", "Hidangan utama legendaris sarat bumbu rempah aromatik.", "Best Seller Food", ""),
    ("Dripper V60 Keramik", "Alat", "Dripper keramik ukuran 02 dengan alur spiral untuk kontrol laju aliran air optimal.", 120000, 3, "ALT-V60-01", "/static/img/img_19_b13c0bcfb347.jpg", "Artisan Ceramics", "Keramik", "-", "-", "Tahan Panas, Presisi Aliran", "Alat seduh manual profesional bagi barista rumahan.", "Aksesoris", ""),
    ("Tumbler Kedai Gayo 350 ml", "Alat", "Tumbler baja tahan karat berdinding ganda penahan panas hingga 8 jam.", 95000, 2, "ALT-TMB-02", "/static/img/img_20_9c746e172a88.jpg", "Merchandise", "Stainless 304", "-", "-", "Double Vacuum, Matte Finish", "Bawa kopi favoritmu ke mana saja dengan gaya atelier minimalis.", "Merchandise", ""),
    ("Filter Kertas V60 (40 lembar)", "Alat", "Kertas saring warna putih ukuran 02 bebas serat kimia untuk hasil seduhan bersih.", 25000, 30, "ALT-FLT-03", "/static/img/img_21_d229c63f2609.jpg", "Paper Craft", "Bleached Pulp", "-", "-", "Tebal Seimbang, Ekstraksi Bersih", "Kertas filter murni tidak meninggalkan bau kertas pada seduhan kopi.", "", "")
]

DEFAULT_SITE_CONTENT = [
    ("hero_title", "Cita Rasa Tanah Gayo, Disajikan Bersama Kecerdasan Masa Kini", "Cita Rasa Tanah Gayo, Disajikan Bersama Kecerdasan Masa Kini"),
    ("hero_subtitle", "Koleksi kopi arabika pilihan dari dataran tinggi Aceh Tengah, dipanggang secara presisi dan dipesan langsung melalui percakapan alami bersama agen AI asisten kami.", "Koleksi kopi arabika pilihan dari dataran tinggi Aceh Tengah, dipanggang secara presisi dan dipesan langsung melalui percakapan alami bersama agen AI asisten kami."),
    ("hero_badge", "ATELIER KOPI GAYO &bull; SINGLE ORIGIN RESERVE", "ATELIER KOPI GAYO &bull; SINGLE ORIGIN RESERVE"),
    ("heritage_title", "Warisan Tanah Vulkanik Dataran Tinggi Takengon", "Warisan Tanah Vulkanik Dataran Tinggi Takengon"),
    ("heritage_body", "Tumbuh di ketinggian 1.400 hingga 1.700 mdpl di bawah naungan pohon pelindung alami pegunungan Leuser, biji kopi kami dipanen dengan pemetikan merah selektif oleh petani mitra generasi ketiga. Menghadirkan profil rasa kompleks yang menjadi kebanggaan Nusantara.", "Tumbuh di ketinggian 1.400 hingga 1.700 mdpl di bawah naungan pohon pelindung alami pegunungan Leuser, biji kopi kami dipanen dengan pemetikan merah selektif oleh petani mitra generasi ketiga. Menghadirkan profil rasa kompleks yang menjadi kebanggaan Nusantara."),
    ("workflow_step1_title", "Eksplorasi Katalog Nyata", "Eksplorasi Katalog Nyata"),
    ("workflow_step1_desc", "Jelajahi varietas kopi sangrai, menu minuman segar, dan perlengkapan seduh dengan inventaris stok yang terhubung langsung ke database.", "Jelajahi varietas kopi sangrai, menu minuman segar, dan perlengkapan seduh dengan inventaris stok yang terhubung langsung ke database."),
    ("workflow_step2_title", "Pesan via Chat Asisten AI", "Pesan via Chat Asisten AI"),
    ("workflow_step2_desc", "Ketik pesanan Anda secara wajar. Agen AI kami akan memeriksa stok secara langsung melalui pemanggilan tool database otomatis.", "Ketik pesanan Anda secara wajar. Agen AI kami akan memeriksa stok secara langsung melalui pemanggilan tool database otomatis."),
    ("workflow_step3_title", "Konfirmasi Aman Dua Langkah", "Konfirmasi Aman Dua Langkah"),
    ("workflow_step3_desc", "AI hanya menyiapkan tiket draf. Pesanan hanya akan resmi dicatat ke database setelah Anda menekan tombol konfirmasi Ya.", "AI hanya menyiapkan tiket draf. Pesanan hanya akan resmi dicatat ke database setelah Anda menekan tombol konfirmasi Ya.")
]

DEFAULT_FAQS = [
    (1, "Bagaimana cara kerja pemesanan kopi lewat Agen Chat AI?", "Anda cukup membuka halaman Chat Pemesanan AI dan mengetik apa yang Anda butuhkan (misal: 'Pesan 2 Kopi Gayo Arabika atas nama Budi'). Agen AI akan memeriksa stok di database, menghitung total harga resmi, dan menampilkan kartu konfirmasi. Setelah Anda menekan 'Ya, Konfirmasi', pesanan resmi tercatat."),
    (2, "Apakah harga kopi dijamin akurat dan tidak dapat dimanipulasi?", "Ya. Sistem menggunakan Server-Side Price Guard. Agen AI sama sekali tidak menentukan harga; harga dan total belanja dihitung secara mutlak dari database SQLite di server kami."),
    (3, "Berapa lama estimasi pengiriman atau penyajian?", "Untuk minuman segar di kedai, pesanan disiapkan dalam 5-10 menit. Untuk produk kemasan biji kopi atau alat seduh, pesanan dikirimkan dalam 1-2 hari kerja ke seluruh Indonesia."),
    (4, "Apakah saya bisa membatalkan pesanan yang belum disetujui?", "Tentu. Selama kartu konfirmasi masih berstatus draf, Anda dapat menekan tombol 'Batal / Ubah' atau mengetikkan pembatalan ke agen AI tanpa mengubah stok database."),
    (5, "Bagaimana bila stok produk yang saya inginkan sedang menipis?", "Halaman katalog dan inventaris chat memperbarui informasi stok secara berkala (polling otomatis). Jika stok habis, sistem akan menolak pesanan secara sopan sebelum konfirmasi.")
]

DEFAULT_SETTINGS = [
    ("shop_name", "Kedai Kopi Gayo"),
    ("address", "Jl. Sengeda No. 42, Takengon, Aceh Tengah"),
    ("opening_hours", "08.00 - 22.00 WIB"),
    ("contact_phone", "+62 812-3456-7890"),
    ("prompt_guard_active", "1")
]

def now_str() -> str:
    return datetime.now(ZoneInfo(config.TIMEZONE)).strftime("%Y-%m-%d %H:%M:%S")

def today_str() -> str:
    return datetime.now(ZoneInfo(config.TIMEZONE)).strftime("%Y-%m-%d")

def connect(path: str | None = None) -> sqlite3.Connection:
    conn = sqlite3.connect(path or config.DB_PATH, timeout=10, isolation_level=None)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA journal_mode = WAL")
    return conn

@contextmanager
def get_conn(path: str | None = None):
    conn = connect(path)
    try:
        yield conn
    finally:
        conn.close()

@contextmanager
def transaction(conn: sqlite3.Connection):
    """Transaksi eksklusif: stok dan pesanan berubah bersama atau tidak sama sekali."""
    conn.execute("BEGIN IMMEDIATE")
    try:
        yield conn
        conn.execute("COMMIT")
    except Exception:
        conn.execute("ROLLBACK")
        raise

def migrate_db(conn: sqlite3.Connection) -> None:
    """Migrasi skema database aman jika tabel lama sudah ada."""
    cur = conn.cursor()
    columns_info = cur.execute("PRAGMA table_info(products)").fetchall()
    col_names = [c["name"] for c in columns_info]
    
    new_cols = [
        ("sku", "TEXT DEFAULT ''"),
        ("image_url", "TEXT DEFAULT ''"),
        ("origin", "TEXT DEFAULT 'Tanah Gayo, Aceh Tengah'"),
        ("process", "TEXT DEFAULT 'Washed'"),
        ("elevation_masl", "TEXT DEFAULT '1400-1600'"),
        ("cupping_score", "TEXT DEFAULT '86.5'"),
        ("tasting_notes", "TEXT DEFAULT ''"),
        ("ai_context", "TEXT DEFAULT ''"),
        ("badge", "TEXT DEFAULT ''"),
        ("lot_label", "TEXT DEFAULT ''"),
    ]
    for col, col_type in new_cols:
        if col not in col_names:
            try:
                cur.execute(f"ALTER TABLE products ADD COLUMN {col} {col_type}")
            except sqlite3.OperationalError:
                pass

    conn.executescript("""
    CREATE TABLE IF NOT EXISTS site_content (
      id INTEGER PRIMARY KEY AUTOINCREMENT,
      key TEXT NOT NULL UNIQUE,
      value_draft TEXT NOT NULL,
      value_published TEXT NOT NULL,
      updated_at TEXT NOT NULL
    );
    CREATE TABLE IF NOT EXISTS faq_items (
      id INTEGER PRIMARY KEY AUTOINCREMENT,
      position INTEGER NOT NULL DEFAULT 0,
      question TEXT NOT NULL,
      answer TEXT NOT NULL,
      is_active INTEGER NOT NULL DEFAULT 1
    );
    CREATE TABLE IF NOT EXISTS settings (
      key TEXT PRIMARY KEY,
      value TEXT NOT NULL
    );
    """)

def init_db(path: str | None = None, seed: bool = True) -> None:
    import os
    p = path or config.DB_PATH
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with get_conn(p) as conn:
        conn.executescript(SCHEMA)
        migrate_db(conn)
        
        count = conn.execute("SELECT COUNT(*) FROM products").fetchone()[0]
        if seed and count < 15:
            ts = now_str()
            for prod in SEED_PRODUCTS:
                conn.execute(
                    """INSERT OR REPLACE INTO products 
                    (name, category, description, price, stock, is_active, sku, image_url, origin, process, elevation_masl, cupping_score, tasting_notes, ai_context, badge, lot_label, updated_at) 
                    VALUES (?,?,?,?,?,1,?,?,?,?,?,?,?,?,?,?,?)""",
                    (prod[0], prod[1], prod[2], prod[3], prod[4], prod[5], prod[6], prod[7], prod[8], prod[9], prod[10], prod[11], prod[12], prod[13], prod[14], ts)
                )

        for key, draft, pub in DEFAULT_SITE_CONTENT:
            conn.execute(
                "INSERT OR IGNORE INTO site_content (key, value_draft, value_published, updated_at) VALUES (?,?,?,?)",
                (key, draft, pub, now_str())
            )

        if conn.execute("SELECT COUNT(*) FROM faq_items").fetchone()[0] == 0:
            for pos, q, a in DEFAULT_FAQS:
                conn.execute(
                    "INSERT INTO faq_items (position, question, answer, is_active) VALUES (?,?,?,1)",
                    (pos, q, a)
                )

        for k, v in DEFAULT_SETTINGS:
            conn.execute("INSERT OR IGNORE INTO settings (key, value) VALUES (?,?)", (k, v))

def reset_db(path: str | None = None) -> None:
    """Hapus data lalu seed ulang. Dipakai oleh tes."""
    import os
    p = path or config.DB_PATH
    for suffix in ("", "-wal", "-shm"):
        try:
            os.remove(p + suffix)
        except FileNotFoundError:
            pass
    init_db(p, seed=True)


# ═══════════════════════════════════════════════════════
#  CUSTOMER SESSION REPOSITORY
# ═══════════════════════════════════════════════════════

def session_create(path=None) -> str:
    """Buat customer session baru, return session_id."""
    import secrets
    sid = secrets.token_hex(24)
    ts = now_str()
    # expires 30 hari
    from datetime import timedelta
    exp = (datetime.now(ZoneInfo(config.TIMEZONE)) + timedelta(days=30)).strftime("%Y-%m-%d %H:%M:%S")
    with get_conn(path) as c:
        c.execute(
            "INSERT INTO customer_sessions (id, created_at, last_seen, expires_at, is_active) VALUES (?,?,?,?,1)",
            (sid, ts, ts, exp)
        )
    return sid


def session_validate(sid: str, path=None) -> bool:
    """Return True jika session valid dan belum expired."""
    if not sid or len(sid) > 64:
        return False
    with get_conn(path) as c:
        row = c.execute(
            "SELECT id FROM customer_sessions WHERE id=? AND is_active=1 AND expires_at > ?",
            (sid, now_str())
        ).fetchone()
    return row is not None


def session_touch(sid: str, path=None) -> None:
    """Perbarui last_seen."""
    with get_conn(path) as c:
        c.execute("UPDATE customer_sessions SET last_seen=? WHERE id=?", (now_str(), sid))


# ═══════════════════════════════════════════════════════
#  CHAT SESSION REPOSITORY
# ═══════════════════════════════════════════════════════

def chat_session_get_or_create(customer_sid: str, path=None) -> str:
    """Return chat_session_id untuk customer. Buat baru jika belum ada."""
    with get_conn(path) as c:
        row = c.execute(
            "SELECT id FROM chat_sessions WHERE customer_session_id=?", (customer_sid,)
        ).fetchone()
        if row:
            return row["id"]
        import secrets
        cid = "chat_" + secrets.token_hex(16)
        ts = now_str()
        c.execute(
            "INSERT INTO chat_sessions (id, customer_session_id, msg_count, orders_made, created_at, updated_at) VALUES (?,?,0,0,?,?)",
            (cid, customer_sid, ts, ts)
        )
        return cid


def chat_messages_load(chat_sid: str, limit: int = 20, path=None) -> list:
    """Load history percakapan dari DB, kembalikan list dict untuk agent.
    Dibatasi `limit` pesan terbaru supaya payload ke Gemini tidak membengkak."""
    with get_conn(path) as c:
        rows = c.execute(
            """SELECT role, content, tool_name FROM (
               SELECT id, role, content, tool_name
               FROM chat_messages WHERE chat_session_id=?
               ORDER BY id DESC LIMIT ?
            ) ORDER BY id ASC""",
            (chat_sid, limit)
        ).fetchall()
    history = []
    for r in rows:
        if r["role"] == "tool":
            import json as _json
            try:
                response = _json.loads(r["content"])
            except Exception:
                response = {"raw": r["content"]}
            history.append({"role": "tool", "name": r["tool_name"] or "", "response": response})
        else:
            history.append({"role": r["role"], "text": r["content"]})
    return history


def chat_messages_append(chat_sid: str, role: str, content, tool_name: str = None, path=None) -> None:
    """Simpan satu pesan ke DB."""
    import json as _json
    if isinstance(content, (dict, list)):
        text = _json.dumps(content, ensure_ascii=False)
    else:
        text = str(content)
    with get_conn(path) as c:
        c.execute(
            "INSERT INTO chat_messages (chat_session_id, role, content, tool_name, created_at) VALUES (?,?,?,?,?)",
            (chat_sid, role, text[:4000], tool_name, now_str())
        )
        c.execute(
            "UPDATE chat_sessions SET msg_count=msg_count+1, updated_at=? WHERE id=?",
            (now_str(), chat_sid)
        )


def chat_session_meta(chat_sid: str, path=None) -> dict:
    """Ambil msg_count dan orders_made dari DB."""
    with get_conn(path) as c:
        row = c.execute(
            "SELECT msg_count, orders_made FROM chat_sessions WHERE id=?", (chat_sid,)
        ).fetchone()
    return dict(row) if row else {"msg_count": 0, "orders_made": 0}


def chat_session_inc_orders(chat_sid: str, path=None) -> None:
    with get_conn(path) as c:
        c.execute("UPDATE chat_sessions SET orders_made=orders_made+1, updated_at=? WHERE id=?",
                  (now_str(), chat_sid))


def chat_session_reset(customer_sid: str, path=None) -> None:
    """Hapus history, draft, dan reset counter untuk customer ini."""
    with get_conn(path) as c:
        row = c.execute(
            "SELECT id FROM chat_sessions WHERE customer_session_id=?", (customer_sid,)
        ).fetchone()
        if not row:
            return
        cid = row["id"]
        c.execute("DELETE FROM chat_messages WHERE chat_session_id=?", (cid,))
        c.execute("DELETE FROM ai_order_drafts WHERE chat_session_id=?", (cid,))
        c.execute(
            "UPDATE chat_sessions SET msg_count=0, orders_made=0, updated_at=? WHERE id=?",
            (now_str(), cid)
        )


# ═══════════════════════════════════════════════════════
#  AI ORDER DRAFT REPOSITORY
# ═══════════════════════════════════════════════════════

def draft_save(chat_sid: str, draft: dict, path=None) -> None:
    import json as _json
    with get_conn(path) as c:
        c.execute(
            """INSERT INTO ai_order_drafts (chat_session_id, customer_name, items_json, total, created_at, updated_at)
               VALUES (?,?,?,?,?,?)
               ON CONFLICT(chat_session_id) DO UPDATE SET
               customer_name=excluded.customer_name,
               items_json=excluded.items_json,
               total=excluded.total,
               updated_at=excluded.updated_at""",
            (chat_sid, draft["customer_name"],
             _json.dumps(draft["items"], ensure_ascii=False),
             draft["total"], now_str(), now_str())
        )


def draft_load(chat_sid: str, path=None) -> dict | None:
    import json as _json
    with get_conn(path) as c:
        row = c.execute(
            "SELECT customer_name, items_json, total FROM ai_order_drafts WHERE chat_session_id=?",
            (chat_sid,)
        ).fetchone()
    if not row:
        return None
    return {
        "customer_name": row["customer_name"],
        "items": _json.loads(row["items_json"]),
        "total": row["total"]
    }


def draft_clear(chat_sid: str, path=None) -> None:
    with get_conn(path) as c:
        c.execute("DELETE FROM ai_order_drafts WHERE chat_session_id=?", (chat_sid,))


# ═══════════════════════════════════════════════════════
#  CART REPOSITORY
# ═══════════════════════════════════════════════════════

def cart_get_or_create(customer_sid: str, path=None) -> int:
    """Return cart_id untuk customer. Buat baru jika belum ada."""
    with get_conn(path) as c:
        row = c.execute("SELECT id FROM carts WHERE customer_session_id=?", (customer_sid,)).fetchone()
        if row:
            return row["id"]
        cur = c.execute(
            "INSERT INTO carts (customer_session_id, updated_at) VALUES (?,?)",
            (customer_sid, now_str())
        )
        return cur.lastrowid


def cart_add(customer_sid: str, product_id: int, qty: int, path=None) -> dict:
    """Tambah atau update item di cart. Harga dari DB."""
    with get_conn(path) as c:
        prod = c.execute(
            "SELECT id, name, price, stock, is_active FROM products WHERE id=? AND is_active=1",
            (product_id,)
        ).fetchone()
        if not prod:
            return {"error": "Produk tidak ditemukan"}
        if qty < 1 or qty > config.MAX_QTY_PER_ITEM:
            return {"error": f"Jumlah harus 1-{config.MAX_QTY_PER_ITEM}"}

        cart_id = cart_get_or_create(customer_sid, path)
        c.execute(
            """INSERT INTO cart_items (cart_id, product_id, qty) VALUES (?,?,?)
               ON CONFLICT(cart_id, product_id) DO UPDATE SET qty=excluded.qty""",
            (cart_id, product_id, qty)
        )
        c.execute("UPDATE carts SET updated_at=? WHERE id=?", (now_str(), cart_id))
    return {"ok": True, "product_name": prod["name"], "qty": qty}


def cart_remove(customer_sid: str, product_id: int, path=None) -> dict:
    with get_conn(path) as c:
        cart_id = cart_get_or_create(customer_sid, path)
        c.execute("DELETE FROM cart_items WHERE cart_id=? AND product_id=?", (cart_id, product_id))
        c.execute("UPDATE carts SET updated_at=? WHERE id=?", (now_str(), cart_id))
    return {"ok": True}


def cart_load(customer_sid: str, path=None) -> dict:
    """Kembalikan isi cart lengkap dengan harga dari DB."""
    with get_conn(path) as c:
        row = c.execute("SELECT id FROM carts WHERE customer_session_id=?", (customer_sid,)).fetchone()
        if not row:
            return {"items": [], "total": 0, "count": 0}
        cart_id = row["id"]
        rows = c.execute(
            """SELECT ci.product_id, ci.qty, p.name, p.price, p.stock, p.image_url
               FROM cart_items ci
               JOIN products p ON p.id = ci.product_id
               WHERE ci.cart_id=? AND p.is_active=1
               ORDER BY ci.id ASC""",
            (cart_id,)
        ).fetchall()
    items = []
    total = 0
    for r in rows:
        sub = r["price"] * r["qty"]
        total += sub
        items.append({
            "product_id": r["product_id"],
            "name": r["name"],
            "price": r["price"],
            "qty": r["qty"],
            "subtotal": sub,
            "image_url": r["image_url"],
            "stock": r["stock"]
        })
    return {"items": items, "total": total, "count": sum(i["qty"] for i in items)}


def cart_clear(customer_sid: str, path=None) -> None:
    with get_conn(path) as c:
        row = c.execute("SELECT id FROM carts WHERE customer_session_id=?", (customer_sid,)).fetchone()
        if row:
            c.execute("DELETE FROM cart_items WHERE cart_id=?", (row["id"],))
            c.execute("UPDATE carts SET updated_at=? WHERE id=?", (now_str(), row["id"]))
