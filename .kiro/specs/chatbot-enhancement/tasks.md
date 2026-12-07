# Implementation Plan: Chatbot AI Enhancement

## Overview

Enhancement chatbot AI Kedai Kopi Gayo dengan 2 fokus utama:
1. **Respons lebih natural**: Prompt engineering untuk tone ramah dan engaging
2. **Optimasi performa**: In-memory caching untuk mengurangi database load

**Total Estimasi:** ~18.5 jam (~2-3 hari kerja)  
**Priority:** High (meningkatkan UX dan performa sistem existing)

## Tasks

- [x] 1. Rewrite system prompt untuk respons natural
  - Backup old prompt ke prompts_legacy.py
  - Tulis new prompt dengan persona barista ramah dari Aceh Tengah
  - Tone: Hangat, informatif, natural (bukan robotic)
  - Tambah response examples untuk situasi umum (5+ examples)
  - Error handling helpful dengan suggestions (bukan "not found")
  - Feature flag USE_NEW_PROMPT untuk rollback via env variable
  - Manual testing dengan 10 sample conversations

- [x] 2. Implement in-memory cache untuk search_products()
  - Buat module-level cache: _product_cache = {}
  - Implement _cache_key() function (MD5 hash query+category)
  - Refactor: rename existing ke _search_products_db()
  - Wrap dengan cache check logic (TTL: 5 menit)
  - Implement invalidate_cache() untuk manual flush
  - Implement get_cache_stats() untuk monitoring (hit/miss rate)
  - Add LRU eviction ketika cache size > 1000 entries

- [x] 3. Implement cache untuk check_stock()
  - Buat module-level cache: _stock_cache = {}
  - Implement cache logic serupa search_products
  - TTL: 1 menit (stock lebih dynamic daripada produk list)
  - Update invalidate_cache() untuk clear stock cache juga
  - Stats include stock cache metrics

- [x] 4. Add cache warming saat server startup
  - Tambah @app.on_event("startup") di web/routes_api.py
  - Pre-load popular queries: all products, each category, common searches
  - Log completion: "Cache warmed with X queries"
  - Verify first user request instant (cache hit)

- [x] 5. Add admin endpoint untuk cache invalidation
  - Create POST /api/admin/cache/invalidate di 
outes_api.py
  - Require admin authentication (session cookie check)
  - Call 	ools.invalidate_cache()
  - Return cache stats before/after clearing
  - Rate limiting (reuse existing decorator)

- [x] 6. Add auto-invalidation hook di product update
  - Find admin product update endpoint di 
outes_admin.py
  - Import 	ools.invalidate_cache()
  - Call setelah successful DB update
  - Log cache invalidation event

- [x] 7. Write unit tests untuk cache logic
  - Create 	ests/test_tools_cache.py
  - Test: cache_hit (no DB query on second call)
  - Test: cache_miss (DB queried on first call)
  - Test: cache_expiration (TTL works, mock time.time)
  - Test: cache_invalidation (manual flush clears cache)
  - Test: lru_eviction (max size enforcement)
  - Test: cache_key_generation (consistent keys)
  - Mock database untuk isolasi
  - Code coverage >= 90% untuk cache logic

- [~] 8. Write integration tests untuk chat dengan cache
  - Create 	ests/test_chat_integration.py
  - Use TestClient dari FastAPI
  - Test: chat_with_cache (second request faster)
  - Test: prompt_quality (natural language responses)
  - Test: cache_across_sessions (shared cache)
  - Measure response time improvement (target: 30% faster)

- [~] 9. Performance benchmarking
  - Create 	ests/test_performance.py
  - Benchmark: 100 queries (50 unique, 50 repeated)
  - Measure: avg response time, DB queries count
  - Compare: no cache vs with cache
  - Document results di PERFORMANCE.md dengan grafik/tabel
  - Verify: >= 30% improvement, >= 60% DB query reduction

- [x] 10. Update documentation
  - Update README.md dengan caching explanation
  - Document env variable USE_NEW_PROMPT
  - Troubleshooting section
  - Create docs/CACHING.md dengan architecture diagram
  - Cache invalidation strategy documentation
  - Monitoring guide (cache stats endpoint)
  - Update CHANGELOG.md dengan version bump

- [~] 11. A/B testing setup (optional)
  - Implement prompt bucketing di 
outes_api.py
  - 50% traffic old prompt, 50% new prompt (hash session ID)
  - Log metrics: session duration, messages/session, conversion rate
  - Admin dashboard untuk view A/B metrics
  - After 1 week, compare dan decide rollout

## Task Dependency Graph

```json
{
  "waves": [
    {
      "wave": 1,
      "tasks": [1, 2],
      "description": "Core implementation - dapat parallel"
    },
    {
      "wave": 2,
      "tasks": [3, 4, 5, 6],
      "description": "Extensions dan integrations - depends on Task 2"
    },
    {
      "wave": 3,
      "tasks": [7, 8, 9],
      "description": "Testing & benchmarking - depends on Task 1 & 2"
    },
    {
      "wave": 4,
      "tasks": [10],
      "description": "Documentation - depends on all previous"
    },
    {
      "wave": 5,
      "tasks": [11],
      "description": "Optional A/B testing - depends on Task 1"
    }
  ],
  "dependencies": {
    "2": [],
    "3": [2],
    "4": [2],
    "5": [2],
    "6": [2],
    "7": [2],
    "8": [1, 2],
    "9": [2],
    "10": [1, 2, 3, 4, 5, 6, 7, 8, 9],
    "11": [1]
  }
}
```

```mermaid
graph TD
    T1[Task 1: New Prompt]
    T2[Task 2: Cache search_products]
    T3[Task 3: Cache check_stock]
    T4[Task 4: Cache warming]
    T5[Task 5: Admin endpoint]
    T6[Task 6: Auto-invalidation]
    T7[Task 7: Unit tests]
    T8[Task 8: Integration tests]
    T9[Task 9: Benchmarking]
    T10[Task 10: Documentation]
    T11[Task 11: A/B testing]

    T2 --> T3
    T2 --> T4
    T2 --> T5
    T2 --> T6
    T2 --> T7
    T1 --> T8
    T2 --> T8
    T2 --> T9
    T1 --> T10
    T2 --> T10
    T3 --> T10
    T4 --> T10
    T5 --> T10
    T6 --> T10
    T7 --> T10
    T8 --> T10
    T9 --> T10
    T1 --> T11
```**Critical Path:** T2 → T7 → T10 (Cache implementation → Testing → Docs)

**Parallelizable:**
- T1 (Prompt) dan T2 (Cache) bisa dikerjakan bersamaan (independent)
- T3, T4, T5, T6 setelah T2 selesai bisa parallel

**Sequential:**
- T7, T8 harus setelah T1 & T2 selesai (testing butuh implementation)
- T10 harus terakhir (docs butuh semua feature selesai)

## Notes

### Priority Breakdown

**High Priority (Must-have):**
- Task 1: System prompt enhancement → User experience impact langsung
- Task 2: Cache implementation → Core performance improvement
- Task 7: Unit tests → Quality assurance

**Medium Priority (Should-have):**
- Task 3: Stock cache → Additional performance gain
- Task 4: Cache warming → Better first-load experience
- Task 6: Auto-invalidation → Prevents stale data issues
- Task 8: Integration tests → End-to-end validation
- Task 9: Benchmarking → Measure success

**Low Priority (Nice-to-have):**
- Task 5: Admin endpoint → Useful but workaround exists (restart server)
- Task 10: Documentation → Important but tidak blocking
- Task 11: A/B testing → Data-driven optimization (optional)

### Rollout Strategy

**Phase 1: Development (1-2 hari)**
- Complete Task 1, 2, 3, 4, 6
- Core features implemented

**Phase 2: Testing (1 hari)**
- Complete Task 7, 8, 9
- Verify correctness & performance

**Phase 3: Documentation (0.5 hari)**
- Complete Task 10
- Ready for deployment

**Phase 4: Monitoring (ongoing)**
- Complete Task 11 (optional)
- Measure real-world impact

### Environment Variables

\\\ash
# .env additions
USE_NEW_PROMPT=true          # Set false untuk rollback ke old prompt
ENABLE_CACHE=true            # Set false untuk disable caching
CACHE_TTL_SEARCH=300         # Cache TTL untuk search (seconds)
CACHE_TTL_STOCK=60           # Cache TTL untuk stock (seconds)
MAX_CACHE_SIZE=1000          # Max cache entries before LRU eviction
\\\

### Success Criteria

✅ **Definition of Done:**
1. Response time turun minimal 30% untuk cached queries
2. Cache hit rate mencapai >60% setelah 1 minggu production
3. User feedback positif tentang tone (survey atau session metrics)
4. Zero regression pada order flow accuracy
5. All tests pass dengan coverage >= 90%
6. Documentation complete dan up-to-date

### Risk Mitigation

**Risk 1:** New prompt terlalu casual → user merasa unprofessional
- **Mitigation:** Feature flag untuk easy rollback, A/B testing optional

**Risk 2:** Cache stale data → user lihat produk out-of-stock
- **Mitigation:** Short TTL (5 min), auto-invalidation on admin update

**Risk 3:** Memory bloat dari cache tanpa batas
- **Mitigation:** LRU eviction at 1000 entries (~10MB memory max)

---

**Prepared by:** Kiro AI Assistant  
**Spec Location:** .kiro/specs/chatbot-enhancement/  
**Status:** ✅ Ready for Implementation
