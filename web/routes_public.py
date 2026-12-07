import sqlite3
from fastapi import APIRouter, Request, Query
from fastapi.responses import HTMLResponse
from core import db
from web.templates_config import templates

router = APIRouter()

@router.get("/", response_class=HTMLResponse)
async def home(request: Request):
    with db.get_conn() as conn:
        # Ambil site content
        content_rows = conn.execute("SELECT key, value_published FROM site_content").fetchall()
        content = {r["key"]: r["value_published"] for r in content_rows}
        
        # Ambil faq — pastikan tabel ada
        try:
            faqs = conn.execute("SELECT * FROM faq_items WHERE is_active = 1 ORDER BY position ASC").fetchall()
        except sqlite3.OperationalError:
            faqs = []
        
        # 4 produk unggulan & semua produk aktif untuk dropdown pesan langsung
        featured = conn.execute("SELECT * FROM products WHERE is_active = 1 LIMIT 4").fetchall()
        all_products = conn.execute("SELECT id, name, category, price, stock FROM products WHERE is_active = 1 ORDER BY id ASC").fetchall()
        
        # Statistik hari ini (pesanan nyata)
        today = db.today_str()
        order_stats = conn.execute("SELECT COUNT(*) as cnt, COALESCE(SUM(total), 0) as omzet FROM orders WHERE date(created_at) = ?", (today,)).fetchone()
        
        # Total stok terdaftar
        total_products = len(all_products)

    # Default FAQ kalau tabel belum ada
    if not faqs:
        faqs = [
            {"question": "Apa itu Kedai Kopi Gayo?", "answer": "Kedai kopi dengan sistem pemesanan AI yang terhubung langsung ke inventaris real-time. Semua produk dari Aceh Tengah."},
            {"question": "Bagaimana cara pesan via AI?", "answer": "Buka halaman Chat AI, ketik pesanan atau tanya menu. Agen AI kami cek stok dan harga dari database, tampilkan konfirmasi, dan simpan ke sistem setelah Anda setuju."},
            {"question": "Apakah harga aman dari manipulasi?", "answer": "Ya. Harga dan stok di-lock di backend. Chat tidak bisa ubah harga — semua kalkulasi dilakukan di server dengan validasi berlapis."},
            {"question": "Berapa lama pesanan diproses?", "answer": "Pesanan langsung muncul di dashboard admin. Status berubah dari Baru → Diproses → Selesai dalam 1–2 jam kerja."},
            {"question": "Siapa yang buat sistem ini?", "answer": "Kelompok 2 — Tugas Besar AI S1 Ilmu Komputer UBBG 2026. Okta, Aidila, Safriana, Ramadhan, Diola, Embun."},
        ]

    return templates.TemplateResponse(request, "pages/home.html", {
        "content": content,
        "faqs": faqs,
        "featured": featured,
        "all_products": all_products,
        "order_count_today": order_stats["cnt"] if order_stats else 0,
        "omzet_today": order_stats["omzet"] if order_stats else 0,
        "total_products": total_products
    })

def _build_katalog_looks(products: list[dict]) -> list[dict]:
    """Susun 6 koleksi lookbook selaras dengan daftar & kategori di Admin Produk."""
    if not products:
        return [
            {"name": "Semua Menu", "category": "Semua", "image_url": "/static/img/hero-coffee.webp", "product_ids": []}
            for _ in range(6)
        ]

    def _hero(group: list[dict], fallback_idx: int = 0) -> str:
        for p in group:
            if p.get("image_url"):
                return p["image_url"]
        return products[fallback_idx % len(products)].get("image_url") or "/static/img/hero-coffee.webp"

    by_cat = {
        cat: [p for p in products if p.get("category") == cat]
        for cat in ("Alat", "Biji", "Makanan", "Minuman")
    }
    terbaru = sorted(products, key=lambda p: p["id"], reverse=True)[:8]

    specs = [
        ("Semua Menu", "Semua", products),
        ("Alat Seduh", "Alat", by_cat["Alat"]),
        ("Biji Kopi", "Biji", by_cat["Biji"]),
        ("Kudapan Aceh", "Makanan", by_cat["Makanan"]),
        ("Minuman Kedai", "Minuman", by_cat["Minuman"]),
        ("Terbaru & Pilihan", "Terbaru", terbaru),
    ]

    looks = []
    for idx, (title, cat_key, group) in enumerate(specs):
        items = group if group else [products[idx % len(products)]]
        looks.append({
            "name": title,
            "category": cat_key,
            "image_url": _hero(items, idx),
            "product_ids": [p["id"] for p in items],
        })
    return looks


@router.get("/katalog", response_class=HTMLResponse)
async def catalog(request: Request, q: str = Query("")):
    with db.get_conn() as conn:
        # Urutan disamakan persis dengan /admin/produk: ORDER BY category, id ASC
        rows = conn.execute("SELECT * FROM products WHERE is_active = 1 ORDER BY category, id ASC").fetchall()

    products = []
    for r in rows:
        d = dict(r)
        d["sku"] = d.get("sku") or f"GYO-{d['id']}"
        d["image_url"] = d.get("image_url") or "/static/img/hero-coffee.webp"
        d["origin"] = d.get("origin") or "Tanah Gayo, Aceh Tengah"
        d["process"] = d.get("process") or "—"
        d["tasting_notes"] = d.get("tasting_notes") or ""
        d["badge"] = d.get("badge") or ""
        d["description"] = d.get("description") or ""
        products.append(d)

    looks = _build_katalog_looks(products)
    resp = templates.TemplateResponse(request, "pages/katalog_tarrow.html", {
        "products": products,
        "looks": looks,
        "initial_q": q,
    })
    resp.headers["Cache-Control"] = "no-store, no-cache, must-revalidate"
    return resp

@router.get("/chat", response_class=HTMLResponse)
async def chat_page(request: Request, prefill: str = Query("")):
    with db.get_conn() as conn:
        # Produk contoh untuk panel inspeksi / inventaris cepat
        sample_products = conn.execute("SELECT * FROM products WHERE is_active = 1 ORDER BY stock ASC LIMIT 5").fetchall()
    return templates.TemplateResponse(request, "pages/chat.html", {
        "prefill": prefill,
        "sample_products": sample_products
    })
