import csv
import io
from fastapi import APIRouter, Request, Form, Depends, HTTPException, Query
from fastapi.responses import HTMLResponse, RedirectResponse, Response, JSONResponse
from pydantic import BaseModel, Field
from core import db, reports, cms, config, tools
from web import deps
from web.templates_config import templates

# Thumbnail generation imports
from PIL import Image
from pathlib import Path
import hashlib
from fastapi.responses import FileResponse

router = APIRouter()

# Thumbnail generation constants
THUMBNAIL_SIZE = (80, 80)
THUMBNAIL_CACHE_DIR = Path("web/static/cache/thumbnails")
THUMBNAIL_CACHE_DIR.mkdir(parents=True, exist_ok=True)


# Models untuk API CMS
class ProductUpdate(BaseModel):
    id: int
    price: int | None = None
    stock: int | None = None
    name: str | None = None
    description: str | None = None
    category: str | None = None
    tasting_notes: str | None = None
    ai_context: str | None = None

class BatchProductUpdate(BaseModel):
    updates: list[ProductUpdate]


# GET /api/thumbnail/<product_id> - Generate optimized thumbnails for admin
@router.get("/api/thumbnail/{product_id}")
async def get_product_thumbnail(product_id: int):
    """
    Generate and cache 80x80px thumbnail for product image.
    Used by admin dashboard to reduce bandwidth and improve scroll performance.
    """
    # 1. Get product image_url from DB
    with db.get_conn() as conn:
        row = conn.execute("SELECT image_url FROM products WHERE id=?", (product_id,)).fetchone()
    
        if not row or not row[0]:
            raise HTTPException(status_code=404, detail="Product or image not found")
        
        image_url = row[0]  # e.g., "/static/img/img_02_xxx.jpg"
    
    # 2. Check cache first
    cache_key = hashlib.md5(f"{product_id}_{image_url}".encode()).hexdigest()
    cache_path = THUMBNAIL_CACHE_DIR / f"{cache_key}.jpg"
    
    if cache_path.exists():
        return FileResponse(cache_path, media_type="image/jpeg")
    
    # 3. Generate thumbnail from source image
    source_path = Path("web") / image_url.lstrip("/")  # "web/static/img/img_02_xxx.jpg"
    
    if not source_path.exists():
        raise HTTPException(status_code=404, detail=f"Source image not found: {source_path}")
    
    try:
        img = Image.open(source_path)
        img.thumbnail(THUMBNAIL_SIZE, Image.Resampling.LANCZOS)
        
        # 4. Save to cache with optimization
        img.save(cache_path, "JPEG", quality=75, optimize=True)
        
        return FileResponse(cache_path, media_type="image/jpeg")
    
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to generate thumbnail: {str(e)}")


# GET /admin/login
@router.get("/login", response_class=HTMLResponse)
async def login_page(request: Request, error: str = ""):
    locked, remaining = deps.is_locked()
    csrf = deps.get_csrf_token(request)
    resp = templates.TemplateResponse(request, "pages/admin_login.html", {
        "error": error,
        "locked": locked,
        "remaining": remaining,
        "csrf_token": csrf
    })
    resp.set_cookie(deps.CSRF_COOKIE, csrf, httponly=True, samesite="lax")
    return resp

# POST /admin/login
@router.post("/login")
async def login_submit(request: Request, password: str = Form(...), csrf_token: str = Form(...)):
    cookie_csrf = request.cookies.get(deps.CSRF_COOKIE)
    if not cookie_csrf or cookie_csrf != csrf_token:
        raise HTTPException(status_code=403, detail="Invalid CSRF token")
        
    locked, remaining = deps.is_locked()
    if locked:
        return RedirectResponse(f"/admin/login?error=Terkunci.+Tunggu+{remaining}+detik", status_code=303)
        
    if deps.verify_password(password):
        with db.get_conn() as conn:
            conn.execute("INSERT INTO login_attempts (ok, created_at) VALUES (1, ?)", (db.now_str(),))
            conn.execute("INSERT INTO admin_logs (action, detail, created_at) VALUES (?, ?, ?)", ("LOGIN", "Admin berhasil masuk", db.now_str()))
        token = deps.create_admin_token()
        resp = RedirectResponse("/admin", status_code=303)
        resp.set_cookie(deps.SESSION_COOKIE, token, httponly=True, samesite="lax", max_age=1800)
        return resp
    else:
        with db.get_conn() as conn:
            conn.execute("INSERT INTO login_attempts (ok, created_at) VALUES (0, ?)", (db.now_str(),))
        return RedirectResponse("/admin/login?error=Sandi+salah.+Percobaan+terbatas.", status_code=303)

# POST /admin/logout
@router.post("/logout")
async def logout(request: Request, csrf_token: str = Form(...)):
    cookie_csrf = request.cookies.get(deps.CSRF_COOKIE)
    if not cookie_csrf or cookie_csrf != csrf_token:
        raise HTTPException(status_code=403, detail="Invalid CSRF token")
    resp = RedirectResponse("/admin/login", status_code=303)
    resp.delete_cookie(deps.SESSION_COOKIE)
    return resp

# GET /admin (Ringkasan & Pesanan)
@router.get("", response_class=HTMLResponse)
async def admin_dashboard(request: Request, date: str = Query(None), authorized: bool = Depends(deps.require_admin)):
    target_date = date or db.today_str()
    csrf = deps.get_csrf_token(request)
    
    with db.get_conn() as conn:
        # Data ringkasan harian
        orders_today = conn.execute("SELECT * FROM orders WHERE date(created_at) = ? ORDER BY id DESC", (target_date,)).fetchall()
        total_omzet = sum(r["total"] for r in orders_today)
        total_orders = len(orders_today)
        
        # Produk terlaris hari ini
        top_items = conn.execute("""
            SELECT oi.product_name, SUM(oi.qty) as total_qty, SUM(oi.qty * oi.unit_price) as subtotal,
                   COALESCE(MAX(p.image_url), '/static/img/img_02_b2befc514992.jpg') as image_url
            FROM order_items oi
            JOIN orders o ON o.id = oi.order_id
            LEFT JOIN products p ON p.id = oi.product_id
            WHERE date(o.created_at) = ? AND o.status != 'batal'
            GROUP BY oi.product_name
            ORDER BY total_qty DESC LIMIT 5
        """, (target_date,)).fetchall()
        
        # Stok menipis
        low_stock = conn.execute("SELECT * FROM products WHERE is_active = 1 AND stock <= 5 ORDER BY stock ASC").fetchall()

    return templates.TemplateResponse(request, "pages/admin_dashboard.html", {
        "active_page": "dashboard",
        "orders": orders_today,
        "total_omzet": total_omzet,
        "total_orders": total_orders,
        "top_items": top_items,
        "low_stock": low_stock,
        "target_date": target_date,
        "today_now": db.now_str(),
        "csrf_token": csrf
    })

# GET /admin/produk (CMS Produk)
@router.get("/produk", response_class=HTMLResponse)
async def admin_products(request: Request, authorized: bool = Depends(deps.require_admin)):
    csrf = deps.get_csrf_token(request)
    with db.get_conn() as conn:
        rows = conn.execute("SELECT * FROM products ORDER BY category, id ASC").fetchall()
    # Convert ke dict dan pastikan semua field ada (safe untuk tojson di template)
    products = []
    for r in rows:
        d = dict(r)
        # Pastikan semua field yang dipakai template ada
        d.setdefault("sku", "")
        d.setdefault("image_url", "")
        d.setdefault("origin", "Tanah Gayo, Aceh Tengah")
        d.setdefault("process", "")
        d.setdefault("tasting_notes", "")
        d.setdefault("ai_context", "")
        d.setdefault("badge", "")
        d.setdefault("description", "")
        d.setdefault("is_active", 1)
        products.append(d)
    return templates.TemplateResponse(request, "pages/admin_products.html", {
        "active_page": "produk",
        "products": products,
        "today_now": db.now_str(),
        "csrf_token": csrf
    })

# GET /admin/landing (CMS Landing Page)
@router.get("/landing", response_class=HTMLResponse)
async def admin_landing(request: Request, authorized: bool = Depends(deps.require_admin)):
    csrf = deps.get_csrf_token(request)
    with db.get_conn() as conn:
        content_rows = conn.execute("SELECT key, value_draft, value_published FROM site_content").fetchall()
        content = {r["key"]: {"draft": r["value_draft"], "published": r["value_published"]} for r in content_rows}
        faqs = conn.execute("SELECT * FROM faq_items ORDER BY position ASC").fetchall()
    return templates.TemplateResponse(request, "pages/admin_landing.html", {
        "active_page": "landing",
        "content": content,
        "faqs": faqs,
        "today_now": db.now_str(),
        "csrf_token": csrf
    })

# GET /admin/log (Log Agen AI)
@router.get("/log", response_class=HTMLResponse)
async def admin_logs(request: Request, authorized: bool = Depends(deps.require_admin)):
    csrf = deps.get_csrf_token(request)
    with db.get_conn() as conn:
        tool_logs = conn.execute("SELECT * FROM tool_logs ORDER BY id DESC LIMIT 100").fetchall()
        admin_logs = conn.execute("SELECT * FROM admin_logs ORDER BY id DESC LIMIT 50").fetchall()
    return templates.TemplateResponse(request, "pages/admin_logs.html", {
        "active_page": "log",
        "tool_logs": tool_logs,
        "admin_logs": admin_logs,
        "today_now": db.now_str(),
        "csrf_token": csrf
    })

# GET /admin/pengaturan (Pengaturan Sistem)
@router.get("/pengaturan", response_class=HTMLResponse)
async def admin_settings(request: Request, authorized: bool = Depends(deps.require_admin)):
    csrf = deps.get_csrf_token(request)
    gemini_key_present = bool(config.get_secret("GEMINI_API_KEY", ""))
    return templates.TemplateResponse(request, "pages/admin_settings.html", {
        "active_page": "pengaturan",
        "gemini_key_present": gemini_key_present,
        "config_info": {
            "max_msg_len": config.MAX_MESSAGE_CHARS,
            "max_history": config.MAX_MESSAGES_PER_SESSION,
            "max_orders_per_session": config.MAX_ORDERS_PER_SESSION,
            "rate_limit_seconds": config.MIN_SECONDS_BETWEEN_MESSAGES,
            "timezone": config.TIMEZONE,
            "model_name": config.MODEL_NAME,
            "max_tool_rounds": config.MAX_TOOL_ROUNDS,
        },
        "today_now": db.now_str(),
        "csrf_token": csrf
    })

# Endpoint API Admin untuk CMS Produk
@router.post("/api/products/batch")
async def update_products_batch(req: BatchProductUpdate, request: Request, authorized: bool = Depends(deps.require_admin_api)):
    results = []
    with db.get_conn() as conn:
        for upd in req.updates:
            try:
                if upd.price is not None:
                    cms.update_price(upd.id, upd.price, conn)
                if upd.stock is not None:
                    cms.update_stock(upd.id, upd.stock, conn)
                if upd.ai_context is not None or upd.tasting_notes is not None:
                    conn.execute(
                        "UPDATE products SET ai_context = COALESCE(?, ai_context), tasting_notes = COALESCE(?, tasting_notes), updated_at = ? WHERE id = ?",
                        (upd.ai_context, upd.tasting_notes, db.now_str(), upd.id)
                    )
                results.append({"id": upd.id, "ok": True})
            except Exception as e:
                results.append({"id": upd.id, "ok": False, "error": str(e)})
        conn.execute("INSERT INTO admin_logs (action, detail, created_at) VALUES (?, ?, ?)", 
                     ("BATCH_UPDATE_PRODUCTS", f"Update {len(req.updates)} item produk", db.now_str()))
    # Auto-invalidate cache after batch update
    tools.invalidate_cache()

    return {"results": results}


class NewProductRequest(BaseModel):
    name: str = Field(..., min_length=2, max_length=120)
    category: str = Field(..., pattern="^(Biji|Minuman|Makanan|Alat)$")
    price: int = Field(..., ge=0, le=10_000_000)
    stock: int = Field(..., ge=0, le=100_000)
    description: str = Field("", max_length=500)
    sku: str = Field("", max_length=40)
    image_url: str = Field("", max_length=300)
    origin: str = Field("Tanah Gayo, Aceh Tengah", max_length=100)
    process: str = Field("Washed", max_length=60)
    tasting_notes: str = Field("", max_length=200)


@router.post("/api/products/add")
async def add_product(req: NewProductRequest, request: Request, authorized: bool = Depends(deps.require_admin)):
    """Tambah produk baru ke database."""
    try:
        with db.get_conn() as conn:
            cur = conn.execute(
                """INSERT INTO products
                   (name, category, price, stock, description, sku, image_url,
                    origin, process, tasting_notes, is_active, updated_at)
                   VALUES (?,?,?,?,?,?,?,?,?,?,1,?)""",
                (req.name, req.category, req.price, req.stock,
                 req.description, req.sku, req.image_url,
                 req.origin, req.process, req.tasting_notes,
                 db.now_str())
            )
            new_id = cur.lastrowid
            conn.execute("INSERT INTO admin_logs (action, detail, created_at) VALUES (?,?,?)",
                         ("ADD_PRODUCT", f"Produk baru: {req.name} (id={new_id})", db.now_str()))
        # Auto-invalidate cache after adding product
        tools.invalidate_cache()
        
        return JSONResponse({"ok": True, "id": new_id, "name": req.name})
    except Exception as e:
        print(f"[ERROR] add_product failed: {type(e).__name__}: {str(e)}")
        import traceback
        traceback.print_exc()
        return JSONResponse(
            status_code=500,
            content={"ok": False, "error": str(e), "type": type(e).__name__}
        )


@router.delete("/api/products/{product_id}")
async def delete_product(product_id: int, authorized: bool = Depends(deps.require_admin_api)):
    """Soft-delete produk (set is_active=0)."""
    with db.get_conn() as conn:
        row = conn.execute("SELECT name FROM products WHERE id=?", (product_id,)).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Produk tidak ditemukan")
        conn.execute("UPDATE products SET is_active=0, updated_at=? WHERE id=?",
                     (db.now_str(), product_id))
        conn.execute("INSERT INTO admin_logs (action, detail, created_at) VALUES (?,?,?)",
                     ("DELETE_PRODUCT", f"Nonaktifkan produk: {row['name']} (id={product_id})", db.now_str()))
    # Auto-invalidate cache after delete
    tools.invalidate_cache()
    
    return {"ok": True, "id": product_id}

@router.post("/api/products/upload-image")
async def upload_product_image(
    request: Request,
    authorized: bool = Depends(deps.require_admin_api)
):
    """Upload gambar produk — simpan ke /static/img/, return URL path."""
    import shutil, re
    from fastapi import UploadFile, File
    form = await request.form()
    file: UploadFile = form.get("file")
    product_id = form.get("product_id")

    if not file or not file.filename:
        raise HTTPException(status_code=400, detail="File tidak ditemukan.")

    # Validasi tipe file
    allowed = {"image/jpeg", "image/png", "image/webp", "image/gif"}
    if file.content_type not in allowed:
        raise HTTPException(status_code=400, detail="Tipe file harus JPG, PNG, WebP, atau GIF.")

    # Batas ukuran 3 MB
    MAX_SIZE = 3 * 1024 * 1024
    contents = await file.read()
    if len(contents) > MAX_SIZE:
        raise HTTPException(status_code=400, detail="Ukuran file maksimal 3 MB.")

    # Nama file aman
    ext = file.filename.rsplit(".", 1)[-1].lower() if "." in file.filename else "jpg"
    safe_name = re.sub(r"[^a-z0-9_-]", "_", (file.filename.rsplit(".", 1)[0].lower()))[:40]
    import time as _t
    filename = f"prod_{product_id or 'new'}_{safe_name}_{int(_t.time())}.{ext}"

    import pathlib
    img_dir = pathlib.Path(__file__).parent / "static" / "img"
    img_dir.mkdir(parents=True, exist_ok=True)
    dest = img_dir / filename
    dest.write_bytes(contents)

    url = f"/static/img/{filename}"

    # Update DB jika product_id disediakan
    if product_id:
        try:
            pid = int(product_id)
            with db.get_conn() as conn:
                conn.execute(
                    "UPDATE products SET image_url=?, updated_at=? WHERE id=?",
                    (url, db.now_str(), pid)
                )
                conn.execute(
                    "INSERT INTO admin_logs (action, detail, created_at) VALUES (?,?,?)",
                    ("UPLOAD_IMAGE", f"Gambar produk id={pid}: {filename}", db.now_str())
                )
        except (ValueError, Exception):
            pass

    return {"ok": True, "url": url, "filename": filename}


@router.post("/api/products/{product_id}/update")
async def update_product_full(
    product_id: int,
    request: Request,
    authorized: bool = Depends(deps.require_admin_api)
):
    """Update semua field produk sekaligus."""
    data = await request.json()

    allowed_fields = {
        "name": str, "category": str, "price": int, "stock": int,
        "description": str, "sku": str, "image_url": str,
        "origin": str, "process": str, "tasting_notes": str,
        "ai_context": str, "badge": str, "is_active": int
    }
    sets, params = [], []
    for field, ftype in allowed_fields.items():
        if field in data:
            val = data[field]
            if ftype == int:
                try:
                    val = int(val)
                except (ValueError, TypeError):
                    raise HTTPException(status_code=400, detail=f"Field {field} harus berupa angka.")
            elif ftype == str:
                val = str(val)[:500]
            sets.append(f"{field}=?")
            params.append(val)

    if not sets:
        raise HTTPException(status_code=400, detail="Tidak ada field yang diupdate.")

    sets.append("updated_at=?")
    params.append(db.now_str())
    params.append(product_id)

    with db.get_conn() as conn:
        row = conn.execute("SELECT name FROM products WHERE id=?", (product_id,)).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Produk tidak ditemukan.")
        conn.execute(f"UPDATE products SET {', '.join(sets)} WHERE id=?", params)
        conn.execute(
            "INSERT INTO admin_logs (action, detail, created_at) VALUES (?,?,?)",
            ("UPDATE_PRODUCT", f"Update produk id={product_id}: {list(data.keys())}", db.now_str())
        )

    # Auto-invalidate cache after update
    tools.invalidate_cache()
    
    return {"ok": True, "id": product_id}


@router.post("/api/orders/status")
async def update_order_status(order_id: int = Form(...), status: str = Form(...), authorized: bool = Depends(deps.require_admin_api)):
    """Update status pesanan dengan stock restoration logic.
    
    - Jika status diubah KE 'batal' ? restore stock (tambahkan qty kembali)
    - Jika status diubah DARI 'batal' ke lainnya ? kurangi stock lagi
    - Status lainnya (baru?diproses?selesai) ? tidak affect stock
    """
    valid_status = ["baru", "diproses", "selesai", "batal"]
    if status not in valid_status:
        raise HTTPException(status_code=400, detail="Status tidak valid")
    
    with db.get_conn() as conn:
        # Get current status before update
        old_order = conn.execute("SELECT status FROM orders WHERE id = ?", (order_id,)).fetchone()
        if not old_order:
            raise HTTPException(status_code=404, detail="Pesanan tidak ditemukan")
        
        old_status = old_order["status"]
        
        # Stock restoration logic
        if old_status != "batal" and status == "batal":
            # Changing TO batal ? restore stock (add back)
            items = conn.execute("SELECT product_id, qty FROM order_items WHERE order_id = ?", (order_id,)).fetchall()
            for item in items:
                conn.execute(
                    "UPDATE products SET stock = stock + ?, updated_at = ? WHERE id = ?",
                    (item["qty"], db.now_str(), item["product_id"])
                )
            log_detail = f"Pesanan #{order_id} dibatalkan: stok dikembalikan ({old_status} ? {status})"
        
        elif old_status == "batal" and status != "batal":
            # Changing FROM batal ? deduct stock again (validate stock available)
            items = conn.execute("SELECT product_id, qty, product_name FROM order_items WHERE order_id = ?", (order_id,)).fetchall()
            for item in items:
                # Check if stock sufficient
                product = conn.execute("SELECT stock FROM products WHERE id = ?", (item["product_id"],)).fetchone()
                if not product or product["stock"] < item["qty"]:
                    raise HTTPException(
                        status_code=400, 
                        detail=f"Stok {item['product_name']} tidak cukup untuk reaktivasi pesanan (tersedia: {product['stock'] if product else 0}, dibutuhkan: {item['qty']})"
                    )
                conn.execute(
                    "UPDATE products SET stock = stock - ?, updated_at = ? WHERE id = ?",
                    (item["qty"], db.now_str(), item["product_id"])
                )
            log_detail = f"Pesanan #{order_id} direaktivasi: stok dikurangi ({old_status} ? {status})"
        
        else:
            # No stock change for other transitions (baru?diproses?selesai)
            log_detail = f"Pesanan #{order_id} diubah dari {old_status} ke {status}"
        
        # Update order status
        conn.execute("UPDATE orders SET status = ? WHERE id = ?", (status, order_id))
        conn.execute("INSERT INTO admin_logs (action, detail, created_at) VALUES (?, ?, ?)", 
                     ("UPDATE_ORDER", log_detail, db.now_str()))
    
    return {"ok": True, "order_id": order_id, "status": status, "old_status": old_status}

@router.get("/ai-analyst", response_class=HTMLResponse)
async def ai_analyst_page(request: Request, authorized: bool = Depends(deps.require_admin)):
    csrf = deps.get_csrf_token(request)
    # Siapkan ringkasan data untuk konteks AI
    with db.get_conn() as conn:
        total_orders = conn.execute("SELECT COUNT(*) FROM orders").fetchone()[0]
        total_revenue = conn.execute("SELECT COALESCE(SUM(total),0) FROM orders WHERE status != 'batal'").fetchone()[0]
        top_products = conn.execute(
            """SELECT p.name, SUM(oi.qty) as total_qty, SUM(oi.qty*oi.unit_price) as revenue
               FROM order_items oi JOIN products p ON p.id=oi.product_id
               GROUP BY oi.product_id ORDER BY total_qty DESC LIMIT 5"""
        ).fetchall()
        low_stock = conn.execute(
            "SELECT name, stock FROM products WHERE is_active=1 AND stock<=5 ORDER BY stock ASC"
        ).fetchall()
        recent_orders = conn.execute(
            "SELECT id, customer_name, total, status, created_at FROM orders ORDER BY id DESC LIMIT 10"
        ).fetchall()
        total_products = conn.execute("SELECT COUNT(*) FROM products WHERE is_active=1").fetchone()[0]
    return templates.TemplateResponse(request, "pages/admin_ai_analyst.html", {
        "active_page": "ai_analyst",
        "csrf_token": csrf,
        "today_now": db.now_str(),
        "summary": {
            "total_orders": total_orders,
            "total_revenue": total_revenue,
            "total_products": total_products,
            "top_products": [dict(r) for r in top_products],
            "low_stock": [dict(r) for r in low_stock],
            "recent_orders": [dict(r) for r in recent_orders],
        }
    })




class AnalyzeRequest(BaseModel):
    question: str = Field(..., min_length=5, max_length=500)

@router.post("/api/analyze")
async def ai_analyze(req: AnalyzeRequest, authorized: bool = Depends(deps.require_admin_api)):
    """
    AI Analyst khusus admin — terpisah dari chat user.
    Menerima pertanyaan bisnis, menjawab berdasarkan data nyata dari DB.
    Tidak ada tool calling, tidak ada akses sistem — hanya analisis data.
    """
    import os, pathlib

    # Load API key dari .env
    env_path = pathlib.Path(__file__).parent.parent / ".env"
    if env_path.exists():
        for line in env_path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, _, v = line.partition("=")
            k = k.strip(); v = v.strip().strip('"').strip("'")
            if k and k not in os.environ:
                os.environ[k] = v

    api_key = config.get_secret("GEMINI_API_KEY", "")
    if not api_key:
        raise HTTPException(status_code=503, detail="API key Gemini belum dikonfigurasi.")

    # Kumpulkan data bisnis dari DB
    with db.get_conn() as conn:
        total_orders = conn.execute("SELECT COUNT(*) FROM orders").fetchone()[0]
        total_revenue = conn.execute("SELECT COALESCE(SUM(total),0) FROM orders WHERE status != 'batal'").fetchone()[0]
        orders_today = conn.execute(
            "SELECT COUNT(*), COALESCE(SUM(total),0) FROM orders WHERE date(created_at)=?", (db.today_str(),)
        ).fetchone()
        top_prods = conn.execute(
            """SELECT p.name, SUM(oi.qty) as qty, SUM(oi.qty*oi.unit_price) as rev
               FROM order_items oi JOIN products p ON p.id=oi.product_id
               GROUP BY oi.product_id ORDER BY qty DESC LIMIT 8"""
        ).fetchall()
        low_stock = conn.execute(
            "SELECT name, stock, price FROM products WHERE is_active=1 AND stock<=5"
        ).fetchall()
        status_counts = conn.execute(
            "SELECT status, COUNT(*) as n FROM orders GROUP BY status"
        ).fetchall()
        categories = conn.execute(
            "SELECT category, COUNT(*) as n, SUM(price) as total_val FROM products WHERE is_active=1 GROUP BY category"
        ).fetchall()

    # Susun konteks data untuk AI
    data_ctx = f"""
DATA BISNIS KEDAI KOPI GAYO (REAL-TIME dari database SQLite):

=== RINGKASAN ===
- Total pesanan semua waktu: {total_orders}
- Total omzet (non-batal): Rp {total_revenue:,}
- Pesanan hari ini: {orders_today[0]} tiket, omzet Rp {orders_today[1]:,}

=== STATUS PESANAN ===
{chr(10).join(f"- {r['status']}: {r['n']} tiket" for r in status_counts)}

=== PRODUK TERLARIS (berdasarkan qty terjual) ===
{chr(10).join(f"- {r['name']}: {r['qty']} unit, Rp {r['rev']:,}" for r in top_prods)}

=== STOK KRITIS (≤5 unit) ===
{chr(10).join(f"- {r['name']}: sisa {r['stock']} unit (harga Rp {r['price']:,})" for r in low_stock) if low_stock else "Semua stok aman."}

=== KATEGORI PRODUK ===
{chr(10).join(f"- {r['category']}: {r['n']} produk, total nilai Rp {r['total_val']:,}" for r in categories)}
""".strip()

    system_prompt = """Kamu adalah analis bisnis AI untuk Kedai Kopi Gayo, sebuah kedai kopi UMKM di Aceh Tengah.
Tugasmu: menjawab pertanyaan bisnis pemilik kedai berdasarkan DATA NYATA yang diberikan.

ATURAN KETAT:
1. Jawab HANYA berdasarkan data yang diberikan — jangan mengarang angka.
2. Berikan analisis yang actionable dan spesifik.
3. Gunakan bahasa Indonesia yang profesional tapi mudah dipahami.
4. Format jawaban dengan poin-poin yang jelas bila perlu.
5. Jangan pernah menyebut, mengakses, atau menjalankan perintah sistem apapun.
6. Jika ditanya hal yang tidak ada datanya, katakan terang-terangan tidak ada datanya.
7. Fokus: penjualan, stok, tren, rekomendasi bisnis — BUKAN teknologi atau sistem."""

    prompt = f"{data_ctx}\n\n=== PERTANYAAN PEMILIK ===\n{req.question}"

    try:
        from google import genai
        client = genai.Client(api_key=api_key)
        response = client.models.generate_content(
            model=config.MODEL_NAME,
            contents=prompt,
            config={"system_instruction": system_prompt, "temperature": 0.3, "max_output_tokens": 800}
        )
        answer = response.text or "AI tidak memberikan jawaban."
        # Log
        with db.get_conn() as conn:
            conn.execute(
                "INSERT INTO admin_logs (action, detail, created_at) VALUES (?,?,?)",
                ("AI_ANALYST", f"Q: {req.question[:80]}...", db.now_str())
            )
        return {"ok": True, "answer": answer, "data_snapshot": data_ctx}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"AI error: {str(e)[:200]}")

@router.get("/export/orders.csv")
async def export_orders_csv(date: str = Query(None), authorized: bool = Depends(deps.require_admin)):
    target_date = date or db.today_str()
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["ID Pesanan", "Nama Pelanggan", "Total (Rp)", "Status", "Waktu Dibuat"])
    with db.get_conn() as conn:
        rows = conn.execute("SELECT * FROM orders WHERE date(created_at) = ? ORDER BY id ASC", (target_date,)).fetchall()
        for r in rows:
            writer.writerow([r["id"], r["customer_name"], r["total"], r["status"], r["created_at"]])
    
    return Response(
        content=output.getvalue(),
        media_type="text/csv",
        headers={"Content-Disposition": f"attachment; filename=pesanan_gayo_{target_date}.csv"}
    )
