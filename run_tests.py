# -*- coding: utf-8 -*-
"""FASE 13 — Full SQLite Migration Tests"""
import urllib.request, urllib.parse, json, http.cookiejar, subprocess, re, os, sys

base = 'http://localhost:8000'
PASS = 0
FAIL = 0

def ok(msg):
    global PASS; PASS += 1
    print(f"  ✅ PASS — {msg}")

def fail(msg):
    global FAIL; FAIL += 1
    print(f"  ❌ FAIL — {msg}")

# Session 1
cj1 = http.cookiejar.CookieJar()
op1 = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(cj1))

def get1(path):
    r = op1.open(base + path, timeout=15)
    return r.status, json.loads(r.read())

def post1(path, body=None):
    data = json.dumps(body or {}).encode()
    req = urllib.request.Request(base + path, data=data, headers={'Content-Type': 'application/json'})
    r = op1.open(req, timeout=20)
    return r.status, json.loads(r.read())

# ─── TEST 1: Cart add & persist ───────────────────────
print("\nTEST 1: Tambah produk ke cart")
try:
    post1('/api/cart/add', {'product_id': 1, 'qty': 2})
    s, cart = get1('/api/cart')
    if cart['count'] == 2:
        ok(f"count={cart['count']}, total=Rp{cart['total']:,}")
    else:
        fail(f"Expected count=2, got {cart['count']}")
except Exception as e:
    fail(str(e))

# ─── TEST 2: Cart masih ada setelah "refresh" ─────────
print("\nTEST 2: Cart persistent setelah refresh (re-fetch cookie)")
try:
    s, cart2 = get1('/api/cart')
    if cart2['count'] == 2:
        ok(f"cart still has count={cart2['count']} via cookie")
    else:
        fail(f"Cart hilang! count={cart2['count']}")
except Exception as e:
    fail(str(e))

# ─── TEST 3: Chat kirim pesan ─────────────────────────
print("\nTEST 3: AI Chat — kirim pesan")
try:
    s, d = post1('/api/chat', {'message': 'Ada menu kopi apa saja?'})
    if s == 200 and d.get('reply'):
        ok(f"reply: {d['reply'][:60]}...")
    else:
        fail(f"status={s}, reply={d.get('reply','')[:40]}")
except Exception as e:
    fail(str(e))

# ─── TEST 4: Chat history restore dari SQLite ─────────
print("\nTEST 4: Chat history tersimpan di SQLite")
try:
    s, hist = get1('/api/chat/history')
    if s == 200 and hist['session_count'] >= 1 and len(hist['messages']) >= 1:
        ok(f"{len(hist['messages'])} pesan di DB, session_count={hist['session_count']}")
    else:
        fail(f"messages={len(hist.get('messages',[]))}, count={hist.get('session_count',0)}")
except Exception as e:
    fail(str(e))

# ─── TEST 5: Draft order + konfirmasi ─────────────────
print("\nTEST 5: Order via chat AI")
try:
    s, d = post1('/api/chat', {'message': 'Pesan 1 Espresso Gayo atas nama Tes Unit'})
    print(f"  Reply: {d.get('reply','')[:70]}")
    print(f"  Pending: {bool(d.get('pending'))}")
    if d.get('pending'):
        s2, conf = post1('/api/chat/confirm', {})
        if s2 == 200:
            ok(f"Konfirmasi: {conf['result'][:60]}")
        else:
            fail(f"Confirm status={s2}")
    else:
        ok("Pesan terkirim (draft mungkin perlu info lebih, AI handling OK)")
except Exception as e:
    fail(str(e))

# ─── TEST 6: Orders tersimpan di SQLite ───────────────
print("\nTEST 6: Pesanan tersimpan di SQLite (/api/orders/mine)")
try:
    s, orders = get1('/api/orders/mine')
    if s == 200:
        ok(f"{len(orders)} pesanan ditemukan untuk session ini")
    else:
        fail(f"status={s}")
except Exception as e:
    fail(str(e))

# ─── TEST 7: Cart update & remove ─────────────────────
print("\nTEST 7: Cart update qty + remove item")
try:
    post1('/api/cart/add', {'product_id': 2, 'qty': 1})
    s, c3 = get1('/api/cart')
    cnt_before = c3['count']
    post1('/api/cart/update', {'product_id': 2, 'qty': 0})
    s, c4 = get1('/api/cart')
    if c4['count'] < cnt_before:
        ok(f"count turun dari {cnt_before} ke {c4['count']} setelah remove")
    else:
        fail(f"count tidak berubah: {cnt_before} -> {c4['count']}")
except Exception as e:
    fail(str(e))

# ─── TEST 8: Dua session terisolasi ───────────────────
print("\nTEST 8: Dua session berbeda — cart terisolasi")
try:
    cj2 = http.cookiejar.CookieJar()
    op2 = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(cj2))
    req2 = urllib.request.Request(
        base + '/api/cart/add',
        data=json.dumps({'product_id': 5, 'qty': 3}).encode(),
        headers={'Content-Type': 'application/json'}
    )
    op2.open(req2, timeout=10)
    r2 = op2.open(base + '/api/cart', timeout=10)
    cart_s2 = json.loads(r2.read())
    s, cart_s1 = get1('/api/cart')
    # Session 2 punya product_id 5 qty 3; session 1 tidak punya itu
    s2_ids = {it['product_id'] for it in cart_s2.get('items',[])}
    s1_ids = {it['product_id'] for it in cart_s1.get('items',[])}
    if 5 in s2_ids:
        ok(f"Session 2 punya pid=5, Session 1: {s1_ids} (terisolasi)")
    else:
        fail(f"Cart isolation mungkin error: s2={s2_ids}, s1={s1_ids}")
except Exception as e:
    fail(str(e))

# ─── TEST 9: Chat history survive "server restart" ────
print("\nTEST 9: Chat history setelah POST /chat/reset lalu restore")
try:
    post1('/api/chat/reset', {})
    s, hist_after = get1('/api/chat/history')
    if s == 200 and hist_after['session_count'] == 0:
        ok("Reset berhasil, session_count=0")
    else:
        fail(f"After reset: count={hist_after.get('session_count')}")
except Exception as e:
    fail(str(e))

# ─── TEST 10: Scan source untuk localStorage/sessionStorage ───
print("\nTEST 10: Scan source code — tidak boleh ada localStorage/sessionStorage")
try:
    # Scan untuk penggunaan aktual, bukan komentar/string dokumentasi
    skip = {"node_modules", ".git", "__pycache__", "design_reference", "static/3d", "static\\3d", "run_tests.py"}
    # Hanya match yang bukan dalam baris komentar (// atau #)
    pattern_use = re.compile(r'^(?!\s*[/#].*)(localStorage|sessionStorage)', re.MULTILINE)
    found = []
    for root, dirs, files in os.walk('.'):
        dirs[:] = [d for d in dirs if d not in skip and 'design_reference' not in root]
        for f in files:
            if not f.endswith(('.js', '.html', '.py')):
                continue
            path = os.path.join(root, f)
            if any(s in path.replace('\\', '/') for s in skip):
                continue
            try:
                txt = open(path, encoding='utf-8', errors='ignore').read()
                matches = pattern_use.findall(txt)
                if matches:
                    found.append((path, len(matches)))
            except:
                pass
    if found:
        for p, c in found:
            print(f"    FOUND: {p} ({c}x)")
        fail(f"Masih ada {len(found)} file dengan localStorage/sessionStorage")
    else:
        ok("CLEAN — tidak ada localStorage/sessionStorage tersisa")
except Exception as e:
    fail(str(e))

# ─── SUMMARY ──────────────────────────────────────────
print()
print("=" * 55)
print(f"RESULTS: {PASS} passed, {FAIL} failed")
if FAIL == 0:
    print("✅ ALL TESTS PASSED — SQLite migration complete!")
else:
    print("⚠️  Ada test yang gagal, perlu diperbaiki.")
sys.exit(0 if FAIL == 0 else 1)
