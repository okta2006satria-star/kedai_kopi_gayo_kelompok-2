import sqlite3
conn = sqlite3.connect('database.db')
tables = [row[0] for row in conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()]
print("Tables in database:", tables)

if 'products' in tables:
    count = conn.execute("SELECT COUNT(*) FROM products").fetchone()[0]
    print(f"Products count: {count}")
    
    # Show first 3 products with their images
    products = conn.execute("SELECT id, name, category, image_url FROM products LIMIT 3").fetchall()
    for p in products:
        print(f"  ID {p[0]}: {p[1]} ({p[2]}) - {p[3][:50]}...")
else:
    print("ERROR: 'products' table not found!")
    print("Database might need initialization. Run: python -m core.db")

conn.close()
