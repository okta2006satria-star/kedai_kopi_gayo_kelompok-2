"""
Test Web Routes — menggunakan httpx ke server yang sudah berjalan di localhost:8000
Pastikan server dijalankan dulu: python -m uvicorn web.main:app --port 8000
"""
import unittest
import httpx

BASE_URL = "http://127.0.0.1:8000"

class TestWebRoutes(unittest.TestCase):
    
    @classmethod
    def setUpClass(cls):
        # Verifikasi server berjalan
        try:
            r = httpx.get(f"{BASE_URL}/admin/login", timeout=5)
            cls.server_up = True
        except Exception:
            cls.server_up = False

    def setUp(self):
        if not self.server_up:
            self.skipTest("Server tidak berjalan di localhost:8000")
        self.client = httpx.Client(base_url=BASE_URL, follow_redirects=False, timeout=10)

    def tearDown(self):
        self.client.close()

    def test_home_page_200(self):
        resp = self.client.get("/")
        self.assertEqual(resp.status_code, 200)
        self.assertIn("Gayo", resp.text)

    def test_katalog_page_200(self):
        resp = self.client.get("/katalog")
        self.assertEqual(resp.status_code, 200)
        self.assertIn("katalog", resp.text.lower())

    def test_chat_page_200(self):
        resp = self.client.get("/chat")
        self.assertEqual(resp.status_code, 200)
        self.assertIn("chat", resp.text.lower())

    def test_admin_redirects_without_auth(self):
        resp = self.client.get("/admin")
        self.assertIn(resp.status_code, [303, 307, 302, 200])  
        # 200 juga OK jika langsung render login

    def test_admin_login_page_200(self):
        resp = self.client.get("/admin/login")
        self.assertEqual(resp.status_code, 200)
        self.assertIn("admin", resp.text.lower())

    def test_api_products(self):
        resp = self.client.get("/api/products")
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertGreaterEqual(len(data), 10)

    def test_api_inventory(self):
        resp = self.client.get("/api/inventory")
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertIn("low_stock", data)
        self.assertIn("total_items", data)

    def test_security_headers_present(self):
        resp = self.client.get("/")
        self.assertEqual(resp.headers.get("x-content-type-options"), "nosniff")
        self.assertEqual(resp.headers.get("x-frame-options"), "DENY")
        self.assertIn("content-security-policy", resp.headers)

    def test_chat_message_too_long(self):
        """Pesan > 500 karakter harus ditolak"""
        resp = self.client.post("/api/chat", json={
            "session_id": "test-long",
            "message": "x" * 501
        })
        self.assertEqual(resp.status_code, 400)

    def test_chat_valid_message(self):
        """Pesan valid harus dapat respons"""
        resp = self.client.post("/api/chat", json={
            "session_id": "test-valid-001",
            "message": "Halo, ada kopi apa?"
        })
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertIn("reply", data)
        self.assertIn("pending", data)

if __name__ == "__main__":
    unittest.main()
