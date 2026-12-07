# Tasks - Admin Product Thumbnail Optimization

## Task 1: Install Pillow dependency
- Run `pip install Pillow==10.4.0`
- Verify installation: `python -c "from PIL import Image; print(Image.__version__)"`
- Update `requirements.txt`: add `Pillow==10.4.0` at the end

**Success Criteria:**
- Pillow imports without error
- requirements.txt contains Pillow entry

---

## Task 2: Create thumbnail endpoint in routes_admin.py
- Add imports at top: `from PIL import Image`, `from pathlib import Path`, `import hashlib`, `from fastapi.responses import FileResponse`
- Define constants after imports:
  `python
  THUMBNAIL_SIZE = (80, 80)
  THUMBNAIL_CACHE_DIR = Path("web/static/cache/thumbnails")
  THUMBNAIL_CACHE_DIR.mkdir(parents=True, exist_ok=True)
  `
- Implement `@router.get("/api/thumbnail/{product_id}")` endpoint:
  - Query DB untuk get product `image_url`
  - Generate cache key: `hashlib.md5(f"{product_id}_{image_url}".encode()).hexdigest()`
  - Check cache: `cache_path = THUMBNAIL_CACHE_DIR / f"{cache_key}.jpg"`
  - If cached: return `FileResponse(cache_path, media_type="image/jpeg")`
  - Else: load source image, resize to 80x80, save to cache, return
  - Error handling: 404 if product/image not found

**Success Criteria:**
- GET `/api/thumbnail/1` returns valid JPEG image
- Cache file created in `web/static/cache/thumbnails/`
- Second request returns same image from cache (fast)

---

## Task 3: Update admin template to use thumbnail endpoint
- File: `web/templates/pages/admin_products.html`
- Line ~112: change `src="{{ p.image_url }}"` to `src="/api/thumbnail/{{ p.id }}"`
- Line 9: simplify `.admin-thumb` CSS:
  `css
  .admin-thumb{image-rendering:auto;object-fit:cover}
  `
  (Remove blur filter and other cosmetic properties)

**Success Criteria:**
- Admin page renders thumbnails from new endpoint
- Images display correctly at 40x40px size
- No broken image icons

---

## Task 4: Add cache directory to gitignore
- Append `web/static/cache/` to `.gitignore`
- Verify cache directory not tracked: `git status` should not show cache files

**Success Criteria:**
- `.gitignore` contains `web/static/cache/`
- Git does not track thumbnail cache files

---

## Task 5: Test scroll performance
- Open `/admin/produk` in browser
- Open DevTools Network tab
- Verify:
  - Each thumbnail is ~10-20KB (vs original ~100-300KB)
  - Total page load <500KB (vs previous 2-5MB)
  - Scroll is smooth at 60fps (use DevTools Performance tab)
- Test cache: refresh page, thumbnails should load instantly (<10ms)
- Test user catalog: open `/katalog` and verify full-size images still load correctly

**Success Criteria:**
- Scroll lag eliminated (smooth 60fps)
- Network tab shows dramatic size reduction
- User-facing catalog unaffected
- Cache hit rate high on subsequent loads

---

## Dependency Graph
`
Task 1 (Install Pillow)
  ↓
Task 2 (Create endpoint) ← depends on Task 1
  ↓
Task 3 (Update template) ← depends on Task 2
  ↓
Task 4 (Gitignore)
  ↓
Task 5 (Test) ← depends on all above
`

**Estimated Time:** 20-30 minutes total
**Risk Level:** Low (easy rollback by reverting template)
