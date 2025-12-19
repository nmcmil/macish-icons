"""
Data model for a system place (folder, drive, mount).
"""
from dataclasses import dataclass
from typing import Optional
from pathlib import Path


@dataclass
class PlaceEntry:
    """Represents a discovered place (folder, drive, etc)."""
    
    # Core fields
    name: str
    uri: str
    icon: str  # Icon name or path
    
    # Metadata
    type: str  # "folder", "drive", "network"
    path: Optional[Path] = None
    is_mount: bool = False
    
    # Mutable state
    is_modified: bool = False
    custom_icon_path: Optional[Path] = None
    
    @property
    def display_name(self) -> str:
        return self.name
    
    @property
    def desktop_id(self) -> str:
        # Used as unique ID in UI
        return self.uri
    
    @property
    def description(self) -> str:
        if self.path:
            return str(self.path)
        return self.uri
