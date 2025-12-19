"""
Icon grid widget for displaying search results.
"""
import threading
import hashlib
from pathlib import Path
import gi

gi.require_version('Gtk', '4.0')
gi.require_version('Adw', '1')
from gi.repository import Gtk, Adw, GLib, GObject, GdkPixbuf

import requests
from io import BytesIO

from ..models.icon_result import IconResult

# Preview cache directory
PREVIEW_CACHE_DIR = Path.home() / ".local" / "share" / "macish-icons" / "previews"
PREVIEW_CACHE_DIR.mkdir(parents=True, exist_ok=True)


class IconButton(Gtk.Button):
    """A button displaying an icon preview."""
    
    def __init__(self, icon_result: IconResult):
        super().__init__()
        
        self.icon_result = icon_result
        
        # Remove default button styling for cleaner look
        self.add_css_class("flat")
        
        # Container for icon + label
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        box.set_halign(Gtk.Align.CENTER)
        
        # Icon image
        self._image = Gtk.Image()
        self._image.set_pixel_size(64)
        self._image.set_from_icon_name("image-loading-symbolic")  # Placeholder
        box.append(self._image)
        
        # App name
        label = Gtk.Label(label=icon_result.app_name)
        label.set_ellipsize(3)  # PANGO_ELLIPSIZE_END
        label.set_max_width_chars(12)
        label.add_css_class("caption")
        box.append(label)
        
        # Downloads badge
        if icon_result.downloads > 0:
            downloads = Gtk.Label(label=f"↓ {icon_result.downloads}")
            downloads.add_css_class("dim-label")
            downloads.add_css_class("caption")
            box.append(downloads)
        
        self.set_child(box)
        
        # Load icon in background
        self._load_icon_async()
    
    def _load_icon_async(self) -> None:
        """Load the icon preview asynchronously with caching."""
        def do_load():
            try:
                # Generate cache filename from URL hash
                url_hash = hashlib.md5(self.icon_result.preview_url.encode()).hexdigest()[:16]
                cache_path = PREVIEW_CACHE_DIR / f"{url_hash}.png"
                
                # Check if cached
                if cache_path.exists():
                    try:
                        pixbuf = GdkPixbuf.Pixbuf.new_from_file(str(cache_path))
                        if pixbuf:
                            scaled = pixbuf.scale_simple(64, 64, GdkPixbuf.InterpType.BILINEAR)
                            GLib.idle_add(self._set_pixbuf, scaled)
                            return
                    except Exception:
                        # Cache file corrupted, re-download
                        pass
                
                # Download
                response = requests.get(
                    self.icon_result.preview_url, 
                    timeout=10,
                    headers={
                        "User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
                        "Referer": "https://macosicons.com/",
                    }
                )
                response.raise_for_status()
                
                # Save to cache
                cache_path.write_bytes(response.content)
                
                # Load into pixbuf
                loader = GdkPixbuf.PixbufLoader()
                loader.write(response.content)
                loader.close()
                pixbuf = loader.get_pixbuf()
                
                if pixbuf:
                    # Scale to 64x64
                    scaled = pixbuf.scale_simple(64, 64, GdkPixbuf.InterpType.BILINEAR)
                    GLib.idle_add(self._set_pixbuf, scaled)
            except Exception as e:
                print(f"Failed to load icon preview: {e}")
        
        thread = threading.Thread(target=do_load, daemon=True)
        thread.start()
    
    def _set_pixbuf(self, pixbuf: GdkPixbuf.Pixbuf) -> bool:
        """Set the loaded pixbuf (called from main thread)."""
        self._image.set_from_pixbuf(pixbuf)
        return False


class IconGrid(Gtk.FlowBox):
    """Grid of icon previews."""
    
    __gsignals__ = {
        'icon-clicked': (GObject.SignalFlags.RUN_FIRST, None, (object,)),
    }
    
    def __init__(self):
        super().__init__()
        
        self._icons: list[IconResult] = []
        
        # Configure flow box
        self.set_selection_mode(Gtk.SelectionMode.NONE)
        self.set_homogeneous(True)
        self.set_max_children_per_line(4)
        self.set_min_children_per_line(2)
        self.set_column_spacing(12)
        self.set_row_spacing(12)
        self.set_valign(Gtk.Align.START)
    
    def set_icons(self, icons: list[IconResult]) -> None:
        """Set the icons to display."""
        self._icons = icons
        self.clear()
        
        for icon in icons:
            button = IconButton(icon)
            button.connect("clicked", self._on_button_clicked, icon)
            self.append(button)
    
    def clear(self) -> None:
        """Remove all icons."""
        while True:
            child = self.get_child_at_index(0)
            if child is None:
                break
            self.remove(child)
    
    def _on_button_clicked(self, button: Gtk.Button, icon_result: IconResult) -> None:
        """Handle icon button click."""
        self.emit('icon-clicked', icon_result)


# Register signals
GObject.type_register(IconGrid)
