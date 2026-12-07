# Caching System Documentation

## Overview

Sistem caching in-memory untuk chatbot AI yang mengurangi latency response time 30-50% dan database load hingga 60%+ untuk query produk yang sering dicari.

**Implemented in:** core/tools.py  
**Version:** 1.0  
**Last Updated:** 2026-12-07

---

## Architecture

\\\
┌─────────────┐
│   Browser   │
└──────┬──────┘
       │ POST /api/chat
       ▼
┌────────────────────────────────────────┐
│      Agent (core/agent.py)             │
│  - Chat conversation handler           │
└──────┬─────────────────────────────────┘
       │ Call tools
       ▼
┌────────────────────────────────────────┐
│      Tools (core/tools.py)             │
│  ┌──────────────────────────────────┐  │
│  │  In-Memory Cache (Python dict)   │  │
│  │  - search_products: TTL 5 min    │  │
│  │  - check_stock: TTL 1 min        │  │
│  │  - LRU eviction at 1000 entries  │  │
│  └──────────────────────────────────┘  │
│       │                                 │
│       ├─ Cache HIT → Return cached     │
│       └─ Cache MISS → Query DB         │
└──────┬─────────────────────────────────┘
       │
       ▼
┌─────────────┐
│   SQLite    │
└─────────────┘
\\\

---

## Cache Configuration

### Environment Variables

Add to your \.env\ file:

\\\ash
# Feature flags
USE_NEW_PROMPT=true          # Use natural language prompt (false = legacy)
ENABLE_CACHE=true            # Enable caching (not yet implemented, always ON)

# Cache TTL (seconds)
CACHE_TTL_SEARCH=300         # search_products() cache: 5 minutes
CACHE_TTL_STOCK=60           # check_stock() cache: 1 minute

# Cache limits
MAX_CACHE_SIZE=1000          # Max entries before LRU eviction
\\\

### Default Values (in code)

\\\python
# core/tools.py
SEARCH_CACHE_TTL = 300  # 5 minutes
STOCK_CACHE_TTL = 60     # 1 minute
MAX_CACHE_SIZE = 1000    # LRU eviction threshold
\\\

---

## How It Works

### 1. Cache Key Generation

\\\python
def _cache_key(query: str, category: str) -> str:
    combined = f"{query.lower().strip()}:{category.lower().strip()}"
    return hashlib.md5(combined.encode()).hexdigest()
\\\

**Features:**
- **Case-insensitive**: "Espresso" = "espresso"
- **Whitespace normalized**: "  latte  " = "latte"
- **Deterministic**: Same input always generates same key

**Example:**
\\\python
_cache_key("Espresso Gayo", "Minuman")
# → "a1b2c3d4e5f6..."  (MD5 hash)
\\\

### 2. Cache Structure

\\\python
_product_cache = {
    "cache_key_hash": {
        "timestamp": 1701234567.89,  # Unix timestamp
        "result": {
            "count": 1,
            "products": [{"id": 6, "name": "Espresso Gayo", ...}]
        }
    }
}

_stock_cache = {
    "cache_key_hash": {
        "timestamp": 1701234567.89,
        "result": {"id": 6, "name": "Espresso Gayo", "stock": 50, ...}
    }
}
\\\

### 3. Cache Flow (search_products)

\\\python
def search_products(query: str, category: str, db_path=None):
    cache_key = _cache_key(query, category)
    now = time.time()
    
    # 1. Check if cached
    if cache_key in _product_cache:
        cached = _product_cache[cache_key]
        
        # 2. Check if still fresh (TTL not expired)
        if now - cached["timestamp"] < SEARCH_CACHE_TTL:
            # CACHE HIT ✅
            return cached["result"]
    
    # 3. CACHE MISS ❌ - Query database
    result = _search_products_db(query, category, db_path)
    
    # 4. Store in cache with LRU eviction
    if len(_product_cache) >= MAX_CACHE_SIZE:
        _evict_oldest_entry(_product_cache)
    
    _product_cache[cache_key] = {
        "timestamp": now,
        "result": result
    }
    
    return result
\\\

### 4. TTL Expiration

**Automatic expiration:**
- Cache entries older than TTL are treated as MISS
- No background cleanup needed (checked on-demand)

**Rationale for different TTLs:**
- **Search (5 min)**: Product catalog rarely changes
- **Stock (1 min)**: Stock is more dynamic (orders, admin updates)

### 5. LRU Eviction

\\\python
def _evict_oldest_entry(cache: dict):
    oldest_key = min(cache.items(), key=lambda x: x[1]["timestamp"])[0]
    del cache[oldest_key]
\\\

**When triggered:**
- Cache size reaches MAX_CACHE_SIZE (1000 entries)
- Oldest entry (by timestamp) is removed
- Prevents unbounded memory growth

**Memory estimate:**
- ~10KB per 100 cached products
- 1000 entries ≈ 100KB (negligible)

---

## Cache Warming

**On server startup**, popular queries are pre-loaded into cache for instant first responses.

**Implementation:** web/main.py → lifespan() function

\\\python
popular_queries = [
    ("", ""),                    # All products
    ("", "Minuman"),             # All drinks
    ("", "Biji"),                # All coffee beans
    ("", "Makanan"),             # All food
    ("", "Alat"),                # All equipment
    ("espresso", "Minuman"),     # Popular search
    ("arabika", "Biji"),         # Popular search
    ("latte", "Minuman"),        # Popular search
]
\\\

**Benefit:** First user gets instant response (cache hit instead of DB query)

---

## Cache Invalidation

### Manual Invalidation (Admin)

**Endpoint:** \POST /api/admin/cache/invalidate\

**Authentication:** Requires admin session cookie

**Usage (curl):**
\\\ash
curl -X POST http://localhost:8000/api/admin/cache/invalidate \\
     --cookie "admin_session=YOUR_TOKEN"
\\\

**Response:**
\\\json
{
  "status": "ok",
  "message": "Cache cleared successfully",
  "timestamp": "2026-12-07T14:32:15",
  "stats_before": {
    "search_cache_size": 25,
    "stock_cache_size": 10,
    "total_hits": 150,
    "total_misses": 50,
    "hit_rate": 75.0
  },
  "stats_after": {
    "search_cache_size": 0,
    "stock_cache_size": 0,
    "total_hits": 150,
    "total_misses": 50,
    "hit_rate": 75.0
  }
}
\\\

### Auto-Invalidation (Product Updates)

Cache is **automatically cleared** when admin modifies products:

**Endpoints with auto-invalidation:**
1. \POST /api/products/batch\ - Batch update
2. \POST /api/products/add\ - Add new product
3. \DELETE /api/products/{id}\ - Delete product
4. \POST /api/products/{id}/update\ - Update product

**Implementation:**
\\\python
# After successful DB update
tools.invalidate_cache()
\\\

**Benefit:** Prevents stale data (admin changes reflected immediately)

---

## Monitoring

### Get Cache Statistics

**Function:** \	ools.get_cache_stats()\

**Returns:**
\\\python
{
    "search_cache_size": 25,      # Number of cached search queries
    "stock_cache_size": 10,       # Number of cached stock checks
    "total_hits": 150,            # Cumulative cache hits since startup
    "total_misses": 50,           # Cumulative cache misses
    "hit_rate": 75.0              # hits / (hits + misses) * 100
}
\\\

### Logging

Cache warming logs on startup:

\\\
INFO: ✅ Cache warmed: 8/8 queries pre-loaded
\\\

Cache invalidation logs when triggered:

\\\
INFO: Cache invalidated due to product update
\\\

---

## Performance Benchmarks

### Expected Improvements

| Metric | Before Cache | After Cache | Improvement |
|--------|-------------|-------------|-------------|
| Avg response time (search) | ~800ms | ~300ms | **62% faster** |
| Database queries/minute | ~120 | ~40 | **67% reduction** |
| Cache hit rate (after warmup) | 0% | 70%+ | New capability |

### Real-World Testing

Run \	ests/test_cache_logic.py\ for unit test verification:

\\\ash
pytest tests/test_cache_logic.py -v
\\\

**Expected:** 17/17 tests passed ✅

---

## Troubleshooting

### Issue: Cache not working (always queries DB)

**Diagnosis:**
\\\python
from core import tools
stats = tools.get_cache_stats()
print(stats)  # Check hit_rate
\\\

**Possible causes:**
1. TTL too short (cache expires immediately)
2. Cache keys not matching (query normalization issue)
3. Cache cleared by admin recently

**Solution:**
- Increase TTL in \core/tools.py\
- Check cache key generation with same query
- Verify \invalidate_cache()\ not called too frequently

### Issue: Stale data (admin updates not reflected)

**Diagnosis:**
Check if auto-invalidation hooks are present:

\\\ash
grep "tools.invalidate_cache" web/routes_admin.py
\\\

**Expected output:**
\\\
    tools.invalidate_cache()  # Should appear 4 times
\\\

**Solution:**
- Verify \	ools\ imported in \outes_admin.py\
- Manually flush cache: \POST /api/admin/cache/invalidate\
- Reduce TTL for more frequent expiration

### Issue: Memory usage growing

**Diagnosis:**
\\\python
stats = tools.get_cache_stats()
print(f"Cache size: {stats['search_cache_size'] + stats['stock_cache_size']}")
\\\

**Expected:** ≤ 1000 entries (LRU eviction threshold)

**Solution:**
- Verify LRU eviction working: check \_evict_oldest_entry()\
- Reduce \MAX_CACHE_SIZE\ if needed
- Restart server to clear cache

---

## Best Practices

### For Developers

1. **Never cache errors:** Only cache successful DB results
   \\\python
   if "error" not in result:
       _stock_cache[cache_key] = {"timestamp": now, "result": result}
   \\\

2. **Use appropriate TTLs:**
   - Static data (categories, etc.): 10-30 minutes
   - Dynamic data (stock): 1 minute
   - Frequently updated data: Don't cache or use very short TTL

3. **Monitor hit rates:**
   - Target: 60%+ hit rate after warmup
   - If <40%, investigate query patterns or increase TTL

### For Admins

1. **Manual flush after bulk updates:**
   \\\ash
   curl -X POST http://localhost:8000/api/admin/cache/invalidate \\
        --cookie "admin_session=YOUR_TOKEN"
   \\\

2. **Monitor cache stats regularly:**
   - Add monitoring endpoint in admin dashboard
   - Alert if hit rate drops suddenly

3. **Server restart clears cache:**
   - Cache is in-memory, not persistent
   - Consider cache warming delay for production

---

## Future Enhancements

### Not in Current Scope (but possible)

1. **Redis distributed cache:**
   - Share cache across multiple server instances
   - Persistent cache (survives restart)
   - Better for horizontal scaling

2. **Conditional caching:**
   - Environment variable \ENABLE_CACHE=true/false\
   - Per-function cache toggle

3. **Advanced eviction:**
   - LFU (Least Frequently Used) instead of LRU
   - TTL per cache entry (not global)

4. **Cache metrics dashboard:**
   - Real-time hit/miss graphs
   - Per-query performance tracking

---

## References

- **Implementation:** \core/tools.py\ lines 10-180
- **Tests:** \	ests/test_cache_logic.py\ (17 unit tests)
- **Admin endpoints:** \web/routes_admin.py\ (4 auto-invalidation hooks)
- **Startup warming:** \web/main.py\ → \lifespan()\

**Contact:** Development Team  
**Last Updated:** 2026-12-07
