"""Unit tests untuk cache logic di core/tools.py

Test coverage:
- Cache hit/miss behavior
- Cache expiration (TTL)
- Cache invalidation
- LRU eviction
- Cache key generation
- Cache statistics
"""

import pytest
import time
from unittest.mock import patch, MagicMock
from core import tools, db, config


@pytest.fixture
def mock_db_connection():
    """Mock database connection untuk isolasi testing."""
    with patch('core.tools.get_conn') as mock_conn:
        mock_context = MagicMock()
        mock_conn.return_value.__enter__.return_value = mock_context
        mock_cursor = MagicMock()
        mock_context.execute.return_value = mock_cursor
        yield mock_context


@pytest.fixture(autouse=True)
def reset_cache():
    """Reset cache sebelum setiap test."""
    tools.invalidate_cache()
    tools._cache_stats["hits"] = 0
    tools._cache_stats["misses"] = 0
    yield
    tools.invalidate_cache()


class TestCacheKeyGeneration:
    """Test cache key generation logic."""
    
    def test_cache_key_deterministic(self):
        """Cache key harus deterministic untuk input yang sama."""
        key1 = tools._cache_key("espresso", "Minuman")
        key2 = tools._cache_key("espresso", "Minuman")
        assert key1 == key2
    
    def test_cache_key_case_insensitive(self):
        """Cache key harus case-insensitive."""
        key1 = tools._cache_key("Espresso", "Minuman")
        key2 = tools._cache_key("espresso", "minuman")
        assert key1 == key2
    
    def test_cache_key_whitespace_normalized(self):
        """Cache key harus normalize whitespace."""
        key1 = tools._cache_key("  espresso  ", "  Minuman  ")
        key2 = tools._cache_key("espresso", "Minuman")
        assert key1 == key2
    
    def test_cache_key_different_inputs(self):
        """Cache key harus berbeda untuk input berbeda."""
        key1 = tools._cache_key("espresso", "Minuman")
        key2 = tools._cache_key("latte", "Minuman")
        assert key1 != key2


class TestSearchProductsCache:
    """Test caching behavior untuk search_products()."""
    
    def test_cache_miss_on_first_call(self, mock_db_connection):
        """First call harus cache MISS dan query database."""
        mock_db_connection.execute.return_value.fetchall.return_value = [
            {
                "id": 1, "name": "Espresso Gayo", "category": "Minuman",
                "description": "Strong espresso", "price": 18000, "stock": 50
            }
        ]
        
        result = tools.search_products("espresso", "Minuman")
        
        assert result["count"] == 1
        assert result["products"][0]["name"] == "Espresso Gayo"
        
        # Verify database was queried
        assert mock_db_connection.execute.called
        
        # Verify stats
        stats = tools.get_cache_stats()
        assert stats["total_misses"] == 1
        assert stats["total_hits"] == 0
    
    def test_cache_hit_on_second_call(self, mock_db_connection):
        """Second call dengan query sama harus cache HIT tanpa query DB."""
        # Setup mock
        mock_db_connection.execute.return_value.fetchall.return_value = [
            {
                "id": 1, "name": "Espresso Gayo", "category": "Minuman",
                "description": "Strong espresso", "price": 18000, "stock": 50
            }
        ]
        
        # First call: cache miss
        result1 = tools.search_products("espresso", "Minuman")
        call_count_after_first = mock_db_connection.execute.call_count
        
        # Second call: cache hit
        result2 = tools.search_products("espresso", "Minuman")
        call_count_after_second = mock_db_connection.execute.call_count
        
        # Verify results sama
        assert result1 == result2
        
        # Verify database TIDAK di-query lagi
        assert call_count_after_second == call_count_after_first
        
        # Verify stats
        stats = tools.get_cache_stats()
        assert stats["total_misses"] == 1
        assert stats["total_hits"] == 1
        assert stats["hit_rate"] == 50.0
    
    def test_cache_expiration_after_ttl(self, mock_db_connection):
        """Cache harus expire setelah TTL (5 menit)."""
        # Setup mock
        mock_db_connection.execute.return_value.fetchall.return_value = [
            {"id": 1, "name": "Espresso Gayo", "category": "Minuman",
             "description": "Strong", "price": 18000, "stock": 50}
        ]
        
        # First call: cache miss
        result1 = tools.search_products("espresso", "Minuman")
        
        # Fast-forward time beyond TTL (5 minutes = 300 seconds)
        with patch('time.time', return_value=time.time() + 400):
            # Second call: should be cache miss (expired)
            result2 = tools.search_products("espresso", "Minuman")
        
        # Verify stats: 2 misses (expired cache = miss)
        stats = tools.get_cache_stats()
        assert stats["total_misses"] == 2
        assert stats["total_hits"] == 0


class TestCheckStockCache:
    """Test caching behavior untuk check_stock()."""
    
    def test_check_stock_cache_hit(self, mock_db_connection):
        """check_stock() harus menggunakan cache."""
        # Setup mock
        mock_db_connection.execute.return_value.fetchone.return_value = {
            "id": 1, "name": "Espresso Gayo", "category": "Minuman",
            "description": "Strong", "price": 18000, "stock": 50
        }
        
        # First call: cache miss
        result1 = tools.check_stock(product_id=1)
        call_count_after_first = mock_db_connection.execute.call_count
        
        # Second call: cache hit
        result2 = tools.check_stock(product_id=1)
        call_count_after_second = mock_db_connection.execute.call_count
        
        # Verify results sama
        assert result1 == result2
        
        # Verify database tidak di-query lagi
        assert call_count_after_second == call_count_after_first
    
    def test_check_stock_ttl_shorter(self, mock_db_connection):
        """check_stock() cache TTL harus 1 menit (lebih pendek dari search)."""
        # Setup mock
        mock_db_connection.execute.return_value.fetchone.return_value = {
            "id": 1, "name": "Espresso Gayo", "category": "Minuman",
            "description": "Strong", "price": 18000, "stock": 50
        }
        
        # First call
        tools.check_stock(product_id=1)
        
        # Fast-forward 90 seconds (past 1 min TTL)
        with patch('time.time', return_value=time.time() + 90):
            tools.check_stock(product_id=1)
        
        # Should have 2 misses (TTL expired)
        stats = tools.get_cache_stats()
        assert stats["total_misses"] == 2
    
    def test_check_stock_error_not_cached(self, mock_db_connection):
        """Error results harus TIDAK di-cache."""
        # Setup mock to return error
        mock_db_connection.execute.return_value.fetchone.return_value = None
        
        # First call: returns error
        result1 = tools.check_stock(product_id=999)
        assert "error" in result1
        
        # Second call: should query DB again (error not cached)
        result2 = tools.check_stock(product_id=999)
        
        # Both should be cache misses
        stats = tools.get_cache_stats()
        assert stats["total_misses"] == 2
        assert stats["total_hits"] == 0


class TestCacheInvalidation:
    """Test manual cache invalidation."""
    
    def test_invalidate_clears_all_caches(self, mock_db_connection):
        """invalidate_cache() harus clear product dan stock cache."""
        # Setup mock
        mock_db_connection.execute.return_value.fetchall.return_value = [
            {"id": 1, "name": "Espresso", "category": "Minuman",
             "description": "", "price": 18000, "stock": 50}
        ]
        mock_db_connection.execute.return_value.fetchone.return_value = {
            "id": 1, "name": "Espresso", "category": "Minuman",
             "description": "", "price": 18000, "stock": 50
        }
        
        # Populate both caches
        tools.search_products("espresso", "Minuman")
        tools.check_stock(product_id=1)
        
        # Verify caches populated
        stats_before = tools.get_cache_stats()
        assert stats_before["search_cache_size"] > 0
        assert stats_before["stock_cache_size"] > 0
        
        # Invalidate
        tools.invalidate_cache()
        
        # Verify caches cleared
        stats_after = tools.get_cache_stats()
        assert stats_after["search_cache_size"] == 0
        assert stats_after["stock_cache_size"] == 0
    
    def test_cache_refills_after_invalidation(self, mock_db_connection):
        """Cache harus bisa di-populate lagi setelah invalidation."""
        # Setup mock
        mock_db_connection.execute.return_value.fetchall.return_value = [
            {"id": 1, "name": "Espresso", "category": "Minuman",
             "description": "", "price": 18000, "stock": 50}
        ]
        
        # Populate cache
        tools.search_products("espresso", "Minuman")
        
        # Invalidate
        tools.invalidate_cache()
        
        # Repopulate cache
        tools.search_products("espresso", "Minuman")
        
        # Verify cache working again
        stats = tools.get_cache_stats()
        assert stats["search_cache_size"] == 1


class TestLRUEviction:
    """Test LRU eviction behavior."""
    
    def test_lru_eviction_at_max_size(self, mock_db_connection):
        """Cache harus evict oldest entry saat mencapai MAX_SIZE."""
        # Setup mock
        mock_db_connection.execute.return_value.fetchall.return_value = [
            {"id": 1, "name": "Product", "category": "Minuman",
             "description": "", "price": 10000, "stock": 10}
        ]
        
        # Temporarily reduce MAX_SIZE untuk testing
        original_max = tools.MAX_CACHE_SIZE
        tools.MAX_CACHE_SIZE = 5
        
        try:
            # Fill cache beyond max size
            for i in range(10):
                tools.search_products(f"product_{i}", "")
            
            # Verify cache size capped at MAX_SIZE
            stats = tools.get_cache_stats()
            assert stats["search_cache_size"] == 5
        
        finally:
            # Restore original MAX_SIZE
            tools.MAX_CACHE_SIZE = original_max
    
    def test_lru_evicts_oldest_not_newest(self, mock_db_connection):
        """LRU harus evict entry tertua, bukan terbaru."""
        # Setup mock
        mock_db_connection.execute.return_value.fetchall.return_value = [
            {"id": 1, "name": "Product", "category": "Minuman",
             "description": "", "price": 10000, "stock": 10}
        ]
        
        # Temporarily reduce MAX_SIZE
        original_max = tools.MAX_CACHE_SIZE
        tools.MAX_CACHE_SIZE = 3
        
        try:
            # Add 3 entries
            tools.search_products("first", "")
            time.sleep(0.01)  # Ensure different timestamps
            tools.search_products("second", "")
            time.sleep(0.01)
            tools.search_products("third", "")
            
            # Cache should be full (3/3)
            assert len(tools._product_cache) == 3
            
            # Add 4th entry (should evict "first")
            time.sleep(0.01)
            tools.search_products("fourth", "")
            
            # Verify "first" evicted but others remain
            assert len(tools._product_cache) == 3
            
            # Verify "first" not in cache (would be cache miss)
            # But "second" should still be cached (cache hit)
            tools._cache_stats["hits"] = 0
            tools._cache_stats["misses"] = 0
            
            tools.search_products("second", "")
            stats = tools.get_cache_stats()
            assert stats["total_hits"] == 1  # "second" still cached
        
        finally:
            tools.MAX_CACHE_SIZE = original_max


class TestCacheStatistics:
    """Test cache statistics tracking."""
    
    def test_get_cache_stats_structure(self):
        """get_cache_stats() harus return structure yang benar."""
        stats = tools.get_cache_stats()
        
        assert "search_cache_size" in stats
        assert "stock_cache_size" in stats
        assert "total_hits" in stats
        assert "total_misses" in stats
        assert "hit_rate" in stats
        
        # Verify types
        assert isinstance(stats["search_cache_size"], int)
        assert isinstance(stats["stock_cache_size"], int)
        assert isinstance(stats["total_hits"], int)
        assert isinstance(stats["total_misses"], int)
        assert isinstance(stats["hit_rate"], float)
    
    def test_hit_rate_calculation(self, mock_db_connection):
        """Hit rate harus dihitung dengan benar."""
        # Setup mock
        mock_db_connection.execute.return_value.fetchall.return_value = [
            {"id": 1, "name": "Espresso", "category": "Minuman",
             "description": "", "price": 18000, "stock": 50}
        ]
        
        # 1 miss, 3 hits (hit rate = 75%)
        tools.search_products("espresso", "Minuman")  # miss
        tools.search_products("espresso", "Minuman")  # hit
        tools.search_products("espresso", "Minuman")  # hit
        tools.search_products("espresso", "Minuman")  # hit
        
        stats = tools.get_cache_stats()
        assert stats["hit_rate"] == 75.0
    
    def test_hit_rate_zero_when_no_requests(self):
        """Hit rate harus 0 jika belum ada request."""
        stats = tools.get_cache_stats()
        assert stats["hit_rate"] == 0.0


if __name__ == "__main__":
    pytest.main([__file__, "-v", "--tb=short"])
