from dataclasses import dataclass
from typing import Optional
from pathlib import Path


@dataclass
class MimeEntry:
    """Represents a file type (MIME type) entry."""
    name: str                  # Human readable name (e.g. "Python Script")
    mime_type: str            # MIME type (e.g. "text/x-python")
    icon: str                 # Icon name (e.g. "text-x-python")
    group: str                # Grouping (e.g. "Developer", "Documents")
    custom_icon_path: Optional[Path] = None
    is_modified: bool = False
    
    @property
    def display_name(self) -> str:
        return self.name
        
    @property
    def desktop_id(self) -> str:
        """Use mime type as ID for consistency with AppEntry interface."""
        return self.mime_type
