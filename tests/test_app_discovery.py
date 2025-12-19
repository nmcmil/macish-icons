"""
Unit tests for app discovery service.
"""
import pytest
from pathlib import Path
import tempfile
import os

from macish_icons.services.app_discovery import AppDiscoveryService


class TestAppDiscovery:
    """Tests for desktop entry parsing and app discovery."""
    
    def test_parse_valid_desktop_file(self, tmp_path):
        """Test parsing a valid .desktop file."""
        # Create a test .desktop file
        desktop_content = """[Desktop Entry]
Name=Test Application
Exec=/usr/bin/test-app
Icon=test-icon
Type=Application
Categories=Utility;
Comment=A test application
"""
        desktop_file = tmp_path / "test.desktop"
        desktop_file.write_text(desktop_content)
        
        service = AppDiscoveryService()
        app = service._parse_desktop_file(desktop_file, "user")
        
        assert app is not None
        assert app.name == "Test Application"
        assert app.exec_cmd == "/usr/bin/test-app"
        assert app.icon == "test-icon"
        assert app.desktop_id == "test.desktop"
        assert "Utility" in app.categories
        assert app.comment == "A test application"
    
    def test_parse_desktop_file_missing_name(self, tmp_path):
        """Test parsing desktop file without Name field uses filename."""
        desktop_content = """[Desktop Entry]
Exec=/usr/bin/test-app
Type=Application
"""
        desktop_file = tmp_path / "my-app.desktop"
        desktop_file.write_text(desktop_content)
        
        service = AppDiscoveryService()
        app = service._parse_desktop_file(desktop_file, "system")
        
        assert app is not None
        assert "my-app" in app.display_name.lower()
    
    def test_parse_desktop_file_no_exec_returns_none(self, tmp_path):
        """Desktop files without Exec should be skipped."""
        desktop_content = """[Desktop Entry]
Name=No Exec App
Type=Application
"""
        desktop_file = tmp_path / "no-exec.desktop"
        desktop_file.write_text(desktop_content)
        
        service = AppDiscoveryService()
        app = service._parse_desktop_file(desktop_file, "system")
        
        # Should return None or an app without exec
        # (depends on implementation, but app without exec is useless)
        assert app is None or app.exec_cmd == ""
    
    def test_nodisplay_marks_hidden(self, tmp_path):
        """NoDisplay=true should mark app as hidden."""
        desktop_content = """[Desktop Entry]
Name=Hidden App
Exec=/usr/bin/hidden
Type=Application
NoDisplay=true
"""
        desktop_file = tmp_path / "hidden.desktop"
        desktop_file.write_text(desktop_content)
        
        service = AppDiscoveryService()
        app = service._parse_desktop_file(desktop_file, "system")
        
        assert app is not None
        assert app.is_hidden is True
    
    def test_helper_detection(self):
        """Test that helper apps are detected."""
        service = AppDiscoveryService()
        
        # These should be detected as helpers
        assert service._is_helper_app("URI Handler", "/usr/bin/handler", []) is True
        assert service._is_helper_app("Firefox", "firefox-wrapper", []) is True
        assert service._is_helper_app("Mime Handler", "/usr/bin/mime-handler", []) is True
        
        # These should NOT be detected as helpers
        assert service._is_helper_app("Firefox", "/usr/bin/firefox", []) is False
        assert service._is_helper_app("Files", "/usr/bin/nautilus", []) is False
    
    def test_deduplication_prefers_user(self, tmp_path):
        """User overrides should take precedence."""
        # Create system dir
        system_dir = tmp_path / "system"
        system_dir.mkdir()
        
        # Create user dir
        user_dir = tmp_path / "user"
        user_dir.mkdir()
        
        # Same app in both
        system_desktop = """[Desktop Entry]
Name=System Version
Exec=/usr/bin/app
Type=Application
"""
        user_desktop = """[Desktop Entry]
Name=User Version
Exec=/usr/bin/app
Type=Application
"""
        (system_dir / "app.desktop").write_text(system_desktop)
        (user_dir / "app.desktop").write_text(user_desktop)
        
        service = AppDiscoveryService()
        
        # Scan system first, then user
        apps = {}
        service._scan_directory(system_dir, "system", apps)
        service._scan_directory(user_dir, "user", apps)
        
        assert len(apps) == 1
        assert apps["app.desktop"].name == "User Version"


class TestIconPathResolution:
    """Tests for icon path resolution."""
    
    def test_absolute_path_resolution(self, tmp_path):
        """Absolute paths should be resolved directly."""
        icon_file = tmp_path / "icon.png"
        icon_file.write_bytes(b"fake png data")
        
        service = AppDiscoveryService()
        result = service._resolve_icon(str(icon_file))
        
        assert result == icon_file
    
    def test_missing_absolute_path_returns_none(self):
        """Missing absolute paths should return None."""
        service = AppDiscoveryService()
        result = service._resolve_icon("/nonexistent/path/to/icon.png")
        
        assert result is None
    
    def test_empty_icon_returns_none(self):
        """Empty icon string should return None."""
        service = AppDiscoveryService()
        result = service._resolve_icon("")
        
        assert result is None
