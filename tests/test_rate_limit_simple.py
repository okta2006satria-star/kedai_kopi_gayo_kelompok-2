# -*- coding: utf-8 -*-
"""Simple manual test for rate limiting"""
import requests
import time

BASE_URL = "http://localhost:8000"
ENDPOINT = f"{BASE_URL}/api/orders/live"

print("=" * 60)
print("Simple Rate Limit Test")
print("=" * 60)
print("Making 12 consecutive requests...")
print("-" * 60)

results = []
for i in range(1, 13):
    try:
        response = requests.get(ENDPOINT, timeout=5)
        status = response.status_code
        results.append(status)
        
        if status == 200:
            print(f"Request {i:2d}: ✓ 200 OK")
        elif status == 429:
            print(f"Request {i:2d}: ✗ 429 Rate Limited")
            if i == results.count(200) + 1:  # First 429
                try:
                    detail = response.json().get('detail', {})
                    if isinstance(detail, dict):
                        print(f"            Message: {detail.get('message', 'N/A')}")
                except:
                    pass
        else:
            print(f"Request {i:2d}: ? {status}")
    except Exception as e:
        print(f"Request {i:2d}: Error - {e}")
        results.append(0)
    
    time.sleep(0.1)  # Small delay

print("-" * 60)
success_count = results.count(200)
limited_count = results.count(429)

print(f"Results:")
print(f"  Success (200):      {success_count}")
print(f"  Rate Limited (429): {limited_count}")
print(f"  Total requests:     {len(results)}")
print("=" * 60)

# Analysis
if limited_count > 0 and success_count <= 10:
    print("✓ Rate limiting is working!")
    print(f"  Allowed {success_count} requests, then blocked the rest")
else:
    print("? Unexpected results")
    print(f"  Expected: Up to 10 success, rest blocked")
    print(f"  Got: {success_count} success, {limited_count} blocked")
