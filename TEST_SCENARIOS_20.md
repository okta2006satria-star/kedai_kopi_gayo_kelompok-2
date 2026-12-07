# 20 Test Scenarios - Chatbot AI Enhancement

**Version:** v1.1.0  
**Date:** 2026-12-07  
**Purpose:** Manual testing untuk validate natural language prompt & caching performance

---

## Test Environment Setup

### Prerequisites
1. Server running: \python -m uvicorn web.main:app --reload\
2. Database initialized: \kedai.db\ exists
3. Environment variable: \USE_NEW_PROMPT=true\

### Success Criteria
- ✅ Response natural (bukan robotic)
- ✅ Cache hit untuk query berulang
- ✅ Response time < 500ms untuk cached queries
- ✅ No errors in console/logs

---

## Scenario Group 1: Natural Language Response (10 scenarios)

### Scenario 1: Greeting & Welcome
**User Input:** "halo"

**Expected Behavior:**
- Response ramah dengan persona barista
- Menyebutkan Kedai Kopi Gayo
- Menawarkan bantuan natural (bukan menu formal)

**Example Expected Response:**
> "Halo! Saya barista virtual Kedai Kopi Gayo ☕ Mau tanya tentang kopi Gayo, lihat menu, atau langsung pesan?"

**Success Rate:** ✅ PASS / ❌ FAIL

**Notes:**
_____________________________________________

---

### Scenario 2: Product Inquiry (Exists)
**User Input:** "ada espresso?"

**Expected Behavior:**
- Natural affirmative response
- Include price & description
- Engaging tone (not "Produk ditemukan")

**Example Expected Response:**
> "Ada dong! Espresso Gayo kami Rp18.000, single shot pakai mesin bertekanan tinggi. Krema emasnya tebal, rasanya strong dan syrupy. Mau pesan berapa?"

**Cache Behavior:**
- First call: Cache MISS → Query DB
- Second call: Cache HIT → No DB query (faster)

**Success Rate:** ✅ PASS / ❌ FAIL

**Notes:**
_____________________________________________

---

### Scenario 3: Product Inquiry (Not Exists)
**User Input:** "ada kopi robusta?"

**Expected Behavior:**
- Polite "not available" message
- Suggest alternatives (Arabika)
- Explain why Arabika is good (body, taste)

**Example Expected Response:**
> "Wah, kami spesialis Arabika nih, jadi robusta belum ada. Tapi Arabika Gayo kami punya body tebal kok, nggak kalah strong! Mau coba yang Natural Process? Rasanya bold banget, body-nya heavy kayak robusta."

**Success Rate:** ✅ PASS / ❌ FAIL

**Notes:**
_____________________________________________

---

### Scenario 4: Vague Request
**User Input:** "mau pesan kopi enak"

**Expected Behavior:**
- Ask preferences warmly (not formal list)
- Offer options with personality
- Use emojis appropriately

**Example Expected Response:**
> "Wah, semua kopi kami enak sih! 😄 Tapi preferensi orang kan beda-beda ya. Kamu sukanya yang gimana?
> 1️⃣ Strong & bold (espresso-based kayak Espresso, Americano)
> 2️⃣ Creamy & smooth (latte, cappuccino yang milky)
> 3️⃣ Biji kopi untuk seduh sendiri di rumah?"

**Success Rate:** ✅ PASS / ❌ FAIL

**Notes:**
_____________________________________________

---

### Scenario 5: Category Browsing
**User Input:** "mau liat menu minuman"

**Expected Behavior:**
- Call search_products with category="Minuman"
- Display all drinks with prices
- Natural invitation to order

**Example Expected Response:**
> "Ini daftar minuman kami:
> 1. Espresso Gayo - Rp18.000 (stok: 80)
> 2. Americano Gayo - Rp20.000 (stok: 80)
> 3. Kopi Susu Gayo - Rp22.000 (stok: 60) [Favorit]
> ...
> Mau pesan yang mana?"

**Cache Behavior:**
- Should cache the full category search
- Repeat query = instant response

**Success Rate:** ✅ PASS / ❌ FAIL

**Notes:**
_____________________________________________

---

### Scenario 6: Direct Order (Complete Info)
**User Input:** "1 Espresso Gayo atas nama Budi"

**Expected Behavior:**
- Detect complete order info
- Skip category flow (direct to validation)
- Create draft order
- Show confirmation button

**Example Expected Response:**
> "📋 Draf pesanan atas nama Budi:
> - 1x Espresso Gayo (Rp18.000)
> Total: Rp18.000
> 
> [✅ Konfirmasi Pesanan] button
> 
> Atau balas 'ya' untuk konfirmasi!"

**Success Rate:** ✅ PASS / ❌ FAIL

**Notes:**
_____________________________________________

---

### Scenario 7: Order Without Name
**User Input:** "pesan 2 latte"

**Expected Behavior:**
- Detect product & quantity
- Ask for customer name naturally (not formal)

**Example Expected Response:**
> "Baik, 2 Latte Gayo (Rp24.000 × 2 = Rp48.000, stok tersedia). Pesanan ini atas nama siapa?"

**Success Rate:** ✅ PASS / ❌ FAIL

**Notes:**
_____________________________________________

---

### Scenario 8: Stock Inquiry
**User Input:** "stok arabika berapa?"

**Expected Behavior:**
- Call check_stock tool
- Natural response with stock info
- Invite to order if available

**Example Expected Response:**
> "Kopi Gayo Arabika 250g kami masih ada 40 unit nih. Harganya Rp75.000. Mau pesan?"

**Cache Behavior:**
- First call: Cache MISS
- Second call within 1 min: Cache HIT

**Success Rate:** ✅ PASS / ❌ FAIL

**Notes:**
_____________________________________________

---

### Scenario 9: Out of Stock Handling
**User Input:** "pesan 100 espresso"

**Expected Behavior:**
- Check stock (assume stock < 100)
- Polite "not enough stock" message
- Suggest reduced quantity

**Example Expected Response:**
> "Waduh, Espresso Gayo kami stoknya cuma 80 nih. Mau ambil 80 aja, atau kurangin jumlahnya?"

**Success Rate:** ✅ PASS / ❌ FAIL

**Notes:**
_____________________________________________

---

### Scenario 10: Recommendation Request
**User Input:** "kopi apa yang paling enak buat pemula?"

**Expected Behavior:**
- Provide personalized recommendation
- Explain why it's good for beginners
- Natural, helpful tone (like a friend)

**Example Expected Response:**
> "Kalau baru mulai suka kopi, saya rekomendasikan Latte atau Cappuccino deh. Susunya bikin rasanya lebih lembut, nggak terlalu strong. Atau kalau mau coba biji kopi, ambil yang Washed Process — rasanya clean, nggak terlalu kompleks, cocok buat kenalan sama kopi Gayo. Mau coba yang mana?"

**Success Rate:** ✅ PASS / ❌ FAIL

**Notes:**
_____________________________________________

---

## Scenario Group 2: Caching Performance (10 scenarios)

### Scenario 11: Cache Hit - Repeated Search
**Test Steps:**
1. Search "espresso" (first time)
2. Search "espresso" (second time within 5 min)

**Expected Behavior:**
- First call: ~800ms (DB query)
- Second call: ~300ms or less (cache hit)
- Response identical for both

**Measurement:**
- Response time 1: ______ ms
- Response time 2: ______ ms
- Improvement: ______ %

**Success Criteria:** 
- Second call ≥ 30% faster
- Cache hit logged in stats

**Success Rate:** ✅ PASS / ❌ FAIL

**Notes:**
_____________________________________________

---

### Scenario 12: Cache Expiration (TTL)
**Test Steps:**
1. Search "latte"
2. Wait 6 minutes (past TTL)
3. Search "latte" again

**Expected Behavior:**
- First call: Cache MISS
- After 6 min: Cache MISS again (expired)
- Both query database

**Verification:**
\\\python
from core import tools
stats = tools.get_cache_stats()
print(stats["total_misses"])  # Should be 2
\\\

**Success Rate:** ✅ PASS / ❌ FAIL

**Notes:**
_____________________________________________

---

### Scenario 13: Cache Miss - Different Queries
**Test Steps:**
1. Search "espresso"
2. Search "latte"
3. Search "arabika"

**Expected Behavior:**
- All 3 are cache MISS (different queries)
- Each queries database
- All stored in cache

**Verification:**
\\\python
stats = tools.get_cache_stats()
print(stats["search_cache_size"])  # Should be 3
print(stats["total_misses"])       # Should be 3
\\\

**Success Rate:** ✅ PASS / ❌ FAIL

**Notes:**
_____________________________________________

---

### Scenario 14: Cache Key Normalization
**Test Steps:**
1. Search "Espresso Gayo" (capital E)
2. Search "espresso gayo" (lowercase)
3. Search "  espresso gayo  " (with spaces)

**Expected Behavior:**
- First call: Cache MISS
- Second & third: Cache HIT (same normalized key)

**Verification:**
\\\python
stats = tools.get_cache_stats()
print(stats["total_hits"])    # Should be 2
print(stats["total_misses"])  # Should be 1
print(stats["hit_rate"])      # Should be 66.67%
\\\

**Success Rate:** ✅ PASS / ❌ FAIL

**Notes:**
_____________________________________________

---

### Scenario 15: Stock Cache (Shorter TTL)
**Test Steps:**
1. Check stock "Espresso Gayo"
2. Check stock "Espresso Gayo" (within 1 min)
3. Wait 90 seconds
4. Check stock "Espresso Gayo" again

**Expected Behavior:**
- Call 1: Cache MISS
- Call 2: Cache HIT (within 1 min TTL)
- Call 4: Cache MISS (expired after 90s)

**Success Rate:** ✅ PASS / ❌ FAIL

**Notes:**
_____________________________________________

---

### Scenario 16: Cache Warming on Startup
**Test Steps:**
1. Restart server
2. Check server logs

**Expected Log:**
\\\
INFO: ✅ Cache warmed: 8/8 queries pre-loaded
\\\

**Expected Behavior:**
- 8 popular queries cached on startup
- First user gets instant response (cache hit)

**Verification:**
\\\python
# Immediately after startup
stats = tools.get_cache_stats()
print(stats["search_cache_size"])  # Should be ≥ 5
\\\

**Success Rate:** ✅ PASS / ❌ FAIL

**Notes:**
_____________________________________________

---

### Scenario 17: Manual Cache Invalidation (Admin)
**Test Steps:**
1. Search "espresso" (populate cache)
2. Admin: POST /api/admin/cache/invalidate
3. Search "espresso" again

**Expected Behavior:**
- Call 1: Cache MISS
- After invalidation: Cache empty
- Call 3: Cache MISS again

**Admin Request:**
\\\ash
curl -X POST http://localhost:8000/api/admin/cache/invalidate \\
     --cookie "admin_session=YOUR_TOKEN"
\\\

**Expected Response:**
\\\json
{
  "status": "ok",
  "message": "Cache cleared successfully",
  "stats_before": {"search_cache_size": 1, ...},
  "stats_after": {"search_cache_size": 0, ...}
}
\\\

**Success Rate:** ✅ PASS / ❌ FAIL

**Notes:**
_____________________________________________

---

### Scenario 18: Auto-Invalidation on Product Add
**Test Steps:**
1. Search "espresso" (populate cache)
2. Admin: Add new product via /api/products/add
3. Search "espresso" again

**Expected Behavior:**
- Call 1: Cache MISS, populate cache
- After product add: Cache auto-cleared
- Call 3: Cache MISS (new data from DB)

**Verification:**
- Check \outes_admin.py\ has \	ools.invalidate_cache()\ after insert

**Success Rate:** ✅ PASS / ❌ FAIL

**Notes:**
_____________________________________________

---

### Scenario 19: Auto-Invalidation on Product Update
**Test Steps:**
1. Search "arabika" (populate cache)
2. Admin: Update price via /api/products/batch
3. Search "arabika" again

**Expected Behavior:**
- Call 3 returns NEW price (not cached old price)
- Cache auto-cleared by update hook

**Success Rate:** ✅ PASS / ❌ FAIL

**Notes:**
_____________________________________________

---

### Scenario 20: LRU Eviction (Max Cache Size)
**Test Steps:**
1. Temporarily set MAX_CACHE_SIZE = 5 (in tools.py)
2. Search 10 different products
3. Check cache size

**Expected Behavior:**
- Cache size never exceeds 5
- Oldest entries evicted (LRU)

**Verification:**
\\\python
tools.MAX_CACHE_SIZE = 5  # Temporarily
for i in range(10):
    tools.search_products(f"product_{i}", "")

stats = tools.get_cache_stats()
print(stats["search_cache_size"])  # Should be exactly 5
\\\

**Success Rate:** ✅ PASS / ❌ FAIL

**Notes:**
_____________________________________________

---

## Summary Report

### Natural Language Response (Scenarios 1-10)

| # | Scenario | Pass | Fail | Notes |
|---|----------|------|------|-------|
| 1 | Greeting | ☐ | ☐ | |
| 2 | Product Inquiry (Exists) | ☐ | ☐ | |
| 3 | Product Inquiry (Not Exists) | ☐ | ☐ | |
| 4 | Vague Request | ☐ | ☐ | |
| 5 | Category Browsing | ☐ | ☐ | |
| 6 | Direct Order | ☐ | ☐ | |
| 7 | Order Without Name | ☐ | ☐ | |
| 8 | Stock Inquiry | ☐ | ☐ | |
| 9 | Out of Stock | ☐ | ☐ | |
| 10 | Recommendation | ☐ | ☐ | |

**Total Passed:** _____ / 10  
**Success Rate:** _____ %

---

### Caching Performance (Scenarios 11-20)

| # | Scenario | Pass | Fail | Notes |
|---|----------|------|------|-------|
| 11 | Cache Hit - Repeated Search | ☐ | ☐ | |
| 12 | Cache Expiration (TTL) | ☐ | ☐ | |
| 13 | Cache Miss - Different Queries | ☐ | ☐ | |
| 14 | Cache Key Normalization | ☐ | ☐ | |
| 15 | Stock Cache (Shorter TTL) | ☐ | ☐ | |
| 16 | Cache Warming on Startup | ☐ | ☐ | |
| 17 | Manual Cache Invalidation | ☐ | ☐ | |
| 18 | Auto-Invalidation (Add) | ☐ | ☐ | |
| 19 | Auto-Invalidation (Update) | ☐ | ☐ | |
| 20 | LRU Eviction | ☐ | ☐ | |

**Total Passed:** _____ / 10  
**Success Rate:** _____ %

---

## Overall Results

**Total Scenarios:** 20  
**Total Passed:** _____ / 20  
**Overall Success Rate:** _____ %

**Status:** 
- ✅ All scenarios passed (100%) → **PRODUCTION READY**
- ⚠️ 80-99% passed → **Minor issues, deploy with caution**
- ❌ <80% passed → **Major issues, do NOT deploy**

---

## Notes & Issues Found

### Critical Issues
_____________________________________________
_____________________________________________

### Minor Issues
_____________________________________________
_____________________________________________

### Improvement Suggestions
_____________________________________________
_____________________________________________

---

**Tested By:** _______________  
**Date:** _______________  
**Environment:** Development / Staging / Production  
**Version:** v1.1.0

**Sign-off:**
- [ ] All scenarios tested
- [ ] Issues documented
- [ ] Ready for deployment

---

**Next Steps:**
1. If all passed → Deploy to production
2. If issues found → Create bug tickets
3. Update CHANGELOG.md with test results
