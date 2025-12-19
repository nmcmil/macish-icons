"""
Application discovery service.
Parses .desktop files from system and user directories.
"""
import os
from pathlib import Path
from typing import Optional
import gi

gi.require_version('Gtk', '4.0')
from gi.repository import Gtk, Gio

try:
    from xdg.DesktopEntry import DesktopEntry
    from xdg.Exceptions import ParsingError
    HAS_XDG = True
except ImportError:
    HAS_XDG = False

from ..models.app_entry import AppEntry


class AppDiscoveryService:
    """Service to discover installed GUI applications."""
    
    # Standard locations for .desktop files
    SYSTEM_APPS_DIR = Path("/usr/share/applications")
    USER_APPS_DIR = Path.home() / ".local" / "share" / "applications"
    FLATPAK_APPS_DIR = Path.home() / ".local" / "share" / "flatpak" / "exports" / "share" / "applications"
    FLATPAK_SYSTEM_DIR = Path("/var/lib/flatpak/exports/share/applications")
    SNAP_APPS_DIR = Path("/var/lib/snapd/desktop/applications")
    
    def __init__(self):
        self._icon_theme: Optional[Gtk.IconTheme] = None
        self._apps_cache: dict[str, AppEntry] = {}
    
    @property
    def icon_theme(self) -> Gtk.IconTheme:
        """Get the default icon theme."""
        if self._icon_theme is None:
            display = Gtk.Settings.get_default()
            self._icon_theme = Gtk.IconTheme.get_for_display(
                Gtk.Settings.get_default().get_property("gtk-application-id") 
                if display else None
            )
            # Fallback: create default theme
            if self._icon_theme is None:
                self._icon_theme = Gtk.IconTheme.new()
        return self._icon_theme
    
    def discover_all(self, include_hidden: bool = False) -> list[AppEntry]:
        """
        Discover all installed GUI applications.
        
        Args:
            include_hidden: If True, include NoDisplay=true apps
            
        Returns:
            List of AppEntry objects, deduplicated
        """
        apps: dict[str, AppEntry] = {}
        
        # Order matters: later entries override earlier ones
        # This means user overrides take precedence
        search_dirs = [
            (self.SYSTEM_APPS_DIR, "system"),
            (self.FLATPAK_SYSTEM_DIR, "flatpak"),
            (self.SNAP_APPS_DIR, "snap"),
            (self.FLATPAK_APPS_DIR, "flatpak"),
            (self.USER_APPS_DIR, "user"),
        ]
        
        for directory, source in search_dirs:
            if directory.exists():
                self._scan_directory(directory, source, apps)
        
        # Filter out hidden apps unless requested
        result = []
        for app in apps.values():
            if not app.is_hidden or include_hidden:
                result.append(app)
        
        # Sort by display name
        result.sort(key=lambda a: a.display_name.lower())
        
        self._apps_cache = {a.desktop_id: a for a in result}
        return result
    
    def get_app(self, desktop_id: str) -> Optional[AppEntry]:
        """Get a specific app by desktop ID."""
        return self._apps_cache.get(desktop_id)
    
    def _scan_directory(self, directory: Path, source: str, apps: dict[str, AppEntry]) -> None:
        """Scan a directory for .desktop files."""
        try:
            for entry in directory.iterdir():
                if entry.suffix == ".desktop" and entry.is_file():
                    app = self._parse_desktop_file(entry, source)
                    if app:
                        # Override if we find a newer/user version
                        if app.desktop_id in apps:
                            existing = apps[app.desktop_id]
                            # Prefer user overrides and non-hidden versions
                            if source == "user" or (not app.is_hidden and existing.is_hidden):
                                apps[app.desktop_id] = app
                        else:
                            apps[app.desktop_id] = app
        except PermissionError:
            pass
    
    def _parse_desktop_file(self, path: Path, source: str) -> Optional[AppEntry]:
        """Parse a .desktop file into an AppEntry."""
        try:
            if HAS_XDG:
                return self._parse_with_xdg(path, source)
            else:
                return self._parse_manual(path, source)
        except Exception:
            return None
    
    def _parse_with_xdg(self, path: Path, source: str) -> Optional[AppEntry]:
        """Parse using PyXDG library."""
        try:
            entry = DesktopEntry(str(path))
            
            # Skip non-application entries
            entry_type = entry.getType()
            if entry_type and entry_type != "Application":
                return None
            
            # Get basic fields
            name = entry.getName() or path.stem
            exec_cmd = entry.getExec() or ""
            icon = entry.getIcon() or ""
            comment = entry.getComment() or ""
            categories = entry.getCategories() or []
            no_display = entry.getNoDisplay()
            hidden = entry.getHidden()
            
            # Skip entries without Exec (not launchable)
            if not exec_cmd:
                return None
            
            # Determine if hidden
            is_hidden = bool(no_display or hidden)
            
            # Check for helper indicators
            if self._is_helper_app(name, exec_cmd, categories):
                is_hidden = True
            
            # Resolve icon path
            icon_path = self._resolve_icon(icon)
            
            # Check if this app has been modified by us
            is_modified = self._check_if_modified(path)
            
            return AppEntry(
                desktop_id=path.name,
                name=name,
                exec_cmd=exec_cmd,
                icon=icon,
                comment=comment,
                categories=list(categories) if categories else [],
                icon_path=icon_path,
                original_desktop_path=path,
                source=source,
                is_hidden=is_hidden,
                is_modified=is_modified,
            )
        except ParsingError:
            return None
    
    def _parse_manual(self, path: Path, source: str) -> Optional[AppEntry]:
        """Parse .desktop file manually (fallback if PyXDG unavailable)."""
        try:
            content = path.read_text(encoding='utf-8', errors='replace')
        except Exception:
            return None
        
        # Simple key-value parsing
        data: dict[str, str] = {}
        in_desktop_entry = False
        
        for line in content.splitlines():
            line = line.strip()
            if line == "[Desktop Entry]":
                in_desktop_entry = True
                continue
            if line.startswith("[") and line.endswith("]"):
                in_desktop_entry = False
                continue
            if in_desktop_entry and "=" in line:
                key, _, value = line.partition("=")
                data[key.strip()] = value.strip()
        
        # Check type
        if data.get("Type") not in (None, "", "Application"):
            return None
        
        name = data.get("Name", path.stem)
        exec_cmd = data.get("Exec", "")
        icon = data.get("Icon", "")
        
        if not exec_cmd:
            return None
        
        no_display = data.get("NoDisplay", "").lower() == "true"
        hidden = data.get("Hidden", "").lower() == "true"
        is_hidden = no_display or hidden
        
        categories = data.get("Categories", "").split(";")
        categories = [c for c in categories if c]
        
        if self._is_helper_app(name, exec_cmd, categories):
            is_hidden = True
        
        icon_path = self._resolve_icon(icon)
        is_modified = self._check_if_modified(path)
        
        return AppEntry(
            desktop_id=path.name,
            name=name,
            exec_cmd=exec_cmd,
            icon=icon,
            comment=data.get("Comment", ""),
            categories=categories,
            icon_path=icon_path,
            original_desktop_path=path,
            source=source,
            is_hidden=is_hidden,
            is_modified=is_modified,
        )
    
    def _is_helper_app(self, name: str, exec_cmd: str, categories: list) -> bool:
        """Check if this looks like a helper/utility app that should be hidden."""
        name_lower = name.lower()
        exec_lower = exec_cmd.lower()
        
        # Common helper patterns
        helper_keywords = [
            "handler", "helper", "daemon", "backend", "service",
            "autostart", "wrapper", "uri-handler", "mime",
        ]
        
        for keyword in helper_keywords:
            if keyword in name_lower or keyword in exec_lower:
                return True
        
        # Check for specific patterns in Exec
        if "env " in exec_lower and "wrapper" in exec_lower:
            return True
        
        return False
    
    def _resolve_icon(self, icon: str) -> Optional[Path]:
        """Resolve an icon name or path to an actual file path."""
        if not icon:
            return None
        
        # If it's already an absolute path
        if icon.startswith("/"):
            path = Path(icon)
            if path.exists():
                return path
            return None
        
        # Try to resolve from icon theme
        # Common sizes to check, largest first
        sizes = [256, 128, 64, 48, 32, 24, 22, 16]
        
        # Check hicolor theme first (fallback theme)
        for size in sizes:
            for category in ["apps", "applications"]:
                for ext in [".png", ".svg", ".xpm"]:
                    candidates = [
                        Path.home() / ".local" / "share" / "icons" / "hicolor" / f"{size}x{size}" / category / f"{icon}{ext}",
                        Path("/usr/share/icons/hicolor") / f"{size}x{size}" / category / f"{icon}{ext}",
                        Path.home() / ".icons" / "hicolor" / f"{size}x{size}" / category / f"{icon}{ext}",
                    ]
                    for candidate in candidates:
                        if candidate.exists():
                            return candidate
        
        # Check scalable
        for category in ["apps", "applications"]:
            scalable_paths = [
                Path.home() / ".local" / "share" / "icons" / "hicolor" / "scalable" / category / f"{icon}.svg",
                Path("/usr/share/icons/hicolor/scalable") / category / f"{icon}.svg",
            ]
            for scalable in scalable_paths:
                if scalable.exists():
                    return scalable
        
        # Check pixmaps (legacy)
        pixmap = Path("/usr/share/pixmaps") / f"{icon}.png"
        if pixmap.exists():
            return pixmap
        pixmap = Path("/usr/share/pixmaps") / f"{icon}.svg"
        if pixmap.exists():
            return pixmap
        pixmap = Path("/usr/share/pixmaps") / icon
        if pixmap.exists():
            return pixmap
        
        return None
    
    def _check_if_modified(self, path: Path) -> bool:
        """Check if this desktop entry was modified by us."""
        # If it's in user apps dir and we have a macish-icons path in Icon=
        if str(self.USER_APPS_DIR) in str(path):
            try:
                content = path.read_text()
                if "macish-icons" in content:
                    return True
            except Exception:
                pass
        return False
