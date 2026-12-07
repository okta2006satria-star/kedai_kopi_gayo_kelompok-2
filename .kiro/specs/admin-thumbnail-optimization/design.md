# Admin Product Thumbnail Optimization - Design Document

## 1. Problem Statement

Halaman admin CRUD produk (/admin/produk) mengalami scroll lag yang sangat terasa karena:
- Merender 20 produk sekaligus dengan gambar full-size (masing-masing ~100-300KB)
- Browser harus load total ~2-5MB gambar saat page load
- CSS-based quality reduction tidak mengurangi bandwidth atau memory usage
- Lazy loading native (loading="lazy") kurang agresif untuk table rendering

**Current State:**
- File: web/templates/pages/admin_products.html
- Image tags: <img src="{{ p.image_url }}" loading="lazy" class="admin-thumb">
- Original images: /static/img/img_02_xxx.jpg to img_21_xxx.jpg
- CSS: .admin-thumb{filter:blur(0.3px);...} (cosmetic only, tidak mengurangi ukuran file)

**Goal:** Scroll harus smooth seperti katalog user (yang hanya render 3-5 item at a time).

---

## 2. Solution Architecture

### **Approach: Server-Side Thumbnail Generation with Caching**

Create lightweight thumbnail endpoint yang:
1. Generate 80x80px thumbnails on-demand dari gambar asli
2. Cache hasil thumbnail ke disk untuk performa
3. Admin page load thumbnails, user catalog tetap full-size

**Why this approach?**
- ✅ Paling efektif: ukuran file turun 80-95% (300KB → 10-20KB)
- ✅ No frontend complexity (virtual scroll, pagination)
- ✅ Backward compatible: katalog user tidak berubah
- ✅ Cache thumbnails → fast subsequent loads

---

## 3. Technical Design

### 3.1 New Endpoint: /api/thumbnail/<int:product_id>

**Location:** web/routes_admin.py

**Logic:**
`python
from PIL import Image
from pathlib import Path
from fastapi.responses import FileResponse
import hashlib

THUMBNAIL_SIZE = (80, 80)
THUMBNAIL_CACHE_DIR = Path("web/static/cache/thumbnails")
THUMBNAIL_CACHE_DIR.mkdir(parents=True, exist_ok=True)

@router.get("/api/thumbnail/{product_id}")
async def get_product_thumbnail(product_id: int):
    # 1. Get product image_url from DB
    conn = db.get_conn()
    row = conn.execute("SELECT image_url FROM products WHERE id=?", (product_id,)).fetchone()
    if not row or not row[0]:
        raise HTTPException(404, "Product or image not found")
    
    image_url = row[0]  # e.g., "/static/img/img_02_xxx.jpg"
    
    # 2. Check cache first
    cache_key = hashlib.md5(f"{product_id}_{image_url}".encode()).hexdigest()
    cache_path = THUMBNAIL_CACHE_DIR / f"{cache_key}.jpg"
    
    if cache_path.exists():
        return FileResponse(cache_path, media_type="image/jpeg")
    
    # 3. Generate thumbnail
    source_path = Path("web") / image_url.lstrip("/")  # "web/static/img/img_02_xxx.jpg"
    if not source_path.exists():
        raise HTTPException(404, "Source image not found")
    
    img = Image.open(source_path)
    img.thumbnail(THUMBNAIL_SIZE, Image.Resampling.LANCZOS)
    
    # 4. Save to cache
    img.save(cache_path, "JPEG", quality=75, optimize=True)
    
    return FileResponse(cache_path, media_type="image/jpeg")
`

**Key Features:**
- **Cache**: MD5 hash dari product_id + image_url → cache invalidation otomatis saat image ganti
- **Thumbnail size**: 80x80px (admin table cell 40x40px, sisanya untuk retina display)
- **Quality**: 75% JPEG compression (balance ukuran vs visual)
- **Storage**: web/static/cache/thumbnails/ (gitignored)

---

### 3.2 Template Update

**File:** web/templates/pages/admin_products.html (line ~112)

**Before:**
`html
<img src="{{ p.image_url }}" loading="lazy" decoding="async" class="admin-thumb">
`

**After:**
`html
<img src="/api/thumbnail/{{ p.id }}" loading="lazy" decoding="async" class="admin-thumb">
`

**CSS Update (line 9):**
Remove blur filter karena tidak perlu lagi:
`css
.admin-thumb{image-rendering:auto;object-fit:cover}
`

---

### 3.3 Dependency Management

**Install Pillow:**
`ash
pip install Pillow==10.4.0
`

**Update equirements.txt:**
Add Pillow==10.4.0 after existing dependencies.

---

### 3.4 Cache Management

**Cache Directory Structure:**
`
web/static/cache/
└── thumbnails/
    ├── a3f5e9c2d1b7.jpg  # MD5 hash filenames
    ├── b8e2c4a9f3d1.jpg
    └── ...
`

**Cache Invalidation:**
- Otomatis: hash includes product_id + image_url, jadi kalau admin ganti gambar (update image_url), hash berubah → cache miss → re-generate
- Manual clear: hapus folder web/static/cache/thumbnails/ kalau perlu

**Gitignore:**
Add to .gitignore:
`
web/static/cache/
`

---

## 4. Implementation Plan

### Task Breakdown:

1. **Install Pillow dependency**
   - Run pip install Pillow==10.4.0
   - Update equirements.txt

2. **Create thumbnail endpoint**
   - Add imports: PIL.Image, pathlib.Path, hashlib
   - Create cache directory constant
   - Implement /api/thumbnail/<product_id> route in outes_admin.py
   - Handle errors: missing product, missing image file

3. **Update admin template**
   - Change src="{{ p.image_url }}" to src="/api/thumbnail/{{ p.id }}"
   - Simplify .admin-thumb CSS (remove blur, keep object-fit)

4. **Add cache directory to gitignore**
   - Append web/static/cache/ to .gitignore

5. **Test scroll performance**
   - Open /admin/produk and verify smooth scroll
   - Check DevTools Network tab: thumbnails should be ~10-20KB each
   - Total page load: ~200-400KB vs previous ~2-5MB

---

## 5. Edge Cases & Error Handling

| Scenario | Handling |
|----------|----------|
| Product tidak punya image_url | Return 404 atau placeholder icon |
| File gambar asli hilang/corrupt | Return 404, log error |
| Pillow gagal decode image | Return 500, log error |
| Cache directory tidak writable | Log error, return generated image tanpa save cache |
| Concurrent requests untuk sama thumbnail | Race condition OK: worst case multiple writes, last write wins |

---

## 6. Performance Metrics (Expected)

| Metric | Before | After | Improvement |
|--------|--------|-------|-------------|
| Page load size | ~2-5MB | ~200-400KB | **80-90% reduction** |
| Scroll FPS | 15-30fps | 55-60fps | **Smooth** |
| Initial render time | 2-4s | 0.5-1s | **70-80% faster** |
| Subsequent loads (cached) | Same | <100ms | **Near instant** |

---

## 7. Rollback Plan

Jika thumbnail endpoint bermasalah:
1. Revert template: src="/api/thumbnail/{{ p.id }}" → src="{{ p.image_url }}"
2. Remove endpoint dari outes_admin.py
3. No data loss: cache directory bisa dihapus sepenuhnya

---

## 8. Future Enhancements (Out of Scope)

- Background job: pre-generate thumbnails untuk semua produk saat startup
- Multiple thumbnail sizes (small/medium/large) untuk responsive design
- WebP format untuk browser modern (20-30% lebih kecil dari JPEG)
- CDN integration untuk cache distribution

---

## 9. Testing Checklist

- [ ] Thumbnail endpoint returns valid JPEG image
- [ ] Cache file created setelah first request
- [ ] Second request hit cache (no Pillow processing)
- [ ] Admin page loads 20 thumbnails successfully
- [ ] Scroll lag hilang (smooth 60fps)
- [ ] Network tab shows ~10-20KB per thumbnail
- [ ] User catalog tetap load full-size images (tidak berubah)
- [ ] Error handling: product tanpa image_url
- [ ] Error handling: source image file missing

---

## 10. Files to Modify

| File | Changes |
|------|---------|
| web/routes_admin.py | Add /api/thumbnail/<product_id> endpoint |
| web/templates/pages/admin_products.html | Change img src to thumbnail endpoint (line 112), simplify CSS (line 9) |
| equirements.txt | Add Pillow==10.4.0 |
| .gitignore | Add web/static/cache/ |

**Estimated LOC:** ~40 lines (30 endpoint + 10 template/config changes)

---

## Conclusion

Server-side thumbnail generation adalah solusi paling efektif untuk fix scroll lag di admin produk:
- Drastis mengurangi bandwidth & memory usage
- Minimal code changes (1 endpoint + 1 template update)
- Backward compatible dengan katalog user
- Caching ensures fast subsequent loads

Implementation straightforward dengan risk rendah.
