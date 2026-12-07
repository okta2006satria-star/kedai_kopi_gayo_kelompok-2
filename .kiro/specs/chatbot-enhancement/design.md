# Chatbot AI Enhancement: Respons Natural & Caching

## Overview

Enhancement untuk sistem chatbot AI Kedai Kopi Gayo dengan fokus pada:
1. **Prompt Engineering**: Meningkatkan kualitas respons agar lebih natural, ramah, dan sesuai persona brand
2. **Response Caching**: Implementasi in-memory cache untuk hasil pencarian produk guna mengurangi latency dan load database

**Tujuan Bisnis:**
- Meningkatkan engagement user dengan percakapan yang lebih manusiawi
- Mengurangi response time 30-50% untuk query produk yang sering dicari
- Mengurangi beban database server tanpa mengubah arsitektur eksisting

**Scope:**
- File yang dimodifikasi: core/prompts.py, core/tools.py, web/routes_api.py
- Backward compatible: tidak ada breaking changes
- Deployment: gradual rollout dengan A/B testing capability

## Architecture

### Current Architecture (Before Enhancement)

\\\
┌─────────────┐
│   Browser   │
└──────┬──────┘
       │ POST /api/chat
       ▼
┌────────────────────────────────────────┐
│      FastAPI Server (routes_api.py)    │
│  - Rate limiting: 10 req/60s           │
│  - Session management via cookie       │
└──────┬─────────────────────────────────┘
       │
       ▼
┌────────────────────────────────────────┐
│      Agent (core/agent.py)             │
│  - Session state machine               │
│  - Tool execution                      │
└──────┬─────────────────────────────────┘
       │
       ├─► LLM (Ollama/Gemini)
       │   └─► SYSTEM_PROMPT (prompts.py)
       │
       └─► Tools (core/tools.py)
           ├─► search_products() ──┐
           ├─► check_stock()       │
           └─► validate_order()    │
                                   ▼
                            ┌─────────────┐
                            │   SQLite    │
                            │  (db.py)    │
                            └─────────────┘
\\\

**Bottlenecks Identified:**
1. SYSTEM_PROMPT terlalu formal/robotic → user experience kurang engaging
2. Setiap search_products() call langsung query SQLite → repeated queries slow
3. Tidak ada caching layer → unnecessary database load

### Enhanced Architecture (After Implementation)

\\\
┌─────────────┐
│   Browser   │
└──────┬──────┘
       │ POST /api/chat
       ▼
┌────────────────────────────────────────┐
│      FastAPI Server (routes_api.py)    │
│  - Rate limiting: 10 req/60s           │
│  - Session management via cookie       │
│  - Cache warming on startup ◄── NEW   │
└──────┬─────────────────────────────────┘
       │
       ▼
┌────────────────────────────────────────┐
│      Agent (core/agent.py)             │
│  - Session state machine               │
│  - Tool execution                      │
└──────┬─────────────────────────────────┘
       │
       ├─► LLM (Ollama/Gemini)
       │   └─► NEW SYSTEM_PROMPT ◄── ENHANCED
       │       ├─ Natural tone
       │       ├─ Persona: Barista Gayo
       │       └─ Error handling examples
       │
       └─► Tools (core/tools.py)
           ├─► search_products() ──┐
           │   ├─ Check cache ◄── NEW
           │   ├─ Return cached (if fresh)
           │   └─ Query DB (if miss)
           │       └─ Store in cache
           │
           ├─► check_stock()       │
           └─► validate_order()    │
                                   ▼
                     ┌─────────────────────────┐
                     │  In-Memory Cache ◄── NEW│
                     │  - TTL: 5 min (search)  │
                     │  - TTL: 1 min (stock)   │
                     │  - LRU eviction         │
                     └─────────────────────────┘
                                   │
                                   ▼
                            ┌─────────────┐
                            │   SQLite    │
                            │  (db.py)    │
                            └─────────────┘
\\\

**Key Changes:**
1. **Prompt Layer**: Rewrite SYSTEM_PROMPT dengan natural language & persona
2. **Caching Layer**: In-memory cache di tools.py dengan TTL strategy
3. **Startup Optimization**: Pre-load popular products saat server start

## Components and Interfaces

### Component 1: Enhanced System Prompt

**File:** core/prompts.py

**Interface:**
\\\python
# Public constant (unchanged interface)
SYSTEM_PROMPT: str = "..."  # Content changed, interface same
\\\

**New Content Structure:**
\\\markdown
# SYSTEM_PROMPT (new content)

## Identitas & Persona
- Anda adalah barista Kedai Kopi Gayo
- Lokasi: Aceh Tengah, dataran tinggi Takengon
- Kepribadian: Hangat, informatif, antusias tentang kopi
- Tone: Natural, bukan robotic

## Knowledge Base
- 20 produk: 8 Biji, 8 Minuman, 4 Makanan, 3 Alat
- Signature: Kopi Gayo Arabika (Rp 75k, medium roast)
- Proses: Washed, Natural, Honey dari ketinggian 1400-1600 mdpl

## Response Guidelines
1. Pembuka ramah (variasi berdasarkan context)
2. Jawab pertanyaan dengan info detail tapi tidak menggurui
3. Jika user bingung, tawarkan opsi kategori
4. Error? Berikan suggestion, bukan "Produk tidak ditemukan"

## Order Flow (5-Step, unchanged)
[... existing flow logic ...]

## Tool Calling Rules (unchanged)
[... existing tool specs ...]

## Examples (NEW)
Q: "Ada espresso?"
A: "Ada! Espresso Gayo kami Rp 18.000, single shot bertekanan tinggi dengan krema emas. Strong dan syrupy. Mau pesan berapa?"

Q: "mau pesan kopi enak"
A: "Wah, semua kopi kami enak! 😄 Tapi preferensi beda-beda nih. Kamu suka yang:
1️⃣ Strong & bold (espresso-based)
2️⃣ Creamy & smooth (latte/cappuccino)
3️⃣ Biji untuk seduh sendiri di rumah?"
\\\

**Dependencies:**
- None (pure string constant)

**Testing:**
- Manual testing: Bandingkan respons old vs new prompt
- A/B testing: Deploy ke 50% traffic, measure engagement

---

### Component 2: Product Search Cache

**File:** core/tools.py

**New Module-Level State:**
\\\python
# In-memory cache (module-level)
_product_cache: dict[str, dict] = {}
_stock_cache: dict[str, dict] = {}

# Configuration
SEARCH_CACHE_TTL = 300  # 5 minutes
STOCK_CACHE_TTL = 60     # 1 minute
MAX_CACHE_SIZE = 1000    # LRU eviction threshold
\\\

**Modified Interface:**
\\\python
# PUBLIC API (unchanged signature, enhanced implementation)
def search_products(query: str, category: str = "", db_path: str | None = None) -> dict:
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
    pass

# NEW API
def invalidate_cache() -> None:
    """Clear all product and stock cache.
    
    Called when:
    - Admin updates products via dashboard
    - Manual flush via admin API endpoint
    """
    pass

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
    pass
\\\

**Internal Implementation:**
\\\python
def _cache_key(query: str, category: str) -> str:
    """Generate deterministic cache key."""
    combined = f"{query.lower().strip()}:{category.lower().strip()}"
    return hashlib.md5(combined.encode()).hexdigest()

def _search_products_db(query: str, category: str, db_path: str | None) -> dict:
    """Original implementation moved to private function."""
    # ... existing SQLite query logic ...
    pass

def search_products(query: str, category: str = "", db_path: str | None = None) -> dict:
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
\\\

**Dependencies:**
- hashlib (stdlib)
- 	ime (stdlib)
- core.db (existing)

**Thread Safety:**
- Current implementation: NOT thread-safe (single-threaded FastAPI worker assumption)
- For production with multiple workers: Use 	hreading.Lock() or Redis

**Testing:**
- Unit test: Mock database, verify cache hit/miss
- Integration test: Verify TTL expiration after 5 minutes
- Performance test: Benchmark response time before/after

---

### Component 3: Cache Warming & Admin Endpoint

**File:** web/routes_api.py

**Startup Event Handler:**
\\\python
@app.on_event("startup")
async def warmup_cache():
    """Pre-load popular products into cache on server startup.
    
    Strategy:
    - Load all products once (category-less search)
    - Load each category separately
    - Primes cache with most common queries
    """
    from core import tools
    
    # Warm cache with common queries
    popular_queries = [
        ("", ""),                    # All products
        ("", "Minuman"),             # All drinks
        ("", "Biji"),                # All coffee beans
        ("espresso", "Minuman"),     # Popular search
        ("arabika", "Biji"),         # Popular search
    ]
    
    for query, category in popular_queries:
        tools.search_products(query, category)
    
    logger.info(f"Cache warmed with {len(popular_queries)} queries")
\\\

**New Admin Endpoint:**
\\\python
@router.post("/api/admin/cache/invalidate")
@rate_limit
async def invalidate_product_cache(request: Request):
    """Admin endpoint to manually flush product cache.
    
    Use cases:
    - After bulk product update
    - After price change
    - Troubleshooting stale data
    
    Auth: Requires admin session cookie
    
    Response:
        {"status": "ok", "message": "Cache invalidated", "stats": {...}}
    """
    from web import deps
    from core import tools
    
    # Auth check
    cookie = request.cookies.get(deps.SESSION_COOKIE)
    if not deps.verify_admin_token(cookie):
        return {"status": "error", "message": "Unauthorized"}
    
    # Get stats before clearing
    stats_before = tools.get_cache_stats()
    
    # Invalidate
    tools.invalidate_cache()
    
    return {
        "status": "ok",
        "message": "Cache cleared successfully",
        "stats_before": stats_before
    }
\\\

**Dependencies:**
- core.tools (modified)
- web.deps (existing admin auth)

**Testing:**
- Startup test: Verify cache populated after server boot
- Admin endpoint test: Verify auth required + cache cleared

## Data Models

### Cache Entry Structure

\\\python
# Type definitions (for documentation, not runtime)
CacheEntry = {
    "timestamp": float,      # Unix timestamp when cached
    "result": SearchResult   # Original function return value
}

SearchResult = {
    "count": int,
    "products": List[Product]
}

Product = {
    "id": int,
    "name": str,
    "category": str,
    "price": int,
    "stock": int,
    "description": str,
    "image_url": str,
    "tasting_notes": str,
    "ai_context": str,
    # ... other fields from database
}
\\\

**Cache Key Format:**
- Type: str (hex digest)
- Generation: MD5(lowercase_query + ":" + lowercase_category)
- Example: "3f8d9e2a..."  for query="espresso", category="Minuman"

**Cache Statistics:**
\\\python
CacheStats = {
    "search_cache_size": int,    # Number of cached search queries
    "stock_cache_size": int,     # Number of cached stock checks
    "total_hits": int,           # Cumulative cache hits since startup
    "total_misses": int,         # Cumulative cache misses
    "hit_rate": float,           # hits / (hits + misses) * 100
    "memory_estimate_kb": float  # Rough estimate of cache memory usage
}
\\\

### Existing Data Models (Unchanged)

**Session State:**
\\\python
@dataclass
class Session:
    id: str
    history: list
    pending: dict | None
    msg_count: int
    orders_made: int
    last_ts: float
    flow_state: str | None           # "category_selection", etc.
    selected_category: str | None    # "Biji", "Minuman", etc.
\\\

**Agent Reply:**
\\\python
@dataclass
class AgentReply:
    text: str                # LLM generated response
    tool_calls: list         # [{"name", "args", "ok"}]
    pending: dict | None     # Draft order awaiting confirmation
    order: dict | None       # Confirmed order
\\\

## Correctness Properties

### Property 1: Cache Freshness
**Invariant:** Cached data never older than TTL
\\\python
# For all cache entries:
assert (current_time - entry["timestamp"]) < CACHE_TTL
\\\

**Enforcement:**
- Check on every cache read
- Expired entries treated as cache miss
- Background cleanup task (optional): Prune expired entries every 10 minutes

### Property 2: Cache Consistency
**Invariant:** Cache invalidation propagates correctly
\\\python
# After admin updates product:
invalidate_cache()
# Next search MUST reflect new data:
assert search_products("updated_product")["products"][0]["price"] == new_price
\\\

**Testing:**
1. Update product in database
2. Call invalidate_cache()
3. Query product
4. Verify new data returned (not stale cache)

### Property 3: Order Flow Integrity (Unchanged)
**Invariant:** Caching never affects order accuracy
\\\python
# Validation and commit use real-time data:
validate_order() -> always queries fresh stock
commit_order() -> transactional stock update
\\\

**Guarantee:**
- search_products() can be cached (read-only)
- check_stock() cached with 1-min TTL (fresher data)
- alidate_order() and commit_order() NEVER cached

### Property 4: Prompt Determinism
**Invariant:** New prompt produces valid tool calls
\\\python
# For all valid user inputs:
response = llm.generate(SYSTEM_PROMPT, user_message)
# response.tool_calls MUST be parseable and in ALLOWED_TOOLS
assert all(tc["name"] in ALLOWED_TOOLS for tc in response.tool_calls)
\\\

**Testing:**
- Regression test suite: 50 sample conversations
- Verify tool calling accuracy >= 95%
- Compare old prompt vs new prompt accuracy

## Error Handling

### Error Scenario 1: Cache Corruption
**Trigger:** Python exception during cache read (e.g., corrupted pickle data)

**Handling:**
\\\python
def search_products(query, category, db_path):
    try:
        # Try cache
        cached = _get_from_cache(cache_key)
        return cached
    except Exception as e:
        logger.warning(f"Cache read error: {e}")
        # Fallback to database (graceful degradation)
        return _search_products_db(query, category, db_path)
\\\

**Result:** System continues working, cache auto-heals on next write

### Error Scenario 2: Memory Overflow
**Trigger:** Cache grows beyond MAX_CACHE_SIZE (1000 entries)

**Handling:**
\\\python
if len(_product_cache) >= MAX_CACHE_SIZE:
    # LRU eviction: Remove oldest entry
    oldest_key = min(_product_cache.items(), key=lambda x: x[1]["timestamp"])[0]
    del _product_cache[oldest_key]
    logger.info(f"Cache eviction: removed {oldest_key}")
\\\

**Result:** Bounded memory usage, oldest/least-used entries evicted

### Error Scenario 3: LLM Generates Invalid Tone
**Trigger:** New prompt causes LLM to be too casual/unprofessional

**Handling:**
1. **Detection:** A/B testing metrics (user feedback, session duration)
2. **Mitigation:** Rollback to old prompt via feature flag
3. **Iteration:** Adjust prompt tone, re-test

**Rollback Mechanism:**
\\\python
# core/prompts.py
USE_NEW_PROMPT = os.getenv("USE_NEW_PROMPT", "true").lower() == "true"

if USE_NEW_PROMPT:
    SYSTEM_PROMPT = NEW_SYSTEM_PROMPT
else:
    SYSTEM_PROMPT = LEGACY_SYSTEM_PROMPT
\\\

### Error Scenario 4: Admin Forgets to Invalidate Cache
**Trigger:** Admin updates product price, but cache still returns old price

**Prevention:**
1. **Auto-invalidation:** Hook into product update endpoint to auto-flush cache
2. **Admin reminder:** Dashboard shows "Cache last cleared: X minutes ago"
3. **Short TTL:** 5-minute TTL means max staleness is 5 minutes

**Implementation (Auto-Invalidation):**
\\\python
# web/routes_admin.py (admin product update endpoint)
@router.post("/admin/products/update")
async def update_product(...):
    # Update database
    db.update_product(product_id, new_data)
    
    # Auto-invalidate cache
    from core import tools
    tools.invalidate_cache()
    
    return {"status": "ok"}
\\\

## Testing Strategy

### Unit Tests

**Test File:** 	ests/test_tools_cache.py

\\\python
def test_cache_hit():
    """Verify cache returns same result without DB query."""
    # First call: cache miss
    result1 = search_products("espresso", "Minuman")
    
    # Mock database to verify no second query
    with patch('core.tools._search_products_db') as mock_db:
        # Second call: should be cache hit
        result2 = search_products("espresso", "Minuman")
        assert result1 == result2
        mock_db.assert_not_called()  # No DB query

def test_cache_expiration():
    """Verify cache expires after TTL."""
    # Cache a result
    result1 = search_products("latte", "Minuman")
    
    # Fast-forward time
    with patch('time.time', return_value=time.time() + 400):  # 6 min > 5 min TTL
        # Should query DB again
        result2 = search_products("latte", "Minuman")
        # Result may be same, but DB was queried again
    
def test_cache_invalidation():
    """Verify manual cache flush works."""
    # Populate cache
    search_products("arabika", "Biji")
    assert len(_product_cache) > 0
    
    # Invalidate
    invalidate_cache()
    assert len(_product_cache) == 0

def test_lru_eviction():
    """Verify cache evicts oldest entry when full."""
    # Fill cache to MAX_SIZE
    for i in range(1001):
        search_products(f"product_{i}", "")
    
    # Cache should have exactly MAX_SIZE entries
    assert len(_product_cache) == MAX_CACHE_SIZE
\\\

### Integration Tests

**Test File:** 	ests/test_chat_integration.py

\\\python
def test_chat_with_cache():
    """End-to-end test: user chat → cached response."""
    client = TestClient(app)
    
    # First request: cache miss
    resp1 = client.post("/api/chat", json={"message": "ada espresso?"})
    assert resp1.status_code == 200
    
    # Second request: cache hit (faster)
    start = time.time()
    resp2 = client.post("/api/chat", json={"message": "ada espresso?"})
    duration = time.time() - start
    
    assert resp2.status_code == 200
    assert duration < 0.5  # Should be fast due to cache

def test_prompt_quality():
    """Verify new prompt generates natural responses."""
    client = TestClient(app)
    
    test_cases = [
        ("ada kopi?", ["Minuman", "Biji", "menu"]),  # Should offer options
        ("pesan espresso", ["Rp", "18000"]),         # Should mention price
        ("produk xyz", ["tidak", "punya", "mungkin"]) # Should suggest alternatives
    ]
    
    for user_msg, expected_keywords in test_cases:
        resp = client.post("/api/chat", json={"message": user_msg})
        reply = resp.json()["reply"].lower()
        
        # Check if response contains expected keywords
        assert any(kw in reply for kw in expected_keywords)
\\\

### Performance Tests

**Test File:** 	ests/test_performance.py

\\\python
def test_cache_performance_improvement():
    """Benchmark: cache should reduce response time by 30%+."""
    # Baseline: no cache (fresh DB)
    invalidate_cache()
    times_no_cache = []
    for _ in range(10):
        start = time.time()
        search_products("arabika", "Biji")
        times_no_cache.append(time.time() - start)
    
    # With cache
    times_with_cache = []
    for _ in range(10):
        start = time.time()
        search_products("arabika", "Biji")  # Same query, should hit cache
        times_with_cache.append(time.time() - start)
    
    avg_no_cache = sum(times_no_cache) / len(times_no_cache)
    avg_with_cache = sum(times_with_cache) / len(times_with_cache)
    
    improvement = (avg_no_cache - avg_with_cache) / avg_no_cache * 100
    
    assert improvement >= 30, f"Cache only improved {improvement:.1f}%, expected >= 30%"
\\\

### A/B Testing Strategy

**Setup:**
\\\python
# web/routes_api.py
def get_system_prompt(session_id: str) -> str:
    """Return prompt based on A/B bucket."""
    # Hash session ID to deterministic bucket
    bucket = int(hashlib.md5(session_id.encode()).hexdigest()[:8], 16) % 100
    
    if bucket < 50:
        # Group A: Old prompt
        return LEGACY_SYSTEM_PROMPT
    else:
        # Group B: New prompt
        return NEW_SYSTEM_PROMPT
\\\

**Metrics to Track:**
- Session duration (longer = more engaged)
- Messages per session (higher = more natural conversation)
- Order conversion rate (should NOT decrease)
- User feedback survey (optional popup after session)

**Success Criteria:**
- Group B (new prompt) has >= same conversion rate as Group A
- Group B has >= 10% longer session duration OR higher messages/session
- No increase in error rate (failed orders)

---

**Document Status:** Ready for Review  
**Next Step:** Approval → Generate tasks.md → Implementation
