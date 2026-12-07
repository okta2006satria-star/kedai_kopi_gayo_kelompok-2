"""Laporan harian untuk halaman pemilik. Tidak diberikan ke agen chat."""
from . import config
from .db import get_conn, today_str


def daily_report(date_str: str | None = None, db_path=None) -> dict:
    d = date_str or today_str()
    with get_conn(db_path) as c:
        orders = [dict(r) for r in c.execute(
            "SELECT * FROM orders WHERE substr(created_at,1,10) = ? ORDER BY id DESC", (d,)).fetchall()]
        valid = [o for o in orders if o["status"] != "batal"]
        top = c.execute(
            """SELECT oi.product_name AS name, SUM(oi.qty) AS qty FROM order_items oi
               JOIN orders o ON o.id = oi.order_id
               WHERE substr(o.created_at,1,10) = ? AND o.status != 'batal'
               GROUP BY oi.product_id ORDER BY qty DESC, name LIMIT 5""", (d,)).fetchall()
        hourly = {h: 0 for h in range(24)}
        for o in valid:
            hourly[int(o["created_at"][11:13])] += 1
        low = [dict(r) for r in c.execute(
            "SELECT id, name, stock FROM products WHERE is_active = 1 AND stock <= ? ORDER BY stock, name",
            (config.LOW_STOCK_THRESHOLD,)).fetchall()]
    return {
        "date": d,
        "order_count": len(valid),
        "revenue": sum(o["total"] for o in valid),
        "top_products": [dict(r) for r in top],
        "hourly": hourly,
        "low_stock": low,
        "orders": orders,
    }


def orders_with_items(date_str: str | None = None, db_path=None):
    d = date_str or today_str()
    with get_conn(db_path) as c:
        out = []
        for o in c.execute("SELECT * FROM orders WHERE substr(created_at,1,10) = ? ORDER BY id DESC", (d,)).fetchall():
            items = c.execute("SELECT product_name, qty, unit_price FROM order_items WHERE order_id = ?", (o["id"],)).fetchall()
            out.append({**dict(o), "items": [dict(i) for i in items]})
    return out
