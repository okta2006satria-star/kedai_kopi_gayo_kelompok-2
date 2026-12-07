"""Agen pemesanan. Tidak mengimpor streamlit.

Gerbang konfirmasi dijaga oleh kode, bukan oleh prompt:
  - create_order dari model hanya menyiapkan draft (session.pending).
  - Penulisan ke database hanya terjadi di Agent.confirm(), dipicu tombol 'Ya' atau balasan 'ya'.
"""
import re
import time
import uuid
from dataclasses import dataclass, field

from . import config, tools
from .prompts import SYSTEM_PROMPT
from .security import clean_text, sanitize_reply
from .tool_specs import ALLOWED_TOOLS

AFFIRM = re.compile(r"(?:^|\b)(ya|iya|iyaa|yup|yap|yes|y|oke|ok|okay|siap|yakin|konfirmasi|lanjut(kan)?|betul|benar|setuju|gas|baik|boleh|deal|confirm)(?:\b|$|\s|,|\.)", re.I)
CANCEL = re.compile(r"^\s*(tidak|nggak|ngga|ga|gak|batal(kan)?|cancel|no|jangan)\b.{0,25}$", re.I)


@dataclass
class Session:
    id: str = field(default_factory=lambda: uuid.uuid4().hex[:12])
    history: list = field(default_factory=list)
    pending: dict | None = None
    msg_count: int = 0
    orders_made: int = 0
    last_ts: float = 0.0
    # Conversation state for category-based order flow
    flow_state: str | None = None  # None, "category_selection", "product_selection", "details_input", "awaiting_confirmation"
    selected_category: str | None = None  # None, "Biji", "Minuman", "Makanan", "Alat"


@dataclass
class AgentReply:
    text: str
    tool_calls: list = field(default_factory=list)   # [{"name","args","ok"}]
    pending: dict | None = None
    order: dict | None = None


def _plain(x):
    if isinstance(x, dict):
        return {str(k): _plain(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [_plain(v) for v in x]
    return x


def _detect_order_intent(user_msg: str) -> str:
    """Detect if user wants to browse products (vague) or direct order (specific).
    
    Returns:
        "browse" - user wants to explore products (trigger category flow)
        "direct" - user has specific product in mind (skip category)
        "none" - not order-related
    """
    lower = user_msg.lower().strip()
    
    # Vague intent (trigger category flow)
    vague_patterns = [
        "mau pesan", "list", "menu", "cari", "ada apa", "apa aja",
        "lihat produk", "katalog", "punya apa", "ada menu",
        "cek menu", "liat menu", "lihat menu"
    ]
    if any(p in lower for p in vague_patterns):
        # Check if it's specific despite having vague words
        # e.g., "mau pesan espresso" is direct, not browse
        if re.search(r"\d+\s*(x|buah|pcs)?\s+\w+", lower):  # quantity + product
            return "direct"
        return "browse"
    
    # Direct intent (skip category, specific product mentioned)
    # Example: "1 espresso", "2 roti", "beli grinder"
    if re.search(r"\d+\s*(x|buah|pcs)?\s+\w+", lower):  # quantity + product
        return "direct"
    
    if any(word in lower for word in ["pesan", "beli", "order"]):
        # Could be vague or direct, check context
        return "direct"  # Default to direct if order keyword found
    
    return "none"


def _extract_category(user_msg: str) -> str | None:
    """Extract category from user message.
    
    Returns:
        "Minuman", "Makanan", "Biji", "Alat", or None
    """
    lower = user_msg.lower().strip()
    
    # Minuman category
    if any(w in lower for w in ["minuman", "kopi", "teh", "drink", "latte", "espresso", "americano"]):
        return "Minuman"
    if lower in ["1", "1️⃣"] or re.match(r"^1\b", lower):
        return "Minuman"
    
    # Makanan category
    if any(w in lower for w in ["makanan", "roti", "snack", "food", "pisang", "mie", "timphan"]):
        return "Makanan"
    if lower in ["2", "2️⃣"] or re.match(r"^2\b", lower):
        return "Makanan"
    
    # Biji category
    if any(w in lower for w in ["biji", "beans", "arabika", "robusta", "natural", "honey"]):
        return "Biji"
    if lower in ["3", "3️⃣"] or re.match(r"^3\b", lower):
        return "Biji"
    
    # Alat category
    if any(w in lower for w in ["alat", "equipment", "tools", "grinder", "v60", "dripper", "tumbler", "filter"]):
        return "Alat"
    if lower in ["4", "4️⃣"] or re.match(r"^4\b", lower):
        return "Alat"
    
    return None


class Agent:
    def __init__(self, llm, db_path=None, system_prompt: str = SYSTEM_PROMPT):
        self.llm = llm
        self.db_path = db_path
        self.system = system_prompt

    # ---------- eksekusi tool ----------
    def _run_tool(self, session: Session, name: str, args: dict) -> dict:
        if name not in ALLOWED_TOOLS:
            result = {"error": "Tool tidak tersedia"}
            tools.log_tool(session.id, name[:40], {}, result, self.db_path)
            return result
        args = _plain(args or {})
        try:
            if name == "search_products":
                # Inject selected_category if in product_selection state
                if session.flow_state == "product_selection" and session.selected_category:
                    args["category"] = session.selected_category
                result = tools.search_products(str(args.get("query", "")), str(args.get("category", "")), self.db_path)
            elif name == "check_stock":
                result = tools.check_stock(args.get("product_id"), str(args.get("product_name", "")), self.db_path)
            else:  # create_order -> hanya draft
                if session.orders_made >= config.MAX_ORDERS_PER_SESSION:
                    result = {"error": "Batas pesanan per sesi tercapai"}
                else:
                    draft = tools.validate_order(args.get("customer_name", ""), args.get("items"), self.db_path)
                    if "error" in draft:
                        result = draft
                    else:
                        session.pending = draft
                        # Transition to awaiting_confirmation state
                        session.flow_state = "awaiting_confirmation"
                        result = {"status": "awaiting_user_confirmation", "draft": draft,
                                  "instruction": "Pesanan BELUM tersimpan. Tampilkan ringkasan dan minta pelanggan menjawab 'ya' atau 'batal'."}
        except Exception:
            result = {"error": "Terjadi kesalahan saat memproses permintaan"}
        tools.log_tool(session.id, name, args, result, self.db_path)
        return result

    # ---------- konfirmasi (satu-satunya jalur tulis) ----------
    def confirm(self, session: Session, order_session_id: str = None) -> AgentReply:
        draft = session.pending
        if not draft:
            return AgentReply("Belum ada pesanan yang menunggu konfirmasi.")
        if session.orders_made >= config.MAX_ORDERS_PER_SESSION:
            session.pending = None
            # Reset flow state
            session.flow_state = None
            session.selected_category = None
            return AgentReply("Batas pesanan per sesi tercapai.")
        # Pakai order_session_id (customer cookie sid) jika diberikan,
        # fallback ke session.id (chat_sid) untuk backward compat
        commit_sid = order_session_id or session.id
        res = tools.commit_order(commit_sid, draft, self.db_path)
        session.pending = None
        # Reset flow state after order confirmed
        session.flow_state = None
        session.selected_category = None
        tools.log_tool(session.id, "create_order", {"customer_name": draft["customer_name"], "confirmed": True}, res, self.db_path)
        if "error" in res:
            text = f"Maaf, pesanan gagal disimpan: {res['error']}. Coba kurangi jumlah atau pilih produk lain."
            ok = False
        else:
            session.orders_made += 1
            text = (f"Pesanan #{res['order_id']} atas nama {res['customer_name']} tercatat. "
                    f"Total Rp{res['total']:,}. Pemilik kedai sudah bisa melihatnya.").replace(",", ".")
            ok = True
        session.history.append({"role": "user", "text": "ya"})
        session.history.append({"role": "model", "text": text})
        return AgentReply(text, [{"name": "create_order", "args": {"confirmed": True}, "ok": ok}], None, res if ok else None)

    def cancel(self, session: Session) -> AgentReply:
        session.pending = None
        # Reset flow state after order cancelled
        session.flow_state = None
        session.selected_category = None
        text = "Pesanan dibatalkan. Tidak ada yang disimpan."
        session.history.append({"role": "user", "text": "batal"})
        session.history.append({"role": "model", "text": text})
        return AgentReply(text)

    # ---------- percakapan ----------
    def chat(self, session: Session, user_text: str, order_session_id: str = None) -> AgentReply:
        text = clean_text(user_text or "", config.MAX_MESSAGE_CHARS)
        if not text:
            return AgentReply("Silakan tulis pesanmu.")
        if len(str(user_text)) > config.MAX_MESSAGE_CHARS * 4:
            return AgentReply(f"Pesan terlalu panjang. Maksimal {config.MAX_MESSAGE_CHARS} karakter.")
        now = time.monotonic()
        if session.msg_count and now - session.last_ts < config.MIN_SECONDS_BETWEEN_MESSAGES:
            return AgentReply("Pelan-pelan ya, tunggu sebentar sebelum mengirim lagi.")
        if session.msg_count >= config.MAX_MESSAGES_PER_SESSION:
            return AgentReply("Batas percakapan sesi ini tercapai. Muat ulang halaman untuk mulai lagi.")
        session.last_ts = now
        session.msg_count += 1

        if session.pending and AFFIRM.match(text):
            return self.confirm(session, order_session_id=order_session_id)
        if session.pending and CANCEL.match(text):
            return self.cancel(session)
        
        # State machine logic for category flow
        # Detect intent only if not in a flow already
        if not session.flow_state:
            intent = _detect_order_intent(text)
            if intent == "browse":
                # User wants to browse products - enter category selection
                session.flow_state = "category_selection"
        
        # Handle category selection state
        if session.flow_state == "category_selection":
            category = _extract_category(text)
            if category:
                # User selected a category
                session.selected_category = category
                session.flow_state = "product_selection"
        
        # If user message contains order-like patterns while in product_selection, move to details_input
        elif session.flow_state == "product_selection":
            # Check if user is now giving order details (product + quantity + name)
            if any(word in text.lower() for word in ["atas nama", "nama", "pesan"]):
                session.flow_state = "details_input"
        
        # Clear pending draft if user starts new conversation (not affirm/cancel)
        if session.pending and not (AFFIRM.match(text) or CANCEL.match(text)):
            session.pending = None

        start = len(session.history)
        session.history.append({"role": "user", "text": text})
        calls_log: list = []
        try:
            for _ in range(config.MAX_TOOL_ROUNDS):
                resp = self.llm.generate(session.history, self.system)
                if not resp.calls:
                    final = sanitize_reply(resp.text) or "Maaf, bisa diulang? Aku bisa bantu menu, stok, dan pesanan."
                    session.history.append({"role": "model", "text": final, "raw": resp.raw})
                    return AgentReply(final, calls_log, session.pending)
                session.history.append({"role": "model", "text": resp.text, "calls": resp.calls, "raw": resp.raw})
                for c in resp.calls:
                    result = self._run_tool(session, c["name"], c["args"])
                    calls_log.append({"name": c["name"], "args": _plain(c["args"]), "ok": "error" not in result})
                    session.history.append({"role": "tool", "name": c["name"], "response": result})
            final = "Maaf, permintaanmu terlalu rumit. Coba satu langkah dulu, misalnya lihat menu."
        except Exception as exc:
            import traceback, logging
            logging.getLogger("agent").error("LLM error: %s\n%s", exc, traceback.format_exc())
            final = "Maaf, layanan AI sedang bermasalah. Coba lagi sebentar."
        del session.history[start:]  # buang giliran yang setengah jadi supaya riwayat tetap valid
        session.history.append({"role": "user", "text": text})
        session.history.append({"role": "model", "text": final})
        return AgentReply(final, calls_log, session.pending)
