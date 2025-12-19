"""
Icon download, normalization, and application manager.
"""
import shutil
import hashlib
import subprocess
from pathlib import Path
from typing import Optional
from io import BytesIO

import requests
from PIL import Image

from ..models.app_entry import AppEntry
from ..models.icon_result import IconResult
from .cache import CacheService


class IconManager:
    """Manages icon downloading, normalization, and application to apps."""
    
    ICON_DIR = Path.home() / ".local" / "share" / "macish-icons" / "icons"
    BACKUP_DIR = Path.home() / ".local" / "share" / "macish-icons" / "backups"
    USER_APPS_DIR = Path.home() / ".local" / "share" / "applications"
    
    # Sizes to generate
    ICON_SIZES = [256, 128, 64]
    
    def __init__(self, cache: Optional[CacheService] = None):
        self._cache = cache or CacheService()
        self._ensure_directories()
    
    def _ensure_directories(self) -> None:
        """Create necessary directories."""
        self.ICON_DIR.mkdir(parents=True, exist_ok=True)
        self.BACKUP_DIR.mkdir(parents=True, exist_ok=True)
        self.USER_APPS_DIR.mkdir(parents=True, exist_ok=True)
    
    def get_icon_dir(self, desktop_id: str) -> Path:
        """Get the icon directory for an app."""
        # Sanitize desktop_id for use as directory name
        safe_id = desktop_id.replace(".desktop", "").replace("/", "_")
        return self.ICON_DIR / safe_id
    
    def download_and_normalize(
        self, 
        icon_result: IconResult, 
        desktop_id: str
    ) -> Optional[Path]:
        """
        Download an icon. If it's an ICNS file (macOS format), convert to PNG.
        If it's already a PNG, save strictly as-is.
        
        Returns path to the icon.png.
        """
        # Check if already cached
        cached = self._cache.get_cached_icon(icon_result.best_png_url)
        if cached and cached.exists():
            return cached
        
        try:
            # Download the icon
            response = requests.get(
                icon_result.best_png_url, 
                timeout=30,
                headers={
                    "User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
                    "Referer": "https://macosicons.com/",
                }
            )
            response.raise_for_status()
            
            icon_dir = self.get_icon_dir(desktop_id)
            icon_dir.mkdir(parents=True, exist_ok=True)
            
            # Detect format
            try:
                img = Image.open(BytesIO(response.content))
                is_icns = img.format == "ICNS"
            except Exception:
                # If Pillow can't open it, assume it's valid binary we should just save
                is_icns = False
            
            icon_path = icon_dir / "icon.png"
            
            if is_icns:
                # Convert ICNS to PNG
                # Pillow opens the largest size in the ICNS by default
                if img.mode != "RGBA":
                    img = img.convert("RGBA")
                img.save(icon_path, "PNG")
            else:
                # Save raw bytes (it's likely a PNG or something else)
                icon_path.write_bytes(response.content)
            
            # Calculate checksum and cache
            checksum = hashlib.md5(response.content).hexdigest()
            self._cache.cache_icon(icon_result.best_png_url, icon_path, checksum)
            
            return icon_path
            
        except Exception as e:
            print(f"Failed to download icon: {e}")
            return None
    
    def _normalize_icon(self, image_data: bytes, output_dir: Path) -> Optional[Path]:
        """
        Normalize icon to standard sizes.
        
        Returns path to the largest (256px) version.
        """
        try:
            # Load image
            img = Image.open(BytesIO(image_data))
            
            # Convert to RGBA for transparency support
            if img.mode != "RGBA":
                img = img.convert("RGBA")
            
            # Generate each size
            result_path = None
            for size in self.ICON_SIZES:
                resized = self._resize_icon(img, size)
                output_path = output_dir / f"icon-{size}.png"
                resized.save(output_path, "PNG", optimize=True)
                
                if size == 256:
                    result_path = output_path
            
            return result_path
            
        except Exception as e:
            print(f"Failed to normalize icon: {e}")
            return None
    
    def _resize_icon(self, img: Image.Image, target_size: int) -> Image.Image:
        """
        Resize icon to target size while preserving aspect ratio and centering.
        """
        # Get current size
        width, height = img.size
        
        # Calculate scaling to fit within target, maintaining aspect ratio
        scale = min(target_size / width, target_size / height)
        
        # Only scale down, not up
        if scale < 1:
            new_width = int(width * scale)
            new_height = int(height * scale)
            img = img.resize((new_width, new_height), Image.Resampling.LANCZOS)
        
        # Create target-sized transparent canvas
        canvas = Image.new("RGBA", (target_size, target_size), (0, 0, 0, 0))
        
        # Center the icon
        paste_x = (target_size - img.width) // 2
        paste_y = (target_size - img.height) // 2
        canvas.paste(img, (paste_x, paste_y), img if img.mode == "RGBA" else None)
        
        return canvas
    
    def apply_icon(self, app: AppEntry, icon_path: Path) -> bool:
        """
        Apply a new icon to an app.
        
        Creates a user override desktop entry with the new icon.
        Returns True on success.
        """
        if not icon_path.exists():
            return False
        
        try:
            # First, backup the current desktop entry if this is first modification
            backup_path = self._backup_desktop_entry(app)
            
            # Read original desktop entry
            source_desktop = app.original_desktop_path
            if source_desktop is None:
                return False
            
            content = source_desktop.read_text()
            
            # Generate unique filename for this specific icon version to bypass GNOME cache
            # We use the checksum from the cache service or calculate a new one
            with open(icon_path, "rb") as f:
                content_bytes = f.read()
                checksum = hashlib.md5(content_bytes).hexdigest()[:8]
            
            icon_dir = icon_path.parent
            unique_name = f"icon-{checksum}.png"
            unique_path = icon_dir / unique_name
            
            # Copy to unique path
            shutil.copy2(icon_path, unique_path)
            
            # Clean up old unique icons (but keep the standard 'icon.png' as 'latest')
            for f in icon_dir.glob("icon-*.png"):
                if f.name != unique_name and f.name != "icon.png":
                    try:
                        f.unlink()
                    except Exception:
                        pass

            # Update Icon= line to point to the unique path
            new_content = self._update_icon_field(content, str(unique_path))
            
            # Write to user applications directory
            user_desktop = self.USER_APPS_DIR / app.desktop_id
            user_desktop.write_text(new_content)
            
            # Record the replacement
            self._cache.record_replacement(
                desktop_id=app.desktop_id,
                original_icon=app.icon,
                original_backup_path=backup_path,
                replaced_icon=icon_path,
                source_url=""  # TODO: Track source URL
            )
            
            # Update desktop database
            self._update_desktop_database()
            
            return True
            
        except Exception as e:
            print(f"Failed to apply icon: {e}")
            return False
    
    def _backup_desktop_entry(self, app: AppEntry) -> Optional[Path]:
        """Backup the original desktop entry if not already backed up."""
        # Check if we already have a backup
        existing_backup = self._cache.get_original_backup(app.desktop_id)
        if existing_backup:
            return existing_backup
        
        # Create backup
        source = app.original_desktop_path
        if source is None or not source.exists():
            return None
        
        backup_path = self.BACKUP_DIR / f"{app.desktop_id}.backup"
        shutil.copy2(source, backup_path)
        
        return backup_path
    
    def _update_icon_field(self, content: str, icon_path: str) -> str:
        """Update the Icon= field in desktop entry content."""
        lines = content.splitlines()
        result = []
        icon_updated = False
        in_desktop_entry = False
        
        for line in lines:
            if line.strip() == "[Desktop Entry]":
                in_desktop_entry = True
                result.append(line)
            elif line.startswith("[") and line.endswith("]"):
                # New section starts
                if in_desktop_entry and not icon_updated:
                    # Add Icon line at end of Desktop Entry section
                    result.append(f"Icon={icon_path}")
                    icon_updated = True
                in_desktop_entry = False
                result.append(line)
            elif in_desktop_entry and line.startswith("Icon="):
                result.append(f"Icon={icon_path}")
                icon_updated = True
            else:
                result.append(line)
        
        # If we never found an Icon line
        if in_desktop_entry and not icon_updated:
            result.append(f"Icon={icon_path}")
        
        return "\n".join(result)
    
    def revert_icon(self, app: AppEntry) -> bool:
        """
        Revert an app's icon to the original.
        
        Returns True on success.
        """
        try:
            user_desktop = self.USER_APPS_DIR / app.desktop_id
            
            # Get original backup
            backup_path = self._cache.get_original_backup(app.desktop_id)
            
            if backup_path and backup_path.exists():
                # If original was a system file, just remove user override
                if app.source in ("system", "flatpak", "snap"):
                    if user_desktop.exists():
                        user_desktop.unlink()
                else:
                    # Restore from backup
                    shutil.copy2(backup_path, user_desktop)
            elif user_desktop.exists():
                # No backup but user override exists - just delete it
                user_desktop.unlink()
            
            # Clean up history
            self._cache.clear_history(app.desktop_id)
            
            # Optionally clean up downloaded icons
            icon_dir = self.get_icon_dir(app.desktop_id)
            if icon_dir.exists():
                shutil.rmtree(icon_dir)
            
            # Update desktop database
            self._update_desktop_database()
            
            return True
            
        except Exception as e:
            print(f"Failed to revert icon: {e}")
            return False
    
    def _update_desktop_database(self) -> None:
        """Update the desktop database after changes."""
        try:
            subprocess.run(
                ["update-desktop-database", str(self.USER_APPS_DIR)],
                capture_output=True,
                timeout=5
            )
        except (subprocess.TimeoutExpired, FileNotFoundError):
            pass
    
    def get_applied_icon(self, desktop_id: str) -> Optional[Path]:
        """Get the currently applied custom icon for an app, if any."""
        icon_dir = self.get_icon_dir(desktop_id)
        
        # Check for unique hash icon first (from desktop file or directory scan)
        # Scan for icon-*.png (excluding standard names)
        if icon_dir.exists():
            for f in icon_dir.glob("icon-*.png"):
                if f.name not in ("icon-256.png", "icon-128.png", "icon-64.png"):
                    return f
        
        # Fallback to standard icon.png
        icon_path = icon_dir / "icon.png"
        if icon_path.exists():
            return icon_path
            
        # Fallback for old format
        icon_256 = icon_dir / "icon-256.png"
        if icon_256.exists():
            return icon_256
        return None

    # --- Place/Folder Icon Management ---
    
    def apply_icon_to_path(self, path: Path, icon_path: Path) -> bool:
        """Apply a custom icon to a specific path (folder/file)."""
        return self.apply_icon_to_uri(path.as_uri(), icon_path)

    def apply_icon_to_uri(self, uri: str, icon_path: Path) -> bool:
        """Apply a custom icon to a specific URI."""
        try:
            icon_uri = icon_path.as_uri()
            # use gio set -t string ... metadata::custom-icon ...
            subprocess.check_call(
                ["gio", "set", "-t", "string", uri, "metadata::custom-icon", icon_uri],
                timeout=5
            )
            return True
        except Exception as e:
            print(f"Failed to set path icon: {e}")
            return False

    def revert_path_icon(self, path: Path) -> bool:
        """Revert custom icon for a path."""
        return self.revert_uri_icon(path.as_uri())

    def revert_uri_icon(self, uri: str) -> bool:
        """Revert custom icon for a URI."""
        try:
            subprocess.check_call(
                ["gio", "set", "-d", uri, "metadata::custom-icon"],
                timeout=5
            )
            return True
        except Exception as e:
            print(f"Failed to revert path icon: {e}")
            return False

    # --- MIME/File Type Icon Management ---

    def apply_mime_icon(self, mime_entry, icon_path: Path) -> bool:
        """
        Apply a custom icon for a MIME type.
        Resizes the icon to standard sizes and saves to ~/.local/share/icons/hicolor.
        """
        try:
            # We need the MimeEntry object to know the icon name
            from ..models.mime_entry import MimeEntry
            
            if not isinstance(mime_entry, MimeEntry):
                return False
                
            icon_name = mime_entry.icon
            
            # Get current icon theme
            current_theme = self._get_current_theme()
            themes_to_update = ["hicolor"]
            if current_theme and current_theme != "hicolor":
                themes_to_update.append(current_theme)
            
            # Load source image
            img = Image.open(icon_path)
            if img.mode != "RGBA":
                img = img.convert("RGBA")
                
            # Standard icon sizes to generate
            sizes = [16, 22, 24, 32, 48, 64, 96, 128, 256, 512]
            
            for theme_name in themes_to_update:
                base_dir = Path.home() / ".local/share/icons" / theme_name
                
                # Ensure index.theme exists for non-hicolor themes to support cache
                if theme_name != "hicolor":
                    self._ensure_index_theme(theme_name, base_dir)
            
                for size in sizes:
                    # Target dir: ~/.local/share/icons/<theme>/<size>x<size>/mimetypes/
                    target_dir = base_dir / f"{size}x{size}" / "mimetypes"
                    target_dir.mkdir(parents=True, exist_ok=True)
                    
                    target_path = target_dir / f"{icon_name}.png"
                    
                    # Resize and save
                    resized = self._resize_icon(img, size)
                    resized.save(target_path, "PNG", optimize=True)
                
                # Update cache for this theme
                self._update_icon_cache(base_dir)
                
            return True
            
        except Exception as e:
            print(f"Failed to apply MIME icon: {e}")
            return False

    def revert_mime_icon(self, mime_entry) -> bool:
        """Revert custom MIME icon by deleting user overrides."""
        try:
            from ..models.mime_entry import MimeEntry
            
            if not isinstance(mime_entry, MimeEntry):
                return False
                
            icon_name = mime_entry.icon
            
            current_theme = self._get_current_theme()
            themes_to_update = ["hicolor"]
            if current_theme and current_theme != "hicolor":
                themes_to_update.append(current_theme)
                
            sizes = [16, 22, 24, 32, 48, 64, 96, 128, 256, 512]
            
            for theme_name in themes_to_update:
                base_dir = Path.home() / ".local/share/icons" / theme_name
                
                for size in sizes:
                    target_path = base_dir / f"{size}x{size}" / "mimetypes" / f"{icon_name}.png"
                    if target_path.exists():
                        target_path.unlink()
                
                # Also check scalable just in case
                scalable_path = base_dir / "scalable" / "mimetypes" / f"{icon_name}.svg"
                if scalable_path.exists():
                    scalable_path.unlink()
                    
                self._update_icon_cache(base_dir)
            
            return True
            
        except Exception as e:
            print(f"Failed to revert MIME icon: {e}")
            return False

    def _get_current_theme(self) -> Optional[str]:
        """Get the current GTK icon theme name."""
        try:
            # Import Gio here to avoid circular dependencies if not needed elsewhere
            from gi.repository import Gio
            settings = Gio.Settings.new("org.gnome.desktop.interface")
            return settings.get_string("icon-theme")
        except Exception:
            return None

    def _ensure_index_theme(self, theme_name: str, target_base: Path) -> None:
        """Ensure index.theme exists in the target directory by copying from system."""
        if (target_base / "index.theme").exists():
            return
            
        system_theme = Path("/usr/share/icons") / theme_name / "index.theme"
        if system_theme.exists():
            try:
                target_base.mkdir(parents=True, exist_ok=True)
                shutil.copy2(system_theme, target_base / "index.theme")
            except Exception:
                pass
    
    def _update_icon_cache(self, base_dir: Path = None) -> None:
        """Run gtk-update-icon-cache."""
        target_dir = base_dir if base_dir else Path.home() / ".local/share/icons/hicolor"
        
        if not target_dir.exists():
            return

        try:
            subprocess.run(
                ["gtk-update-icon-cache", "-f", "-t", str(target_dir)],
                check=False,
                start_new_session=True  # Don't wait/block
            )
        except Exception:
            pass
