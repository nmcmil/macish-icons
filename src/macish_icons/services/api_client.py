"""
macOSIcons.com API client.
"""
import time
import threading
import requests
from typing import Optional, Callable
from dataclasses import dataclass

from ..models.icon_result import IconResult
from .cache import CacheService
from .settings import get_settings


@dataclass
class RateLimitConfig:
    """Rate limiting configuration."""
    requests_per_minute: int = 30
    debounce_ms: int = 300


class ApiClient:
    """Client for macOSIcons.com API with rate limiting and caching."""
    
    API_URL = "https://api.macosicons.com/api/search"
    
    def __init__(self, cache: Optional[CacheService] = None):
        self._cache = cache or CacheService()
        self._rate_config = RateLimitConfig()
        
        # Rate limiting state
        self._request_times: list[float] = []
        self._lock = threading.Lock()
        
        # Debouncing state
        self._pending_search: Optional[threading.Timer] = None
        self._pending_callback: Optional[Callable] = None
    
    def _get_api_key(self) -> str:
        """Get the API key from settings."""
        return get_settings().get_api_key()
    
    def search(
        self, 
        query: str, 
        desktop_id: str = "",
        hits_per_page: int = 20,
        use_cache: bool = True
    ) -> list[IconResult]:
        """
        Search for icons synchronously.
        
        Args:
            query: Search query
            desktop_id: Desktop ID for cache keying
            hits_per_page: Number of results to return
            use_cache: Whether to use cached results
            
        Returns:
            List of IconResult objects
        """
        if not query.strip():
            return []
        
        # Check cache first
        if use_cache:
            cached = self._cache.get_cached_results(desktop_id, query)
            if cached is not None:
                return cached
        
        # Apply rate limiting
        self._wait_for_rate_limit()
        
        # Make API request
        try:
            response = requests.post(
                self.API_URL,
                headers={
                    "Content-Type": "application/json",
                    "x-api-key": self._get_api_key(),
                    "User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
                    "Accept": "application/json",
                    "Origin": "https://macosicons.com",
                    "Referer": "https://macosicons.com/",
                },
                json={
                    "query": query,
                    "searchOptions": {
                        "hitsPerPage": hits_per_page,
                        "page": 1,
                        "sort": ["downloads:desc"]
                    }
                },
                timeout=10
            )
            response.raise_for_status()
            data = response.json()
            
            # Parse results
            hits = data.get("hits", [])
            results = [IconResult.from_api_response(hit) for hit in hits]
            
            # Cache results
            self._cache.cache_results(desktop_id, query, hits)
            
            return results
            
        except requests.RequestException as e:
            print(f"API request failed: {e}")
            return []
    
    def search_async(
        self, 
        query: str, 
        desktop_id: str,
        callback: Callable[[list[IconResult], Optional[str]], None],
        hits_per_page: int = 20
    ) -> None:
        """
        Search for icons asynchronously with debouncing.
        
        Args:
            query: Search query
            desktop_id: Desktop ID for cache keying
            callback: Function to call with (results, error_message)
            hits_per_page: Number of results to return
        """
        # Cancel any pending search
        if self._pending_search is not None:
            self._pending_search.cancel()
        
        def do_search():
            try:
                results = self.search(query, desktop_id, hits_per_page)
                callback(results, None)
            except Exception as e:
                callback([], str(e))
        
        # Schedule debounced search
        delay = self._rate_config.debounce_ms / 1000.0
        self._pending_search = threading.Timer(delay, do_search)
        self._pending_search.start()
    
    def _wait_for_rate_limit(self) -> None:
        """Wait if we've exceeded rate limit."""
        with self._lock:
            now = time.time()
            minute_ago = now - 60
            
            # Remove old request times
            self._request_times = [t for t in self._request_times if t > minute_ago]
            
            # Check if we're at the limit
            if len(self._request_times) >= self._rate_config.requests_per_minute:
                # Wait until oldest request is more than a minute old
                oldest = self._request_times[0]
                wait_time = oldest + 60 - now
                if wait_time > 0:
                    time.sleep(wait_time)
            
            # Record this request
            self._request_times.append(time.time())
    
    def cancel_pending(self) -> None:
        """Cancel any pending async search."""
        if self._pending_search is not None:
            self._pending_search.cancel()
            self._pending_search = None
