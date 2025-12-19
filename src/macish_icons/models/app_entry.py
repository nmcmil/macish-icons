"""
Data model for a discovered application entry.
"""
from dataclasses import dataclass, field
from typing import Optional
from pathlib import Path


@dataclass
class AppEntry:
    """Represents a discovered desktop application."""
    
    # Core identifiers
    desktop_id: str  # e.g., "org.gnome.Nautilus.desktop"
    name: str  # Human-readable name (localized if available)
    
    # Desktop entry fields
    exec_cmd: str = ""  # Exec field value
    icon: str = ""  # Icon field (theme name or path)
    comment: str = ""  # Description/comment field
    categories: list[str] = field(default_factory=list)
    
    # Resolved paths
    icon_path: Optional[Path] = None  # Resolved absolute path to icon file
    original_desktop_path: Optional[Path] = None  # Path to original .desktop file
    
    # Source and status
    source: str = "system"  # "system", "user", "flatpak", "snap"
    is_favorite: bool = False  # In GNOME dock favorites
    is_hidden: bool = False  # NoDisplay=true or helper app
    is_modified: bool = False  # Icon has been replaced by us
    
    # For sorting/display
    @property
    def display_name(self) -> str:
        """Return a clean display name."""
        return self.name or self.desktop_id.replace('.desktop', '')
    
    @property
    def user_desktop_path(self) -> Path:
        """Path where user override would be stored."""
        return Path.home() / ".local" / "share" / "applications" / self.desktop_id
    
    def __hash__(self) -> int:
        return hash(self.desktop_id)
    
    def __eq__(self, other: object) -> bool:
        if not isinstance(other, AppEntry):
            return False
        return self.desktop_id == other.desktop_id
