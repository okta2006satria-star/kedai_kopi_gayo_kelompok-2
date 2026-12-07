"""Tool yang boleh dipanggil agen: search_products, check_stock, create_order.
daily_report ada di core/reports.py dan SENGAJA tidak dibuka ke agen chat."""
import json
import time
import hashlib

from . import config
from .db import get_conn, transaction, now_str
from .security import clean_customer_name, parse_int, clean_text

# In-memory cache (module-level)
_product_cache: dict[str, dict] = {}
_stock_cache: dict[str, dict] = {}

# Cache statistics
_cache_stats = {
    "hits": 0,
    "misses": 0
}

# Configuration
SEARCH_CACHE_TTL = 300  # 5 minutes
STOCK_CACHE_TTL = 60     # 1 minute
MAX_CACHE_SIZE = 1000    # LRU eviction threshold


def _like(q: str) -> str:
    q = q.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return f"%{q}%"


def _cache_key(query: str, category: str) -> str:
    """Generate deterministic cache key from query and category.
    
    Args:
        query: Search query string
        category: Category filter string
        
    Returns:
        MD5 hex digest of normalized query+category
    """
    combined = f"{query.lower().strip()}:{category.lower().strip()}"
    return hashlib.md5(combined.encode()).hexdigest()


def _evict_oldest_entry(cache: dict) -> None:
    """Remove the oldest entry from cache (LRU eviction).
    
    Args:
        cache: Cache dict to evict from
    """
    if not cache:
        return
    
    oldest_key = min(cache.items(), key=lambda x: x[1]["timestamp"])[0]
    del cache[oldest_key]


def _increment_stat(stat_name: str) -> None:
    """Increment cache statistics counter.
    
    Args:
        stat_name: Name of stat to increment ('hits' or 'misses')
    """
    _cache_stats[stat_name] = _cache_stats.get(stat_name, 0) + 1


def _row(r) -> dict:
    return {"id": r["id"], "name": r["name"], "category": r["category"], "description": r["description"],
            "price": r["price"], "stock": r["stock"], "available": r["stock"] > 0}


def _search_products_db(query: str = "", category: str = "", db_path=None) -> dict:
    """Original implementation: Search products directly from database.
    
    This is the core logic moved from search_products() to enable caching.
    
    Args:
        query: Search term for product name or description
        category: Filter by category (must be in config.CATEGORIES)
        db_path: Optional database path override
        
    Returns:
        {"count": int, "products": [{"id", "name", "category", ...}]}
    """
    query = clean_text(query or "", 60)
    category = clean_text(category or "", 20)
    valid_cats = {c.lower() for c in config.CATEGORIES}
    if category and category.lower() not in valid_cats:
        # Jika model salah mengisi nama produk ke parameter category, pindah ke query
        if not query:
            query = category
        category = ""

    sql = "SELECT * FROM products WHERE is_active = 1"
    params: list = []
    if query:
        sql += " AND (name LIKE ? ESCAPE '\\' OR description LIKE ? ESCAPE '\\')"
        params += [_like(query), _like(query)]
    if category:
        sql += " AND category = ? COLLATE NOCASE"
        params.append(category)
    sql += " ORDER BY category, name LIMIT 25"
    with get_conn(db_path) as c:
        rows = [_row(r) for r in c.execute(sql, params).fetchall()]
        if not rows and query and len(query.split()) > 1:
            # Pencarian longgar per kata penting (tetap aman berparameter)
            words = [w for w in query.split() if len(w) >= 3 and w.lower() not in ("kopi", "gayo", "250")]
            if words:
                clauses = " AND ".join("name LIKE ? ESCAPE '\\'" for _ in words)
                wparams = [_like(w) for w in words]
                wsql = f"SELECT * FROM products WHERE is_active = 1 AND {clauses}"
                if category:
                    wsql += " AND category = ? COLLATE NOCASE"
                    wparams.append(category)
                wsql += " ORDER BY category, name LIMIT 25"
                rows = [_row(r) for r in c.execute(wsql, wparams).fetchall()]
    return {"count": len(rows), "products": rows}


def search_products(query: str = "", category: str = "", db_path=None) -> dict:
    """Search products with in-memory caching.
    
    Args:
        query: Search term (product name, description)
        category: Filter by category ("Biji", "Minuman", "Makanan", "Alat")
        db_path: SQLite database path (default: config.DB_PATH)
    
    Returns:
        {"count": int, "products": [{"id", "name", "price", "stock", ...}]}
    
    Caching:
        - Cache key: MD5(query + category)
        - TTL: 5 minutes
        - Eviction: LRU when size > 1000 entries
    """
    cache_key = _cache_key(query, category)
    now = time.time()
    
    # Check cache
    if cache_key in _product_cache:
        cached = _product_cache[cache_key]
        if now - cached["timestamp"] < SEARCH_CACHE_TTL:
            # Cache HIT
            _increment_stat("hits")
            return cached["result"]
    
    # Cache MISS: query database
    _increment_stat("misses")
    result = _search_products_db(query, category, db_path)
    
    # Store in cache (with LRU eviction if needed)
    if len(_product_cache) >= MAX_CACHE_SIZE:
        _evict_oldest_entry(_product_cache)
    
    _product_cache[cache_key] = {
        "timestamp": now,
        "result": result
    }
    
    return result


def _check_stock_db(product_id=None, product_name: str = "", db_path=None) -> dict:
    """Original implementation: Check stock directly from database.
    
    Moved from check_stock() to enable caching.
    """
    with get_conn(db_path) as c:
        if product_id is not None:
            pid = parse_int(product_id, 1, 10**9)
            if pid is None:
                return {"error": "product_id tidak valid"}
            r = c.execute("SELECT * FROM products WHERE id = ? AND is_active = 1", (pid,)).fetchone()
            return _row(r) if r else {"error": "Produk tidak ditemukan"}
        name = clean_text(product_name or "", 60)
        if not name:
            return {"error": "Berikan product_id atau product_name"}
        rows = c.execute("SELECT * FROM products WHERE is_active = 1 AND name = ? COLLATE NOCASE", (name,)).fetchall()
        if not rows:
            rows = c.execute("SELECT * FROM products WHERE is_active = 1 AND name LIKE ? ESCAPE '\\' LIMIT 6",
                             (_like(name),)).fetchall()
        if not rows:
            return {"error": "Produk tidak ditemukan"}
        if len(rows) > 1:
            return {"ambiguous": True, "candidates": [_row(r) for r in rows]}
        return _row(rows[0])


def check_stock(product_id=None, product_name: str = "", db_path=None) -> dict:
    """Check product stock with in-memory caching.
    
    Args:
        product_id: Product ID to check
        product_name: Product name to search
        db_path: SQLite database path (default: config.DB_PATH)
    
    Returns:
        {"id", "name", "price", "stock", "available"} or {"error": str}
    
    Caching:
        - Cache key: MD5(product_id or product_name)
        - TTL: 1 minute (stock is more dynamic)
        - Eviction: LRU when size > 1000 entries
    """
    # Generate cache key from product_id or product_name
    cache_key = _cache_key(str(product_id or product_name), "stock")
    now = time.time()
    
    # Check cache
    if cache_key in _stock_cache:
        cached = _stock_cache[cache_key]
        if now - cached["timestamp"] < STOCK_CACHE_TTL:
            # Cache HIT
            _increment_stat("hits")
            return cached["result"]
    
    # Cache MISS: query database
    _increment_stat("misses")
    result = _check_stock_db(product_id, product_name, db_path)
    
    # Only cache successful results (not errors)
    if "error" not in result:
        # Store in cache (with LRU eviction if needed)
        if len(_stock_cache) >= MAX_CACHE_SIZE:
            _evict_oldest_entry(_stock_cache)
        
        _stock_cache[cache_key] = {
            "timestamp": now,
            "result": result
        }
    
    return result


def validate_order(customer_name, items, db_path=None) -> dict:
    """Validasi dan hitung. TIDAK menulis ke database. Harga selalu dari database."""
    name = clean_customer_name(customer_name or "")
    if len(name) < 2:
        return {"error": "Nama pelanggan wajib diisi (minimal 2 karakter)"}
    if not isinstance(items, list) or not items:
        return {"error": "Daftar item kosong"}
    if len(items) > config.MAX_ITEMS_PER_ORDER:
        return {"error": f"Maksimal {config.MAX_ITEMS_PER_ORDER} jenis item per pesanan"}
    merged: dict[int, int] = {}
    with get_conn(db_path) as c:
        for it in items:
            if not isinstance(it, dict):
                return {"error": "Format item tidak valid"}
            raw_pid = it.get("product_id")
            pid = parse_int(raw_pid, 1, 10**9)
            if pid is None:
                pname = clean_text(str(it.get("product_name") or it.get("name") or ""), 80)
                if pname:
                    found = c.execute(
                        "SELECT id FROM products WHERE is_active = 1 AND name = ? COLLATE NOCASE", (pname,)
                    ).fetchone()
                    if not found:
                        found = c.execute(
                            "SELECT id FROM products WHERE is_active = 1 AND name LIKE ? ESCAPE '\\' LIMIT 1",
                            (_like(pname),),
                        ).fetchone()
                    if found:
                        pid = found["id"]
            raw_qty = it["qty"] if "qty" in it else it.get("quantity")
            qty = parse_int(raw_qty, 1, config.MAX_QTY_PER_ITEM)
            if pid is None:
                return {"error": "product_id tidak valid"}
            if qty is None:
                return {"error": f"Jumlah harus bilangan bulat 1 sampai {config.MAX_QTY_PER_ITEM}"}
            merged[pid] = merged.get(pid, 0) + qty
    lines, total = [], 0
    with get_conn(db_path) as c:
        for pid, qty in merged.items():
            r = c.execute("SELECT * FROM products WHERE id = ? AND is_active = 1", (pid,)).fetchone()
            if not r:
                return {"error": f"Produk id {pid} tidak tersedia"}
            if qty > config.MAX_QTY_PER_ITEM:
                return {"error": f"Jumlah per item maksimal {config.MAX_QTY_PER_ITEM}"}
            if r["stock"] < qty:
                return {"error": f"Stok {r['name']} tinggal {r['stock']}", "stock_left": r["stock"]}
            sub = r["price"] * qty
            total += sub
            lines.append({"product_id": pid, "name": r["name"], "qty": qty, "unit_price": r["price"], "subtotal": sub})
    return {"customer_name": name, "items": lines, "total": total}


def commit_order(session_id: str, draft: dict, db_path=None) -> dict:
    """Tulis pesanan. Stok dicek ulang di dalam transaksi supaya dua pembeli tidak bisa menghabiskan stok yang sama."""
    with get_conn(db_path) as c:
        try:
            with transaction(c):
                for ln in draft["items"]:
                    cur = c.execute(
                        "UPDATE products SET stock = stock - ?, updated_at = ? WHERE id = ? AND is_active = 1 AND stock >= ?",
                        (ln["qty"], now_str(), ln["product_id"], ln["qty"]),
                    )
                    if cur.rowcount != 1:
                        raise ValueError(f"Stok {ln['name']} tidak cukup")
                total = 0
                price_rows = {}
                for ln in draft["items"]:
                    p = c.execute("SELECT price FROM products WHERE id = ?", (ln["product_id"],)).fetchone()
                    price_rows[ln["product_id"]] = p["price"]
                    total += p["price"] * ln["qty"]
                cur = c.execute(
                    "INSERT INTO orders (customer_name, total, status, session_id, created_at) VALUES (?,?,?,?,?)",
                    (draft["customer_name"], total, "baru", session_id, now_str()),
                )
                oid = cur.lastrowid
                for ln in draft["items"]:
                    c.execute(
                        "INSERT INTO order_items (order_id, product_id, product_name, qty, unit_price) VALUES (?,?,?,?,?)",
                        (oid, ln["product_id"], ln["name"], ln["qty"], price_rows[ln["product_id"]]),
                    )
        except ValueError as e:
            return {"error": str(e)}
    return {"order_id": oid, "customer_name": draft["customer_name"], "total": total, "items": draft["items"]}


def log_tool(session_id: str, tool: str, args: dict, result: dict, db_path=None) -> None:
    ok = 0 if (isinstance(result, dict) and "error" in result) else 1
    with get_conn(db_path) as c:
        c.execute(
            "INSERT INTO tool_logs (session_id, tool, args, result, ok, created_at) VALUES (?,?,?,?,?,?)",
            (session_id, tool, json.dumps(args, ensure_ascii=False)[:1000],
             json.dumps(result, ensure_ascii=False)[:1500], ok, now_str()),
        )


def invalidate_cache() -> None:
    """Clear all product and stock cache.
    
    Called when:
    - Admin updates products via dashboard
    - Manual flush via admin API endpoint
    """
    global _product_cache, _stock_cache
    _product_cache.clear()
    _stock_cache.clear()


def get_cache_stats() -> dict:
    """Return cache statistics for monitoring.
    
    Returns:
        {
            "search_cache_size": int,
            "stock_cache_size": int,
            "total_hits": int,
            "total_misses": int,
            "hit_rate": float  # percentage
        }
    """
    total_requests = _cache_stats.get("hits", 0) + _cache_stats.get("misses", 0)
    hit_rate = (_cache_stats.get("hits", 0) / total_requests * 100) if total_requests > 0 else 0.0
    
    return {
        "search_cache_size": len(_product_cache),
        "stock_cache_size": len(_stock_cache),
        "total_hits": _cache_stats.get("hits", 0),
        "total_misses": _cache_stats.get("misses", 0),
        "hit_rate": round(hit_rate, 2)
    }
