"""
Service for discovering system places (dirs, mounts).
"""
import gi
from pathlib import Path
from typing import List, Optional

gi.require_version('Gio', '2.0')
from gi.repository import Gio, GLib

from ..models.place_entry import PlaceEntry


class PlacesDiscoveryService:
    """Discovers system folders and mounted volumes."""
    
    def get_places(self) -> List[PlaceEntry]:
        """Get all available places."""
        places = []
        
        # 1. Standard XDG Directories
        places.extend(self._get_xdg_dirs())
        
        # 2. Mounted Volumes
        places.extend(self._get_mounts())
        
        return places
        
    def _resolve_custom_icon(self, uri: str) -> Optional[Path]:
        """Check if a custom icon is set in metadata."""
        try:
            f = Gio.File.new_for_uri(uri)
            info = f.query_info("metadata::custom-icon", Gio.FileQueryInfoFlags.NONE, None)
            icon_uri = info.get_attribute_string("metadata::custom-icon")
            
            if icon_uri and icon_uri.startswith("file://"):
                path = Path(icon_uri.replace("file://", ""))
                if path.exists():
                    return path
            return None
        except Exception:
            return None
            
    def _get_xdg_dirs(self) -> List[PlaceEntry]:
        entries = []
        
        # Add Home explicitly
        home_path = Path.home()
        if home_path.exists():
            uri = home_path.as_uri()
            custom_icon = self._resolve_custom_icon(uri)
            entries.append(PlaceEntry(
                name="Home",
                uri=uri,
                icon="user-home",
                type="folder",
                path=home_path,
                is_mount=False,
                custom_icon_path=custom_icon,
                is_modified=bool(custom_icon)
            ))
        
        # Map of GLib directory types to human names and default icons
        xdg_map = [
            (GLib.UserDirectory.DIRECTORY_DESKTOP, "Desktop", "user-desktop"),
            (GLib.UserDirectory.DIRECTORY_DOCUMENTS, "Documents", "folder-documents"),
            (GLib.UserDirectory.DIRECTORY_DOWNLOAD, "Downloads", "folder-download"),
            (GLib.UserDirectory.DIRECTORY_MUSIC, "Music", "folder-music"),
            (GLib.UserDirectory.DIRECTORY_PICTURES, "Pictures", "folder-pictures"),
            (GLib.UserDirectory.DIRECTORY_VIDEOS, "Videos", "folder-videos"),
            (GLib.UserDirectory.DIRECTORY_PUBLIC_SHARE, "Public", "folder-publicshare"),
        ]
        
        for dir_type, name, icon in xdg_map:
            path_str = GLib.get_user_special_dir(dir_type)
            if path_str:
                path = Path(path_str)
                if path.exists():
                    # Check custom icon
                    uri = path.as_uri()
                    custom_icon = self._resolve_custom_icon(uri)
                    
                    entries.append(PlaceEntry(
                        name=name,
                        uri=uri,
                        icon=icon,
                        type="folder",
                        path=path,
                        is_mount=False,
                        custom_icon_path=custom_icon,
                        is_modified=bool(custom_icon)
                    ))
        
        # Add Trash
        try:
            trash_uri = "trash:///"
            f = Gio.File.new_for_uri(trash_uri)
            if f.query_exists(None):
                custom_icon = self._resolve_custom_icon(trash_uri)
                entries.append(PlaceEntry(
                    name="Trash",
                    uri=trash_uri,
                    icon="user-trash",
                    type="folder",
                    path=None,
                    is_mount=False,
                    custom_icon_path=custom_icon,
                    is_modified=bool(custom_icon)
                ))
        except Exception:
            pass
            
        return entries
        
    def _get_mounts(self) -> List[PlaceEntry]:
        entries = []
        
        # Get volume monitor
        monitor = Gio.VolumeMonitor.get()
        
        # Check connected drives/volumes
        for mount in monitor.get_mounts():
            # Skip hidden or system internal mounts if needed
            
            icon = mount.get_icon()
            icon_name = icon.to_string() if icon else "drive-harddisk"
            
            root = mount.get_root()
            uri = root.get_uri()
            path = Path(root.get_path()) if root.get_path() else None
            
            custom_icon = self._resolve_custom_icon(uri)
            
            entries.append(PlaceEntry(
                name=mount.get_name(),
                uri=uri,
                icon=icon_name,
                type="drive",
                path=path,
                is_mount=True,
                custom_icon_path=custom_icon,
                is_modified=bool(custom_icon)
            ))
            
        return entries
