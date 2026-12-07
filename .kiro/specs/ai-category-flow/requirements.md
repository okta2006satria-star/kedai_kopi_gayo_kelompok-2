# Requirements: AI Category-Based Order Flow

## Overview
Sistem AI chatbot saat ini tidak membedakan kategori produk (Makanan/Minuman/Alat) dan langsung menampilkan semua produk. User request: Buat alur bertahap dimana AI guide user pilih kategori dulu, baru tampilkan produk sesuai kategori, lalu konfirmasi pesanan dengan tombol aksi.

## Problem Statement
1. **No Category Filtering:** AI tidak tanya kategori, langsung list semua produk → overwhelming untuk user
2. **No Guided Flow:** User harus langsung tau nama produk yang mau dipesan
3. **No Action Button:** Konfirmasi pesanan hanya via text "ya/iya" → kurang jelas untuk user

## Proposed Solution
Implementasi **5-step guided order flow** dengan category filtering:

### Step 1: Category Selection
- AI tanya: "Mau cari yang mana? Minuman, Makanan, atau Alat kopi?"
- User pilih kategori (text input atau tombol)

### Step 2: Product List by Category
- AI tampilkan list produk sesuai kategori pilihan
- Format: Nomor, Nama produk, Harga, Stok tersisa

### Step 3: Product Selection
- User pilih produk (by nomor atau nama)
- AI confirm produk yang dipilih

### Step 4: Customer Details
- AI tanya: "Berapa banyak? Dan atas nama siapa?"
- User input: jumlah + nama pemesan

### Step 5: Order Confirmation
- AI tampilkan draft pesanan (order summary)
- **NEW:** Tampilkan tombol aksi "Konfirmasi Pesanan"
- User bisa klik tombol atau ketik "ya/iya/confirm"
- Order masuk ke admin dashboard

## User Stories

### US-1: Category-Based Product Search
**As a** customer  
**I want to** filter products by category (Minuman/Makanan/Alat)  
**So that** I can easily find what I'm looking for without seeing all products

**Acceptance Criteria:**
- AI asks for category when user starts ordering
- AI shows only products from selected category
- User can switch category if needed

### US-2: Guided Step-by-Step Order Flow
**As a** customer  
**I want** AI to guide me through ordering step-by-step  
**So that** I don't miss any required information

**Acceptance Criteria:**
- Step 1: AI asks for category
- Step 2: AI shows filtered product list
- Step 3: User selects product
- Step 4: AI asks for quantity and customer name
- Step 5: AI shows order summary with confirmation button

### US-3: Visual Confirmation Button
**As a** customer  
**I want** a clear confirmation button for my order  
**So that** I know exactly when my order will be submitted

**Acceptance Criteria:**
- Order summary includes prominent "Konfirmasi Pesanan" button
- Button is visually distinct (colored, clear CTA)
- Clicking button saves order to admin dashboard
- Text confirmation ("ya/iya") still works as fallback

## Functional Requirements

### FR-1: Category Detection in User Intent
- AI should detect when user wants to browse products
- Trigger phrases: "mau pesan", "cari menu", "list produk", "ada apa aja"
- AI responds with category selection question

### FR-2: Category Filtering via search_products Tool
- Modify existing \search_products()\ tool call to use category parameter
- Categories: "Minuman", "Makanan", "Alat"
- Return only products matching selected category

### FR-3: Multi-Product Selection Support
- User can order multiple different products in one conversation
- AI should handle: "1 kopi + 2 roti + 1 alat grinder"

### FR-4: Order Summary with Action Button
- Order summary must include:
  - Product name, quantity, price
  - Total price
  - Customer name
  - **NEW:** HTML button for confirmation
- Button format: \<button class="order-confirm-btn">Konfirmasi Pesanan</button>\

### FR-5: Order State Management
- Track conversation state: category_selection → product_selection → details_input → confirmation
- Persist draft order across messages
- Clear state after order confirmed

## Non-Functional Requirements

### NFR-1: Performance
- Category filtering should not slow down product search
- Search results returned within 500ms

### NFR-2: Usability
- Confirmation button must be mobile-friendly (min 44px touch target)
- Button text clear and actionable
- Support both button click and text confirmation

### NFR-3: Accessibility
- Button has proper aria-label
- Keyboard accessible (Enter key to confirm)

## Technical Requirements

### TR-1: System Prompt Modification
- Update \core/prompts.py\ to include category-based flow instructions
- Add state management rules for multi-step conversation

### TR-2: Agent Logic Update
- Update \core/agent.py\ to handle category selection state
- Modify \search_products\ tool calls to include category parameter
- Add button HTML generation in order summary

### TR-3: Frontend Button Handling
- Add JavaScript event handler for confirmation button clicks
- Send button click as message: "CONFIRM_ORDER_{order_id}"
- Style button to match existing design system

### TR-4: Database Schema (Optional)
- Consider adding \conversation_state\ field to track order flow progress
- Store draft orders with state: "category_selected", "product_selected", "awaiting_confirmation"

## Example Flow

\\\
User: "mau pesan dong"

AI: "Mau cari yang mana? 
     1️⃣ Minuman (Kopi, Teh, dll)
     2️⃣ Makanan (Roti, Snack, dll)
     3️⃣ Alat Kopi (Grinder, V60, dll)"

User: "minuman"

AI: "Oke! Ini daftar minuman kami:
     1. Espresso Gayo - Rp18.000 (stok: 73)
     2. Americano - Rp20.000 (stok: 78)
     3. Latte - Rp28.000 (stok: 50)
     ...
     Mau pesan yang mana?"

User: "espresso 2 atas nama Budi"

AI: "Baik! Ini ringkasan pesanan kamu:
     
     📋 Pesanan #51 (Budi)
     - 2x Espresso Gayo (Rp18.000) = Rp36.000
     
     Total: Rp36.000
     
     [Konfirmasi Pesanan] ← tombol
     
     Balas 'ya' untuk konfirmasi atau 'batal' untuk mengubah."

User: *klik tombol* atau ketik "ya"

AI: "✅ Pesanan berhasil disimpan! Pesanan #51 atas nama Budi sudah masuk ke sistem."
\\\

## Success Metrics

### SM-1: User Experience
- Target: 80% orders completed via guided flow (vs direct order)
- Measure: Track category selection usage

### SM-2: Order Completion Rate
- Target: Increase order completion rate by 20%
- Measure: Compare (confirmed orders / draft orders) before vs after

### SM-3: User Satisfaction
- Target: Positive feedback on new flow
- Measure: User feedback, support tickets

## Constraints

### C-1: Backward Compatibility
- Existing direct order flow ("aku mau pesan 1 kopi espresso atas nama Budi") must still work
- Don't force category selection if user already knows what they want

### C-2: Mobile-First Design
- Button must work well on mobile devices
- Touch target size minimum 44x44px

### C-3: No Breaking Changes
- Don't break existing order processing logic
- Admin dashboard should work without changes

## Out of Scope

- Multi-language support (keep Indonesian only)
- Payment integration (cash on delivery only)
- Order modification after confirmation (delete and recreate instead)
- WhatsApp/Telegram integration

## Dependencies

- Existing \search_products()\ tool
- Existing order creation logic in \core/agent.py\
- Existing admin dashboard in \web/routes_admin.py\

## Risks & Mitigations

### Risk 1: Users confused by multi-step flow
**Mitigation:** Allow direct orders to bypass category selection

### Risk 2: Button click not registered
**Mitigation:** Keep text-based confirmation as fallback

### Risk 3: State lost between messages
**Mitigation:** Store conversation state in session or database

## References

- Existing code: \core/agent.py\ (order processing)
- Existing code: \core/prompts.py\ (system prompt)
- Existing code: \core/tools.py\ (search_products tool)
- Database schema: \db/schema.sql\ (orders, products tables)

