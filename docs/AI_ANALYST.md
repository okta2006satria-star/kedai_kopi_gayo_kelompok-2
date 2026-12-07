# AI Business Analyst - Enhanced Features

## 📊 Overview
AI Business Analyst adalah fitur analisis bisnis mendalam di admin dashboard yang memberikan insight komprehensif dan rekomendasi strategis berdasarkan data real-time kedai kopi.

## ✨ Fitur Utama

### 1. **Analisis Komprehensif**
- **Sales Analytics**: Tren penjualan, produk terlaris, underperformers
- **Inventory Optimization**: Rekomendasi stok, identifikasi overstock/understock
- **Customer Insights**: Pola pembelian, pelanggan setia, lifetime value
- **Operational Intelligence**: Jam sibuk, hari terbaik untuk operasional
- **Growth Opportunities**: Bundling produk, cross-sell, upsell

### 2. **Data yang Dianalisis**
AI menganalisis lebih dari 15+ metrik bisnis:

#### Overview Metrics
- Total pesanan (all time)
- Total omzet
- Rata-rata nilai pesanan (AOV)
- Performa hari ini
- Tren 7 hari & 30 hari terakhir

#### Product Performance
- Top 10 produk terlaris (qty, revenue, order count)
- Produk underperforming (perlu evaluasi)
- Performa per kategori
- Peluang bundling (produk yang sering dibeli bersamaan)

#### Inventory Management
- Stok kritis (≤5 unit)
- Produk habis stok
- Overstock (stok tinggi, penjualan rendah)

#### Customer Behavior
- Repeat customers dengan lifetime value
- Pola pembelian per jam (hourly pattern)
- Performa per hari dalam seminggu

### 3. **Mode Pertanyaan**
Sistem mendukung berbagai jenis pertanyaan bisnis:

**Quick Insights**:
- "Produk apa yang paling laku?"
- "Stok mana yang kritis?"
- "Bagaimana performa hari ini?"

**Strategic Analysis**:
- "Analisis produk terlaris dan berikan rekomendasi stok"
- "Berikan rekomendasi bundling produk berdasarkan pola pembelian"
- "Identifikasi overstock dan berikan solusi"

**Trend Analysis**:
- "Bagaimana tren penjualan 7 hari terakhir?"
- "Kapan jam dan hari tersibuk kedai?"
- "Kategori mana yang paling menguntungkan?"

**Customer Insights**:
- "Siapa pelanggan setia dan bagaimana mempertahankan mereka?"
- "Produk mana yang harus dipromosikan bulan ini?"

## 🏗️ Arsitektur

### Backend Components

#### 1. `core/analytics.py`
Module analytics yang menyediakan:
- `get_comprehensive_business_data()`: Mengumpulkan 15+ metrik dari database
- `format_data_for_ai()`: Format data menjadi context yang mudah dipahami AI
- `get_enhanced_system_prompt()`: System prompt yang sophisticated untuk AI

#### 2. `web/routes_admin.py`
Endpoint `/api/analyze`:
- Menggunakan analytics module untuk data gathering
- Mengirim comprehensive data ke Gemini AI
- Temperature: 0.3 (consistent analysis)
- Max tokens: 1200 (detailed responses)

### Frontend Components

#### 1. `admin_ai_analyst.html`
- Chat interface dengan bubble design
- 10 suggested questions (strategic focus)
- Real-time KPI sidebar
- Data snapshot viewer (raw data yang dikirim ke AI)
- Typing indicator & smooth UX

## 🔐 Security & Isolation

### Prinsip Keamanan:
1. **Isolated from User Chat**: Jalur terpisah dari chat pelanggan
2. **No System Access**: AI tidak bisa akses sistem, database, atau command
3. **Data-Only Analysis**: Hanya analisis data, bukan eksekusi perintah
4. **Admin-Only**: Requires admin authentication
5. **CSRF Protection**: Token validation on all requests

### Logging:
Semua query ke AI dicatat di `admin_logs`:
```sql
INSERT INTO admin_logs (action, detail, created_at) 
VALUES ('AI_ANALYST', 'Q: ...', NOW())
```

## 📈 Use Cases

### 1. Daily Operations
**Admin tanya**: "Bagaimana performa hari ini dibanding kemarin?"

**AI analisis**:
- Bandingkan orders & revenue hari ini vs yesterday
- Identifikasi produk yang trending
- Berikan rekomendasi untuk besok

### 2. Inventory Management
**Admin tanya**: "Stok mana yang perlu saya isi ulang minggu ini?"

**AI analisis**:
- List produk dengan stok kritis
- Prediksi berdasarkan sales velocity
- Prioritas berdasarkan revenue potential

### 3. Strategic Planning
**Admin tanya**: "Produk mana yang harus saya promosikan bulan depan?"

**AI analisis**:
- Identifikasi high-margin products
- Produk dengan demand tinggi tapi awareness rendah
- Rekomendasi bundling untuk meningkatkan AOV

### 4. Customer Retention
**Admin tanya**: "Bagaimana cara meningkatkan repeat customers?"

**AI analisis**:
- Profil pelanggan setia (lifetime value tinggi)
- Produk favorit repeat customers
- Rekomendasi loyalty program atau promo

## 🎯 Response Format

AI mengikuti format terstruktur:

```
[Ringkasan singkat 1-2 kalimat]

📊 Insight utama:
- Data point 1 dengan angka spesifik
- Data point 2 dengan angka spesifik
- Data point 3 dengan angka spesifik

💡 Rekomendasi:
1. Action item pertama (spesifik & actionable)
2. Action item kedua
3. Action item ketiga
```

## 🚀 Usage Example

### Input:
```
Analisis produk terlaris dan berikan rekomendasi stok
```

### AI Output:
```
Berdasarkan data penjualan all-time, Biji Gayo Arabika adalah produk terlaris dengan margin keuntungan tinggi.

📊 Insight utama:
- Biji Gayo Arabika: 127 unit terjual, Rp 10.795.000 revenue
- Moccamaster: 89 unit terjual, Rp 44.500.000 revenue (highest revenue)
- Stok kritis: Biji Gayo Arabika (3 kg), V60 Dripper (4 unit)

💡 Rekomendasi:
1. Prioritas restock Biji Gayo Arabika minimal 20 kg (risiko habis dalam 2-3 hari)
2. Bundling Biji Gayo + V60 Dripper (sering dibeli bersamaan 8×)
3. Promosikan Moccamaster dengan diskon 10% untuk meningkatkan volume
```

## 🔄 Integration Points

### Database Queries
Analytics module query database untuk:
- `orders` table: Sales trends, customer behavior
- `order_items` table: Product performance, bundling
- `products` table: Inventory status, pricing

### AI Integration
- **Model**: Gemini 1.5 Flash (via `google-genai` SDK)
- **Temperature**: 0.3 (balanced between creativity & consistency)
- **Max Tokens**: 1200 (cukup untuk analisis detail)
- **System Prompt**: Enhanced prompt dengan 6 kemampuan analisis

## 📊 Metrics Tracked

| Metric | Source | Purpose |
|--------|--------|---------|
| Total Orders | orders table | Overall performance |
| Total Revenue | orders.total SUM | Financial health |
| AOV | AVG(orders.total) | Customer spend behavior |
| Top Products | order_items GROUP BY | Product strategy |
| Underperformers | products LEFT JOIN | Clearance candidates |
| Category Performance | products + order_items | Portfolio optimization |
| Stock Levels | products.stock | Inventory planning |
| Repeat Customers | orders GROUP BY customer | Loyalty insights |
| Hourly Pattern | orders.created_at | Operational scheduling |
| Day of Week | orders.created_at | Staffing optimization |
| Bundling Opportunities | order_items self-join | Cross-sell strategy |

## 🛠️ Technical Details

### Dependencies
```python
from core import db, analytics
from google import genai
```

### API Endpoint
```
POST /admin/api/analyze
Content-Type: application/json
Authorization: Admin session required

{
  "question": "Analisis produk terlaris..."
}

Response:
{
  "ok": true,
  "answer": "...",
  "data_snapshot": "..."
}
```

### Error Handling
- API key missing: HTTP 503
- Data collection error: HTTP 500 with detail
- AI error: HTTP 500 with truncated error message

## 🎨 UI Features

### Chat Interface
- Bubble design dengan avatar icons
- User bubble: Gold theme (#c8a86a)
- AI bubble: Blue theme (#60a5fa)
- System bubble: Gray muted

### Sidebar KPI
Real-time metrics:
- Total Pesanan (blue)
- Total Omzet (green)
- Produk Aktif (gold)
- Stok Kritis (yellow/green)

### Suggested Questions
10 strategic questions yang di-categorize:
- Sales analysis
- Inventory management
- Customer insights
- Operational optimization

### Data Snapshot Toggle
- Expandable panel
- Monospace font untuk readability
- Shows exact data sent to AI
- Max height 260px dengan scroll

## 🚦 Future Enhancements

Potential improvements:
1. **Export Analysis**: Download PDF report
2. **Scheduled Reports**: Daily/weekly email summary
3. **Comparative Analysis**: Compare periods (this month vs last month)
4. **Predictive Analytics**: Forecast demand menggunakan ML
5. **Multi-language**: Support English for international queries
6. **Chart Visualization**: Embed charts in AI responses
7. **Custom Metrics**: User-defined KPIs to track

## 📝 Changelog

### v1.2.0 - Enhanced AI Analyst (Current)
- ✅ Created `core/analytics.py` module
- ✅ 15+ comprehensive business metrics
- ✅ Enhanced system prompt for deeper analysis
- ✅ 10 strategic suggested questions
- ✅ Increased max tokens to 1200
- ✅ Improved response format with emoji & structure

### v1.1.0 - AI Analyst Initial Release
- Basic AI analyst with simple metrics
- 6 basic suggested questions
- Simple system prompt

---

**Author**: Kiro AI Assistant  
**Date**: December 2026  
**Version**: 1.2.0
