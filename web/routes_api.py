# -*- coding: utf-8 -*-
"""API routes — semua state persistent disimpan ke SQLite.
Tidak ada localStorage, sessionStorage, atau in-memory dict untuk data penting.
Customer session diidentifikasi via HttpOnly cookie 'gsid'.
"""
import json
import time
from collections import defaultdict
from fastapi import APIRouter, Request, Response, HTTPException, Cookie
from pydantic import BaseModel, Field
from typing import Optional
from core import db, agent, security, config, llm, tools, knowledge

router = APIRouter()

# ═══════════════════════════════════════════════════════
# RATE LIMITING — in-memory tracking untuk UMKM scale
# ═══════════════════════════════════════════════════════

# Track request timestamps per IP: {ip: [timestamp1, timestamp2, ...]}
_rate_limit_tracker: dict[str, list[float]] = defaultdict(list)

# Rate limit config
RATE_LIMIT_WINDOW = 60  # seconds
RATE_LIMIT_MAX_REQUESTS = 10


def _cleanup_rate_limit_tracker():
    """Periodic cleanup untuk hapus IP yang sudah tidak aktif (> 60 detik)."""
    now = time.time()
    cutoff = now - RATE_LIMIT_WINDOW
    # Remove IPs yang semua timestamps-nya sudah expired
    to_remove = [ip for ip, timestamps in _rate_limit_tracker.items() 
                 if all(ts <= cutoff for ts in timestamps)]
    for ip in to_remove:
        del _rate_limit_tracker[ip]


def _get_client_ip(request: Request) -> str:
    """Extract client IP dari request headers (support proxy forwarding)."""
    # Check X-Forwarded-For header untuk reverse proxy
    forwarded = request.headers.get("X-Forwarded-For")
    if forwarded:
        return forwarded.split(",")[0].strip()
    # Check X-Real-IP header
    real_ip = request.headers.get("X-Real-IP")
    if real_ip:
        return real_ip.strip()
    # Fallback to direct client IP
    return request.client.host if request.client else "unknown"


def _check_rate_limit(ip: str) -> bool:
    """
    Check apakah IP sudah exceed rate limit.
    Returns True jika masih OK, False jika exceed.
    Side effect: clean old entries dan tambah current timestamp jika allowed.
    """
    import logging
    log = logging.getLogger("routes_api")
    
    now = time.time()
    cutoff = now - RATE_LIMIT_WINDOW
    
    # Clean old entries (older than 60 seconds) untuk IP ini
    _rate_limit_tracker[ip] = [ts for ts in _rate_limit_tracker[ip] if ts > cutoff]
    
    current_count = len(_rate_limit_tracker[ip])
    log.info(f"Rate limit check for {ip}: {current_count}/{RATE_LIMIT_MAX_REQUESTS} requests in window")
    
    # Check if we're at the limit BEFORE adding this request
    if current_count >= RATE_LIMIT_MAX_REQUESTS:
        log.warning(f"Rate limit exceeded for {ip}: {current_count}/{RATE_LIMIT_MAX_REQUESTS}")
        return False
    
    # We're under the limit, so record this request
    _rate_limit_tracker[ip].append(now)
    log.info(f"Request allowed for {ip}: now at {current_count + 1}/{RATE_LIMIT_MAX_REQUESTS}")
    
    # Periodic cleanup (every ~20 requests, cleanup expired IPs)
    if len(_rate_limit_tracker) > 20:
        _cleanup_rate_limit_tracker()
    
    return True


def rate_limit(func):
    """Decorator untuk enforce rate limiting pada endpoint."""
    from functools import wraps
    
    @wraps(func)
    async def wrapper(*args, **kwargs):
        # Extract request object dari args atau kwargs
        request = None
        for arg in args:
            if isinstance(arg, Request):
                request = arg
                break
        if not request:
            request = kwargs.get('request')
        
        if not request:
            raise HTTPException(status_code=500, detail="Request object not found")
        
        client_ip = _get_client_ip(request)
        
        if not _check_rate_limit(client_ip):
            raise HTTPException(
                status_code=429,
                detail={
                    "error": "Too Many Requests",
                    "message": f"Rate limit exceeded. Max {RATE_LIMIT_MAX_REQUESTS} requests per {RATE_LIMIT_WINDOW} seconds.",
                    "retry_after": RATE_LIMIT_WINDOW
                }
            )
        
        return await func(*args, **kwargs)
    
    return wrapper

# ═══════════════════════════════════════════════════════
# LLM SETUP (sekali saat startup, tidak ada state di sini)
# ═══════════════════════════════════════════════════════

def _match_products_from_text(message: str, limit: int = 3) -> list[dict]:
    """Cocokkan produk aktif dari teks pesan dengan skor relevansi (hindari kata umum 'kopi'/'gayo')."""
    msg_lower = message.lower()
    stop_words = {"kopi", "gayo", "250", "350", "ml", "lembar", "yang", "atas", "nama", "pesan", "beli", "order", "stok"}
    with db.get_conn() as conn:
        rows = [dict(r) for r in conn.execute(
            "SELECT id, name, category, price, stock FROM products WHERE is_active=1"
        ).fetchall()]

    # 1. Exact substring nama produk penuh (prioritas tertinggi)
    exact = [r for r in rows if r["name"].lower() in msg_lower]
    if exact:
        exact.sort(key=lambda r: len(r["name"]), reverse=True)
        return exact[:limit]

    # 2. Skor kecocokan kata khas
    scored = []
    for r in rows:
        words = [w.lower() for w in r["name"].split() if len(w) >= 3 and w.lower() not in stop_words]
        hits = sum(1 for w in words if w in msg_lower)
        if hits > 0:
            scored.append((hits, -len(r["name"]), r))
    scored.sort(key=lambda x: (x[0], x[1]), reverse=True)
    return [x[2] for x in scored[:limit]]


class LocalFallbackLLM:
    """Fallback cerdas berbasis SQLite jika Ollama dan Gemini sama-sama tidak terjangkau."""

    def generate(self, history, system_prompt):
        import re
        if history and history[-1].get("role") == "tool":
            last_tool = history[-1]
            res = last_tool.get("response", {})
            tname = last_tool.get("name", "")
            if isinstance(res, dict) and "error" in res:
                return llm.LLMResponse(text=f"Maaf, {res['error']}. Silakan periksa kembali pesanan Anda.")
            if tname == "create_order" and isinstance(res, dict) and res.get("draft"):
                d = res["draft"]
                items_txt = ", ".join(f"{it['qty']}x {it['name']}" for it in d.get("items", []))
                tot = f"Rp{int(d.get('total', 0)):,}".replace(",", ".")
                return llm.LLMResponse(
                    text=f"Draf pesanan atas nama {d.get('customer_name')}: {items_txt} (Total {tot}). Balas 'ya' atau tekan Ya, Konfirmasi untuk menyimpan."
                )
            if tname == "check_stock" and isinstance(res, dict) and "name" in res:
                pr = f"Rp{int(res.get('price', 0)):,}".replace(",", ".")
                return llm.LLMResponse(text=f"{res['name']} tersedia {res.get('stock', 0)} unit dengan harga {pr}.")
            if tname == "search_products" and isinstance(res, dict):
                prods = res.get("products", [])[:5]
                if not prods:
                    return llm.LLMResponse(text="Produk tidak ditemukan di katalog saat ini.")
                daftar = ", ".join(f"{p['name']} (Rp{int(p['price']):,}, stok {p['stock']})".replace(",", ".") for p in prods)
                return llm.LLMResponse(text=f"Menu yang tersedia: {daftar}.")
            return llm.LLMResponse(text="Permintaan sudah diproses. Ada lagi yang bisa dibantu?")

        last = next((m["text"] for m in reversed(history) if m.get("role") == "user"), "")
        clean_msg = re.sub(r"\s*\[info_produk:.*?\]\s*$", "", last).strip()
        last_lower = clean_msg.lower()
        matched = _match_products_from_text(clean_msg, limit=1)


        # ENHANCED: Extract last discussed product from conversation history
        def extract_last_product_from_history():
            """Look back in conversation history to find last mentioned product."""
            for msg in reversed(history):
                if msg.get("role") == "model":
                    text = msg.get("text", "")
                    # Try to extract product name from AI responses
                    product_matches = _match_products_from_text(text, limit=1)
                    if product_matches:
                        return product_matches[0]
                elif msg.get("role") == "user":
                    # Also check user messages
                    text = msg.get("text", "")
                    product_matches = _match_products_from_text(text, limit=1)
                    if product_matches:
                        return product_matches[0]
            return None


        # ENHANCED: Context-aware name detection
        # If AI just asked "atas nama siapa?", treat next user message as customer name
        if history and len(history) >= 1:
            last_ai_msg = None
            for msg in reversed(history[-3:]):
                if msg.get("role") == "model":
                    last_ai_msg = msg.get("text", "").lower()
                    break
            
            # Check if AI just asked for customer name
            if last_ai_msg and any(phrase in last_ai_msg for phrase in ["atas nama siapa", "nama pelanggan", "nama pemesan", "siapa nama"]):
                # User response should be the customer name (unless it's a question or command)
                if not any(w in last_lower for w in ["list", "menu", "lihat", "apa", "berapa", "?"]) and len(clean_msg) >= 2:
                    # Treat entire message as customer name
                    potential_name = clean_msg.strip()
                    
                    # Extract product and quantity from history
                    context_product = matched[0] if matched else extract_last_product_from_history()
                    
                    if context_product:
                        # Extract quantity from AI response
                        last_qty = 1
                        for msg in reversed(history[-3:]):
                            if msg.get("role") == "model":
                                text = msg.get("text", "")
                                qty_match = re.search(r"(\d{1,2})x\s", text)
                                if qty_match:
                                    last_qty = max(1, min(20, int(qty_match.group(1))))
                                    break
                        
                        return llm.LLMResponse(
                            text="",
                            calls=[{"name": "create_order", "args": {"customer_name": potential_name, "items": [{"product_id": context_product["id"], "qty": last_qty}]}}],
                        )

        # BUGFIX: Handle "jumlah X atas nama Y" pattern without needing "pesan" keyword
        # This fixes AI getting stuck showing menu instead of creating order
        # ENHANCED: Use conversation context if product not in current message
        qty_pattern = re.search(r"(?:jumlah|qty|jumlahnya)\s*(\d{1,2})", clean_msg, re.I)
        name_pattern = re.search(r"(?:atas\s+nama|a/n|nama|namanya)\s+([A-Za-z0-9 .,'-]{2,50})", clean_msg, re.I)
        
        if qty_pattern and name_pattern:
            # Try current message first, fallback to conversation history
            context_product = matched[0] if matched else extract_last_product_from_history()
            
            if context_product:
                qty = max(1, min(20, int(qty_pattern.group(1))))
                cust = name_pattern.group(1).strip()
                return llm.LLMResponse(
                    text="",
                    calls=[{"name": "create_order", "args": {"customer_name": cust, "items": [{"product_id": context_product["id"], "qty": qty}]}}],
                )


        # ENHANCED: Handle "atas nama X" without quantity (use context)
        # User already provided qty in previous message, now just giving name
        if name_pattern and not qty_pattern:
            # Extract customer name from current message
            cust = name_pattern.group(1).strip()
            
            # Try to get product from current message or history
            context_product = matched[0] if matched else extract_last_product_from_history()
            
            if context_product:
                # Try to extract quantity from recent AI response
                # Look for pattern like "Baik, 1x Kopi Susu Gayo" or "2x Espresso"
                last_qty = 1  # default
                for msg in reversed(history[-3:]):  # Check last 3 messages
                    if msg.get("role") == "model":
                        text = msg.get("text", "")
                        # Match "Baik, 2x Product" or "2x Product"
                        qty_match = re.search(r"(\d{1,2})x\s", text)
                        if qty_match:
                            last_qty = max(1, min(20, int(qty_match.group(1))))
                            break
                
                return llm.LLMResponse(
                    text="",
                    calls=[{"name": "create_order", "args": {"customer_name": cust, "items": [{"product_id": context_product["id"], "qty": last_qty}]}}],
                )

        if any(w in last_lower for w in ["pesan", "order", "beli"]):
            if not matched:
                return llm.LLMResponse(text="Memeriksa daftar menu...", calls=[{"name": "search_products", "args": {"query": ""}}])
            m_qty = re.search(r"\b(\d{1,2})\b", clean_msg)
            qty = max(1, min(20, int(m_qty.group(1)))) if m_qty else 1
            m_name = re.search(r"atas\s+nama\s+([A-Za-z0-9 .,'-]{2,50})", clean_msg, re.I)
            cust = m_name.group(1).strip() if m_name else ""
            if len(cust) < 2:
                return llm.LLMResponse(text=f"Baik, {qty}x {matched[0]['name']} (stok {matched[0]['stock']}). Pesanan ini atas nama siapa?")
            return llm.LLMResponse(
                text="",
                calls=[{"name": "create_order", "args": {"customer_name": cust, "items": [{"product_id": matched[0]["id"], "qty": qty}]}}],
            )
        if any(w in last_lower for w in ["stok", "ada", "tersedia", "harga"]):
            if matched:
                return llm.LLMResponse(text="", calls=[{"name": "check_stock", "args": {"product_id": matched[0]["id"]}}])
            return llm.LLMResponse(text="", calls=[{"name": "search_products", "args": {"query": ""}}])
        
        

        # ENHANCED: Detect "<product_name> <quantity>" pattern
        # Example: "kopi susu gayo 1", "espresso 2", "latte 3"
        if matched and re.search(r"\b\d{1,2}\b", clean_msg):
            # Found product + quantity in message
            m_qty = re.search(r"\b(\d{1,2})\b", clean_msg)
            qty = max(1, min(20, int(m_qty.group(1))))
            # Check if customer name also provided
            m_name = re.search(r"(?:atas\s+nama|a/n|nama|untuk)\s+([A-Za-z0-9 .,'-]{2,50})", clean_msg, re.I)
            if m_name:
                # Complete order: product + qty + name
                cust = m_name.group(1).strip()
                return llm.LLMResponse(
                    text="",
                    calls=[{"name": "create_order", "args": {"customer_name": cust, "items": [{"product_id": matched[0]["id"], "qty": qty}]}}],
                )
            else:
                # Only product + qty, ask for name
                return llm.LLMResponse(text=f"Baik, {qty}x {matched[0]['name']} (stok {matched[0]['stock']}). Pesanan ini atas nama siapa?")

        # BUGFIX: Detect category request (makanan, minuman, biji, alat)
        # Map Indonesian terms to proper category names
        category_map = {
            "makanan": "Makanan",
            "makan": "Makanan",
            "food": "Makanan",
            "minuman": "Minuman",
            "minum": "Minuman",
            "drink": "Minuman",
            "kopi": "Minuman",  # Default kopi to Minuman
            "biji": "Biji",
            "bean": "Biji",
            "alat": "Alat",
            "tool": "Alat",
            "dripper": "Alat",
            "tumbler": "Alat"
        }
        
        detected_category = None
        for keyword, cat in category_map.items():
            if keyword in last_lower:
                detected_category = cat
                break
        
        # If category detected, search with that category
        if detected_category:
            return llm.LLMResponse(
                text="",
                calls=[{"name": "search_products", "args": {"query": "", "category": detected_category}}]
            )
        # Coba jawab dari knowledge base dulu
        kb_answer = knowledge.get_knowledge_response(clean_msg)
        if kb_answer:
            return llm.LLMResponse(text=kb_answer)
        
        # Jika pertanyaan umum tidak match, cari produk
        if any(w in last_lower for w in ["apa", "bagaimana", "cara", "jelaskan", "info", "tentang", "perbedaan", "beda"]):
            return llm.LLMResponse(text="Maaf, saya belum bisa menjawab pertanyaan spesifik itu. Tapi saya bisa bantu cari produk kopi Gayo atau proses pemesanan. Ada yang bisa dibantu?")
        
        return llm.LLMResponse(text="Mau lihat daftar menu kopi Gayo kami?", calls=[{"name": "search_products", "args": {"query": ""}}])


def _load_env_file():
    import os, pathlib
    env_path = pathlib.Path(__file__).parent.parent / ".env"
    if env_path.exists():
        for line in env_path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, _, val = line.partition("=")
            key, val = key.strip(), val.strip().strip('"').strip("'")
            if key and key not in os.environ:
                os.environ[key] = val

_load_env_file()

def _build_llm():
    """Prioritas runtime: Ollama utama -> silent fallback Gemini -> LocalFallbackLLM."""
    import logging
    log = logging.getLogger("routes_api")
    primary = llm.OllamaLLM(timeout=20, attempts=1)
    secondary = None
    api_key = config.get_secret("GEMINI_API_KEY", "")
    if api_key:
        try:
            secondary = llm.GeminiLLM(api_key=api_key)
        except Exception as e:
            log.warning("Gemini fallback tidak siap: %s", e)

    log.info(
        "LLM aktif: PriorityLLM (utama=Ollama %s @ %s, cadangan=%s)",
        config.OLLAMA_MODEL,
        config.OLLAMA_BASE_URL,
        f"Gemini {config.MODEL_NAME}" if secondary else "LocalFallback",
    )
    return llm.PriorityLLM(primary=primary, secondary=secondary, fallback=LocalFallbackLLM())

_active_llm = _build_llm()
_agent_instance = agent.Agent(llm=_active_llm)

# ═══════════════════════════════════════════════════════
# HELPER: CUSTOMER SESSION VIA COOKIE
# ═══════════════════════════════════════════════════════

COOKIE_NAME = "gsid"
COOKIE_MAX_AGE = 60 * 60 * 24 * 30  # 30 hari


def _get_or_create_session(request: Request, response: Response) -> str:
    """Ambil session dari cookie. Buat baru jika tidak ada atau expired."""
    sid = request.cookies.get(COOKIE_NAME)
    if sid and db.session_validate(sid):
        db.session_touch(sid)
        return sid
    # Buat baru
    sid = db.session_create()
    response.set_cookie(
        key=COOKIE_NAME,
        value=sid,
        max_age=COOKIE_MAX_AGE,
        httponly=True,
        samesite="lax",
        secure=False,  # set True di production HTTPS
    )
    return sid


# ═══════════════════════════════════════════════════════
# PYDANTIC MODELS
# ═══════════════════════════════════════════════════════

class ChatRequest(BaseModel):
    message: str = Field(..., max_length=500)

class CartAddRequest(BaseModel):
    product_id: int = Field(..., ge=1)
    qty: int = Field(..., ge=1, le=20)

class CartUpdateRequest(BaseModel):
    product_id: int = Field(..., ge=1)
    qty: int = Field(..., ge=0, le=20)  # 0 = remove

class CartCheckoutRequest(BaseModel):
    customer_name: str = Field(..., min_length=2, max_length=80)


# ═══════════════════════════════════════════════════════
# PRODUCTS & INVENTORY
# ═══════════════════════════════════════════════════════

@router.get("/products")
async def get_products():
    with db.get_conn() as conn:
        rows = conn.execute("SELECT * FROM products WHERE is_active=1 ORDER BY category, id").fetchall()
        return [dict(r) for r in rows]


@router.get("/inventory")
async def get_inventory():
    with db.get_conn() as conn:
        low = conn.execute(
            "SELECT id, name, category, stock, price FROM products WHERE is_active=1 AND stock<=5 ORDER BY stock ASC"
        ).fetchall()
        total = conn.execute("SELECT COUNT(*) FROM products WHERE is_active=1").fetchone()[0]
    return {"low_stock": [dict(r) for r in low], "total_items": total}


# ═══════════════════════════════════════════════════════
# CART — semua state di SQLite, identified by cookie
# ═══════════════════════════════════════════════════════

@router.get("/cart")
async def cart_get(request: Request, response: Response):
    sid = _get_or_create_session(request, response)
    return db.cart_load(sid)


@router.post("/cart/add")
async def cart_add(req: CartAddRequest, request: Request, response: Response):
    sid = _get_or_create_session(request, response)
    result = db.cart_add(sid, req.product_id, req.qty)
    if "error" in result:
        raise HTTPException(status_code=400, detail=result["error"])
    return {**result, "cart": db.cart_load(sid)}


@router.post("/cart/update")
async def cart_update(req: CartUpdateRequest, request: Request, response: Response):
    sid = _get_or_create_session(request, response)
    if req.qty == 0:
        db.cart_remove(sid, req.product_id)
    else:
        result = db.cart_add(sid, req.product_id, req.qty)
        if "error" in result:
            raise HTTPException(status_code=400, detail=result["error"])
    return db.cart_load(sid)


@router.delete("/cart/item/{product_id}")
async def cart_remove_item(product_id: int, request: Request, response: Response):
    sid = _get_or_create_session(request, response)
    db.cart_remove(sid, product_id)
    return db.cart_load(sid)


@router.post("/cart/checkout")
async def cart_checkout(req: CartCheckoutRequest, request: Request, response: Response):
    """Checkout cart — validasi & commit ke SQLite dalam satu transaksi."""
    sid = _get_or_create_session(request, response)
    cart = db.cart_load(sid)
    if not cart["items"]:
        raise HTTPException(status_code=400, detail="Keranjang kosong")

    items = [{"product_id": it["product_id"], "qty": it["qty"]} for it in cart["items"]]
    draft = tools.validate_order(req.customer_name, items)
    if "error" in draft:
        raise HTTPException(status_code=400, detail=draft["error"])

    result = tools.commit_order(sid, draft)
    if "error" in result:
        raise HTTPException(status_code=400, detail=result["error"])

    db.cart_clear(sid)
    return {
        "ok": True,
        "order_id": result["order_id"],
        "customer_name": result["customer_name"],
        "total": result["total"],
        "items": result["items"],
    }


# ═══════════════════════════════════════════════════════
# ORDERS
# ═══════════════════════════════════════════════════════

@router.get("/orders/mine")
async def get_my_orders(request: Request, response: Response):
    """Ambil semua pesanan milik session ini — persistent di SQLite."""
    sid = _get_or_create_session(request, response)
    with db.get_conn() as conn:
        rows = conn.execute(
            """SELECT o.id, o.customer_name, o.total, o.status, o.created_at,
                      GROUP_CONCAT(oi.product_name || ' x' || oi.qty, ', ') as items_summary
               FROM orders o
               LEFT JOIN order_items oi ON oi.order_id = o.id
               WHERE o.session_id=?
               GROUP BY o.id
               ORDER BY o.id DESC LIMIT 20""",
            (sid,)
        ).fetchall()
    return [dict(r) for r in rows]


@router.get("/orders/status/{order_id}")
async def get_order_status(order_id: int, request: Request, response: Response):
    sid = _get_or_create_session(request, response)
    with db.get_conn() as conn:
        row = conn.execute(
            "SELECT id, status, customer_name, total FROM orders WHERE id=? AND session_id=?",
            (order_id, sid)
        ).fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="Pesanan tidak ditemukan")
    return dict(row)


# ═══════════════════════════════════════════════════════
# CHAT — history & draft persisted ke SQLite
# ═══════════════════════════════════════════════════════

def _inject_product_context(sess: agent.Session, message: str) -> str:
    """
    Jika pesan mengandung nama produk + kata order/stok, sisipkan info produk paling cocok
    (maks 2 produk) agar model lokal langsung tahu product_id, harga, dan stok nyata.
    """
    import re
    msg_lower = message.lower()

    if not re.search(r'\b(pesan|order|beli|stok|harga|mau\s+(beli|pesan))\b', msg_lower):
        return message

    matched = _match_products_from_text(message, limit=2)
    if not matched:
        return message

    prod_info = "; ".join(
        f"{r['name']} (id={r['id']}, Rp{r['price']:,}, stok={r['stock']})"
        for r in matched
    )
    return f"{message} [info_produk: {prod_info}]"


def _build_session_from_db(customer_sid: str) -> tuple[agent.Session, str]:
    """Rekonstruksi agent.Session dari SQLite dalam SATU connection."""
    with db.get_conn() as conn:
        # 1. Get or create chat session
        row = conn.execute(
            "SELECT id, orders_made FROM chat_sessions WHERE customer_session_id=?",
            (customer_sid,)
        ).fetchone()
        if row:
            chat_sid    = row["id"]
            orders_made = row["orders_made"]
        else:
            import secrets as _sec
            chat_sid = "chat_" + _sec.token_hex(16)
            ts = db.now_str()
            conn.execute(
                "INSERT INTO chat_sessions (id, customer_session_id, msg_count, orders_made, created_at, updated_at) VALUES (?,?,0,0,?,?)",
                (chat_sid, customer_sid, ts, ts)
            )
            orders_made = 0

        # 2. Hitung msg_count dari jumlah pesan USER di DB (sumber kebenaran)
        msg_count = conn.execute(
            "SELECT COUNT(*) FROM chat_messages WHERE chat_session_id=? AND role='user'",
            (chat_sid,)
        ).fetchone()[0]

        # 3. Load history (10 pesan terakhir) + sanitasi struktur
        rows = conn.execute(
            """SELECT role, content, tool_name FROM (
               SELECT id, role, content, tool_name
               FROM chat_messages WHERE chat_session_id=?
               ORDER BY id DESC LIMIT 10
            ) ORDER BY id ASC""",
            (chat_sid,)
        ).fetchall()

        # Hanya teks user/model yang dikirim ulang ke Gemini.
        # Panggilan tool tidak disimpan bersama function-call asli (termasuk
        # thought signature Gemini 3). Mengirim function response tanpa
        # function call membuat API menolak seluruh giliran berikutnya
        # (400 INVALID_ARGUMENT) sehingga chat terasa tidak bisa diakses.
        history = []
        for r in rows:
            if r["role"] != "user" and r["role"] != "model":
                continue
            text = r["content"] or ""
            if r["role"] == "model" and not text.strip():
                continue
            history.append({"role": r["role"], "text": text})

        # 4. Load draft
        draft_row = conn.execute(
            "SELECT customer_name, items_json, total FROM ai_order_drafts WHERE chat_session_id=?",
            (chat_sid,)
        ).fetchone()
        if draft_row:
            import json as _json
            draft = {
                "customer_name": draft_row["customer_name"],
                "items": _json.loads(draft_row["items_json"]),
                "total": draft_row["total"]
            }
        else:
            draft = None

    sess = agent.Session(
        id=chat_sid,
        history=history,
        pending=draft,
        msg_count=msg_count,
        orders_made=orders_made,
        last_ts=0.0,
    )
    return sess, chat_sid


def _persist_new_messages(chat_sid: str, old_len: int, session: agent.Session, base_msg_count: int = None) -> None:
    """Simpan semua pesan baru dalam SATU connection + satu batch.
    old_len: index pertama pesan baru di session.history.
    base_msg_count: hitung msg_count dari ini (opsional).
    """
    new_messages = session.history[old_len:]
    if not new_messages:
        return
    import json as _json
    rows = []
    ts = db.now_str()
    for msg in new_messages:
        role = msg.get("role", "")
        content_text = msg.get("text", "")
        # Skip pesan inject internal
        if role == "model" and content_text.startswith("[Konteks internal:"):
            continue
        if role == "user":
            import re as _re
            clean_u = _re.sub(r"\s*\[info_produk:.*?\]$", "", content_text).strip()
            rows.append((chat_sid, "user", clean_u[:4000], None, ts))
        elif role == "model":
            rows.append((chat_sid, "model", content_text[:4000], None, ts))
        elif role == "tool":
            content = msg.get("response", {})
            if isinstance(content, (dict, list)):
                content = _json.dumps(content, ensure_ascii=False)
            rows.append((chat_sid, "tool", str(content)[:4000], msg.get("name", ""), ts))
    with db.get_conn() as conn:
        if rows:
            conn.executemany(
                "INSERT INTO chat_messages (chat_session_id, role, content, tool_name, created_at) VALUES (?,?,?,?,?)",
                rows
            )
        # Update msg_count dengan nilai dari agent session (hanya hitung user messages)
        conn.execute(
            "UPDATE chat_sessions SET msg_count=?, updated_at=? WHERE id=?",
            (session.msg_count, ts, chat_sid)
        )


@router.get("/chat/history")
async def chat_history(request: Request, response: Response):
    """Return history percakapan dari SQLite untuk restore UI setelah refresh."""
    sid = _get_or_create_session(request, response)
    chat_sid = db.chat_session_get_or_create(sid)
    with db.get_conn() as conn:
        rows = conn.execute(
            """SELECT role, content, tool_name, created_at
               FROM chat_messages WHERE chat_session_id=? ORDER BY id ASC""",
            (chat_sid,)
        ).fetchall()
    import re as _re
    messages = []
    for r in rows:
        if r["role"] == "tool" or not (r["content"] or "").strip():
            continue
        txt = _re.sub(r"\s*\[info_produk:.*?\]$", "", r["content"]).strip()
        messages.append({
            "role": r["role"],
            "text": txt,
            "created_at": r["created_at"]
        })
    meta = db.chat_session_meta(chat_sid)
    draft = db.draft_load(chat_sid)
    # Hitung user msg count langsung dari DB (akurat)
    with db.get_conn() as conn:
        user_msg_count = conn.execute(
            "SELECT COUNT(*) FROM chat_messages WHERE chat_session_id=? AND role='user'",
            (chat_sid,)
        ).fetchone()[0]
    return {
        "messages": messages,
        "session_count": user_msg_count,
        "pending": draft
    }


def _guard_reply_against_hallucination(sess: agent.Session, raw_message: str, reply_obj: agent.AgentReply) -> None:
    """Pastikan model tidak berbohong soal stok habis atau klaim pesanan dibuat tanpa tool create_order."""
    import re
    if sess.pending is not None or reply_obj.order is not None:
        return

    msg_lower = raw_message.lower()
    reply_lower = (reply_obj.text or "").lower()
    has_order_intent = bool(re.search(r"\b(pesan|order|beli|mau\s+(beli|pesan))\b", msg_lower))
    matched = _match_products_from_text(raw_message, limit=1)

    if has_order_intent and matched:
        prod = matched[0]
        m_qty = re.search(r"\b(\d{1,2})\b", raw_message)
        qty = max(1, min(20, int(m_qty.group(1)))) if m_qty else 1
        m_name = re.search(r"(?:atas\s+nama|a/n|nama)\s+([A-Za-z0-9 .,'-]{2,50})", raw_message, re.I)
        cust = m_name.group(1).strip() if m_name else ""
        if len(cust) >= 2 and prod["stock"] >= qty:
            res = _agent_instance._run_tool(
                sess,
                "create_order",
                {"customer_name": cust, "items": [{"product_id": prod["id"], "qty": qty}]},
            )
            if sess.pending:
                reply_obj.pending = sess.pending
                reply_obj.tool_calls.append({
                    "name": "create_order",
                    "args": {"customer_name": cust, "items": [{"product_id": prod["id"], "qty": qty}]},
                    "ok": True,
                })
                tot = f"Rp{int(sess.pending['total']):,}".replace(",", ".")
                reply_obj.text = (
                    f"Draf pesanan atas nama {sess.pending['customer_name']}: "
                    f"{qty}x {prod['name']} (Total {tot}). "
                    "Balas 'ya' atau tekan tombol Ya, Konfirmasi untuk mencatat ke sistem."
                )
                if sess.history and sess.history[-1].get("role") == "model":
                    sess.history[-1]["text"] = reply_obj.text
                return
            if isinstance(res, dict) and "error" in res:
                reply_obj.text = f"Maaf, {res['error']}."
                if sess.history and sess.history[-1].get("role") == "model":
                    sess.history[-1]["text"] = reply_obj.text
                return

    if matched and matched[0]["stock"] > 0 and any(w in reply_lower for w in ("habis", "kosong", "tidak tersedia", "stok 0")):
        prod = matched[0]
        pr = f"Rp{int(prod['price']):,}".replace(",", ".")
        reply_obj.text = f"{prod['name']} masih tersedia {prod['stock']} unit dengan harga {pr}. Silakan sebutkan jumlah dan nama Anda untuk memesan."
        if sess.history and sess.history[-1].get("role") == "model":
            sess.history[-1]["text"] = reply_obj.text
        return

    # Guard: Cegah AI bilang pesanan "sudah dibuat" atau "siap diproses" sebelum konfirmasi
    if any(w in reply_lower for w in ("telah dibuat", "sudah dibuat", "pesanan tercatat", "pesanan berhasil", "siap untuk di-proses", "siap diproses", "siap untuk pembayaran", "siap bayar")):
        reply_obj.text = "Pesanan belum tersimpan karena draf belum dibuat. Ketik format: \"Pesan 1 [Nama Produk] atas nama [Nama Anda]\"."
        if sess.history and sess.history[-1].get("role") == "model":
            sess.history[-1]["text"] = reply_obj.text


@router.post("/chat")
async def chat_endpoint(req: ChatRequest, request: Request, response: Response):
    if not req.message.strip():
        raise HTTPException(status_code=400, detail="Pesan tidak boleh kosong")

    sid = _get_or_create_session(request, response)
    sess, chat_sid = _build_session_from_db(sid)

    # Inject product context ke dalam pesan user (tidak merusak history structure)
    old_len     = len(sess.history)
    enriched_msg = _inject_product_context(sess, req.message)

    reply_obj = _agent_instance.chat(sess, enriched_msg, order_session_id=sid)
    _guard_reply_against_hallucination(sess, req.message, reply_obj)

    # Persist hanya pesan dari user/model/tool ke DB
    _persist_new_messages(chat_sid, old_len, sess)

    if reply_obj.order:
        db.chat_session_inc_orders(chat_sid)
        with db.get_conn() as conn:
            conn.execute(
                "UPDATE chat_sessions SET orders_made=?, updated_at=? WHERE id=?",
                (sess.orders_made, db.now_str(), chat_sid)
            )

    if sess.pending:
        db.draft_save(chat_sid, sess.pending)
    else:
        db.draft_clear(chat_sid)

    return {
        "reply": security.sanitize_reply(reply_obj.text),
        "pending": sess.pending,
        "order": reply_obj.order,
        "tool_calls": [{"tool": c.get("name",""), "args": c.get("args",{}), "ok": c.get("ok",True)}
                       for c in reply_obj.tool_calls],
        "session_count": sess.msg_count,
        "max_session": config.MAX_MESSAGES_PER_SESSION,
    }


@router.post("/chat/confirm")
async def confirm_endpoint(request: Request, response: Response):
    sid = _get_or_create_session(request, response)
    sess, chat_sid = _build_session_from_db(sid)
    old_len = len(sess.history)

    # Pass customer sid supaya order.session_id = cookie sid, bukan chat_sid
    reply_obj = _agent_instance.confirm(sess, order_session_id=sid)

    _persist_new_messages(chat_sid, old_len, sess)
    db.draft_clear(chat_sid)

    if reply_obj.order:
        db.chat_session_inc_orders(chat_sid)
        with db.get_conn() as conn:
            conn.execute(
                "UPDATE chat_sessions SET orders_made=?, updated_at=? WHERE id=?",
                (sess.orders_made, db.now_str(), chat_sid)
            )

    return {"result": reply_obj.text, "pending": None}


@router.post("/chat/cancel")
async def cancel_endpoint(request: Request, response: Response):
    sid = _get_or_create_session(request, response)
    sess, chat_sid = _build_session_from_db(sid)
    old_len = len(sess.history)

    reply_obj = _agent_instance.cancel(sess)

    _persist_new_messages(chat_sid, old_len, sess)
    db.draft_clear(chat_sid)

    return {"result": reply_obj.text, "pending": None}


@router.post("/chat/reset")
async def reset_endpoint(request: Request, response: Response):
    sid = _get_or_create_session(request, response)
    db.chat_session_reset(sid)
    return {"status": "ok", "message": "Sesi chat telah direset"}


# ═══════════════════════════════════════════════════════
# AUTO-REFRESH POLLING ENDPOINT (Admin Only)
# ═══════════════════════════════════════════════════════

@router.get("/orders/live")
@rate_limit
async def get_orders_live(request: Request, date: str = None):
    """
    Endpoint untuk auto-refresh admin dashboard.
    Return JSON data orders untuk tanggal tertentu.
    Protected dengan admin session auth.
    
    Query params:
    - date: YYYY-MM-DD format (optional, default: today)
    
    Response format:
    {
        "success": true,
        "timestamp": "2026-12-06T14:32:15",
        "data": {
            "orders": [...],
            "total_omzet": 150000,
            "total_orders": 5
        }
    }
    """
    from web import deps
    from datetime import datetime
    
    # Auth check: require admin session
    cookie = request.cookies.get(deps.SESSION_COOKIE)
    if not deps.verify_admin_token(cookie):
        return {
            "success": False,
            "error": "Unauthorized: Admin session required",
            "timestamp": datetime.now().isoformat()
        }
    
    try:
        # Default ke hari ini kalau date tidak disediakan
        target_date = date or db.today_str()
        
        # Validate date format (YYYY-MM-DD)
        try:
            datetime.strptime(target_date, "%Y-%m-%d")
        except ValueError:
            return {
                "success": False,
                "error": f"Invalid date format: {target_date}. Expected YYYY-MM-DD",
                "timestamp": datetime.now().isoformat()
            }
        
        with db.get_conn() as conn:
            # Query orders untuk tanggal tertentu
            orders_rows = conn.execute(
                "SELECT * FROM orders WHERE date(created_at) = ? ORDER BY id DESC",
                (target_date,)
            ).fetchall()
            
            # Convert to dict dan hitung total
            orders = [dict(row) for row in orders_rows]
            total_omzet = sum(order["total"] for order in orders)
            total_orders = len(orders)
        
        return {
            "success": True,
            "timestamp": datetime.now().isoformat(),
            "data": {
                "orders": orders,
                "total_omzet": total_omzet,
                "total_orders": total_orders
            }
        }
    
    except Exception as e:
        # Handle error gracefully
        import logging
        logging.getLogger("routes_api").error(f"Error in /api/orders/live: {e}")
        return {
            "success": False,
            "error": f"Internal server error: {str(e)}",
            "timestamp": datetime.now().isoformat()
        }

# ═══════════════════════════════════════════════════════
# CACHE MANAGEMENT ENDPOINT (Admin Only)
# ═══════════════════════════════════════════════════════

@router.post("/admin/cache/invalidate")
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
    from datetime import datetime
    
    # Auth check: require admin session
    cookie = request.cookies.get(deps.SESSION_COOKIE)
    if not deps.verify_admin_token(cookie):
        return {
            "status": "error",
            "message": "Unauthorized: Admin session required",
            "timestamp": datetime.now().isoformat()
        }
    
    try:
        # Get stats before clearing
        stats_before = tools.get_cache_stats()
        
        # Invalidate cache
        tools.invalidate_cache()
        
        # Get stats after clearing
        stats_after = tools.get_cache_stats()
        
        return {
            "status": "ok",
            "message": "Cache cleared successfully",
            "timestamp": datetime.now().isoformat(),
            "stats_before": stats_before,
            "stats_after": stats_after
        }
    
    except Exception as e:
        import logging
        logging.getLogger("routes_api").error(f"Error in /api/admin/cache/invalidate: {e}")
        return {
            "status": "error",
            "message": f"Internal server error: {str(e)}",
            "timestamp": datetime.now().isoformat()
        }
