import os
from contextlib import asynccontextmanager
from fastapi import FastAPI, Request
from fastapi.staticfiles import StaticFiles
from fastapi.responses import Response
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.middleware.gzip import GZipMiddleware

from core import db, config
from web.routes_public import router as public_router
from web.routes_api import router as api_router
from web.routes_admin import router as admin_router

@asynccontextmanager
async def lifespan(app: FastAPI):
    # Inisialisasi & migrasi database saat aplikasi start
    db.init_db()
    
    # Cache warming: pre-load popular products
    from core import tools
    import logging
    logger = logging.getLogger("cache_warming")
    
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
    
    cached_count = 0
    for query, category in popular_queries:
        try:
            tools.search_products(query, category)
            cached_count += 1
        except Exception as e:
            logger.warning(f"Cache warming error for query={query}, category={category}: {e}")
    
    logger.info(f"✅ Cache warmed: {cached_count}/{len(popular_queries)} queries pre-loaded")
    
    yield

app = FastAPI(
    title="Kedai Kopi Gayo",
    description="Aplikasi Web UMKM Kedai Kopi Gayo dengan AI Order Agent dan Desain Stitch Atelier",
    lifespan=lifespan
)

# Middleware Security Headers & CSP
class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        response: Response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        
        # CSP: Izinkan sumber yang dipakai (self, tailwind cdn, google fonts, threejs jsdelivr, dll)
        csp = "default-src 'self'; script-src 'self' 'unsafe-inline' 'unsafe-eval' https://cdn.tailwindcss.com https://cdn.jsdelivr.net; style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; font-src 'self' https://fonts.gstatic.com data:; img-src 'self' data: https: blob:; connect-src 'self';"
        response.headers["Content-Security-Policy"] = csp
        if request.url.path.startswith("/static/"):
            response.headers.setdefault("Cache-Control", "public, max-age=604800")
        return response

app.add_middleware(SecurityHeadersMiddleware)
app.add_middleware(GZipMiddleware, minimum_size=500)

# Mount folder static
app.mount("/static", StaticFiles(directory="web/static"), name="static")

# Registrasi Router
app.include_router(public_router)
app.include_router(api_router, prefix="/api")
app.include_router(admin_router, prefix="/admin")

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("web.main:app", host="0.0.0.0", port=8000, reload=True)
