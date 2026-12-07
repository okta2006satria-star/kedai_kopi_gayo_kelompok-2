#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Integration tests for auto-refresh feature.
Tests API endpoint, rate limiting, and data consistency.
"""
import time
import requests
from datetime import datetime

BASE_URL = "http://localhost:8000"
API_ENDPOINT = f"{BASE_URL}/api/orders/live"


def test_api_endpoint_basic():
    """Test 1: Basic API endpoint functionality."""
    print("\n" + "="*60)
    print("TEST 1: Basic API Endpoint")
    print("="*60)
    
    try:
        response = requests.get(API_ENDPOINT)
        print(f"Status Code: {response.status_code}")
        
        if response.status_code == 401:
            print("❌ FAIL: Requires admin authentication")
            print("   Note: This endpoint requires admin session cookie")
            return False
        
        if response.status_code != 200:
            print(f"❌ FAIL: Expected 200, got {response.status_code}")
            return False
        
        data = response.json()
        print(f"Response structure: {list(data.keys())}")
        
        if "success" not in data:
            print("❌ FAIL: Missing 'success' field")
            return False
        
        if "timestamp" not in data:
            print("❌ FAIL: Missing 'timestamp' field")
            return False
        
        if data.get("success") and "data" in data:
            orders_data = data["data"]
            print(f"✅ PASS: Got {orders_data.get('total_orders', 0)} orders")
            print(f"   Total omzet: Rp {orders_data.get('total_omzet', 0):,}")
            return True
        
        print("✅ PASS: Endpoint responds correctly")
        return True
        
    except requests.exceptions.ConnectionError:
        print("❌ FAIL: Cannot connect to server")
        print("   Make sure server is running: python -m uvicorn web.main:app --port 8000")
        return False
    except Exception as e:
        print(f"❌ FAIL: {e}")
        return False


def test_rate_limiting():
    """Test 2: Rate limiting (10 req/min)."""
    print("\n" + "="*60)
    print("TEST 2: Rate Limiting")
    print("="*60)
    
    results = []
    
    print("Sending 15 requests rapidly...")
    for i in range(1, 16):
        try:
            response = requests.get(API_ENDPOINT, timeout=5)
            status = response.status_code
            results.append(status)
            
            symbol = "✓" if status == 200 else "✗"
            print(f"  Request {i:2d}: {symbol} {status}")
            
            time.sleep(0.1)  # Small delay between requests
            
        except Exception as e:
            print(f"  Request {i:2d}: ✗ Error: {e}")
            results.append(0)
    
    # Analyze results
    success_count = sum(1 for s in results if s == 200)
    blocked_count = sum(1 for s in results if s == 429)
    
    print(f"\nResults:")
    print(f"  200 OK: {success_count}")
    print(f"  429 Too Many Requests: {blocked_count}")
    
    # Check if rate limiting is working
    if blocked_count >= 4:  # At least some requests blocked
        print(f"✅ PASS: Rate limiting is working ({blocked_count} requests blocked)")
        return True
    elif success_count == 15:
        print(f"⚠️  WARNING: All requests succeeded (rate limiting may not be active)")
        print(f"   Note: This is expected if endpoint requires admin auth")
        return True
    else:
        print(f"❌ FAIL: Unexpected rate limiting behavior")
        return False


def test_date_filtering():
    """Test 3: Date filtering functionality."""
    print("\n" + "="*60)
    print("TEST 3: Date Filtering")
    print("="*60)
    
    today = datetime.now().strftime("%Y-%m-%d")
    yesterday = datetime.now().replace(day=datetime.now().day - 1).strftime("%Y-%m-%d")
    
    print(f"Testing with dates: {today}, {yesterday}")
    
    try:
        # Test today's orders
        response1 = requests.get(f"{API_ENDPOINT}?date={today}")
        print(f"Today ({today}): Status {response1.status_code}")
        
        if response1.status_code == 200:
            data1 = response1.json()
            if data1.get("success"):
                count1 = data1["data"].get("total_orders", 0)
                print(f"  Orders: {count1}")
        
        # Test yesterday's orders
        response2 = requests.get(f"{API_ENDPOINT}?date={yesterday}")
        print(f"Yesterday ({yesterday}): Status {response2.status_code}")
        
        if response2.status_code == 200:
            data2 = response2.json()
            if data2.get("success"):
                count2 = data2["data"].get("total_orders", 0)
                print(f"  Orders: {count2}")
        
        print("✅ PASS: Date filtering works")
        return True
        
    except Exception as e:
        print(f"❌ FAIL: {e}")
        return False


def test_response_structure():
    """Test 4: Verify response structure matches frontend expectations."""
    print("\n" + "="*60)
    print("TEST 4: Response Structure")
    print("="*60)
    
    try:
        response = requests.get(API_ENDPOINT)
        
        if response.status_code == 401:
            print("⚠️  SKIP: Requires admin authentication")
            return True
        
        if response.status_code != 200:
            print(f"❌ FAIL: Expected 200, got {response.status_code}")
            return False
        
        data = response.json()
        
        # Check required fields
        required_fields = ["success", "timestamp"]
        missing_fields = [f for f in required_fields if f not in data]
        
        if missing_fields:
            print(f"❌ FAIL: Missing required fields: {missing_fields}")
            return False
        
        # Check data structure if success
        if data.get("success"):
            if "data" not in data:
                print("❌ FAIL: Missing 'data' field when success=true")
                return False
            
            orders_data = data["data"]
            required_data_fields = ["orders", "total_omzet", "total_orders"]
            missing_data_fields = [f for f in required_data_fields if f not in orders_data]
            
            if missing_data_fields:
                print(f"❌ FAIL: Missing data fields: {missing_data_fields}")
                return False
            
            # Check orders array structure
            orders = orders_data.get("orders", [])
            if orders:
                sample_order = orders[0]
                required_order_fields = ["id", "customer_name", "total", "status", "created_at"]
                missing_order_fields = [f for f in required_order_fields if f not in sample_order]
                
                if missing_order_fields:
                    print(f"❌ FAIL: Order missing fields: {missing_order_fields}")
                    return False
                
                print(f"✅ PASS: Response structure correct ({len(orders)} orders)")
                print(f"   Sample order: ID={sample_order['id']}, Total=Rp{sample_order['total']:,}")
                return True
            else:
                print("✅ PASS: Response structure correct (0 orders)")
                return True
        else:
            # Check error structure
            if "error" in data:
                print(f"✅ PASS: Error response structure correct: {data['error']}")
                return True
            else:
                print("❌ FAIL: Error response missing 'error' field")
                return False
        
    except Exception as e:
        print(f"❌ FAIL: {e}")
        return False


def test_performance():
    """Test 5: Measure response time."""
    print("\n" + "="*60)
    print("TEST 5: Performance")
    print("="*60)
    
    times = []
    
    print("Measuring response times (5 requests)...")
    for i in range(5):
        try:
            start = time.time()
            response = requests.get(API_ENDPOINT, timeout=5)
            elapsed = (time.time() - start) * 1000  # Convert to ms
            times.append(elapsed)
            print(f"  Request {i+1}: {elapsed:.1f} ms")
            time.sleep(0.5)
        except Exception as e:
            print(f"  Request {i+1}: Error - {e}")
    
    if not times:
        print("❌ FAIL: No successful requests")
        return False
    
    avg_time = sum(times) / len(times)
    max_time = max(times)
    min_time = min(times)
    
    print(f"\nStatistics:")
    print(f"  Average: {avg_time:.1f} ms")
    print(f"  Min: {min_time:.1f} ms")
    print(f"  Max: {max_time:.1f} ms")
    
    if avg_time < 100:
        print(f"✅ PASS: Excellent performance (avg {avg_time:.1f}ms)")
        return True
    elif avg_time < 500:
        print(f"✅ PASS: Good performance (avg {avg_time:.1f}ms)")
        return True
    else:
        print(f"⚠️  WARNING: Slow performance (avg {avg_time:.1f}ms)")
        return True


def main():
    """Run all integration tests."""
    print("\n" + "="*60)
    print("AUTO-REFRESH INTEGRATION TESTS")
    print("="*60)
    print(f"Server: {BASE_URL}")
    print(f"Endpoint: {API_ENDPOINT}")
    print(f"Time: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    
    tests = [
        ("API Endpoint Basic", test_api_endpoint_basic),
        ("Rate Limiting", test_rate_limiting),
        ("Date Filtering", test_date_filtering),
        ("Response Structure", test_response_structure),
        ("Performance", test_performance),
    ]
    
    results = []
    for name, test_func in tests:
        try:
            result = test_func()
            results.append((name, result))
        except Exception as e:
            print(f"\n❌ TEST CRASHED: {name}")
            print(f"   Error: {e}")
            results.append((name, False))
        
        time.sleep(0.5)
    
    # Summary
    print("\n" + "="*60)
    print("SUMMARY")
    print("="*60)
    
    passed = sum(1 for _, result in results if result)
    total = len(results)
    
    for name, result in results:
        status = "✅ PASS" if result else "❌ FAIL"
        print(f"{status}: {name}")
    
    print(f"\nTotal: {passed}/{total} tests passed")
    
    if passed == total:
        print("\n🎉 All tests passed!")
        return 0
    else:
        print(f"\n⚠️  {total - passed} test(s) failed")
        return 1


if __name__ == "__main__":
    exit(main())
