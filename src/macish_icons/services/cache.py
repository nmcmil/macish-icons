"""
SQLite caching layer for API results and downloaded icons.
"""
import sqlite3
import json
import hashlib
import time
from pathlib import Path
from typing import Optional
from contextlib import contextmanager

from ..models.icon_result import IconResult


class CacheService:
    """SQLite-based caching for API queries and downloaded icons."""
    
    CACHE_DIR = Path.home() / ".local" / "share" / "macish-icons"
    DB_FILE = "cache.db"
    
    # Cache expiry in seconds
    QUERY_CACHE_EXPIRY = 14 * 24 * 60 * 60  # 14 days
    
    def __init__(self):
        self._ensure_cache_dir()
        self._init_db()
    
    def _ensure_cache_dir(self) -> None:
        """Create cache directory if it doesn't exist."""
        self.CACHE_DIR.mkdir(parents=True, exist_ok=True)
        (self.CACHE_DIR / "icons").mkdir(exist_ok=True)
        (self.CACHE_DIR / "backups").mkdir(exist_ok=True)
    
    @property
    def db_path(self) -> Path:
        return self.CACHE_DIR / self.DB_FILE
    
    @contextmanager
    def _get_connection(self):
        """Get database connection context manager."""
        conn = sqlite3.connect(str(self.db_path))
        conn.row_factory = sqlite3.Row
        try:
            yield conn
            conn.commit()
        finally:
            conn.close()
    
    def _init_db(self) -> None:
        """Initialize database tables."""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            
            # Query cache table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS query_cache (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    query_hash TEXT UNIQUE NOT NULL,
                    query_string TEXT NOT NULL,
                    desktop_id TEXT NOT NULL,
                    results_json TEXT NOT NULL,
                    timestamp INTEGER NOT NULL
                )
            """)
            
            # Icon cache table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS icon_cache (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    url_hash TEXT UNIQUE NOT NULL,
                    url TEXT NOT NULL,
                    local_path TEXT NOT NULL,
                    downloaded_at INTEGER NOT NULL,
                    checksum TEXT
                )
            """)
            
            # App history table (for reverts)
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS app_history (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    desktop_id TEXT NOT NULL,
                    original_icon TEXT,
                    original_desktop_backup TEXT,
                    replaced_icon TEXT,
                    replaced_at INTEGER NOT NULL,
                    icon_source_url TEXT
                )
            """)
            
            # Create indexes
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_query_desktop ON query_cache(desktop_id)")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_history_desktop ON app_history(desktop_id)")
    
    @staticmethod
    def _hash(value: str) -> str:
        """Generate SHA256 hash of a string."""
        return hashlib.sha256(value.encode()).hexdigest()[:32]
    
    # Query cache methods
    
    def get_cached_results(self, desktop_id: str, query: str) -> Optional[list[IconResult]]:
        """
        Get cached search results for a query.
        
        Returns None if not cached or expired.
        """
        query_hash = self._hash(f"{desktop_id}:{query}")
        now = int(time.time())
        
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT results_json, timestamp FROM query_cache
                WHERE query_hash = ?
            """, (query_hash,))
            row = cursor.fetchone()
            
            if row is None:
                return None
            
            # Check expiry
            if now - row["timestamp"] > self.QUERY_CACHE_EXPIRY:
                # Expired, delete it
                cursor.execute("DELETE FROM query_cache WHERE query_hash = ?", (query_hash,))
                return None
            
            try:
                results_data = json.loads(row["results_json"])
                return [IconResult.from_api_response(r) for r in results_data]
            except (json.JSONDecodeError, KeyError):
                return None
    
    def cache_results(self, desktop_id: str, query: str, results: list[dict]) -> None:
        """Cache search results."""
        query_hash = self._hash(f"{desktop_id}:{query}")
        now = int(time.time())
        
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                INSERT OR REPLACE INTO query_cache 
                (query_hash, query_string, desktop_id, results_json, timestamp)
                VALUES (?, ?, ?, ?, ?)
            """, (query_hash, query, desktop_id, json.dumps(results), now))
    
    # Icon cache methods
    
    def get_cached_icon(self, url: str) -> Optional[Path]:
        """Get local path for a cached icon URL."""
        url_hash = self._hash(url)
        
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT local_path FROM icon_cache WHERE url_hash = ?
            """, (url_hash,))
            row = cursor.fetchone()
            
            if row is None:
                return None
            
            path = Path(row["local_path"])
            if path.exists():
                return path
            
            # File missing, remove from cache
            cursor.execute("DELETE FROM icon_cache WHERE url_hash = ?", (url_hash,))
            return None
    
    def cache_icon(self, url: str, local_path: Path, checksum: Optional[str] = None) -> None:
        """Record a cached icon."""
        url_hash = self._hash(url)
        now = int(time.time())
        
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                INSERT OR REPLACE INTO icon_cache
                (url_hash, url, local_path, downloaded_at, checksum)
                VALUES (?, ?, ?, ?, ?)
            """, (url_hash, url, str(local_path), now, checksum))
    
    # App history methods
    
    def record_replacement(
        self, 
        desktop_id: str, 
        original_icon: str,
        original_backup_path: Optional[Path],
        replaced_icon: Path,
        source_url: str
    ) -> None:
        """Record an icon replacement for history/revert."""
        now = int(time.time())
        
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                INSERT INTO app_history
                (desktop_id, original_icon, original_desktop_backup, replaced_icon, replaced_at, icon_source_url)
                VALUES (?, ?, ?, ?, ?, ?)
            """, (
                desktop_id, 
                original_icon, 
                str(original_backup_path) if original_backup_path else None,
                str(replaced_icon),
                now,
                source_url
            ))
    
    def get_last_replacement(self, desktop_id: str) -> Optional[dict]:
        """Get the most recent replacement info for an app."""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT * FROM app_history
                WHERE desktop_id = ?
                ORDER BY replaced_at DESC
                LIMIT 1
            """, (desktop_id,))
            row = cursor.fetchone()
            
            if row:
                return dict(row)
            return None
    
    def get_original_backup(self, desktop_id: str) -> Optional[Path]:
        """Get the original desktop file backup path for an app."""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT original_desktop_backup FROM app_history
                WHERE desktop_id = ? AND original_desktop_backup IS NOT NULL
                ORDER BY replaced_at ASC
                LIMIT 1
            """, (desktop_id,))
            row = cursor.fetchone()
            
            if row and row["original_desktop_backup"]:
                path = Path(row["original_desktop_backup"])
                if path.exists():
                    return path
            return None
    
    def clear_history(self, desktop_id: str) -> None:
        """Clear replacement history for an app (after revert)."""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("DELETE FROM app_history WHERE desktop_id = ?", (desktop_id,))
    
    # Utility methods
    
    def clear_all_query_cache(self) -> None:
        """Clear all cached queries."""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("DELETE FROM query_cache")
    
    def get_stats(self) -> dict:
        """Get cache statistics."""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            
            cursor.execute("SELECT COUNT(*) as count FROM query_cache")
            query_count = cursor.fetchone()["count"]
            
            cursor.execute("SELECT COUNT(*) as count FROM icon_cache")
            icon_count = cursor.fetchone()["count"]
            
            cursor.execute("SELECT COUNT(*) as count FROM app_history")
            history_count = cursor.fetchone()["count"]
            
            return {
                "queries_cached": query_count,
                "icons_cached": icon_count,
                "replacements_in_history": history_count,
            }
