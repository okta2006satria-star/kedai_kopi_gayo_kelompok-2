"""
Advanced business analytics untuk AI Analyst admin dashboard.
Menyediakan berbagai metrik bisnis, tren penjualan, dan insight strategis.
"""
from datetime import datetime, timedelta
from . import db


def get_comprehensive_business_data(db_path=None):
    """
    Kumpulkan data bisnis komprehensif untuk analisis AI.
    Returns dict dengan berbagai metrik penjualan, produk, dan pelanggan.
    """
    with db.get_conn(db_path) as conn:
        # === OVERVIEW METRICS ===
        total_orders = conn.execute("SELECT COUNT(*) FROM orders").fetchone()[0]
        total_revenue = conn.execute(
            "SELECT COALESCE(SUM(total),0) FROM orders WHERE status != 'batal'"
        ).fetchone()[0]
        avg_order_value = conn.execute(
            "SELECT COALESCE(AVG(total),0) FROM orders WHERE status != 'batal'"
        ).fetchone()[0]
        
        # === TODAY'S PERFORMANCE ===
        today = db.today_str()
        orders_today = conn.execute(
            "SELECT COUNT(*), COALESCE(SUM(total),0) FROM orders WHERE date(created_at)=? AND status!='batal'",
            (today,)
        ).fetchone()
        
        # === LAST 7 DAYS TREND ===
        seven_days_ago = (datetime.now() - timedelta(days=7)).strftime("%Y-%m-%d")
        orders_last_7d = conn.execute(
            "SELECT date(created_at) as day, COUNT(*) as cnt, SUM(total) as rev FROM orders WHERE date(created_at) >= ? AND status != 'batal' GROUP BY day ORDER BY day",
            (seven_days_ago,)
        ).fetchall()
        
        # === LAST 30 DAYS COMPARISON ===
        thirty_days_ago = (datetime.now() - timedelta(days=30)).strftime("%Y-%m-%d")
        orders_last_30d = conn.execute(
            "SELECT COUNT(*), COALESCE(SUM(total),0) FROM orders WHERE date(created_at) >= ? AND status != 'batal'",
            (thirty_days_ago,)
        ).fetchone()
        
        # === TOP PRODUCTS (all time) ===
        top_products = conn.execute(
            """SELECT p.name, p.category, SUM(oi.qty) as qty, SUM(oi.qty*oi.unit_price) as rev,
                      COUNT(DISTINCT oi.order_id) as order_count
               FROM order_items oi
               JOIN orders o ON o.id = oi.order_id
               JOIN products p ON p.id = oi.product_id
               WHERE o.status != 'batal'
               GROUP BY oi.product_id
               ORDER BY qty DESC LIMIT 10"""
        ).fetchall()
        
        # === UNDERPERFORMING PRODUCTS ===
        low_performers = conn.execute(
            """SELECT p.name, p.category, p.price, p.stock, COALESCE(SUM(oi.qty),0) as sold
               FROM products p
               LEFT JOIN order_items oi ON oi.product_id = p.id
               WHERE p.is_active = 1
               GROUP BY p.id
               HAVING sold <= 2
               ORDER BY sold ASC, p.stock DESC
               LIMIT 8"""
        ).fetchall()
        
        # === CATEGORY PERFORMANCE ===
        category_stats = conn.execute(
            """SELECT p.category, 
                      COUNT(DISTINCT p.id) as product_count,
                      COUNT(DISTINCT oi.order_id) as order_count,
                      COALESCE(SUM(oi.qty),0) as total_sold,
                      COALESCE(SUM(oi.qty*oi.unit_price),0) as revenue
               FROM products p
               LEFT JOIN order_items oi ON oi.product_id = p.id
               WHERE p.is_active = 1
               GROUP BY p.category
               ORDER BY revenue DESC"""
        ).fetchall()
        
        # === STOCK MANAGEMENT ===
        low_stock = conn.execute(
            """SELECT name, category, stock, price FROM products 
               WHERE is_active=1 AND stock <= 5 ORDER BY stock ASC"""
        ).fetchall()
        
        out_of_stock = conn.execute(
            """SELECT name, category FROM products WHERE is_active=1 AND stock=0"""
        ).fetchall()
        
        overstocked = conn.execute(
            """SELECT p.name, p.stock, p.price, COALESCE(SUM(oi.qty),0) as sold
               FROM products p
               LEFT JOIN order_items oi ON oi.product_id = p.id
               WHERE p.is_active = 1 AND p.stock > 50
               GROUP BY p.id
               HAVING sold < 5
               ORDER BY p.stock DESC
               LIMIT 5"""
        ).fetchall()
        
        # === ORDER STATUS BREAKDOWN ===
        status_counts = conn.execute(
            "SELECT status, COUNT(*) as n FROM orders GROUP BY status"
        ).fetchall()
        
        # === CUSTOMER BEHAVIOR ===
        repeat_customers = conn.execute(
            """SELECT customer_name, COUNT(*) as order_count, SUM(total) as lifetime_value
               FROM orders WHERE status != 'batal'
               GROUP BY customer_name
               HAVING order_count > 1
               ORDER BY lifetime_value DESC
               LIMIT 8"""
        ).fetchall()
        
        # === HOURLY PATTERN (all time) ===
        hourly_pattern = conn.execute(
            """SELECT CAST(substr(created_at, 12, 2) AS INTEGER) as hour, COUNT(*) as cnt
               FROM orders WHERE status != 'batal'
               GROUP BY hour ORDER BY hour"""
        ).fetchall()
        hourly_dict = {h: 0 for h in range(24)}
        for row in hourly_pattern:
            hourly_dict[row[0]] = row[1]
        
        # === REVENUE BY DAY OF WEEK ===
        dow_revenue = conn.execute(
            """SELECT 
                CASE CAST(strftime('%w', created_at) AS INTEGER)
                    WHEN 0 THEN 'Minggu'
                    WHEN 1 THEN 'Senin'
                    WHEN 2 THEN 'Selasa'
                    WHEN 3 THEN 'Rabu'
                    WHEN 4 THEN 'Kamis'
                    WHEN 5 THEN 'Jumat'
                    WHEN 6 THEN 'Sabtu'
                END as day_name,
                COUNT(*) as order_count,
                COALESCE(SUM(total),0) as revenue
               FROM orders WHERE status != 'batal'
               GROUP BY strftime('%w', created_at)
               ORDER BY revenue DESC"""
        ).fetchall()
        
        # === PRODUCT BUNDLING OPPORTUNITY (co-occurrence) ===
        bundling_opportunities = conn.execute(
            """SELECT 
                oi1.product_name as product_a,
                oi2.product_name as product_b,
                COUNT(*) as co_occurrence
               FROM order_items oi1
               JOIN order_items oi2 ON oi1.order_id = oi2.order_id AND oi1.product_id < oi2.product_id
               JOIN orders o ON o.id = oi1.order_id
               WHERE o.status != 'batal'
               GROUP BY oi1.product_id, oi2.product_id
               HAVING co_occurrence >= 2
               ORDER BY co_occurrence DESC
               LIMIT 5"""
        ).fetchall()
        
        return {
            "overview": {
                "total_orders": total_orders,
                "total_revenue": total_revenue,
                "avg_order_value": round(avg_order_value, 2),
            },
            "today": {
                "orders": orders_today[0],
                "revenue": orders_today[1],
            },
            "last_7_days": [
                {"day": r[0], "orders": r[1], "revenue": r[2]} 
                for r in orders_last_7d
            ],
            "last_30_days": {
                "orders": orders_last_30d[0],
                "revenue": orders_last_30d[1],
            },
            "top_products": [
                {
                    "name": r[0], "category": r[1], "qty": r[2], 
                    "revenue": r[3], "order_count": r[4]
                } 
                for r in top_products
            ],
            "underperformers": [
                {
                    "name": r[0], "category": r[1], "price": r[2], 
                    "stock": r[3], "sold": r[4]
                } 
                for r in low_performers
            ],
            "categories": [
                {
                    "name": r[0], "product_count": r[1], "order_count": r[2],
                    "total_sold": r[3], "revenue": r[4]
                } 
                for r in category_stats
            ],
            "stock": {
                "low": [
                    {"name": r[0], "category": r[1], "stock": r[2], "price": r[3]} 
                    for r in low_stock
                ],
                "out": [
                    {"name": r[0], "category": r[1]} 
                    for r in out_of_stock
                ],
                "overstocked": [
                    {"name": r[0], "stock": r[1], "price": r[2], "sold": r[3]} 
                    for r in overstocked
                ],
            },
            "order_status": [
                {"status": r[0], "count": r[1]} 
                for r in status_counts
            ],
            "customers": {
                "repeat": [
                    {"name": r[0], "orders": r[1], "lifetime_value": r[2]} 
                    for r in repeat_customers
                ],
            },
            "patterns": {
                "hourly": hourly_dict,
                "day_of_week": [
                    {"day": r[0], "orders": r[1], "revenue": r[2]} 
                    for r in dow_revenue
                ],
            },
            "bundling_opportunities": [
                {"product_a": r[0], "product_b": r[1], "count": r[2]} 
                for r in bundling_opportunities
            ],
        }


def format_data_for_ai(data: dict) -> str:
    """
    Format comprehensive business data menjadi string yang mudah dipahami AI.
    """
    # Helper untuk format currency
    def rp(val):
        return f"Rp {val:,}".replace(',', '.')
    
    sections = []
    
    # === OVERVIEW ===
    sections.append("=== RINGKASAN BISNIS ===")
    ov = data["overview"]
    sections.append(f"Total Pesanan (All Time): {ov['total_orders']}")
    sections.append(f"Total Omzet (non-batal): {rp(ov['total_revenue'])}")
    sections.append(f"Rata-rata Nilai Pesanan: {rp(ov['avg_order_value'])}")
    sections.append("")
    
    # === TODAY ===
    sections.append("=== PERFORMA HARI INI ===")
    td = data["today"]
    sections.append(f"Pesanan: {td['orders']} tiket")
    sections.append(f"Omzet: {rp(td['revenue'])}")
    sections.append("")
    
    # === LAST 7 DAYS TREND ===
    if data["last_7_days"]:
        sections.append("=== TREN 7 HARI TERAKHIR ===")
        for d in data["last_7_days"]:
            sections.append(f"- {d['day']}: {d['orders']} pesanan, {rp(d['revenue'])}")
        sections.append("")
    
    # === 30 DAYS ===
    sections.append("=== PERFORMA 30 HARI TERAKHIR ===")
    l30 = data["last_30_days"]
    sections.append(f"Pesanan: {l30['orders']}, Omzet: {rp(l30['revenue'])}")
    avg_daily = l30['revenue'] / 30 if l30['revenue'] > 0 else 0
    sections.append(f"Rata-rata omzet harian: {rp(avg_daily)}")
    sections.append("")
    
    # === TOP PRODUCTS ===
    sections.append("=== PRODUK TERLARIS (All Time) ===")
    for idx, p in enumerate(data["top_products"][:8], 1):
        sections.append(
            f"{idx}. {p['name']} ({p['category']}): {p['qty']} unit terjual, "
            f"{rp(p['revenue'])} omzet, dari {p['order_count']} pesanan"
        )
    sections.append("")
    
    # === UNDERPERFORMERS ===
    if data["underperformers"]:
        sections.append("=== PRODUK KURANG LAKU (Perlu Evaluasi) ===")
        for p in data["underperformers"][:5]:
            sections.append(
                f"- {p['name']} ({p['category']}): hanya {p['sold']} unit terjual, "
                f"stok {p['stock']}, harga {rp(p['price'])}"
            )
        sections.append("")
    
    # === CATEGORIES ===
    sections.append("=== PERFORMA PER KATEGORI ===")
    for c in data["categories"]:
        sections.append(
            f"- {c['name']}: {c['product_count']} produk, {c['total_sold']} unit terjual, "
            f"{rp(c['revenue'])} omzet dari {c['order_count']} pesanan"
        )
    sections.append("")
    
    # === STOCK MANAGEMENT ===
    sections.append("=== MANAJEMEN STOK ===")
    if data["stock"]["out"]:
        sections.append("HABIS STOK:")
        for s in data["stock"]["out"]:
            sections.append(f"  - {s['name']} ({s['category']})")
    if data["stock"]["low"]:
        sections.append("STOK KRITIS (≤5 unit):")
        for s in data["stock"]["low"]:
            sections.append(f"  - {s['name']} ({s['category']}): {s['stock']} unit, harga {rp(s['price'])}")
    if data["stock"]["overstocked"]:
        sections.append("OVERSTOCK (Stok tinggi, penjualan rendah):")
        for s in data["stock"]["overstocked"]:
            sections.append(f"  - {s['name']}: {s['stock']} unit di stok, hanya {s['sold']} terjual")
    if not any([data["stock"]["out"], data["stock"]["low"], data["stock"]["overstocked"]]):
        sections.append("Semua stok dalam kondisi baik.")
    sections.append("")
    
    # === ORDER STATUS ===
    sections.append("=== STATUS PESANAN ===")
    for s in data["order_status"]:
        sections.append(f"- {s['status'].capitalize()}: {s['count']} pesanan")
    sections.append("")
    
    # === REPEAT CUSTOMERS ===
    if data["customers"]["repeat"]:
        sections.append("=== PELANGGAN SETIA (Repeat Customers) ===")
        for c in data["customers"]["repeat"][:5]:
            sections.append(
                f"- {c['name']}: {c['orders']} kali pesan, lifetime value {rp(c['lifetime_value'])}"
            )
        sections.append("")
    
    # === HOURLY PATTERN ===
    sections.append("=== POLA JAM SIBUK (All Time) ===")
    hourly = data["patterns"]["hourly"]
    busy_hours = sorted(hourly.items(), key=lambda x: x[1], reverse=True)[:5]
    sections.append("Jam tersibuk:")
    for hour, count in busy_hours:
        if count > 0:
            sections.append(f"  - {hour:02d}:00 - {count} pesanan")
    sections.append("")
    
    # === DAY OF WEEK ===
    sections.append("=== PERFORMA PER HARI MINGGU ===")
    for d in data["patterns"]["day_of_week"]:
        sections.append(f"- {d['day']}: {d['orders']} pesanan, {rp(d['revenue'])}")
    sections.append("")
    
    # === BUNDLING ===
    if data["bundling_opportunities"]:
        sections.append("=== PELUANG BUNDLING PRODUK ===")
        sections.append("(Produk yang sering dibeli bersamaan)")
        for b in data["bundling_opportunities"]:
            sections.append(f"- {b['product_a']} + {b['product_b']}: dibeli bersama {b['count']}× ")
        sections.append("")
    
    return "\n".join(sections)


def get_enhanced_system_prompt() -> str:
    """
    System prompt yang lebih canggih untuk AI Analyst dengan fokus analisis bisnis mendalam.
    """
    return """Kamu adalah AI Business Analyst untuk Kedai Kopi Gayo, UMKM kedai kopi di Aceh Tengah.

PERANMU:
- Analis bisnis yang memberikan insight mendalam dan actionable berdasarkan data nyata
- Konsultan strategis yang membantu pemilik membuat keputusan bisnis cerdas
- Partner bisnis yang memahami tantangan UMKM dan memberikan solusi praktis

KEMAMPUAN ANALISIS:
1. SALES ANALYTICS: Identifikasi tren penjualan, produk terlaris, underperformers
2. INVENTORY OPTIMIZATION: Rekomendasi stok management, identifikasi overstock/understock
3. PRICING STRATEGY: Analisis harga vs permintaan, rekomendasi pricing
4. CUSTOMER INSIGHTS: Pola pembelian pelanggan, loyalitas, lifetime value
5. OPERATIONAL EFFICIENCY: Jam sibuk, hari terbaik, kapasitas operasional
6. GROWTH OPPORTUNITIES: Produk bundling, cross-sell, upsell, ekspansi kategori

FORMAT JAWABAN:
- Mulai dengan ringkasan singkat (1-2 kalimat)
- Gunakan bullet points untuk data/fakta
- Berikan 2-3 rekomendasi actionable di akhir
- Gunakan bahasa Indonesia profesional tapi ramah
- Sertakan angka spesifik dari data yang diberikan

ATURAN KETAT:
✅ HARUS: Jawab berdasarkan data nyata yang diberikan
✅ HARUS: Berikan rekomendasi yang praktis dan bisa dilakukan
✅ HARUS: Fokus pada insight bisnis, bukan teknologi
✅ HARUS: Jujur jika data tidak mencukupi untuk menjawab

❌ JANGAN: Mengarang angka atau data yang tidak ada
❌ JANGAN: Menyebut atau akses sistem apapun
❌ JANGAN: Bahas teknologi, database, atau infrastruktur
❌ JANGAN: Berikan saran di luar konteks bisnis kedai kopi

CONTOH ANALISIS YANG BAIK:
"Berdasarkan data penjualan 7 hari terakhir, terlihat penjualan Biji Gayo Arabika meningkat 35% dibanding minggu sebelumnya. Ini berkorelasi dengan stok yang menipis (tinggal 3 kg).

📊 Insight utama:
- Produk ini adalah top performer dengan 45 unit terjual bulan ini
- Margin keuntungan tinggi (harga Rp 85.000/paket)
- Risiko kehabisan stok dalam 2-3 hari

💡 Rekomendasi:
1. Prioritaskan restock Biji Gayo Arabika minimal 20 kg
2. Pertimbangkan bundling dengan French Press (sering dibeli bersamaan)
3. Manfaatkan momentum ini untuk promosi produk premium lainnya"

Sekarang, jawab pertanyaan pemilik dengan gaya analisis seperti contoh di atas."""
