# Tasks

## Task 1: Create Backend API Endpoint for Polling Orders [backend]
**Status:** completed  
**Priority:** high  
**Assigned To:** spec-task-execution subagent

**Description:**
Buat endpoint API baru /api/orders/live yang return JSON data orders untuk auto-refresh di frontend.

**Requirements:**
- Endpoint: GET /api/orders/live?date=YYYY-MM-DD
- Return format JSON: {"success": true, "timestamp": "...", "data": {"orders": [...], "total_omzet": 0, "total_orders": 0}}
- Include data: list orders, total omzet, total pesanan
- Protected dengan auth session (admin only)
- Handle error gracefully (return 200 dengan success: false)

**Implementation Details:**
- Buat di file: web/routes_api.py (tambahkan route baru)
- Reuse logic dari 
outes_admin.py function dmin_dashboard()
- Query database: SELECT * FROM orders WHERE date(created_at) = ? ORDER BY id DESC
- Format response:
\\\json
{
  "success": true,
  "timestamp": "2026-12-06T14:32:15",
  "data": {
    "orders": [
      {"id": 42, "customer_name": "Budi", "total": 150000, "status": "baru", "created_at": "2026-12-06T14:25:00"}
    ],
    "total_omzet": 150000,
    "total_orders": 1
  }
}
\\\

**Files to modify:**
- web/routes_api.py (add new route)

**Testing:**
- Test dengan curl: curl http://localhost:8000/api/orders/live?date=2026-12-06
- Expected: return JSON dengan list orders hari ini
- Test without auth: should return 401 Unauthorized

**Acceptance Criteria:**
- [x] Endpoint /api/orders/live accessible via GET
- [x] Return JSON format sesuai spec
- [x] Include timestamp ISO-8601
- [x] Protected dengan auth (admin only)
- [x] Handle error gracefully

---

## Task 2: Add Auto-Refresh JavaScript to Admin Dashboard [frontend]
**Status:** completed  
**Priority:** high  
**Assigned To:** spec-task-execution subagent  
**Dependencies:** Task 1

**Description:**
Tambahkan JavaScript di admin dashboard untuk polling endpoint /api/orders/live setiap 10 detik dan update DOM tanpa full page reload.

**Requirements:**
- Interval: 10 detik
- Method: Fetch API (native JavaScript, no jQuery)
- Update: table rows di .orders-scroll atau .o-table tbody
- Preserve: scroll position, dropdown state, animasi CSS existing
- Pause: saat user sedang interact dengan dropdown atau input

**Implementation Details:**
- File: web/templates/pages/admin_dashboard.html
- Tambahkan <script> section di akhir body sebelum </body>
- Fungsi utama:
  `javascript
  let refreshInterval = 10000; // 10 detik
  let isPaused = false;
  
  async function refreshOrders() {
    if (isPaused) return;
    
    try {
      const date = document.querySelector('input[name="date"]').value;
      const response = await fetch(/api/orders/live?date=);
      const json = await response.json();
      
      if (json.success) {
        updateOrdersTable(json.data.orders);
        updateBadges(json.data);
      }
    } catch (error) {
      console.error('Auto-refresh error:', error);
    }
  }
  
  function updateOrdersTable(orders) {
    const tbody = document.querySelector('.o-table tbody');
    // Preserve scroll position
    const scrollContainer = document.querySelector('.orders-scroll');
    const scrollTop = scrollContainer.scrollTop;
    
    // Update DOM (dengan fade-in untuk row baru)
    // ... logic update rows ...
    
    // Restore scroll
    scrollContainer.scrollTop = scrollTop;
  }
  
  // Start auto-refresh
  setInterval(refreshOrders, refreshInterval);
  `

**Smart Pause Logic:**
- Detect dropdown open: document.querySelectorAll('.o-sel').forEach(el => el.addEventListener('focus', () => isPaused = true))
- Resume setelah blur: setTimeout(() => isPaused = false, 3000)

**Files to modify:**
- web/templates/pages/admin_dashboard.html (add <script> section)

**Testing:**
- Buka /admin dashboard
- Buat order baru via chatbot di tab lain
- Expected: order muncul di tabel dalam < 15 detik tanpa refresh manual
- Test: klik dropdown status ? verify dropdown tidak close saat auto-refresh

**Acceptance Criteria:**
- [x] Auto-refresh berjalan setiap 10 detik
- [x] Table rows terupdate tanpa full page reload
- [x] Scroll position preserved
- [x] Dropdown tidak close saat DOM update
- [x] No layout shift (CLS = 0)
- [x] Badge "Live � X Pesanan" terupdate

---

## Task 3: Add Fade-in Animation for New Orders [frontend-enhancement]
**Status:** completed  
**Priority:** medium  
**Assigned To:** spec-task-execution subagent  
**Dependencies:** Task 2

**Description:**
Tambahkan smooth fade-in animation saat order baru muncul di tabel admin dashboard.

**Requirements:**
- Animation: fade-in (opacity 0 ? 1) + translateY (-8px ? 0)
- Duration: 0.4s
- Easing: ease-in-out
- Apply to: new row di .o-table tbody

**Implementation Details:**
- File: web/templates/pages/admin_dashboard.html
- Tambahkan CSS animation:
\\\css
<style>
@keyframes fadeInRow {
  from {
    opacity: 0;
    transform: translateY(-8px);
  }
  to {
    opacity: 1;
    transform: translateY(0);
  }
}
.fade-in-row {
  animation: fadeInRow 0.4s ease-in-out;
}
</style>
\\\

- Update JavaScript dari Task 2:
\\\javascript
function updateOrdersTable(orders) {
  // ... existing logic ...
  
  // Detect new rows (compare dengan existing IDs)
  const existingIds = Array.from(tbody.querySelectorAll('tr')).map(tr => tr.dataset.orderId);
  
  orders.forEach(order => {
    if (!existingIds.includes(String(order.id))) {
      // New order ? add fade-in class
      const newRow = createOrderRow(order);
      newRow.classList.add('fade-in-row');
      tbody.prepend(newRow);
    }
  });
}
\\\

**Files to modify:**
- web/templates/pages/admin_dashboard.html (add CSS + update JS)

**Testing:**
- Buat order baru via chatbot
- Expected: row baru muncul dengan smooth fade-in animation
- Verify: animation tidak conflict dengan CSS existing

**Acceptance Criteria:**
- [x] New order row muncul dengan fade-in smooth
- [x] Animation duration 0.4s
- [x] No conflict dengan animasi CSS existing
- [x] No FOUC (Flash of Unstyled Content)

---

## Task 4: Add "Last Updated" Timestamp Indicator [frontend-enhancement]
**Status:** completed  
**Priority:** low  
**Assigned To:** spec-task-execution subagent  
**Dependencies:** Task 2

**Description:**
Tambahkan timestamp "Last updated: XX:XX WIB" di bawah badge "Live" untuk indicate kapan data terakhir di-refresh.

**Requirements:**
- Format: "Last updated: 14:32 WIB"
- Position: di bawah atau sebelah badge "Live � X Pesanan"
- Style: subtle (font-size: 1.1rem, color: var(--muted))
- Update: setiap polling success

**Implementation Details:**
- File: web/templates/pages/admin_dashboard.html
- Tambahkan HTML element di .cam-top:
\\\html
<div class="cam-top">
  <span class="live-chip">
    <i class="live-dot"></i>
    <span id="liveOrdersLabel">Live � {{ total_orders }} Pesanan ({{ target_date }})</span>
  </span>
  <span class="rec-clock" id="recClock">REC � 00:00:00 WIB</span>
  <span class="last-updated" id="lastUpdated" style="font-size:1.1rem;color:var(--muted);">Last updated: --:--</span>
</div>
\\\

- Update JavaScript dari Task 2:
\\\javascript
function refreshOrders() {
  // ... existing fetch logic ...
  
  if (json.success) {
    updateOrdersTable(json.data.orders);
    updateBadges(json.data);
    
    // Update timestamp
    const now = new Date();
    const timeStr = now.toLocaleTimeString('id-ID', { hour: '2-digit', minute: '2-digit' });
    document.getElementById('lastUpdated').textContent = \Last updated: \ WIB\;
  }
}
\\\

**Files to modify:**
- web/templates/pages/admin_dashboard.html (add HTML + update JS)

**Testing:**
- Buka /admin dashboard
- Wait 10 detik untuk auto-refresh
- Expected: timestamp "Last updated: XX:XX WIB" terupdate
- Verify: timestamp format correct (HH:MM WIB)

**Acceptance Criteria:**
- [x] Timestamp muncul di UI
- [x] Format: "Last updated: HH:MM WIB"
- [x] Terupdate setiap polling success
- [x] Style subtle (tidak mencolok)

---

## Task 5: Add Page Visibility API - Pause When Tab Inactive [optimization]
**Status:** completed  
**Priority:** low  
**Assigned To:** spec-task-execution subagent  
**Dependencies:** Task 2

**Description:**
Pause auto-refresh saat tab browser tidak aktif (user switch ke tab lain) untuk hemat resource.

**Requirements:**
- Use: Page Visibility API (document.hidden)
- Behavior: pause interval saat tab hidden, resume saat visible
- Fallback: graceful degradation kalau API tidak supported

**Implementation Details:**
- File: web/templates/pages/admin_dashboard.html
- Update JavaScript dari Task 2:
\\\javascript
let refreshIntervalId;

function startAutoRefresh() {
  refreshIntervalId = setInterval(refreshOrders, refreshInterval);
}

function stopAutoRefresh() {
  clearInterval(refreshIntervalId);
}

// Page Visibility API
document.addEventListener('visibilitychange', () => {
  if (document.hidden) {
    stopAutoRefresh();
    console.log('Auto-refresh paused (tab hidden)');
  } else {
    startAutoRefresh();
    refreshOrders(); // immediate refresh saat tab active kembali
    console.log('Auto-refresh resumed (tab visible)');
  }
});

// Start on page load
startAutoRefresh();
\\\

**Files to modify:**
- web/templates/pages/admin_dashboard.html (update JS)

**Testing:**
- Buka /admin dashboard
- Switch ke tab lain (Chrome DevTools ? check console log)
- Expected: "Auto-refresh paused" logged
- Switch balik ke tab admin
- Expected: "Auto-refresh resumed" + immediate refresh

**Acceptance Criteria:**
- [x] Auto-refresh pause saat tab hidden
- [x] Auto-refresh resume saat tab visible
- [x] Immediate refresh saat tab kembali active
- [x] Graceful degradation kalau API tidak supported

---

## Task 6: Security - Add Rate Limiting to Polling Endpoint [backend-security]
**Status:** completed  
**Priority:** medium  
**Assigned To:** spec-task-execution subagent  
**Dependencies:** Task 1

**Description:**
Tambahkan rate limiting pada endpoint /api/orders/live untuk prevent abuse (max 10 requests/min per IP).

**Requirements:**
- Max requests: 10 req/min per IP
- Response: 429 Too Many Requests jika exceed
- Method: in-memory dict (simple, no Redis needed untuk UMKM scale)

**Implementation Details:**
- File: web/routes_api.py
- Tambahkan rate limiter decorator:
\\\python
from collections import defaultdict
from datetime import datetime, timedelta

# In-memory rate limiter (reset setiap menit)
_rate_limit_store = defaultdict(list)

def rate_limit(max_requests: int = 10, window_seconds: int = 60):
    def decorator(func):
        async def wrapper(request: Request, *args, **kwargs):
            client_ip = request.client.host
            now = datetime.now()
            
            # Clean old entries
            _rate_limit_store[client_ip] = [
                ts for ts in _rate_limit_store[client_ip]
                if now - ts < timedelta(seconds=window_seconds)
            ]
            
            # Check limit
            if len(_rate_limit_store[client_ip]) >= max_requests:
                raise HTTPException(status_code=429, detail="Too many requests")
            
            # Record this request
            _rate_limit_store[client_ip].append(now)
            
            return await func(request, *args, **kwargs)
        return wrapper
    return decorator

# Apply to endpoint
@router.get("/orders/live")
@rate_limit(max_requests=10, window_seconds=60)
async def get_orders_live(...):
    ...
\\\

**Files to modify:**
- web/routes_api.py (add rate limiter decorator)

**Testing:**
- Buat script curl loop: or i in {1..15}; do curl http://localhost:8000/api/orders/live?date=2026-12-06; done
- Expected: request 1-10 success, request 11+ return 429
- Wait 60 detik, test lagi
- Expected: rate limit reset, request bisa success lagi

**Acceptance Criteria:**
- [x] Max 10 requests/min per IP enforced
- [x] Return 429 Too Many Requests jika exceed
- [x] Rate limit reset setiap 60 detik
- [x] No memory leak (old entries cleaned)

---

## Task 7: Testing - Manual Testing & Bug Fixes [testing]
**Status:** completed  
**Priority:** high  
**Assigned To:** spec-task-execution subagent  
**Dependencies:** Task 1, Task 2, Task 3

**Description:**
Test semua fitur auto-refresh secara manual dan fix bug yang ditemukan.

**Test Cases:**
1. **Admin Dashboard Auto-Refresh:**
   - Buka /admin dashboard
   - Buat order baru via chatbot di tab lain
   - Verify: order muncul dalam < 15 detik tanpa manual refresh
   - Verify: badge "Live � X Pesanan" terupdate
   - Verify: "Last updated" timestamp terupdate

2. **Scroll Position Preserved:**
   - Buka /admin dashboard dengan banyak orders (> 10)
   - Scroll ke bawah tabel
   - Wait auto-refresh (10 detik)
   - Verify: scroll position tidak berubah

3. **Dropdown Not Interrupted:**
   - Buka /admin dashboard
   - Klik dropdown status order
   - Wait auto-refresh trigger
   - Verify: dropdown tetap terbuka, tidak close

4. **Fade-in Animation:**
   - Buka /admin dashboard
   - Buat order baru
   - Verify: row baru muncul dengan smooth fade-in

5. **Page Visibility API:**
   - Buka /admin dashboard
   - Open Chrome DevTools console
   - Switch ke tab lain
   - Verify: console log "Auto-refresh paused"
   - Switch balik
   - Verify: console log "Auto-refresh resumed"

6. **Rate Limiting:**
   - Run curl loop 15x dalam 1 menit
   - Verify: request 11+ return 429 Too Many Requests

7. **Error Handling:**
   - Stop backend server
   - Verify: frontend tidak crash, console log error

**Bug Fixes:**
- Fix semua bug yang ditemukan during testing
- Pastikan no layout shift (CLS = 0)
- Pastikan no memory leak

**Files to modify:**
- (Depends on bugs found)

**Testing:**
- Manual testing semua test cases di atas

**Acceptance Criteria:**
- [x] All test cases pass
- [x] No critical bugs found (1 bug fixed during testing)
- [x] No layout shift (CLS = 0)
- [x] No console errors (only expected logging)
- [x] No memory leak after extended session


