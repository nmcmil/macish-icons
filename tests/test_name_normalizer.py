"""
Unit tests for name normalization.
"""
import pytest
import tempfile
import json
from pathlib import Path

from macish_icons.services.name_normalizer import NameNormalizer


class TestNameNormalizer:
    """Tests for app name normalization."""
    
    def test_basic_name_unchanged(self):
        """Simple names should be returned as-is."""
        normalizer = NameNormalizer()
        
        result = normalizer.normalize("Firefox", "firefox.desktop")
        
        assert "Firefox" in result
    
    def test_strip_web_app_suffix(self):
        """Web app suffixes should be stripped."""
        normalizer = NameNormalizer()
        
        result = normalizer.normalize("Notion-Web-App", "")
        
        assert "Notion" in result
        # Original should also be included
        assert len(result) >= 1
    
    def test_strip_launcher_suffix(self):
        """Launcher suffix should be stripped."""
        normalizer = NameNormalizer()
        
        result = normalizer.normalize("Steam Launcher", "")
        
        assert "Steam" in result
    
    def test_reverse_domain_extraction(self):
        """Reverse domain desktop IDs should extract app name."""
        normalizer = NameNormalizer()
        
        result = normalizer.normalize("Spotify Client", "com.spotify.Client.desktop")
        
        assert "Spotify" in result
    
    def test_flatpak_reverse_domain(self):
        """Flatpak-style IDs should work."""
        normalizer = NameNormalizer()
        
        result = normalizer.normalize("Unknown App", "org.gnome.Calculator.desktop")
        
        assert "Calculator" in result
    
    def test_alias_lookup(self, tmp_path):
        """Aliases should be included in results."""
        # Create custom aliases file
        aliases = {
            "GIMP": ["GNU Image Manipulation Program", "Gimp Painting"]
        }
        aliases_file = tmp_path / "aliases.json"
        aliases_file.write_text(json.dumps(aliases))
        
        normalizer = NameNormalizer(aliases_file)
        
        result = normalizer.normalize("GIMP", "")
        
        # Should include aliases
        assert any("Image Manipulation" in r for r in result)
    
    def test_camel_case_splitting(self):
        """CamelCase names should be tokenized."""
        normalizer = NameNormalizer()
        
        tokens = normalizer._tokenize("VisualStudioCode")
        
        assert "Visual" in tokens
        assert "Studio" in tokens
        assert "Code" in tokens
    
    def test_dash_splitting(self):
        """Dashed names should be tokenized."""
        normalizer = NameNormalizer()
        
        tokens = normalizer._tokenize("visual-studio-code")
        
        assert len(tokens) == 3
    
    def test_underscore_splitting(self):
        """Underscored names should be tokenized."""
        normalizer = NameNormalizer()
        
        tokens = normalizer._tokenize("my_cool_app")
        
        assert len(tokens) == 3
    
    def test_trademark_removal(self):
        """Trademark symbols should be removed."""
        normalizer = NameNormalizer()
        
        result = normalizer._clean_name("Firefox™ Browser®")
        
        assert "™" not in result
        assert "®" not in result
    
    def test_get_best_query(self):
        """get_best_query should return first candidate."""
        normalizer = NameNormalizer()
        
        result = normalizer.get_best_query("Steam Launcher", "steam.desktop")
        
        # Should return a single string
        assert isinstance(result, str)
        assert len(result) > 0
    
    def test_deduplication(self):
        """Results should not contain duplicates."""
        normalizer = NameNormalizer()
        
        result = normalizer.normalize("firefox", "firefox.desktop")
        
        # Check for uniqueness (case-insensitive)
        lower_results = [r.lower() for r in result]
        assert len(lower_results) == len(set(lower_results))
    
    def test_empty_name_fallback(self):
        """Empty name should fallback gracefully."""
        normalizer = NameNormalizer()
        
        result = normalizer.normalize("", "some.desktop")
        
        assert len(result) > 0
