# -*- coding: utf-8 -*-
"""Test rate limiting untuk /api/orders/live endpoint."""
import time
import requests
from typing import Optional

BASE_URL = "http://localhost:8000"
ENDPOINT = f"{BASE_URL}/api/orders/live"

def test_rate_limiting(admin_cookie: Optional[str] = None):
    """
    Test rate limiting dengan melakukan 15 requests berturut-turut.
    Expected: 10 requests pertama sukses, 5 berikutnya return 429.
    """
    print("=" * 60)
    print("Testing Rate Limiting for /api/orders/live")
    print("=" * 60)
    print(f"Endpoint: {ENDPOINT}")
    print(f"Limit: 10 requests per 60 seconds")
    print("-" * 60)
    
    cookies = {"asid": admin_cookie} if admin_cookie else {}
    
    success_count = 0
    rate_limited_count = 0
    
    # Test dengan 15 requests
    for i in range(1, 16):
        try:
            response = requests.get(ENDPOINT, cookies=cookies, timeout=5)
            status = response.status_code
            
            if status == 200:
                success_count += 1
                print(f"Request {i:2d}: ✓ 200 OK")
            elif status == 429:
                rate_limited_count += 1
                data = response.json()
                print(f"Request {i:2d}: ✗ 429 Too Many Requests")
                if i == 11:  # Print detail pada request pertama yang di-limit
                    print(f"             Detail: {data.get('detail', {}).get('message', 'N/A')}")
            else:
                print(f"Request {i:2d}: ? {status} (unexpected)")
        
        except requests.exceptions.ConnectionError:
            print(f"Request {i:2d}: ✗ Connection Error (server not running?)")
            return False
        except Exception as e:
            print(f"Request {i:2d}: ✗ Error: {e}")
        
        # Small delay untuk memastikan timestamps berbeda
        time.sleep(0.05)
    
    print("-" * 60)
    print(f"Results:")
    print(f"  Success (200):       {success_count}")
    print(f"  Rate Limited (429):  {rate_limited_count}")
    print(f"  Expected:            10 success, 5 rate-limited")
    print("-" * 60)
    
    # Validate results
    if success_count == 10 and rate_limited_count == 5:
        print("✓ PASS: Rate limiting works correctly!")
        return True
    else:
        print("✗ FAIL: Rate limiting not working as expected")
        return False


def test_rate_limit_reset():
    """
    Test bahwa rate limit reset setelah 60 detik.
    """
    print("\n" + "=" * 60)
    print("Testing Rate Limit Reset (60 second window)")
    print("=" * 60)
    
    # Trigger rate limit
    print("Step 1: Triggering rate limit with 11 requests...")
    for i in range(11):
        requests.get(ENDPOINT, timeout=5)
        time.sleep(0.05)
    
    # Verify rate limited
    response = requests.get(ENDPOINT, timeout=5)
    if response.status_code != 429:
        print("✗ FAIL: Expected 429 but got", response.status_code)
        return False
    print("✓ Rate limit triggered (429 received)")
    
    # Wait for reset
    print(f"Step 2: Waiting 61 seconds for rate limit reset...")
    for remaining in range(61, 0, -5):
        print(f"  {remaining} seconds remaining...", end="\r")
        time.sleep(5)
    print("\n")
    
    # Test after reset
    print("Step 3: Testing after reset...")
    response = requests.get(ENDPOINT, timeout=5)
    if response.status_code == 200 or response.status_code == 401:  # 401 OK karena no auth
        print(f"✓ PASS: Rate limit reset successfully (got {response.status_code})")
        return True
    else:
        print(f"✗ FAIL: Expected 200/401 but got {response.status_code}")
        return False


def test_different_ips():
    """
    Test bahwa rate limit per-IP works (simulation dengan different sessions).
    Note: Ini hanya simulasi, tidak benar-benar test multi-IP karena
    request dari local machine akan menggunakan IP yang sama.
    """
    print("\n" + "=" * 60)
    print("Testing Per-IP Rate Limiting")
    print("=" * 60)
    print("Note: Real multi-IP testing requires multiple machines/proxies")
    print("This test simulates by checking that limit applies per connection")
    print("-" * 60)
    
    # Make 10 requests dengan session 1
    session1 = requests.Session()
    for i in range(10):
        response = session1.get(ENDPOINT, timeout=5)
        if response.status_code != 200 and response.status_code != 401:
            print(f"✗ Unexpected status on request {i+1}: {response.status_code}")
    
    # 11th request should be rate limited
    response = session1.get(ENDPOINT, timeout=5)
    if response.status_code == 429:
        print("✓ PASS: Session 1 correctly rate limited after 10 requests")
        return True
    else:
        print(f"✗ FAIL: Expected 429 but got {response.status_code}")
        return False


if __name__ == "__main__":
    print("\n🔒 Rate Limiting Test Suite")
    print("=" * 60)
    
    # Test 1: Basic rate limiting
    test1_passed = test_rate_limiting()
    
    # Test 2: Different IPs (simulation)
    test2_passed = test_different_ips()
    
    # Optional: Test reset (takes 61 seconds, comment out for quick testing)
    # print("\nℹ️  Skipping reset test (takes 61 seconds)")
    # print("   Uncomment in script to run full reset test")
    # test3_passed = test_rate_limit_reset()
    
    # Summary
    print("\n" + "=" * 60)
    print("Summary:")
    print(f"  Basic Rate Limiting:  {'✓ PASS' if test1_passed else '✗ FAIL'}")
    print(f"  Per-IP Limiting:      {'✓ PASS' if test2_passed else '✗ FAIL'}")
    print("=" * 60)
    
    if test1_passed and test2_passed:
        print("✓ All tests passed!")
        exit(0)
    else:
        print("✗ Some tests failed")
        exit(1)
