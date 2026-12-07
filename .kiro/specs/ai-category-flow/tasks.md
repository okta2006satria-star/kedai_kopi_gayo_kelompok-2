# Tasks: AI Category-Based Order Flow

## Task 1: Update System Prompt with Category Flow [prompts]
**Status:** not_started  
**Priority:** high  
**Assigned To:** spec-task-execution subagent

**Description:**
Update system prompt di \core/prompts.py\ untuk implement 5-step category-based order flow.

**Requirements:**
- Add category selection step BEFORE showing products
- Guide AI to ask category first: "Mau cari yang mana? Minuman, Makanan, atau Alat kopi?"
- Support both guided flow (category first) dan direct order (user sudah tau mau apa)
- Keep backward compatibility dengan existing direct order flow

**Implementation Details:**
File: \core/prompts.py\

Add to SYSTEM_PROMPT after "ATURAN WAJIB" section:

\\\python
ALUR PEMESANAN BERTAHAP (BARU):

**Jika user BELUM JELAS mau pesan apa** (contoh: "mau pesan", "cari menu", "list produk"):
1. **Step 1 - Tanya Kategori**: 
   "Mau cari yang mana?
    1️⃣ Minuman (Kopi, Teh, dll)
    2️⃣ Makanan (Roti, Snack, dll)
    3️⃣ Alat Kopi (Grinder, V60, dll)"

2. **Step 2 - List by Category**: 
   Panggil search_products(query="", category="Minuman") sesuai pilihan user
   Tampilkan hasil dengan format:
   "Ini daftar [kategori] kami:
    1. [Nama] - Rp[harga] (stok: [jumlah])
    2. ...
    Mau pesan yang mana?"

3. **Step 3 - Product Selection**:
   User pilih produk (by nomor atau nama)
   Confirm: "Oke, [nama produk]. Berapa banyak dan atas nama siapa?"

4. **Step 4 - Quantity & Name**:
   User input jumlah + nama
   Panggil create_order() untuk buat draft

5. **Step 5 - Confirmation**:
   Tampilkan draft dengan format:
   "📋 Pesanan #XX (Nama)
    - [Qty]x [Produk] ([Harga]) = [Subtotal]
    Total: [Total]
    
    Balas 'ya' untuk konfirmasi atau 'batal' untuk mengubah."

**Jika user SUDAH JELAS** (contoh: "1 espresso gayo atas nama Budi"):
- Langsung ke Step 4 (skip category selection)
- Panggil check_stock atau search_products untuk validasi produk
- Lanjut ke create_order

**Kategori yang Valid**:
- "Minuman" atau "Biji Kopi" atau "Alat"
- Alias: Minuman = kopi/teh/drink, Biji = beans/roasted, Alat = equipment/tools
\\\

**Testing:**
Test alur category:
- User: "mau pesan dong"
- Expected: AI tanya kategori (Minuman/Makanan/Alat)
- User: "minuman"
- Expected: AI panggil search_products(query="", category="Minuman")

Test alur direct:
- User: "1 espresso gayo atas nama Budi"
- Expected: AI skip category, langsung proses order

**Acceptance Criteria:**
- [ ] System prompt includes 5-step category flow instructions
- [ ] AI asks for category when user intent is vague ("mau pesan", "list menu")
- [ ] AI skips category when user already specifies product name
- [ ] Backward compatibility maintained (direct orders still work)

---

## Task 2: Add Category Parameter to search_products Tool [backend-tools]
**Status:** not_started  
**Priority:** high  
**Assigned To:** spec-task-execution subagent

**Description:**
Update \search_products()\ function di \core/tools.py\ untuk support category filtering.

**Requirements:**
- Add \category\ parameter to \search_products(query, category="")\
- Filter results by \products.category\ column
- Support exact match: "Minuman", "Biji Kopi", "Alat"
- If category="" → return all products (existing behavior)

**Implementation Details:**
File: \core/tools.py\

**Current code** (approximate):
\\\python
def search_products(query: str, category: str = "", db_path=None) -> dict:
    # ... existing query logic ...
    sql = "SELECT * FROM products WHERE is_active = 1 AND name LIKE ? LIMIT 20"
    rows = cur.execute(sql, (f"%{query}%",)).fetchall()
\\\

**New code**:
\\\python
def search_products(query: str, category: str = "", db_path=None) -> dict:
    db = sqlite3.connect(db_path or config.DB_PATH)
    cur = db.cursor()
    
    # Build SQL with category filter
    sql = "SELECT * FROM products WHERE is_active = 1"
    params = []
    
    if query.strip():
        sql += " AND (name LIKE ? OR description LIKE ?)"
        params.extend([f"%{query}%", f"%{query}%"])
    
    if category.strip():
        sql += " AND category = ?"
        params.append(category.strip())
    
    sql += " ORDER BY name LIMIT 20"
    
    rows = cur.execute(sql, params).fetchall()
    
    # ... rest of existing logic ...
\\\

**Database schema verification:**
Check if \products.category\ column exists:
\\\sql
SELECT sql FROM sqlite_master WHERE name='products';
\\\

If column missing, add migration (unlikely, check first).

**Testing:**
\\\python
# Test 1: Category filter
result = search_products(query="", category="Minuman")
# Expected: Only products with category="Minuman"

# Test 2: Query + Category
result = search_products(query="gayo", category="Minuman")
# Expected: Products matching "gayo" AND category="Minuman"

# Test 3: Backward compat (no category)
result = search_products(query="kopi", category="")
# Expected: All products matching "kopi" (any category)
\\\

**Acceptance Criteria:**
- [ ] \search_products()\ accepts \category\ parameter
- [ ] SQL query filters by category when provided
- [ ] Backward compatible (category="" returns all products)
- [ ] Database schema supports category column

---

## Task 3: Add Conversation State Tracking [backend-state]
**Status:** not_started  
**Priority:** medium  
**Assigned To:** spec-task-execution subagent  
**Dependencies:** Task 1

**Description:**
Add conversation state tracking ke \Session\ dataclass untuk track 5-step order flow progress.

**Requirements:**
- Track current step: None, "category_selection", "product_selection", "details_input", "awaiting_confirmation"
- Track selected category: None, "Minuman", "Biji Kopi", "Alat"
- Reset state after order confirmed or cancelled

**Implementation Details:**
File: \core/agent.py\

**Current Session dataclass**:
\\\python
@dataclass
class Session:
    id: str = field(default_factory=lambda: uuid.uuid4().hex[:12])
    history: list = field(default_factory=list)
    pending: dict | None = None
    msg_count: int = 0
    orders_made: int = 0
    last_ts: float = 0.0
\\\

**Updated Session dataclass**:
\\\python
@dataclass
class Session:
    id: str = field(default_factory=lambda: uuid.uuid4().hex[:12])
    history: list = field(default_factory=list)
    pending: dict | None = None
    msg_count: int = 0
    orders_made: int = 0
    last_ts: float = 0.0
    # NEW: Conversation state for category flow
    flow_state: str | None = None  # None, "category_selection", "product_selection", "details_input", "awaiting_confirmation"
    selected_category: str | None = None  # None, "Minuman", "Biji Kopi", "Alat"
\\\

**State transitions** (add logic to \Agent.chat()\):
1. User says "mau pesan" → \low_state = "category_selection"\
2. User picks category → \low_state = "product_selection"\, \selected_category = "Minuman"\
3. User picks product → \low_state = "details_input"\
4. create_order called → \low_state = "awaiting_confirmation"\
5. User confirms → reset \low_state = None\, \selected_category = None\

**State reset conditions**:
- Order confirmed (\Agent.confirm()\)
- Order cancelled (user says "batal")
- User starts new topic (not order-related)

**Testing:**
\\\python
session = Session()
# Initial state
assert session.flow_state is None
assert session.selected_category is None

# After category selection
session.flow_state = "product_selection"
session.selected_category = "Minuman"
assert session.flow_state == "product_selection"
\\\

**Acceptance Criteria:**
- [ ] Session dataclass includes \low_state\ and \selected_category\ fields
- [ ] State transitions correctly during order flow
- [ ] State resets after order confirmed or cancelled
- [ ] No breaking changes to existing Session usage

---

## Task 4: Implement Category Detection Logic in Agent [backend-logic]
**Status:** not_started  
**Priority:** high  
**Assigned To:** spec-task-execution subagent  
**Dependencies:** Task 2, Task 3

**Description:**
Add logic to \Agent.chat()\ untuk detect user intent dan manage category flow state transitions.

**Requirements:**
- Detect vague order intent: "mau pesan", "list menu", "cari produk"
- Detect category selection: "minuman", "makanan", "alat", "1️⃣", "2️⃣", "3️⃣"
- Inject category to search_products tool calls
- Handle direct orders (skip category flow)

**Implementation Details:**
File: \core/agent.py\, function \Agent.chat()\

**Add intent detection** (before LLM call):
\\\python
def _detect_order_intent(user_msg: str) -> str:
    """Detect if user wants to browse products (vague) or direct order (specific)."""
    lower = user_msg.lower().strip()
    
    # Vague intent (trigger category flow)
    vague_patterns = [
        "mau pesan", "list", "menu", "cari", "ada apa", "apa aja", 
        "lihat produk", "katalog", "punya apa"
    ]
    if any(p in lower for p in vague_patterns):
        return "browse"
    
    # Direct intent (skip category, specific product mentioned)
    # Example: "1 espresso", "2 roti", "beli grinder"
    if re.search(r"\d+\s*(x|buah|pcs)?\s+\w+", lower):  # quantity + product
        return "direct"
    
    if any(word in lower for word in ["pesan", "beli", "order"]):
        return "direct"  # Assume specific if not caught by vague patterns
    
    return "none"

# In Agent.chat():
intent = _detect_order_intent(user_msg)
if intent == "browse" and not session.flow_state:
    session.flow_state = "category_selection"
\\\

**Add category detection** (from user response):
\\\python
def _extract_category(user_msg: str) -> str | None:
    """Extract category from user message."""
    lower = user_msg.lower().strip()
    
    if any(w in lower for w in ["minuman", "kopi", "teh", "drink", "1", "1️⃣"]):
        return "Minuman"
    if any(w in lower for w in ["makanan", "roti", "snack", "food", "2", "2️⃣"]):
        return "Biji Kopi"  # NOTE: Check actual category name in DB
    if any(w in lower for w in ["alat", "equipment", "tools", "grinder", "v60", "3", "3️⃣"]):
        return "Alat"
    
    return None

# In Agent.chat():
if session.flow_state == "category_selection":
    category = _extract_category(user_msg)
    if category:
        session.selected_category = category
        session.flow_state = "product_selection"
\\\

**Inject category into tool calls** (modify \_run_tool\):
\\\python
def _run_tool(self, session: Session, name: str, args: dict) -> dict:
    # ... existing code ...
    if name == "search_products":
        # Inject selected_category if in product_selection state
        if session.flow_state == "product_selection" and session.selected_category:
            args["category"] = session.selected_category
        
        result = tools.search_products(
            str(args.get("query", "")), 
            str(args.get("category", "")),  # Will use injected category
            self.db_path
        )
\\\

**Testing:**
Test intent detection:
- "mau pesan" → browse
- "1 espresso gayo" → direct
- "list menu" → browse

Test category extraction:
- "minuman" → "Minuman"
- "2️⃣" → "Biji Kopi"
- "alat kopi" → "Alat"

**Acceptance Criteria:**
- [ ] Intent detection correctly identifies browse vs direct orders
- [ ] Category extraction works for text and emoji inputs
- [ ] \selected_category\ injected into search_products calls
- [ ] Direct orders bypass category flow
- [ ] State transitions match flow diagram

---

## Task 5: Add Confirmation Button HTML to Order Summary [frontend-integration]
**Status:** not_started  
**Priority:** medium  
**Assigned To:** spec-task-execution subagent  
**Dependencies:** Task 1

**Description:**
Modify order confirmation message di \Agent.confirm()\ untuk include HTML button "Konfirmasi Pesanan".

**Requirements:**
- Add \<button class="order-confirm-btn" data-action="confirm">Konfirmasi Pesanan</button>\ to draft order summary
- Button should be visually distinct (use existing design system colors)
- Keep text-based confirmation ("ya/iya") as fallback

**Implementation Details:**
File: \core/agent.py\, function that generates draft order summary (likely in \_run_tool\ for create_order result)

**Current draft message** (approximate):
\\\python
"Draf pesanan atas nama {customer_name}: {items_summary}. Total Rp{total}. Balas 'ya' untuk konfirmasi atau 'batal' untuk mengubah."
\\\

**New draft message with button**:
\\\python
def _format_order_draft(draft: dict) -> str:
    customer_name = draft["customer_name"]
    items = draft["items"]
    total = draft["total_price"]
    
    # Format items list
    items_text = "\n".join([
        f"- {item['qty']}x {item['product_name']} (Rp{item['price']:,}) = Rp{item['subtotal']:,}"
        for item in items
    ])
    
    # Build message with button
    msg = f"""📋 Draf Pesanan (belum tersimpan)
Nama: {customer_name}
{items_text}

💰 Total: Rp{total:,}

<button class="order-confirm-btn" data-action="confirm" style="background:#8B4513;color:white;padding:12px 24px;border:none;border-radius:8px;font-size:16px;font-weight:bold;cursor:pointer;margin:8px 0;">
  ✅ Konfirmasi Pesanan
</button>

Atau balas 'ya' untuk konfirmasi, 'batal' untuk mengubah."""
    
    return msg
\\\

**Find where draft message is generated:**
Grep for "Draf pesanan" or "awaiting_user_confirmation" in \core/agent.py\

**Button styling**:
- Use inline styles for now (or add CSS class to \web/templates/base.html\)
- Background: \#8B4513\ (saddle brown, matches coffee theme)
- Text: white, bold, 16px
- Padding: 12px 24px (44px min touch target for mobile)
- Border radius: 8px (rounded)

**Testing:**
- Create draft order
- Expected: Message includes HTML button
- Expected: Button is clickable (frontend handling in Task 6)

**Acceptance Criteria:**
- [ ] Draft order summary includes HTML \<button>\ element
- [ ] Button has \data-action="confirm"\ attribute
- [ ] Button is styled appropriately (inline or CSS class)
- [ ] Text confirmation fallback still works

---

## Task 6: Handle Button Click in Chat Frontend [frontend-js]
**Status:** not_started  
**Priority:** medium  
**Assigned To:** spec-task-execution subagent  
**Dependencies:** Task 5

**Description:**
Add JavaScript event handler di chat frontend untuk capture button click dan send confirmation message.

**Requirements:**
- Detect button click dengan selector \.order-confirm-btn\
- Send message "ya" (or special token) to backend when button clicked
- Disable button after click (prevent double submission)
- Show loading state during submission

**Implementation Details:**
File: \web/templates/pages/chat_customer.html\ (or equivalent chat template)

**Add event delegation** (after chat messages rendered):
\\\javascript
// Event delegation for dynamically added buttons
document.getElementById('chatMessages').addEventListener('click', function(e) {
    if (e.target.classList.contains('order-confirm-btn') || e.target.closest('.order-confirm-btn')) {
        e.preventDefault();
        
        const btn = e.target.closest('.order-confirm-btn') || e.target;
        
        // Prevent double click
        if (btn.disabled) return;
        btn.disabled = true;
        btn.textContent = '⏳ Memproses...';
        btn.style.opacity = '0.6';
        
        // Send confirmation message
        const confirmMsg = 'ya';  // Trigger AFFIRM regex
        sendMessage(confirmMsg);  // Use existing sendMessage function
    }
});
\\\

**Find existing sendMessage function:**
Grep for "function sendMessage" or similar in chat template

**Alternative approach** (if sendMessage not accessible):
\\\javascript
// Programmatically fill input and submit form
const chatInput = document.getElementById('chatInput');  // Find actual input ID
const chatForm = document.getElementById('chatForm');    // Find actual form ID

chatInput.value = 'ya';
chatForm.dispatchEvent(new Event('submit'));
\\\

**Testing:**
1. Create draft order (via chat: "1 espresso atas nama Test")
2. See draft message with button
3. Click "Konfirmasi Pesanan" button
4. Expected: Message "ya" sent automatically
5. Expected: Button disabled with loading state
6. Expected: Order confirmed by backend

**Acceptance Criteria:**
- [ ] Button click detected by JavaScript event handler
- [ ] Clicking button sends confirmation message ("ya")
- [ ] Button disabled after click (no double submission)
- [ ] Loading state shown during processing
- [ ] Works on mobile and desktop

---

## Task 7: Update Database Schema (if needed) [database]
**Status:** not_started  
**Priority:** low  
**Assigned To:** spec-task-execution subagent  
**Dependencies:** Task 2

**Description:**
Verify \products.category\ column exists. If missing, add migration script.

**Requirements:**
- Check if \products\ table has \category\ column
- If missing, create migration to add column
- Populate existing products with categories based on product names

**Implementation Details:**

**Step 1: Check schema**
\\\ash
sqlite3 database.db "PRAGMA table_info(products);"
\\\

Look for \category\ column in output.

**Step 2: If column exists** → Task complete, no changes needed.

**Step 3: If column missing** → Create migration:

File: \db/migrations/003_add_product_category.sql\ (or next number)

\\\sql
-- Add category column to products table
ALTER TABLE products ADD COLUMN category TEXT DEFAULT 'Minuman';

-- Populate categories based on product names
UPDATE products SET category = 'Minuman' 
WHERE name LIKE '%Kopi%' OR name LIKE '%Espresso%' OR name LIKE '%Latte%' OR name LIKE '%Teh%';

UPDATE products SET category = 'Biji Kopi'
WHERE name LIKE '%Gayo%' AND name NOT LIKE '%Espresso%' AND name NOT LIKE '%Latte%';

UPDATE products SET category = 'Alat'
WHERE name LIKE '%Grinder%' OR name LIKE '%V60%' OR name LIKE '%French Press%' OR name LIKE '%Filter%';

-- Verify categorization
SELECT category, COUNT(*) as count FROM products GROUP BY category;
\\\

**Run migration**:
\\\ash
sqlite3 database.db < db/migrations/003_add_product_category.sql
\\\

**Step 4: Update seed data** (if exists)
File: \db/seed.sql\ or similar

Add \category\ to INSERT statements:
\\\sql
INSERT INTO products (name, description, price, stock, is_active, category) 
VALUES ('Espresso Gayo', '...', 18000, 73, 1, 'Minuman');
\\\

**Testing:**
\\\ash
# Verify column exists
sqlite3 database.db "PRAGMA table_info(products);"

# Check categories populated
sqlite3 database.db "SELECT category, COUNT(*) FROM products GROUP BY category;"
# Expected output:
# Minuman|8
# Biji Kopi|5
# Alat|7
\\\

**Acceptance Criteria:**
- [ ] \products.category\ column exists in database
- [ ] All existing products have category assigned
- [ ] Categories: "Minuman", "Biji Kopi", "Alat"
- [ ] Migration script documented (if created)

---

## Task 8: Testing - End-to-End Category Flow [testing]
**Status:** not_started  
**Priority:** high  
**Assigned To:** spec-task-execution subagent  
**Dependencies:** Task 1, Task 2, Task 4, Task 5, Task 6

**Description:**
Test complete category-based order flow end-to-end, covering both guided and direct order paths.

**Test Cases:**

### Test Case 1: Guided Category Flow (Happy Path)
**Steps:**
1. User: "mau pesan dong"
2. Expected: AI asks "Mau cari yang mana? 1️⃣ Minuman 2️⃣ Makanan 3️⃣ Alat"
3. User: "minuman"
4. Expected: AI calls \search_products(query="", category="Minuman")\
5. Expected: AI shows list of Minuman products (8 items)
6. User: "espresso gayo 2 atas nama Budi"
7. Expected: AI calls \create_order(customer_name="Budi", items=[{"product_id":6, "qty":2}])\
8. Expected: AI shows draft with button
9. User: *clicks button* (or types "ya")
10. Expected: Order #XX confirmed and saved to database

**Acceptance:**
- [~] All steps execute correctly
- [~] Category filtering works (only Minuman shown)
- [~] Button appears in draft message
- [~] Order saved after confirmation

### Test Case 2: Direct Order (Bypass Category)
**Steps:**
1. User: "1 espresso gayo atas nama Andi"
2. Expected: AI skips category question (flow_state stays None)
3. Expected: AI calls \check_stock("Espresso Gayo")\ or \search_products(query="espresso gayo")\
4. Expected: AI calls \create_order(customer_name="Andi", items=[...])\
5. Expected: Draft shown with button
6. User: "ya"
7. Expected: Order confirmed

**Acceptance:**
- [~] Category selection skipped
- [~] Direct order processed correctly
- [~] Backward compatibility maintained

### Test Case 3: Category Switch Mid-Flow
**Steps:**
1. User: "list menu"
2. AI: asks category
3. User: "minuman"
4. AI: shows Minuman products
5. User: "eh salah, mau lihat alat kopi"
6. Expected: AI resets to category selection
7. Expected: AI calls \search_products(category="Alat")\

**Acceptance:**
- [~] User can change category mid-flow
- [~] State resets correctly

### Test Case 4: Cancel Order
**Steps:**
1. User: "1 kopi atas nama Test"
2. AI: shows draft with button
3. User: "batal"
4. Expected: Draft cleared, flow_state reset
5. Expected: AI confirms cancellation

**Acceptance:**
- [~] Cancel works from draft state
- [~] State resets properly

### Test Case 5: Multiple Products (Stress Test)
**Steps:**
1. User: "mau pesan"
2. AI: asks category
3. User: "minuman"
4. AI: shows Minuman list
5. User: "1 espresso, 2 latte, 1 americano atas nama Multi"
6. Expected: AI creates draft with 3 items
7. User: confirms
8. Expected: Order saved with all 3 items

**Acceptance:**
- [~] Multi-item orders work
- [~] Total calculated correctly

### Test Case 6: Edge Cases
**Test 6a: Invalid category**
- User: "mau pesan" → "pizza" (not valid category)
- Expected: AI asks to pick valid category

**Test 6b: Missing customer name**
- User: "1 kopi" (no name)
- Expected: AI asks "Atas nama siapa?"

**Test 6c: Out of stock**
- User: orders product with stock=0
- Expected: AI suggests alternatives

**Test 6d: Emoji category selection**
- User: "1️⃣" (emoji)
- Expected: AI recognizes as Minuman category

**Acceptance:**
- [~] All edge cases handled gracefully
- [~] No crashes or unexpected errors

### Test Case 7: Button Interaction (Frontend)
**Steps:**
1. Create draft order on mobile device
2. Tap "Konfirmasi Pesanan" button
3. Expected: Button disabled with loading state
4. Expected: Order confirmed within 2 seconds
5. Expected: No double submission

**Acceptance:**
- [~] Button works on mobile (44px touch target)
- [~] Button disabled after click
- [~] No double order creation

### Manual Testing Checklist
- [ ] Test on Chrome desktop
- [ ] Test on Chrome mobile
- [ ] Test on Safari iOS
- [ ] Test with slow network (throttling)
- [ ] Test with JavaScript disabled (text fallback)

### Performance Metrics
- [ ] Category selection response < 500ms
- [ ] Product list load < 1 second
- [ ] Order confirmation < 2 seconds
- [ ] No memory leaks after 10 orders

**Bug Fixes:**
- Fix semua bugs yang ditemukan during testing
- Pastikan no regression pada existing features

**Acceptance Criteria:**
- [ ] All test cases pass (7/7)
- [ ] No critical bugs found
- [ ] Performance metrics met
- [ ] Mobile-friendly and accessible
- [ ] Backward compatibility verified

---

## Summary

**Total Tasks:** 8  
**High Priority:** 4 (Task 1, 2, 4, 8)  
**Medium Priority:** 3 (Task 3, 5, 6)  
**Low Priority:** 1 (Task 7)

**Estimated Completion:**
- Backend (Tasks 1-4, 7): ~4 hours
- Frontend (Tasks 5-6): ~2 hours  
- Testing (Task 8): ~2 hours
- **Total:** ~8 hours

**Critical Path:**
Task 1 → Task 2 → Task 4 → Task 8  
(System prompt → Category filtering → Intent detection → Testing)

**Dependencies:**
- Task 3, 5, 6 can be done in parallel after Task 1
- Task 7 (database) should be checked early (might be already done)
- Task 8 requires all other tasks completed

