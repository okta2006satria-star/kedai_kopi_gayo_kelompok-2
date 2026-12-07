"""CMS produk untuk pemilik. Semua perubahan divalidasi dan dicatat di admin_logs."""
from . import config
from .db import get_conn, now_str
from .security import clean_text, parse_int, safe_sort

SORT_COLUMNS = {"name": "name", "category": "category", "price": "price", "stock": "stock", "updated": "updated_at"}


def list_products(sort_by: str = "category", descending: bool = False, include_inactive: bool = True, db_path=None):
    col = safe_sort(sort_by, SORT_COLUMNS, "category")  # nama kolom hanya dari daftar putih
    direction = "DESC" if descending else "ASC"
    where = "" if include_inactive else "WHERE is_active = 1"
    with get_conn(db_path) as c:
        return [dict(r) for r in c.execute(f"SELECT * FROM products {where} ORDER BY {col} {direction}, id").fetchall()]


def _log(c, action: str, detail: str):
    c.execute("INSERT INTO admin_logs (action, detail, created_at) VALUES (?,?,?)", (action, detail[:500], now_str()))


def _validate(name, category, description, price, stock):
    name = clean_text(name, 60)
    if len(name) < 2:
        return None, "Nama produk minimal 2 karakter"
    if category not in config.CATEGORIES:
        return None, "Kategori tidak valid"
    p = parse_int(price, 0, config.PRICE_MAX)
    if p is None:
        return None, f"Harga harus bilangan bulat 0 sampai {config.PRICE_MAX:,}".replace(",", ".")
    s = parse_int(stock, 0, config.STOCK_MAX)
    if s is None:
        return None, f"Stok harus bilangan bulat 0 sampai {config.STOCK_MAX:,}".replace(",", ".")
    return (name, category, clean_text(description or "", 200), p, s), None


def create_product(name, category, description, price, stock, db_path=None):
    data, err = _validate(name, category, description, price, stock)
    if err:
        return {"error": err}
    with get_conn(db_path) as c:
        try:
            cur = c.execute(
                "INSERT INTO products (name, category, description, price, stock, is_active, updated_at) VALUES (?,?,?,?,?,1,?)",
                (*data, now_str()),
            )
        except Exception:
            return {"error": "Nama produk sudah dipakai"}
        _log(c, "create_product", f"id={cur.lastrowid} {data[0]}")
        return {"id": cur.lastrowid}


def update_product(pid, name, category, description, price, stock, db_path=None):
    pid = parse_int(pid, 1, 10**9)
    if pid is None:
        return {"error": "id tidak valid"}
    data, err = _validate(name, category, description, price, stock)
    if err:
        return {"error": err}
    with get_conn(db_path) as c:
        try:
            cur = c.execute(
                "UPDATE products SET name=?, category=?, description=?, price=?, stock=?, updated_at=? WHERE id=?",
                (*data, now_str(), pid),
            )
        except Exception:
            return {"error": "Nama produk sudah dipakai"}
        if cur.rowcount != 1:
            return {"error": "Produk tidak ditemukan"}
        _log(c, "update_product", f"id={pid} price={data[3]} stock={data[4]}")
    return {"ok": True}


def update_price(pid, price, conn):
    """Update harga produk dengan validasi. Menerima connection object dari luar."""
    pid = parse_int(pid, 1, 10**9)
    if pid is None:
        raise ValueError("id tidak valid")
    p = parse_int(price, 0, config.PRICE_MAX)
    if p is None:
        raise ValueError(f"Harga harus bilangan bulat 0 sampai {config.PRICE_MAX:,}".replace(",", "."))
    
    cur = conn.execute(
        "UPDATE products SET price=?, updated_at=? WHERE id=?",
        (p, now_str(), pid)
    )
    if cur.rowcount != 1:
        raise ValueError("Produk tidak ditemukan")
    _log(conn, "update_price", f"id={pid} price={p}")


def update_stock(pid, stock, conn):
    """Update stok produk dengan validasi. Menerima connection object dari luar."""
    pid = parse_int(pid, 1, 10**9)
    if pid is None:
        raise ValueError("id tidak valid")
    s = parse_int(stock, 0, config.STOCK_MAX)
    if s is None:
        raise ValueError(f"Stok harus bilangan bulat 0 sampai {config.STOCK_MAX:,}".replace(",", "."))
    
    cur = conn.execute(
        "UPDATE products SET stock=?, updated_at=? WHERE id=?",
        (s, now_str(), pid)
    )
    if cur.rowcount != 1:
        raise ValueError("Produk tidak ditemukan")
    _log(conn, "update_stock", f"id={pid} stock={s}")


def set_active(pid, active: bool, db_path=None):
    pid = parse_int(pid, 1, 10**9)
    if pid is None:
        return {"error": "id tidak valid"}
    with get_conn(db_path) as c:
        cur = c.execute("UPDATE products SET is_active=?, updated_at=? WHERE id=?", (1 if active else 0, now_str(), pid))
        if cur.rowcount != 1:
            return {"error": "Produk tidak ditemukan"}
        _log(c, "set_active", f"id={pid} active={int(active)}")
    return {"ok": True}


def set_order_status(order_id, status: str, db_path=None):
    oid = parse_int(order_id, 1, 10**9)
    if oid is None or status not in config.STATUSES:
        return {"error": "Data tidak valid"}
    with get_conn(db_path) as c:
        cur = c.execute("UPDATE orders SET status=? WHERE id=?", (status, oid))
        if cur.rowcount != 1:
            return {"error": "Pesanan tidak ditemukan"}
        _log(c, "order_status", f"order={oid} status={status}")
    return {"ok": True}