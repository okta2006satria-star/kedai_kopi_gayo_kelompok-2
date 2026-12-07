# Requirements Document

**Feature:** Auto-Refresh untuk Halaman Order & Keranjang  
**Version:** 1.0  
**Date:** 2026-12-06  
**Status:** Draft

---

## Introduction

### Purpose
Dokumen ini mendefinisikan requirements untuk fitur **auto-refresh** pada halaman-halaman tertentu di aplikasi web Kedai Kopi Gayo. Tujuannya agar data pesanan (orders) dan status terupdate secara otomatis tanpa user perlu manual refresh browser.

### Background
Saat ini, admin dan customer harus manual refresh browser untuk melihat:
- Pesanan baru yang masuk (admin dashboard)
- Perubahan status pesanan (halaman chat customer)
- Update stok produk (keranjang belanja)

Ini mengganggu user experience dan membuat monitoring pesanan tidak real-time.

### Scope
Fitur auto-refresh akan diterapkan pada:
1. **Admin Dashboard** (\/admin\) - tabel daftar pesanan
2. **Halaman Chat Pemesanan** - section "STATUS PESANANKU (LIVE)"
3. **Halaman Keranjang** (dalam chat) - live cart items

**Out of Scope:**
- WebSocket implementation (terlalu complex)
- Push notification browser
- Offline mode / PWA

### Stakeholders
- **Admin Kedai:** Butuh monitoring pesanan real-time
- **Customer:** Ingin tracking status order tanpa refresh manual
- **Developer:** Implementor fitur ini

---

## Requirements

### Business Requirements

#### BR-1: Real-Time Data Update
**Priority:** Must Have  
**Category:** Functionality

Halaman yang mendukung auto-refresh:
1. Admin Dashboard (\/admin\) - daftar pesanan live
2. Halaman Chat Pemesanan AI - status pesanan user
3. Keranjang belanja - item count & total price

**Rationale:**
- Admin perlu tahu pesanan baru segera setelah masuk (< 15 detik)
- Customer ingin tracking status tanpa refresh manual
- Meningkatkan responsiveness bisnis UMKM

**Acceptance Criteria:**
- [ ] Data pesanan terupdate otomatis setiap 10-15 detik
- [ ] User tidak perlu manual refresh browser
- [ ] Pesanan baru muncul di tabel admin dalam < 15 detik setelah created
- [ ] Status pesanan terupdate di halaman customer dalam < 20 detik

---

#### BR-2: Preservasi Desain & UX Existing
**Priority:** Must Have  
**Category:** Quality

Auto-refresh **TIDAK BOLEH** merusak:
- Animasi CSS yang sudah ada (fade, slide, parallax)
- Layout stability (no flash/flicker)
- User interaction (input, dropdown, scroll)
- Performance (no lag)

**Rationale:**
Desain UI Kedai Gayo sudah polished dengan custom animations. Fitur baru harus seamless dan tidak mengganggu visual experience.

**Acceptance Criteria:**
- [ ] Semua animasi CSS tetap smooth (no interrupt)
- [ ] Tidak ada layout shift (CLS = 0)
- [ ] Scroll position tidak reset saat refresh
- [ ] Dropdown tidak close saat DOM update
- [ ] Font & image assets tidak reload ulang

---

#### BR-3: Indikator Visual "Live"
**Priority:** Should Have  
**Category:** Usability

Tambahkan indikator subtle bahwa data sedang live/real-time:
- Badge "Live" dengan pulse animation (sudah ada di admin)
- Timestamp "Last updated: XX:XX WIB"
- Fade-in smooth untuk data baru

**Rationale:**
User perlu aware bahwa data yang dilihat adalah real-time, bukan stale data.

**Acceptance Criteria:**
- [ ] Badge "Live" muncul di halaman dengan auto-refresh
- [ ] Timestamp "Last updated" terupdate setiap polling success
- [ ] New row di tabel muncul dengan fade-in animation (0.4s)
- [ ] Indikator tidak mencolok atau mengganggu

---

### Functional Requirements

#### FR-1: Auto-Refresh Interval Configuration
**Priority:** Must Have  
**Category:** Functionality

**Description:**
Interval refresh harus configurable dan berbeda per halaman:
- Admin Dashboard: **10 detik**
- Halaman Chat Customer: **15 detik**
- Halaman Keranjang: **15 detik**

**Rationale:**
- 10 detik cukup real-time untuk admin (monitoring pesanan)
- 15 detik tidak terlalu sering untuk user (hemat bandwidth & server load)

**Acceptance Criteria:**
- [ ] Interval bisa diubah via JavaScript variable (tidak hardcode)
- [ ] Refresh otomatis start saat page loaded
- [ ] Refresh pause saat tab browser tidak aktif (Page Visibility API)
- [ ] Timer reset setelah setiap successful fetch

**Implementation Notes:**
\\\javascript
const REFRESH_INTERVAL_ADMIN = 10000; // ms
const REFRESH_INTERVAL_USER = 15000;
\\\

---

#### FR-2: Polling via Fetch API (AJAX)
**Priority:** Must Have  
**Category:** Technical

**Description:**
Gunakan JavaScript Fetch API untuk polling data tanpa full page reload.

**Method:**
- HTTP GET request ke endpoint JSON
- Update DOM hanya untuk bagian yang berubah (table rows, badges)
- Preserve existing DOM elements yang tidak berubah

**Rationale:**
- Lebih ringan dari full page reload
- Tidak merusak animasi CSS
- User tidak kehilangan scroll position

**Acceptance Criteria:**
- [ ] Request menggunakan \etch()\ native JavaScript
- [ ] Response berupa JSON (bukan HTML)
- [ ] DOM update menggunakan \innerHTML\ atau \insertAdjacentHTML\
- [ ] Error handling graceful (retry after 5s on failure)
- [ ] No XSS vulnerability (sanitize data sebelum insert DOM)

**API Contract:**
\\\javascript
// Request
GET /api/orders/live?date=2026-12-06

// Response
{
  "success": true,
  "timestamp": "2026-12-06T14:32:15",
  "data": {
    "orders": [
      {
        "id": 42,
        "customer_name": "Budi",
        "total": 150000,
        "status": "baru",
        "created_at": "2026-12-06T14:25:00"
      }
    ]
  }
}
\\\

---

#### FR-3: Backend API Endpoint untuk Polling
**Priority:** Must Have  
**Category:** Backend

**Description:**
Buat endpoint API baru untuk data polling (return JSON):

1. \GET /api/orders/live?date=YYYY-MM-DD\  
   Return list orders untuk tanggal tertentu

2. \GET /api/orders/status/:order_id\  
   Return status single order (untuk tracking customer)

**Response Format:**
\\\json
{
  "success": true,
  "timestamp": "ISO-8601 datetime",
  "data": {
    "orders": [ ... ] // or single order object
  }
}
\\\

**Error Format:**
\\\json
{
  "success": false,
  "error": "Error message",
  "timestamp": "ISO-8601 datetime"
}
\\\

**Acceptance Criteria:**
- [ ] Endpoint return JSON (Content-Type: application/json)
- [ ] Include timestamp untuk "last updated" indicator
- [ ] Handle query parameter validation (date format)
- [ ] Return 200 OK even on error (dengan success: false)
- [ ] Protected dengan auth session (admin only untuk /orders/live)

---

#### FR-4: Smart Refresh - Pause on User Interaction
**Priority:** Should Have  
**Category:** Usability

**Description:**
Pause auto-refresh timer saat user sedang:
- Focus pada input text atau textarea
- Scroll aktif (dalam 2 detik terakhir)
- Hover/focus pada dropdown select (status pesanan)

**Rationale:**
Hindari interrupt user experience:
- Input text tidak kehilangan focus
- Dropdown tidak tiba-tiba close
- Scroll position tidak jump

**Acceptance Criteria:**
- [ ] Detect \ocus\ event pada input/textarea → pause timer
- [ ] Resume timer 3 detik setelah \lur\
- [ ] Detect scroll event → pause timer
- [ ] Resume timer 2 detik setelah scroll stop
- [ ] Dropdown <select> tidak di-replace saat user sedang interact

**Implementation Strategy:**
\\\javascript
let isPaused = false;
document.querySelectorAll('input, textarea, select').forEach(el => {
  el.addEventListener('focus', () => { isPaused = true; });
  el.addEventListener('blur', () => {
    setTimeout(() => { isPaused = false; }, 3000);
  });
});
\\\

---

#### FR-5: Smooth Fade-in Animation untuk New Data
**Priority:** Should Have  
**Category:** UX

**Description:**
Tambahkan subtle animation saat data baru muncul:
- New row di tabel → fade-in (opacity 0 → 1)
- Updated row → background flash (highlight yellow → transparent)

**Animation Spec:**
\\\css
.fade-in {
  animation: fadeIn 0.4s ease-in;
}
@keyframes fadeIn {
  from { opacity: 0; transform: translateY(-8px); }
  to { opacity: 1; transform: translateY(0); }
}
\\\

**Acceptance Criteria:**
- [ ] New row muncul dengan fade-in smooth (0.4s duration)
- [ ] Updated row highlight dengan background flash (optional)
- [ ] Animation tidak conflict dengan CSS existing
- [ ] No FOUC (Flash of Unstyled Content)

---

### Non-Functional Requirements

#### NFR-1: Performance
**Priority:** Must Have  
**Category:** Performance

**Requirements:**
- **Page Load Time:** No increase (auto-refresh only active post-load)
- **Network Request Size:** Polling request < 50KB per call
- **Memory Leak:** No memory leak setelah 1000+ refresh cycles
- **CPU Usage:** < 5% CPU saat idle (no visual updates)

**Acceptance Criteria:**
- [ ] Lighthouse Performance score tidak turun (> 90)
- [ ] Network request size < 30KB (JSON data only)
- [ ] Chrome DevTools Memory Profiler: no memory leak after 1 hour
- [ ] CPU usage < 5% when no data changes

**Testing Method:**
- Run page for 1 hour dengan auto-refresh active
- Monitor Chrome Task Manager (Memory & CPU)
- Run Lighthouse audit before/after implementation

---

#### NFR-2: Browser Compatibility
**Priority:** Must Have  
**Category:** Compatibility

**Supported Browsers:**
- Chrome 90+ ✅
- Firefox 88+ ✅
- Safari 14+ ✅
- Edge 90+ ✅

**Acceptance Criteria:**
- [ ] Fetch API supported (no polyfill needed)
- [ ] Page Visibility API supported (or graceful degradation)
- [ ] No console errors di browser target
- [ ] Graceful degradation: jika JavaScript disabled, halaman tetap work (manual refresh)

---

#### NFR-3: Security
**Priority:** Must Have  
**Category:** Security

**Requirements:**
- **CSRF Protection:** Polling endpoint validate session token
- **XSS Prevention:** Sanitize data sebelum insert ke DOM
- **Rate Limiting:** Max 10 requests/min per IP (backend)
- **Auth Check:** Admin-only endpoints require auth

**Acceptance Criteria:**
- [ ] API endpoint protected dengan session auth
- [ ] Data dari API di-escape sebelum insert innerHTML
- [ ] Rate limiting di backend prevent abuse (429 Too Many Requests)
- [ ] No XSS vulnerability via injected order names
- [ ] No CSRF attack possible (SameSite cookie or token)

**Security Testing:**
- Test dengan order name: \<script>alert('XSS')</script>\
- Test rapid polling (> 100 req/min) → should return 429
- Test unauthorized access to \/api/orders/live\ → should return 401

---

## User Stories

### US-1: Admin Monitoring Orders Real-Time
**As an** admin,  
**I want** pesanan baru muncul otomatis di dashboard tanpa refresh manual,  
**So that** saya bisa respond cepat ke customer baru.

**Acceptance Criteria:**
- Given: Admin membuka \/admin\ dashboard
- When: Customer buat order baru via chatbot
- Then: Order muncul di tabel dalam < 15 detik tanpa admin refresh
- And: Badge "Live · X Pesanan" terupdate otomatis

**Priority:** Must Have

---

### US-2: User Tracking Order Status
**As a** customer,  
**I want** status pesanan saya terupdate otomatis di halaman chat,  
**So that** saya tidak perlu refresh untuk cek "sudah diproses atau belum".

**Acceptance Criteria:**
- Given: User pesan kopi via chatbot → order created (#42)
- When: User lihat "STATUS PESANANKU (LIVE)" di sidebar
- And: Admin ubah status dari "Baru" ke "Selesai"
- Then: Badge status di sidebar user terupdate dalam < 20 detik tanpa refresh

**Priority:** Must Have

---

### US-3: Smooth UX During Refresh
**As an** admin editing order status,  
**I want** dropdown tidak close saat auto-refresh berjalan,  
**So that** saya bisa update status tanpa interrupted.

**Acceptance Criteria:**
- Given: Admin klik dropdown status order #41
- When: Auto-refresh timer triggered (10 detik habis)
- Then: Dropdown tetap terbuka, tidak di-reset oleh DOM update
- And: Admin bisa pilih status baru tanpa gangguan

**Priority:** Should Have

---

## Constraints & Assumptions

### Technical Constraints
- **Backend:** Python FastAPI/Uvicorn (no WebSocket support)
- **Frontend:** Vanilla JavaScript (no frameworks: no React, Vue, jQuery)
- **Database:** SQLite (no Redis cache layer)
- **Hosting:** Local development (Windows) + production server (no CDN)

### Assumptions
- Target users have modern browsers (Chrome 90+, Firefox 88+)
- Network connection is stable (3G+ speed)
- Database query < 100ms (efficient with proper indexes)
- Max concurrent users: 50 (UMKM scale)

### Dependencies
- Backend API endpoint \/api/orders/live\ harus dibuat
- Database schema tidak berubah (table orders sudah ada)
- Session auth sudah implemented (admin login)

---

## Risks & Mitigations

| Risk | Impact | Probability | Mitigation |
|------|--------|-------------|------------|
| DOM update rusak event listener existing | High | Medium | Gunakan event delegation (listener di parent container) |
| High server load dengan banyak polling request | Medium | High | Add rate limiting (10 req/min) + efficient DB query dengan index |
| User confusion karena data tiba-tiba berubah | Low | Medium | Smooth fade-in animation + "Last updated" timestamp |
| Memory leak after long session | Medium | Low | Clear interval dengan \clearInterval()\ on page unload |
| Flicker effect during DOM update | High | Medium | Update DOM dengan \documentFragment\ + batch update |

---

## Success Metrics

| Metric | Target | Measurement Method |
|--------|--------|-------------------|
| Auto-refresh works on all target pages | 100% | Manual testing |
| Zero layout shift (CLS) during refresh | CLS = 0 | Lighthouse audit |
| Network request size per poll | < 30KB | Chrome DevTools Network tab |
| Page load time increase | 0% | Lighthouse Performance score |
| User complaints about flicker | 0 | User feedback |
| Admin response time to new order | < 20s | Business metric (before: > 60s) |

---

## Glossary

- **Auto-refresh:** Automatic data update tanpa user manual refresh browser
- **Polling:** Teknik client request data ke server secara periodik (interval-based)
- **Fetch API:** Modern JavaScript API untuk HTTP request (replacement untuk XMLHttpRequest)
- **DOM:** Document Object Model - struktur HTML di browser
- **CLS:** Cumulative Layout Shift - metric stabilitas visual layout
- **XSS:** Cross-Site Scripting - vulnerability inject malicious script
- **CSRF:** Cross-Site Request Forgery - attack submit unauthorized request

---

## Approval

**Requirements Author:** Kiro AI Assistant  
**Reviewed By:** [Developer Name]  
**Approved By:** [Project Owner]  
**Date:** 2026-12-06  
**Status:** Draft → Awaiting Approval

---

## Next Steps

1. ✅ Requirements document created
2. ⏳ Analyze existing codebase (routes, templates, database)
3. ⏳ Create Design Document (technical solution architecture)
4. ⏳ Break down into Tasks (backend → frontend → testing)
5. ⏳ Implementation by spec-task-execution subagent

