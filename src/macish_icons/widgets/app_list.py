"""
App list widget with tabs for Favorites and All Apps.
"""
import gi

gi.require_version('Gtk', '4.0')
gi.require_version('Adw', '1')
from gi.repository import Gtk, Adw, GLib, GObject, GdkPixbuf, Gio

from ..models.app_entry import AppEntry
from ..models.place_entry import PlaceEntry
from ..models.mime_entry import MimeEntry


class AppRow(Gtk.Box):
    """A row representing a single application in the list."""
    
    def __init__(self, app: AppEntry):
        super().__init__(
            orientation=Gtk.Orientation.HORIZONTAL,
            spacing=12,
            margin_top=8,
            margin_bottom=8,
            margin_start=12,
            margin_end=12,
        )
        
        self.app = app
        
        # Icon
        self._icon = Gtk.Image()
        self._icon.set_pixel_size(32)
        self._load_icon()
        self.append(self._icon)
        
        # Name and info
        vbox = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        vbox.set_valign(Gtk.Align.CENTER)
        vbox.set_hexpand(True)
        
        name_label = Gtk.Label(label=app.display_name)
        name_label.set_halign(Gtk.Align.START)
        name_label.set_ellipsize(3)  # PANGO_ELLIPSIZE_END
        name_label.add_css_class("heading")
        vbox.append(name_label)
        
        # Show source badge for flatpak/snap
        if app.source in ("flatpak", "snap"):
            source_label = Gtk.Label(label=app.source.capitalize())
            source_label.set_halign(Gtk.Align.START)
            source_label.add_css_class("dim-label")
            source_label.add_css_class("caption")
            vbox.append(source_label)
        
        self.append(vbox)
        
        # Modified indicator
        if app.is_modified:
            modified_icon = Gtk.Image.new_from_icon_name("emblem-ok-symbolic")
            modified_icon.set_pixel_size(16)
            modified_icon.set_tooltip_text("Icon customized")
            modified_icon.add_css_class("success")
            self.append(modified_icon)
    
    def _load_icon(self) -> None:
        """Load the app icon."""
        if self.app.icon_path and self.app.icon_path.exists():
            try:
                pixbuf = GdkPixbuf.Pixbuf.new_from_file_at_scale(
                    str(self.app.icon_path), 32, 32, True
                )
                self._icon.set_from_pixbuf(pixbuf)
                return
            except Exception:
                pass
        
        # Try icon name
        if self.app.icon:
            self._icon.set_from_icon_name(self.app.icon)
        else:
            self._icon.set_from_icon_name("application-x-executable")


class PlaceRow(Gtk.Box):
    """A row representing a place (folder/drive) in the list."""
    
    def __init__(self, place: PlaceEntry):
        super().__init__(
            orientation=Gtk.Orientation.HORIZONTAL,
            spacing=12,
            margin_top=8,
            margin_bottom=8,
            margin_start=12,
            margin_end=12,
        )
        
        self.place = place
        
        # Icon
        self._icon = Gtk.Image()
        self._icon.set_pixel_size(32)
        self._load_icon()
        self.append(self._icon)
        
        # Name and info
        vbox = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        vbox.set_valign(Gtk.Align.CENTER)
        vbox.set_hexpand(True)
        
        name_label = Gtk.Label(label=place.display_name)
        name_label.set_halign(Gtk.Align.START)
        name_label.set_ellipsize(3)
        name_label.add_css_class("heading")
        vbox.append(name_label)
        
        # Show path/uri
        desc_label = Gtk.Label(label=str(place.path) if place.path else place.uri)
        desc_label.set_halign(Gtk.Align.START)
        desc_label.set_ellipsize(3)
        desc_label.add_css_class("dim-label")
        desc_label.add_css_class("caption")
        vbox.append(desc_label)
        
        self.append(vbox)
        
        # Modified indicator
        if place.is_modified:
            modified_icon = Gtk.Image.new_from_icon_name("emblem-ok-symbolic")
            modified_icon.set_pixel_size(16)
            modified_icon.set_tooltip_text("Icon customized")
            modified_icon.add_css_class("success")
            self.append(modified_icon)
    
    def _load_icon(self) -> None:
        """Load the place icon."""
        # Try custom icon path first
        if self.place.custom_icon_path:
            try:
                pixbuf = GdkPixbuf.Pixbuf.new_from_file_at_scale(
                    str(self.place.custom_icon_path), 32, 32, True
                )
                self._icon.set_from_pixbuf(pixbuf)
                return
            except Exception:
                pass
        
        # Fallback to system theme icon
        self._icon.set_from_icon_name(self.place.icon)


class MimeRow(Gtk.Box):
    """A row representing a file type (MIME) in the list."""
    
    def __init__(self, mime: MimeEntry):
        super().__init__(
            orientation=Gtk.Orientation.HORIZONTAL,
            spacing=12,
            margin_top=8,
            margin_bottom=8,
            margin_start=12,
            margin_end=12,
        )
        
        self.mime = mime
        
        # Icon
        self._icon = Gtk.Image()
        self._icon.set_pixel_size(32)
        self._load_icon()
        self.append(self._icon)
        
        # Name and info
        vbox = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        vbox.set_valign(Gtk.Align.CENTER)
        vbox.set_hexpand(True)
        
        name_label = Gtk.Label(label=mime.display_name)
        name_label.set_halign(Gtk.Align.START)
        name_label.set_ellipsize(3)
        name_label.add_css_class("heading")
        vbox.append(name_label)
        
        # Show mime type
        desc_label = Gtk.Label(label=mime.mime_type)
        desc_label.set_halign(Gtk.Align.START)
        desc_label.set_ellipsize(3)
        desc_label.add_css_class("dim-label")
        desc_label.add_css_class("caption")
        vbox.append(desc_label)
        
        self.append(vbox)
        
        # Modified indicator
        if mime.is_modified:
            modified_icon = Gtk.Image.new_from_icon_name("emblem-ok-symbolic")
            modified_icon.set_pixel_size(16)
            modified_icon.set_tooltip_text("Icon customized")
            modified_icon.add_css_class("success")
            self.append(modified_icon)
    
    def _load_icon(self) -> None:
        """Load the mime icon."""
        # Try custom icon path first
        if self.mime.custom_icon_path:
            try:
                pixbuf = GdkPixbuf.Pixbuf.new_from_file_at_scale(
                    str(self.mime.custom_icon_path), 32, 32, True
                )
                self._icon.set_from_pixbuf(pixbuf)
                return
            except Exception:
                pass
        
        # Fallback to system theme icon
        self._icon.set_from_icon_name(self.mime.icon)


class AppListWidget(Gtk.Box):
    """Widget showing list of apps and places."""
    
    __gsignals__ = {
        'app-selected': (GObject.SignalFlags.RUN_FIRST, None, (object,)),
        'place-selected': (GObject.SignalFlags.RUN_FIRST, None, (object,)),
        'mime-selected': (GObject.SignalFlags.RUN_FIRST, None, (object,)),
        'hidden-toggled': (GObject.SignalFlags.RUN_FIRST, None, (bool,)),
        'filter-changed': (GObject.SignalFlags.RUN_FIRST, None, (str,)),
    }
    
    def __init__(self):
        super().__init__(orientation=Gtk.Orientation.VERTICAL)
        
        self._all_apps: list[AppEntry] = []
        self._favorites: list[AppEntry] = []
        self._places: list[PlaceEntry] = []
        self._mimetypes: list[MimeEntry] = []
        self._filter_text = ""
        
        self._setup_ui()
    
    def _setup_ui(self) -> None:
        """Build the widget UI."""
        # Add some styling
        self.add_css_class("background")
        
        # View stack for tabs
        self._stack = Adw.ViewStack()
        self._stack.set_vexpand(True)
        
        # Favorites list - no boxed-list class to avoid rounded corners
        self._favorites_scroll = Gtk.ScrolledWindow()
        self._favorites_list = Gtk.ListBox()
        self._favorites_list.set_selection_mode(Gtk.SelectionMode.SINGLE)
        self._favorites_list.connect("row-selected", self._on_row_selected)
        self._favorites_scroll.set_child(self._favorites_list)
        self._stack.add_titled(self._favorites_scroll, "favorites", "Favorites")
        
        # All apps list
        self._all_scroll = Gtk.ScrolledWindow()
        self._all_list = Gtk.ListBox()
        self._all_list.set_selection_mode(Gtk.SelectionMode.SINGLE)
        self._all_list.connect("row-selected", self._on_row_selected)
        self._all_scroll.set_child(self._all_list)
        self._stack.add_titled(self._all_scroll, "all", "All Apps")
        
        # Places list
        self._places_scroll = Gtk.ScrolledWindow()
        self._places_list = Gtk.ListBox()
        self._places_list.set_selection_mode(Gtk.SelectionMode.SINGLE)
        self._places_list.connect("row-selected", self._on_row_selected)
        self._places_scroll.set_child(self._places_list)
        self._stack.add_titled(self._places_scroll, "places", "Places")
        
        # File Types list
        self._mimes_scroll = Gtk.ScrolledWindow()
        self._mimes_list = Gtk.ListBox()
        self._mimes_list.set_selection_mode(Gtk.SelectionMode.SINGLE)
        self._mimes_list.connect("row-selected", self._on_row_selected)
        self._mimes_scroll.set_child(self._mimes_list)
        self._stack.add_titled(self._mimes_scroll, "mimes", "File Types")
        
        # View Dropdown
        dropdown_model = Gtk.StringList.new([
            "Favorites",
            "All Apps",
            "Places",
            "File Types"
        ])
        
        self._view_dropdown = Gtk.DropDown(model=dropdown_model)
        self._view_dropdown.set_margin_top(12)
        self._view_dropdown.set_margin_bottom(6)
        self._view_dropdown.set_margin_start(12)
        self._view_dropdown.set_margin_end(12)
        self._view_dropdown.connect("notify::selected", self._on_view_changed)
        
        # Search entry - placed after dropdown
        self._search_entry = Gtk.SearchEntry()
        self._search_entry.set_placeholder_text("Filter items...")
        self._search_entry.set_margin_top(6)
        self._search_entry.set_margin_bottom(12)
        self._search_entry.set_margin_start(12)
        self._search_entry.set_margin_end(12)
        self._search_entry.connect("search-changed", self._on_search_changed)
        
        self.append(self._view_dropdown)
        self.append(self._search_entry)
        self.append(Gtk.Separator())
        self.append(self._stack)
        
        # Hidden apps toggle
        hidden_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
        hidden_box.set_margin_top(12)
        hidden_box.set_margin_bottom(12)
        hidden_box.set_margin_start(12)
        hidden_box.set_margin_end(12)
        
        self._hidden_check = Gtk.CheckButton(label="Show Hidden Apps")
        self._hidden_check.set_tooltip_text("Show background apps and runtimes (e.g. Python)")
        self._hidden_check.connect("toggled", self._on_hidden_toggled)
        hidden_box.append(self._hidden_check)
        
        self.append(Gtk.Separator())
        self.append(hidden_box)
    
    def _on_search_changed(self, entry: Gtk.SearchEntry) -> None:
        """Handle search entry text change."""
        text = entry.get_text().lower().strip()
        self._filter_text = text
        self._refresh_lists()
        self.emit('filter-changed', text)
        
    def _on_view_changed(self, dropdown: Gtk.DropDown, pspec) -> None:
        """Handle view dropdown selection."""
        selected = dropdown.get_selected()
        if selected == 0:
            self._stack.set_visible_child_name("favorites")
        elif selected == 1:
            self._stack.set_visible_child_name("all")
        elif selected == 2:
            self._stack.set_visible_child_name("places")
        elif selected == 3:
            self._stack.set_visible_child_name("mimes")
            
    def _on_hidden_toggled(self, button: Gtk.CheckButton) -> None:
        """Handle hidden toggle."""
        self.emit('hidden-toggled', button.get_active())
    
    def set_apps(self, all_apps: list[AppEntry], favorites: list[AppEntry]) -> None:
        """Set the apps to display."""
        self._all_apps = all_apps
        self._favorites = favorites
        self._refresh_lists()
        
    def set_places(self, places: list[PlaceEntry]) -> None:
        """Set the places to display."""
        self._places = places
        self._refresh_lists()

    def set_mimetypes(self, mimetypes: list[MimeEntry]) -> None:
        """Set the mime types to display."""
        self._mimetypes = mimetypes
        self._refresh_lists()
    
    def set_filter(self, text: str) -> None:
        """Set filter text."""
        self._filter_text = text.lower()
        self._refresh_lists()
    
    def _refresh_lists(self) -> None:
        """Refresh all lists based on current data and filter."""
        # Clear existing
        self._clear_list(self._favorites_list)
        self._clear_list(self._all_list)
        self._clear_list(self._places_list)
        self._clear_list(self._mimes_list)
        
        # Filter function
        def matches(item) -> bool:
            if not self._filter_text:
                return True
            text = self._filter_text
            return text in item.display_name.lower()
        
        # Add favorites
        for app in self._favorites:
            if matches(app):
                row = Gtk.ListBoxRow()
                row.set_child(AppRow(app))
                row._item = app
                self._favorites_list.append(row)
        
        # Add all apps
        for app in self._all_apps:
            if matches(app):
                row = Gtk.ListBoxRow()
                row.set_child(AppRow(app))
                row._item = app
                self._all_list.append(row)
                
        # Add places
        for place in self._places:
            if matches(place):
                row = Gtk.ListBoxRow()
                row.set_child(PlaceRow(place))
                row._item = place
                self._places_list.append(row)

        # Add mime types
        for mime in self._mimetypes:
            if matches(mime):
                row = Gtk.ListBoxRow()
                row.set_child(MimeRow(mime))
                row._item = mime
                self._mimes_list.append(row)
    
    def _clear_list(self, listbox: Gtk.ListBox) -> None:
        """Remove all rows from a listbox."""
        while True:
            row = listbox.get_row_at_index(0)
            if row is None:
                break
            listbox.remove(row)
    
    def _on_row_selected(self, listbox: Gtk.ListBox, row: Gtk.ListBoxRow) -> None:
        """Handle row selection."""
        if row is None:
            return
        
        if hasattr(row, '_item'):
            if isinstance(row._item, PlaceEntry):
                self.emit('place-selected', row._item)
            elif isinstance(row._item, MimeEntry):
                self.emit('mime-selected', row._item)
            else:
                self.emit('app-selected', row._item)


# Register signal
GObject.type_register(AppListWidget)

# Register signal
GObject.type_register(AppListWidget)
