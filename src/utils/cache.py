"""
Cache utilities for PhD Shortlist Builder
Provides decorators and helpers for caching API responses
"""

import functools
import hashlib
import json
import logging
from typing import Optional, Any, Callable
from datetime import datetime, timedelta

logger = logging.getLogger(__name__)


class CacheHelper:
    """
    Helper class for caching operations with SQLite database
    """

    def __init__(self, db, ttl_hours: int = 24):
        """
        Initialize cache helper

        Args:
            db: SQLiteDB instance
            ttl_hours: Default time-to-live in hours
        """
        self.db = db
        self.ttl_hours = ttl_hours

    def generate_cache_key(self, api_source: str, endpoint: str, params: dict) -> str:
        """
        Generate unique cache key from API call parameters

        Args:
            api_source: API name (e.g., 'semantic_scholar')
            endpoint: API endpoint (e.g., 'author')
            params: Request parameters

        Returns:
            Unique cache key string
        """
        # Sort params for consistent key generation
        sorted_params = json.dumps(params, sort_keys=True)
        param_hash = hashlib.md5(sorted_params.encode()).hexdigest()
        return f"{api_source}:{endpoint}:{param_hash}"

    def get(self, cache_key: str) -> Optional[Any]:
        """
        Get cached value

        Args:
            cache_key: Cache key

        Returns:
            Cached value or None
        """
        try:
            cached = self.db.get_cached(cache_key)
            if cached:
                logger.debug(f"Cache HIT: {cache_key}")
                return cached
            else:
                logger.debug(f"Cache MISS: {cache_key}")
                return None
        except Exception as e:
            logger.error(f"Cache get error: {e}")
            return None

    def set(self, cache_key: str, value: Any, api_source: str, ttl_hours: Optional[int] = None) -> bool:
        """
        Set cached value

        Args:
            cache_key: Cache key
            value: Value to cache
            api_source: API source name
            ttl_hours: Optional TTL override

        Returns:
            Success status
        """
        try:
            ttl = ttl_hours if ttl_hours is not None else self.ttl_hours
            success = self.db.set_cache(cache_key, value, api_source, ttl)
            if success:
                logger.debug(f"Cached: {cache_key} (TTL: {ttl}h)")
            return success
        except Exception as e:
            logger.error(f"Cache set error: {e}")
            return False

    def clear_expired(self) -> int:
        """
        Clear expired cache entries

        Returns:
            Number of entries cleared
        """
        try:
            count = self.db.clear_expired_cache()
            logger.info(f"Cleared {count} expired cache entries")
            return count
        except Exception as e:
            logger.error(f"Cache clear error: {e}")
            return 0


def cached_api_call(api_source: str, ttl_hours: int = 24):
    """
    Decorator for caching API calls

    Usage:
        @cached_api_call('semantic_scholar', ttl_hours=24)
        def fetch_author(self, author_id):
            # Make API call
            return response

    Args:
        api_source: API source name
        ttl_hours: Cache TTL in hours

    Returns:
        Decorated function
    """
    def decorator(func: Callable) -> Callable:
        @functools.wraps(func)
        def wrapper(self, *args, **kwargs):
            # Check if cache is available
            if not hasattr(self, 'cache'):
                # No cache available, execute directly
                return func(self, *args, **kwargs)

            # Generate cache key from function arguments
            cache_params = {
                'function': func.__name__,
                'args': args,
                'kwargs': kwargs
            }

            cache_key = self.cache.generate_cache_key(
                api_source,
                func.__name__,
                cache_params
            )

            # Try to get from cache
            cached_result = self.cache.get(cache_key)
            if cached_result is not None:
                return cached_result

            # Execute function
            result = func(self, *args, **kwargs)

            # Cache result if not None
            if result is not None:
                self.cache.set(cache_key, result, api_source, ttl_hours)

            return result

        return wrapper
    return decorator


class InMemoryCache:
    """
    Simple in-memory cache for temporary storage during execution
    Used for caching embeddings and intermediate results
    """

    def __init__(self, max_size: int = 1000):
        """
        Initialize in-memory cache

        Args:
            max_size: Maximum number of items to cache
        """
        self.cache = {}
        self.max_size = max_size
        self.access_count = {}

    def get(self, key: str) -> Optional[Any]:
        """Get value from cache"""
        if key in self.cache:
            self.access_count[key] = self.access_count.get(key, 0) + 1
            return self.cache[key]
        return None

    def set(self, key: str, value: Any):
        """Set value in cache"""
        # If cache is full, remove least accessed item
        if len(self.cache) >= self.max_size:
            least_accessed = min(self.access_count, key=self.access_count.get)
            del self.cache[least_accessed]
            del self.access_count[least_accessed]

        self.cache[key] = value
        self.access_count[key] = 0

    def clear(self):
        """Clear all cache"""
        self.cache.clear()
        self.access_count.clear()

    def size(self) -> int:
        """Get current cache size"""
        return len(self.cache)

    def has(self, key: str) -> bool:
        """Check if key exists in cache"""
        return key in self.cache


class CacheStats:
    """
    Track cache statistics for monitoring
    """

    def __init__(self):
        self.hits = 0
        self.misses = 0
        self.sets = 0
        self.errors = 0

    def record_hit(self):
        """Record cache hit"""
        self.hits += 1

    def record_miss(self):
        """Record cache miss"""
        self.misses += 1

    def record_set(self):
        """Record cache set"""
        self.sets += 1

    def record_error(self):
        """Record cache error"""
        self.errors += 1

    def get_hit_rate(self) -> float:
        """Calculate cache hit rate"""
        total = self.hits + self.misses
        if total == 0:
            return 0.0
        return self.hits / total

    def get_stats(self) -> dict:
        """Get all statistics"""
        return {
            'hits': self.hits,
            'misses': self.misses,
            'sets': self.sets,
            'errors': self.errors,
            'hit_rate': self.get_hit_rate(),
            'total_requests': self.hits + self.misses
        }

    def reset(self):
        """Reset all statistics"""
        self.hits = 0
        self.misses = 0
        self.sets = 0
        self.errors = 0

    def __str__(self):
        stats = self.get_stats()
        return (
            f"Cache Stats: {stats['hits']} hits, {stats['misses']} misses, "
            f"hit rate: {stats['hit_rate']:.2%}"
        )


if __name__ == "__main__":
    # Test in-memory cache
    print("Testing InMemoryCache...")
    mem_cache = InMemoryCache(max_size=3)

    mem_cache.set("key1", "value1")
    mem_cache.set("key2", "value2")
    mem_cache.set("key3", "value3")

    print(f"Cache size: {mem_cache.size()}")
    print(f"Get key1: {mem_cache.get('key1')}")
    print(f"Has key2: {mem_cache.has('key2')}")

    # Test eviction
    mem_cache.set("key4", "value4")
    print(f"After adding key4, cache size: {mem_cache.size()}")

    # Test cache stats
    print("\nTesting CacheStats...")
    stats = CacheStats()
    stats.record_hit()
    stats.record_hit()
    stats.record_miss()
    stats.record_set()

    print(stats)
    print(f"Stats dict: {stats.get_stats()}")

    print("\nCache utilities test complete!")
