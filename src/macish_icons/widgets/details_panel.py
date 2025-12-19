"""
Details panel showing app info and icon suggestions.
"""
import gi

gi.require_version('Gtk', '4.0')
gi.require_version('Adw', '1')
from gi.repository import Gtk, Adw, GLib, GObject, GdkPixbuf

from ..models.app_entry import AppEntry
from ..models.place_entry import PlaceEntry
from ..models.icon_result import IconResult
from .icon_grid import IconGrid


class DetailsPanel(Gtk.Box):
    """Right panel showing item details and icon suggestions."""
    
    __gsignals__ = {
        'icon-selected': (GObject.SignalFlags.RUN_FIRST, None, (object,)),
        'revert-requested': (GObject.SignalFlags.RUN_FIRST, None, ()),
        'search-requested': (GObject.SignalFlags.RUN_FIRST, None, (str,)),
    }
    
    def __init__(self):
        super().__init__(
            orientation=Gtk.Orientation.VERTICAL,
            spacing=0,
        )
        
        self._current_item = None
        self._icons: list[IconResult] = []
        
        self._setup_ui()
    
    def _setup_ui(self) -> None:
        """Build the panel UI."""
        self.add_css_class("background")
        
        # Main scrollable area
        scroll = Gtk.ScrolledWindow()
        scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        scroll.set_vexpand(True)
        
        # Content box
        content = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=16)
        content.set_margin_top(24)
        content.set_margin_bottom(24)
        content.set_margin_start(24)
        content.set_margin_end(24)
        
        # Empty state
        self._empty_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        self._empty_box.set_valign(Gtk.Align.CENTER)
        self._empty_box.set_vexpand(True)
        
        empty_icon = Gtk.Image.new_from_icon_name("preferences-desktop-appearance-symbolic")
        empty_icon.set_pixel_size(64)
        empty_icon.add_css_class("dim-label")
        self._empty_box.append(empty_icon)
        
        empty_label = Gtk.Label(label="Select an item to see icons")
        empty_label.add_css_class("dim-label")
        empty_label.add_css_class("title-2")
        self._empty_box.append(empty_label)
        
        content.append(self._empty_box)
        
        # App info section (initially hidden)
        self._info_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=16)
        self._info_box.set_visible(False)
        
        # Header: icon + name
        header = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=16)
        header.set_halign(Gtk.Align.CENTER)
        
        self._app_icon = Gtk.Image()
        self._app_icon.set_pixel_size(128)
        header.append(self._app_icon)
        
        header_info = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        header_info.set_valign(Gtk.Align.CENTER)
        
        self._app_name = Gtk.Label()
        self._app_name.set_halign(Gtk.Align.START)
        self._app_name.add_css_class("title-1")
        header_info.append(self._app_name)
        
        self._app_id = Gtk.Label()
        self._app_id.set_halign(Gtk.Align.START)
        self._app_id.add_css_class("dim-label")
        self._app_id.set_selectable(True)
        header_info.append(self._app_id)
        
        self._modified_badge = Gtk.Label(label="✓ Customized")
        self._modified_badge.set_halign(Gtk.Align.START)
        self._modified_badge.add_css_class("success")
        self._modified_badge.set_visible(False)
        header_info.append(self._modified_badge)
        
        header.append(header_info)
        self._info_box.append(header)
        
        # Action buttons
        actions = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        actions.set_halign(Gtk.Align.CENTER)
        
        self._revert_button = Gtk.Button(label="Revert to Original")
        self._revert_button.add_css_class("destructive-action")
        self._revert_button.set_visible(False)
        self._revert_button.connect("clicked", lambda _: self.emit('revert-requested'))
        actions.append(self._revert_button)
        
        self._info_box.append(actions)
        
        # Separator
        self._info_box.append(Gtk.Separator())
        
        # Suggested icons section
        icons_header = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        icons_header.set_margin_top(8)
        
        icons_label = Gtk.Label(label="Suggested Icons")
        icons_label.set_halign(Gtk.Align.START)
        icons_label.set_hexpand(True)
        icons_label.add_css_class("title-3")
        icons_header.append(icons_label)
        
        self._info_box.append(icons_header)
        
        # Manual search entry
        search_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        self._manual_search = Gtk.Entry()
        self._manual_search.set_placeholder_text("Search macOSIcons.com...")
        self._manual_search.set_hexpand(True)
        self._manual_search.connect("activate", self._on_manual_search)
        search_box.append(self._manual_search)
        
        search_button = Gtk.Button.new_from_icon_name("system-search-symbolic")
        search_button.connect("clicked", self._on_manual_search)
        search_box.append(search_button)
        
        self._info_box.append(search_box)
        
        # Loading spinner
        self._spinner_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        self._spinner_box.set_valign(Gtk.Align.CENTER)
        self._spinner_box.set_vexpand(True)
        self._spinner_box.set_visible(False)
        
        spinner = Gtk.Spinner()
        spinner.set_size_request(32, 32)
        spinner.set_spinning(True)
        self._spinner_box.append(spinner)
        
        loading_label = Gtk.Label(label="Searching for icons...")
        loading_label.add_css_class("dim-label")
        self._spinner_box.append(loading_label)
        
        self._info_box.append(self._spinner_box)
        
        # Icon grid
        self._icon_grid = IconGrid()
        self._icon_grid.connect("icon-clicked", self._on_icon_clicked)
        self._info_box.append(self._icon_grid)
        
        # No results message
        self._no_results = Gtk.Label(label="No icons found. Try a different search term.")
        self._no_results.add_css_class("dim-label")
        self._no_results.set_visible(False)
        self._info_box.append(self._no_results)
        
        # Error message
        self._error_label = Gtk.Label()
        self._error_label.add_css_class("error")
        self._error_label.set_visible(False)
        self._error_label.set_wrap(True)
        self._info_box.append(self._error_label)
        
        # Applying overlay
        self._applying_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        self._applying_box.set_valign(Gtk.Align.CENTER)
        self._applying_box.set_vexpand(True)
        self._applying_box.set_visible(False)
        
        applying_spinner = Gtk.Spinner()
        applying_spinner.set_size_request(32, 32)
        applying_spinner.set_spinning(True)
        self._applying_box.append(applying_spinner)
        
        applying_label = Gtk.Label(label="Applying icon...")
        self._applying_box.append(applying_label)
        
        self._info_box.append(self._applying_box)
        
        content.append(self._info_box)
        
        scroll.set_child(content)
        self.append(scroll)
    
    def set_item(self, item) -> None:
        """Set the current item (app or place) to display."""
        self._current_item = item
        
        self._empty_box.set_visible(False)
        self._info_box.set_visible(True)
        
        # Update header
        self._app_name.set_label(item.display_name)
        
        if isinstance(item, AppEntry):
            self._app_id.set_label(item.desktop_id)
        elif isinstance(item, PlaceEntry):
            # Show path or URI for places
            path_str = str(item.path) if item.path else item.uri
            self._app_id.set_label(path_str)
        elif isinstance(item, MimeEntry):
            self._app_id.set_label(item.mime_type)
        
        # Load icon
        self._load_item_icon(item)
        
        # Update modified state
        self._modified_badge.set_visible(item.is_modified)
        self._revert_button.set_visible(item.is_modified)
        
        # Clear icons while loading new ones
        self._icon_grid.clear()
        self._no_results.set_visible(False)
        self._error_label.set_visible(False)
    
    def _load_item_icon(self, item) -> None:
        """Load the item's current icon."""
        # Check specific icon path first
        icon_path = None
        if isinstance(item, AppEntry):
            icon_path = item.icon_path
        elif isinstance(item, PlaceEntry):
            icon_path = item.custom_icon_path
        elif isinstance(item, MimeEntry):
            icon_path = item.custom_icon_path
            
        if icon_path and icon_path.exists():
            try:
                pixbuf = GdkPixbuf.Pixbuf.new_from_file_at_scale(
                    str(icon_path), 128, 128, True
                )
                self._app_icon.set_from_pixbuf(pixbuf)
                return
            except Exception:
                pass
        
        # Try icon name
        if item.icon:
            self._app_icon.set_from_icon_name(item.icon)
            self._app_icon.set_pixel_size(128)
        else:
            fallback = "application-x-executable"
            if isinstance(item, PlaceEntry):
                fallback = "folder"
            elif isinstance(item, MimeEntry):
                fallback = "text-x-generic"
            self._app_icon.set_from_icon_name(fallback)
            self._app_icon.set_pixel_size(128)
    
    def set_icons(self, icons: list[IconResult]) -> None:
        """Set the suggested icons to display."""
        self._icons = icons
        self._icon_grid.set_icons(icons)
        self._no_results.set_visible(len(icons) == 0)
    
    def set_loading(self, loading: bool) -> None:
        """Show/hide loading state."""
        self._spinner_box.set_visible(loading)
        self._icon_grid.set_visible(not loading)
        self._no_results.set_visible(False)
        self._error_label.set_visible(False)
    
    def set_applying(self, applying: bool) -> None:
        """Show/hide applying state."""
        self._applying_box.set_visible(applying)
        self._icon_grid.set_visible(not applying)
    
    def set_error(self, message: str) -> None:
        """Show error message."""
        self._error_label.set_label(f"Error: {message}")
        self._error_label.set_visible(True)
    
    def _on_icon_clicked(self, widget, icon_result: IconResult) -> None:
        """Handle icon click from grid."""
        self.emit('icon-selected', icon_result)
    
    def _on_manual_search(self, *args) -> None:
        """Handle manual search."""
        query = self._manual_search.get_text().strip()
        if query:
            self.emit('search-requested', query)


# Register signals
GObject.type_register(DetailsPanel)
