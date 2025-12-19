"""
Unit tests for cache service.
"""
import pytest
import tempfile
import time
from pathlib import Path
import os

from macish_icons.services.cache import CacheService
from macish_icons.models.icon_result import IconResult


class TestCacheService:
    """Tests for SQLite caching layer."""
    
    @pytest.fixture
    def temp_cache(self, tmp_path, monkeypatch):
        """Create a cache service with temporary directory."""
        # Override the cache dir
        cache_dir = tmp_path / "macish-icons"
        monkeypatch.setattr(CacheService, 'CACHE_DIR', cache_dir)
        
        return CacheService()
    
    def test_cache_creation(self, temp_cache):
        """Cache database should be created."""
        assert temp_cache.db_path.exists()
    
    def test_query_cache_miss(self, temp_cache):
        """Non-cached queries should return None."""
        result = temp_cache.get_cached_results("nonexistent.desktop", "test query")
        
        assert result is None
    
    def test_query_cache_hit(self, temp_cache):
        """Cached queries should be returned."""
        desktop_id = "test.desktop"
        query = "test icon"
        results = [
            {"appName": "Test", "icnsUrl": "", "iOSUrl": "", "lowResPngUrl": "http://example.com/icon.png"}
        ]
        
        # Cache the results
        temp_cache.cache_results(desktop_id, query, results)
        
        # Retrieve
        cached = temp_cache.get_cached_results(desktop_id, query)
        
        assert cached is not None
        assert len(cached) == 1
        assert cached[0].app_name == "Test"
    
    def test_query_cache_different_query(self, temp_cache):
        """Different queries should not return each other's results."""
        desktop_id = "test.desktop"
        
        temp_cache.cache_results(desktop_id, "query1", [{"appName": "Result1", "icnsUrl": "", "iOSUrl": "", "lowResPngUrl": ""}])
        temp_cache.cache_results(desktop_id, "query2", [{"appName": "Result2", "icnsUrl": "", "iOSUrl": "", "lowResPngUrl": ""}])
        
        result1 = temp_cache.get_cached_results(desktop_id, "query1")
        result2 = temp_cache.get_cached_results(desktop_id, "query2")
        
        assert result1[0].app_name == "Result1"
        assert result2[0].app_name == "Result2"
    
    def test_icon_cache_miss(self, temp_cache):
        """Non-cached icons should return None."""
        result = temp_cache.get_cached_icon("http://example.com/nonexistent.png")
        
        assert result is None
    
    def test_icon_cache_hit(self, temp_cache, tmp_path):
        """Cached icons should return the path."""
        url = "http://example.com/icon.png"
        local_path = tmp_path / "icon.png"
        local_path.write_bytes(b"fake image data")
        
        temp_cache.cache_icon(url, local_path, "abc123")
        
        result = temp_cache.get_cached_icon(url)
        
        assert result == local_path
    
    def test_icon_cache_missing_file(self, temp_cache, tmp_path):
        """Cache hit for missing file should return None and clean up."""
        url = "http://example.com/deleted.png"
        local_path = tmp_path / "deleted.png"
        
        # Cache without creating file
        temp_cache.cache_icon(url, local_path, "abc123")
        
        result = temp_cache.get_cached_icon(url)
        
        assert result is None
    
    def test_record_replacement(self, temp_cache, tmp_path):
        """Replacement history should be recorded."""
        desktop_id = "firefox.desktop"
        icon_path = tmp_path / "new-icon.png"
        backup_path = tmp_path / "backup.desktop"
        
        temp_cache.record_replacement(
            desktop_id=desktop_id,
            original_icon="firefox",
            original_backup_path=backup_path,
            replaced_icon=icon_path,
            source_url="http://example.com/icon.png"
        )
        
        last = temp_cache.get_last_replacement(desktop_id)
        
        assert last is not None
        assert last["original_icon"] == "firefox"
    
    def test_get_original_backup(self, temp_cache, tmp_path):
        """Should retrieve oldest backup path."""
        desktop_id = "test.desktop"
        backup_path = tmp_path / "original-backup.desktop"
        backup_path.write_text("[Desktop Entry]")
        
        temp_cache.record_replacement(
            desktop_id=desktop_id,
            original_icon="old-icon",
            original_backup_path=backup_path,
            replaced_icon=tmp_path / "new1.png",
            source_url=""
        )
        
        # Second replacement (newer backup, but we want original)
        temp_cache.record_replacement(
            desktop_id=desktop_id,
            original_icon="new1-icon",
            original_backup_path=tmp_path / "second-backup.desktop",
            replaced_icon=tmp_path / "new2.png",
            source_url=""
        )
        
        result = temp_cache.get_original_backup(desktop_id)
        
        assert result == backup_path
    
    def test_clear_history(self, temp_cache, tmp_path):
        """Clearing history should remove all entries for app."""
        desktop_id = "test.desktop"
        
        temp_cache.record_replacement(
            desktop_id=desktop_id,
            original_icon="old",
            original_backup_path=None,
            replaced_icon=tmp_path / "new.png",
            source_url=""
        )
        
        assert temp_cache.get_last_replacement(desktop_id) is not None
        
        temp_cache.clear_history(desktop_id)
        
        assert temp_cache.get_last_replacement(desktop_id) is None
    
    def test_stats(self, temp_cache):
        """Stats should return counts."""
        stats = temp_cache.get_stats()
        
        assert "queries_cached" in stats
        assert "icons_cached" in stats
        assert "replacements_in_history" in stats
        assert stats["queries_cached"] >= 0
    
    def test_clear_all_query_cache(self, temp_cache):
        """Should clear all cached queries."""
        temp_cache.cache_results("app1.desktop", "query", [])
        temp_cache.cache_results("app2.desktop", "query", [])
        
        temp_cache.clear_all_query_cache()
        
        stats = temp_cache.get_stats()
        assert stats["queries_cached"] == 0
