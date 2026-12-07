"""Deklarasi tool untuk model. Hanya tiga tool ini yang terlihat oleh agen chat."""
TOOL_SPECS = [
    {
        "name": "search_products",
        "description": "Cari produk aktif di menu berdasarkan kata kunci atau kategori. Kosongkan keduanya untuk melihat seluruh menu.",
        "parameters": {
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "Kata kunci nama atau deskripsi, mis. 'latte'"},
                "category": {"type": "string", "description": "Salah satu: Biji, Minuman, Makanan, Alat"},
            },
        },
    },
    {
        "name": "check_stock",
        "description": "Cek harga dan stok satu produk berdasarkan product_id atau nama produk.",
        "parameters": {
            "type": "object",
            "properties": {
                "product_id": {"type": "integer", "description": "ID produk dari search_products"},
                "product_name": {"type": "string", "description": "Nama produk bila ID belum diketahui"},
            },
        },
    },
    {
        "name": "create_order",
        "description": "Siapkan pesanan dan hitung total dari database. Pesanan baru tersimpan setelah pelanggan mengonfirmasi 'ya' di sistem.",
        "parameters": {
            "type": "object",
            "properties": {
                "customer_name": {"type": "string", "description": "Nama pelanggan"},
                "items": {
                    "type": "array",
                    "description": "Daftar item pesanan",
                    "items": {
                        "type": "object",
                        "properties": {
                            "product_id": {"type": "integer"},
                            "qty": {"type": "integer", "description": "Jumlah, 1 sampai 20"},
                        },
                        "required": ["product_id", "qty"],
                    },
                },
            },
            "required": ["customer_name", "items"],
        },
    },
]
ALLOWED_TOOLS = {t["name"] for t in TOOL_SPECS}
