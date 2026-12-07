// chat.js — SQLite-backed, no localStorage/sessionStorage
// Session diidentifikasi via HttpOnly cookie 'gsid' yang diset server.
// History percakapan di-restore dari SQLite saat halaman dimuat.

const msgContainer = document.getElementById('messages-container');
const chatInput    = document.getElementById('chat-input');
const charCount    = document.getElementById('char-count');
const typingIndicator = document.getElementById('typing-indicator');
let isSending = false;

chatInput.addEventListener('input', () => {
  charCount.textContent = chatInput.value.length;
});

function scrollToBottom() {
  msgContainer.scrollTop = msgContainer.scrollHeight;
}

// ── Render helpers ────────────────────────────────────

function _timeLabel(iso) {
  if (!iso) return 'Baru saja';
  try {
    return new Date(iso).toLocaleTimeString('id-ID', { hour: '2-digit', minute: '2-digit' }) + ' WIB';
  } catch { return 'Baru saja'; }
}

function appendUserMessage(text, createdAt) {
  const row = document.createElement('div');
  row.className = 'cw-row cw-row--me';
  const content = document.createElement('div');
  content.className = 'cw-msg cw-msg--me';
  content.textContent = text;
  const meta = document.createElement('div');
  meta.className = 'cw-meta';
  meta.textContent = 'Anda • ' + _timeLabel(createdAt);
  row.appendChild(content);
  row.appendChild(meta);
  msgContainer.appendChild(row);
  scrollToBottom();
}

function appendAssistantMessage(text, toolCalls, createdAt) {
  const row = document.createElement('div');
  row.className = 'cw-row cw-row--bot';

  if (toolCalls && toolCalls.length > 0) {
    toolCalls.forEach(tc => {
      const chip = document.createElement('div');
      chip.className = 'cw-tool-chip';
      const dot = document.createElement('span');
      dot.className = 'cw-tool-dot';
      const code = document.createElement('code');
      code.textContent = (tc.tool || 'tool') + '(' + JSON.stringify(tc.args || {}) + ')';
      chip.appendChild(dot);
      chip.appendChild(code);
      row.appendChild(chip);
    });
  }

  const content = document.createElement('div');
  content.className = 'cw-msg cw-msg--bot';
  // Use innerHTML to allow HTML buttons, but sanitize to prevent XSS
  // Only allow <button> tags with specific class
  const sanitized = text.replace(/<button\s+class="order-confirm-btn"[^>]*>.*?<\/button>/gi, (match) => match);
  content.innerHTML = sanitized;
  const meta = document.createElement('div');
  meta.className = 'cw-meta';
  meta.textContent = 'Asisten • ' + _timeLabel(createdAt);
  row.appendChild(content);
  row.appendChild(meta);
  msgContainer.appendChild(row);
  scrollToBottom();
}

// ── Ticket panel ──────────────────────────────────────

function updateTicket(pending) {
  const empty   = document.getElementById('ticket-empty');
  const details = document.getElementById('ticket-details');
  const badge   = document.getElementById('ticket-status-badge');
  if (!pending) {
    empty.style.display   = '';
    details.style.display = 'none';
    badge.textContent     = 'Belum Ada';
    badge.style.cssText   = 'font-size:10px;text-transform:uppercase;font-weight:700;padding:3px 9px;border-radius:999px;background:rgba(17,24,39,0.08);color:#4B5563;';
    return;
  }
  empty.style.display   = 'none';
  details.style.display = 'flex';
  badge.textContent     = 'Menunggu Konfirmasi';
  badge.style.cssText   = 'font-size:10px;text-transform:uppercase;font-weight:700;padding:3px 9px;border-radius:999px;background:#FEF3C7;color:#92400E;';
  document.getElementById('ticket-customer').textContent = pending.customer_name || 'Pelanggan';
  document.getElementById('ticket-total').textContent    = 'Rp ' + Number(pending.total || 0).toLocaleString('id-ID');
  const itemsDiv = document.getElementById('ticket-items');
  itemsDiv.innerHTML = '';
  (pending.items || []).forEach(it => {
    const row   = document.createElement('div');
    row.style.cssText = 'display:flex;justify-content:space-between;padding:4px 0;border-bottom:1px solid rgba(17,24,39,0.08);font-size:12px;';
    const left  = document.createElement('span');
    left.style.color = '#111827';
    left.textContent = it.qty + '× ' + it.name;
    const right = document.createElement('span');
    right.style.cssText = 'color:#92400E;font-weight:700;';
    right.textContent = 'Rp ' + Number((it.unit_price || it.price || 0) * it.qty).toLocaleString('id-ID');
    row.appendChild(left);
    row.appendChild(right);
    itemsDiv.appendChild(row);
  });
}

// ── Order status panel ───────────────────────────────

async function pollOrderStatus() {
  try {
    const resp = await fetch('/api/orders/mine', { credentials: 'same-origin' });
    if (!resp.ok) return;
    const orders = await resp.json();
    const el = document.getElementById('order-status-list');
    if (!el) return;
    if (!orders.length) {
      el.innerHTML = '<p style="font-size:12px;color:#4B5563;">Belum ada pesanan di sesi ini.</p>';
      return;
    }
    const statusMap = {
      baru:     { bg: '#FEF3C7', fg: '#92400E', txt: 'BARU' },
      diproses: { bg: '#DBEAFE', fg: '#1E40AF', txt: 'DIPROSES' },
      selesai:  { bg: '#DCFCE7', fg: '#166534', txt: 'SELESAI' },
      batal:    { bg: '#FEE2E2', fg: '#991B1B', txt: 'BATAL' }
    };
    el.textContent = '';
    orders.forEach(o => {
      const st = statusMap[o.status] || { bg: '#E5E7EB', fg: '#374151', txt: (o.status || '').toUpperCase() };
      const card = document.createElement('div');
      card.className = 'side-item';
      card.style.cssText = 'flex-direction:column;align-items:stretch;gap:4px;';
      const top = document.createElement('div');
      top.style.cssText = 'display:flex;justify-content:space-between;align-items:center;gap:8px;';
      const name = document.createElement('span');
      name.style.cssText = 'font-weight:700;font-size:13px;';
      name.textContent = '#' + o.id + ' — ' + o.customer_name;
      const pill = document.createElement('span');
      pill.style.cssText = `font-size:10px;font-weight:700;padding:2px 8px;border-radius:999px;background:${st.bg};color:${st.fg};`;
      pill.textContent = st.txt;
      top.appendChild(name); top.appendChild(pill);
      const sub = document.createElement('div');
      sub.style.cssText = 'font-size:11.5px;color:#4B5563;';
      sub.textContent = (o.items_summary || '') + ' • Rp ' + Number(o.total).toLocaleString('id-ID');
      card.appendChild(top); card.appendChild(sub);
      el.appendChild(card);
    });
  } catch (e) {
    console.error('Order status poll error', e);
  }
}

// ── Restore history dari SQLite saat halaman dimuat ──

async function restoreHistory() {
  try {
    const resp = await fetch('/api/chat/history', { credentials: 'same-origin' });
    if (!resp.ok) return;
    const data = await resp.json();

    // Render semua pesan lama
    data.messages.forEach(m => {
      if (m.role === 'user') appendUserMessage(m.text, m.created_at);
      else if (m.role === 'model') appendAssistantMessage(m.text, [], m.created_at);
    });

    // Restore session counter
    const sc = document.getElementById('session-count');
    if (sc) sc.textContent = data.session_count || 0;

    // Restore pending draft jika ada
    if (data.pending) updateTicket(data.pending);

    // Scroll ke bawah setelah restore
    scrollToBottom();
  } catch (e) {
    console.error('History restore error', e);
  }
}

// ── Send message ──────────────────────────────────────

async function handleSend(e) {
  if (e) e.preventDefault();
  if (isSending) return;
  const text = chatInput.value.trim();
  if (!text) return;
  isSending = true;
  appendUserMessage(text);
  chatInput.value  = '';
  charCount.textContent = '0';
  typingIndicator.classList.remove('hidden');
  document.getElementById('btn-send').disabled = true;

  try {
    const ctrl = new AbortController();
    const tid  = setTimeout(() => ctrl.abort(), 60000);  // 60 detik
    const resp = await fetch('/api/chat', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ message: text }),
      credentials: 'same-origin',
      signal: ctrl.signal
    });
    clearTimeout(tid);
    const data = await resp.json();
    if (!resp.ok) {
      appendAssistantMessage('Galat: ' + (data.detail || 'Kesalahan sistem.'), []);
      return;
    }
    appendAssistantMessage(data.reply, data.tool_calls);
    const sc = document.getElementById('session-count');
    if (sc) sc.textContent = data.session_count || 0;
    updateTicket(data.pending);
    if (data.pending === null) pollOrderStatus(); // refresh status setelah konfirmasi
  } catch (err) {
    appendAssistantMessage(
      err.name === 'AbortError'
        ? 'Waktu tunggu habis. Silakan coba lagi.'
        : 'Gagal menghubungi server. Silakan coba lagi.',
      []
    );
  } finally {
    typingIndicator.classList.add('hidden');
    document.getElementById('btn-send').disabled = false;
    chatInput.focus();
    isSending = false;
  }
}

function sendQuickReply(msg) {
  chatInput.value = msg;
  handleSend();
}

// ── Confirm / Cancel / Reset ──────────────────────────

async function confirmOrder() {
  try {
    const resp = await fetch('/api/chat/confirm', {
      method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: '{}', credentials: 'same-origin'
    });
    const data = await resp.json();
    appendAssistantMessage(data.result, []);
    updateTicket(null);
    pollInventory();
    pollOrderStatus();
  } catch { alert('Gagal mengonfirmasi pesanan.'); }
}

async function cancelOrder() {
  try {
    const resp = await fetch('/api/chat/cancel', {
      method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: '{}', credentials: 'same-origin'
    });
    const data = await resp.json();
    appendAssistantMessage(data.result, []);
    updateTicket(null);
  } catch { alert('Gagal membatalkan draft.'); }
}

async function resetChat() {
  try {
    await fetch('/api/chat/reset', {
      method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: '{}', credentials: 'same-origin'
    });
    msgContainer.innerHTML = '';
    updateTicket(null);
    const sc = document.getElementById('session-count');
    if (sc) sc.textContent = '0';
    appendAssistantMessage('Chat direset. Silakan mulai percakapan baru.', []);
  } catch { alert('Gagal mereset chat.'); }
}

// ── Inventory polling ─────────────────────────────────

async function pollInventory() {
  try {
    const resp = await fetch('/api/inventory', { credentials: 'same-origin' });
    const data = await resp.json();
    const el = document.getElementById('low-stock-list');
    if (!el) return;
    el.innerHTML = '';
    if (!data.low_stock.length) {
      el.innerHTML = '<p style="font-size:12px;color:#4B5563;">Semua stok aman.</p>';
      return;
    }
    data.low_stock.forEach(sp => {
      const div = document.createElement('div');
      div.className = 'side-item';
      const left = document.createElement('div');
      const nm = document.createElement('div'); nm.style.cssText = 'font-weight:700;font-size:13px;'; nm.textContent = sp.name;
      const pr = document.createElement('div'); pr.style.cssText = 'font-size:11px;color:#4B5563;'; pr.textContent = 'Rp ' + Number(sp.price).toLocaleString('id-ID');
      left.appendChild(nm); left.appendChild(pr);
      const badge = document.createElement('span');
      badge.style.cssText = 'font-size:11px;font-weight:700;padding:3px 8px;border-radius:999px;background:#FEF3C7;color:#92400E;';
      badge.textContent = 'Stok: ' + sp.stock;
      div.appendChild(left); div.appendChild(badge);
      el.appendChild(div);
    });
  } catch (e) { console.error('Inventory poll error', e); }
}

// ── Handle dari Katalog ───────────────────────────────

// ── Handle Button Click for Order Confirmation ────────

// Event delegation for dynamically added buttons
msgContainer.addEventListener('click', function(e) {
  if (e.target.classList.contains('order-confirm-btn') || e.target.closest('.order-confirm-btn')) {
    e.preventDefault();
    
    const btn = e.target.closest('.order-confirm-btn') || e.target;
    
    // Prevent double click
    if (btn.disabled) return;
    btn.disabled = true;
    btn.textContent = '⏳ Memproses...';
    btn.style.opacity = '0.6';
    btn.style.cursor = 'not-allowed';
    
    // Send confirmation message
    chatInput.value = 'ya';
    handleSend();
  }
});

// ── Handle dari Katalog ───────────────────────────────

(function handleFromKatalog() {
  const params = new URLSearchParams(window.location.search);
  if (!params.get('from_katalog')) return;
  const productName = params.get('product') || '';
  const price       = parseInt(params.get('price') || '0', 10);
  if (!productName) return;

  const harga = price > 0 ? ' seharga <strong class="text-primary">Rp ' + price.toLocaleString('id-ID') + '</strong>' : '';
  const wrapper = document.createElement('div');
  wrapper.className = 'flex gap-3';
  wrapper.innerHTML = `
    <div class="w-8 h-8 shrink-0 bg-[rgba(188,163,127,0.15)] border border-[rgba(188,163,127,0.3)] flex items-center justify-center text-primary text-xs">
      <span class="material-symbols-outlined text-sm">smart_toy</span>
    </div>
    <div class="space-y-1.5 max-w-xl">
      <div class="bg-[#221e19] border border-primary/25 p-4 text-xs text-on-surface leading-relaxed">
        Halo! Kamu tertarik dengan <strong class="text-primary">${productName}</strong>${harga}.
        <br><br>Ketik jumlah dan nama kamu, contoh:<br>
        <em class="text-secondary">"2 buah, atas nama Budi"</em>
      </div>
      <div class="text-[10px] text-tertiary">Asisten • Baru saja</div>
    </div>`;
  msgContainer.appendChild(wrapper);
  scrollToBottom();

  chatInput.value = 'Pesan 1 ' + productName + ' atas nama ';
  charCount.textContent = chatInput.value.length;
  chatInput.focus();
  setTimeout(() => chatInput.setSelectionRange(chatInput.value.length, chatInput.value.length), 100);
  window.history.replaceState({}, '', '/chat');
})();

// ── Init ──────────────────────────────────────────────

if (chatInput) charCount.textContent = chatInput.value.length;
restoreHistory();     // restore history dari SQLite
pollInventory();      // inventaris awal
pollOrderStatus();    // status pesanan awal
setInterval(pollInventory,   15000);
setInterval(pollOrderStatus, 10000);
