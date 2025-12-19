"""
Main application window.
"""
import threading
import gi

gi.require_version('Gtk', '4.0')
gi.require_version('Adw', '1')
from gi.repository import Gtk, Adw, GLib, Gio, GdkPixbuf, Gdk

from .models.app_entry import AppEntry
from .models.place_entry import PlaceEntry
from .models.mime_entry import MimeEntry
from .models.icon_result import IconResult
from .services.app_discovery import AppDiscoveryService
from .services.places_discovery import PlacesDiscoveryService
from .services.mime_discovery import MimeDiscoveryService
from .services.favorites import FavoritesService
from .services.cache import CacheService
from .services.api_client import ApiClient
from .services.name_normalizer import NameNormalizer
from .services.icon_manager import IconManager
from .services.settings import get_settings
from .widgets.app_list import AppListWidget
from .widgets.details_panel import DetailsPanel


class MainWindow(Adw.ApplicationWindow):
    """Main application window with two-pane layout."""
    
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        
        # Services
        self._cache = CacheService()
        self._discovery = AppDiscoveryService()
        self._places_discovery = PlacesDiscoveryService()
        self._mime_discovery = MimeDiscoveryService()
        self._favorites = FavoritesService()
        self._api = ApiClient(self._cache)
        self._normalizer = NameNormalizer()
        self._icon_manager = IconManager(self._cache)
        
        # Data
        self._all_apps: list[AppEntry] = []
        self._favorite_apps: list[AppEntry] = []
        self._places: list[PlaceEntry] = []
        self._mimetypes: list[MimeEntry] = []
        self._selected_item: AppEntry | PlaceEntry | MimeEntry | None = None
        self._show_hidden = False
        
        # UI setup
        self._setup_window()
        self._setup_ui()
        
        # Load data asynchronously
        GLib.idle_add(self._load_data_async)
    
    def _setup_window(self) -> None:
        """Configure window properties."""
        self.set_default_size(1100, 700)
        self.set_title("Macish Icons")
    
    def _setup_ui(self) -> None:
        """Build the user interface."""
        # Main layout with toolbar view
        toolbar_view = Adw.ToolbarView()
        self.set_content(toolbar_view)
        
        # Header bar
        header = Adw.HeaderBar()
        header.set_title_widget(Gtk.Label(label="Macish Icons"))
        toolbar_view.add_top_bar(header)
        
        # Menu button
        menu_button = Gtk.MenuButton()
        menu_button.set_icon_name("open-menu-symbolic")
        menu_button.set_menu_model(self._create_menu())
        header.pack_end(menu_button)
        
        # Warning banner for missing API key
        self._api_warning_banner = Adw.Banner(
            title="No API key configured. Icon search will not work. Go to Preferences to add your API key.",
            button_label="Open Preferences",
        )
        self._api_warning_banner.connect("button-clicked", self._on_banner_button_clicked)
        self.update_api_warning_visibility()
        toolbar_view.add_top_bar(self._api_warning_banner)
        
        # Separator between header and content
        separator = Gtk.Separator(orientation=Gtk.Orientation.HORIZONTAL)
        toolbar_view.add_top_bar(separator)
        
        # Main content: horizontal paned
        paned = Gtk.Paned(orientation=Gtk.Orientation.HORIZONTAL)
        paned.set_shrink_start_child(False)
        paned.set_shrink_end_child(False)
        paned.set_resize_start_child(False)
        paned.set_resize_end_child(True)
        toolbar_view.set_content(paned)
        
        # Left sidebar: App list
        self._app_list = AppListWidget()
        self._app_list.connect("app-selected", self._on_item_selected)
        self._app_list.connect("place-selected", self._on_item_selected)
        self._app_list.connect("mime-selected", self._on_item_selected)
        self._app_list.connect("hidden-toggled", self._on_hidden_toggled)
        self._app_list.set_size_request(300, -1)
        paned.set_start_child(self._app_list)
        
        # Right panel: Details
        self._details_panel = DetailsPanel()
        self._details_panel.set_hexpand(True)
        self._details_panel.connect("icon-selected", self._on_icon_selected)
        self._details_panel.connect("revert-requested", self._on_revert_requested)
        self._details_panel.connect("search-requested", self._on_manual_search)
        paned.set_end_child(self._details_panel)
        
        # Initial position
        paned.set_position(300)
    
    def update_api_warning_visibility(self) -> None:
        """Show/hide the API key warning banner."""
        settings = get_settings()
        self._api_warning_banner.set_revealed(not settings.has_api_key())
    
    def _on_banner_button_clicked(self, banner: Adw.Banner) -> None:
        """Handle click on the banner button to open Preferences."""
        app = self.get_application()
        if app:
            app.activate_action("preferences")
    
    def _create_menu(self) -> Gio.Menu:
        """Create the application menu."""
        menu = Gio.Menu()
        menu.append("Preferences", "app.preferences")
        menu.append("About Macish Icons", "app.about")
        menu.append("Quit", "app.quit")
        return menu
    
    def _on_hidden_toggled(self, widget, show_hidden: bool) -> None:
        """Handle hidden apps toggle."""
        self._show_hidden = show_hidden
        self._load_data_async()
    
    def _load_data_async(self) -> None:
        """Load apps and places in background thread."""
        def do_load():
            # Load apps
            apps = self._discovery.discover_all(include_hidden=self._show_hidden)
            favorites = self._favorites.mark_favorites(apps)
            
            # Load places
            places = self._places_discovery.get_places()
            
            # Load mime types
            mimetypes = self._mime_discovery.get_mime_types()
            
            GLib.idle_add(self._on_data_loaded, apps, favorites, places, mimetypes)
        
        thread = threading.Thread(target=do_load, daemon=True)
        thread.start()
    
    def _on_data_loaded(self, apps: list[AppEntry], favorites: list[AppEntry], places: list[PlaceEntry], mimetypes: list[MimeEntry]) -> None:
        """Handle data loaded from background."""
        self._all_apps = apps
        self._favorite_apps = favorites
        self._places = places
        self._mimetypes = mimetypes
        
        self._app_list.set_apps(apps, favorites)
        self._app_list.set_places(places)
        self._app_list.set_mimetypes(mimetypes)
        return False
    
    def _on_item_selected(self, widget, item: AppEntry | PlaceEntry | MimeEntry) -> None:
        """Handle item (app, place, or mime) selection."""
        self._selected_item = item
        self._details_panel.set_item(item)
        
        # Search for icons
        self._search_icons_for_item(item)
    
    def _search_icons_for_item(self, item: AppEntry | PlaceEntry | MimeEntry) -> None:
        """Search for icons matching the selected item."""
        query = item.name
        
        if isinstance(item, AppEntry):
            queries = self._normalizer.normalize(item.name, item.desktop_id)
            query = queries[0] if queries else item.name
        
        self._details_panel.set_loading(True)
        
        def on_results(results: list[IconResult], error: str | None):
            GLib.idle_add(self._on_icon_results, results, error)
        
        # Context ID derivation
        if isinstance(item, AppEntry):
            context_id = item.desktop_id
        elif isinstance(item, PlaceEntry):
            context_id = item.uri
        else: # MimeEntry
            context_id = item.mime_type
            
        self._api.search_async(query, context_id, on_results)
    
    def _on_icon_results(self, results: list[IconResult], error: str | None) -> None:
        """Handle icon search results."""
        self._details_panel.set_loading(False)
        
        if error:
            self._details_panel.set_error(error)
        else:
            self._details_panel.set_icons(results)
        
        return False
    
    def _on_icon_selected(self, widget, icon_result: IconResult) -> None:
        """Handle icon selection from results."""
        if not self._selected_item:
            return
        
        # Show confirmation dialog
        self._show_replace_dialog(self._selected_item, icon_result)
    
    def _show_replace_dialog(self, item: AppEntry | PlaceEntry | MimeEntry, icon_result: IconResult) -> None:
        """Show confirmation dialog for icon replacement."""
        dialog = Adw.MessageDialog(
            transient_for=self,
            heading=f"Replace icon for {item.display_name}?",
            body="This will customize the icon for this item. You can revert this change at any time.",
        )
        dialog.add_response("cancel", "Cancel")
        dialog.add_response("replace", "Replace")
        dialog.set_response_appearance("replace", Adw.ResponseAppearance.SUGGESTED)
        dialog.set_default_response("replace")
        dialog.set_close_response("cancel")
        
        dialog.connect("response", self._on_replace_response, item, icon_result)
        dialog.present()
    
    def _on_replace_response(
        self, 
        dialog: Adw.MessageDialog, 
        response: str,
        item: AppEntry | PlaceEntry | MimeEntry,
        icon_result: IconResult
    ) -> None:
        """Handle replace dialog response."""
        if response != "replace":
            return
        
        # Show progress
        self._details_panel.set_applying(True)
        
        def do_replace():
            try:
                # Use name or desktop_id/mime for download name
                if isinstance(item, AppEntry):
                    download_dest_id = item.desktop_id
                elif isinstance(item, MimeEntry):
                    download_dest_id = item.icon # use icon name (e.g. text-x-python)
                else:
                    download_dest_id = item.name
                
                # Download and normalize
                icon_path = self._icon_manager.download_and_normalize(icon_result, download_dest_id)
                
                if icon_path:
                    # Apply
                    success = False
                    if isinstance(item, AppEntry):
                        success = self._icon_manager.apply_icon(item, icon_path)
                    elif isinstance(item, PlaceEntry):
                        if item.path:
                            success = self._icon_manager.apply_icon_to_path(item.path, icon_path)
                        else:
                            success = self._icon_manager.apply_icon_to_uri(item.uri, icon_path)
                    elif isinstance(item, MimeEntry):
                        success = self._icon_manager.apply_mime_icon(item, icon_path)
                            
                    GLib.idle_add(self._on_replace_complete, success, item, icon_path, None)
                else:
                    GLib.idle_add(self._on_replace_complete, False, item, None, "Failed to download icon")
            except Exception as e:
                import traceback
                error_msg = f"{str(e)}"
                print(f"Replace error: {error_msg}")
                GLib.idle_add(self._on_replace_complete, False, item, None, str(e))
        
        thread = threading.Thread(target=do_replace, daemon=True)
        thread.start()
    
    def _on_replace_complete(self, success: bool, item, icon_path, error_msg: str = None) -> None:
        """Handle replacement completion."""
        self._details_panel.set_applying(False)
        
        if success:
            # Update item state
            item.is_modified = True
            if isinstance(item, AppEntry):
                item.icon_path = icon_path
            elif isinstance(item, PlaceEntry) or isinstance(item, MimeEntry):
                item.custom_icon_path = icon_path
            
            # Refresh display
            self._details_panel.set_item(item)
            
            # Show success toast
            name = item.display_name
            toast = Adw.Toast(title=f"Icon replaced for {name}")
            toast.set_timeout(3)
            
            # Get toast overlay (we need to add one)
            if hasattr(self, '_toast_overlay'):
                self._toast_overlay.add_toast(toast)
            
            # Show refresh hint dialog
            self._show_refresh_hint()
        else:
            # Show error with details
            body = error_msg if error_msg else "An error occurred while replacing the icon. Please try again."
            error_dialog = Adw.MessageDialog(
                transient_for=self,
                heading="Failed to replace icon",
                body=body,
            )
            error_dialog.add_response("ok", "OK")
            error_dialog.present()
        
        return False
    
    def _show_refresh_hint(self) -> None:
        """Show hint about refreshing GNOME shell."""
        dialog = Adw.MessageDialog(
            transient_for=self,
            heading="Icon Applied!",
            body="The icon has been applied. You may need to log out and back in, or restart GNOME Shell to see the change everywhere.",
        )
        dialog.add_response("ok", "OK")
        dialog.present()
    
    def _on_revert_requested(self, widget) -> None:
        """Handle revert request."""
        if not self._selected_item:
            return
        
        item = self._selected_item
        
        dialog = Adw.MessageDialog(
            transient_for=self,
            heading=f"Revert icon for {item.display_name}?",
            body="This will restore the original icon.",
        )
        dialog.add_response("cancel", "Cancel")
        dialog.add_response("revert", "Revert")
        dialog.set_response_appearance("revert", Adw.ResponseAppearance.DESTRUCTIVE)
        dialog.set_default_response("revert")
        dialog.set_close_response("cancel")
        
        dialog.connect("response", self._on_revert_response, item)
        dialog.present()

    def _on_revert_response(self, dialog: Adw.MessageDialog, response: str, item) -> None:
        """Handle revert dialog response."""
        if response != "revert":
            return
        
        def do_revert():
            success = False
            if isinstance(item, AppEntry):
                success = self._icon_manager.revert_icon(item)
            elif isinstance(item, PlaceEntry):
                if item.path:
                    success = self._icon_manager.revert_path_icon(item.path)
                else:
                    success = self._icon_manager.revert_uri_icon(item.uri)
            elif isinstance(item, MimeEntry):
                success = self._icon_manager.revert_mime_icon(item)
            
            GLib.idle_add(self._on_revert_complete, success, item)
        
        thread = threading.Thread(target=do_revert, daemon=True)
        thread.start()
    
    def _on_revert_complete(self, success: bool, item) -> None:
        """Handle revert completion."""
        if success:
            item.is_modified = False
            if isinstance(item, PlaceEntry) or isinstance(item, MimeEntry):
                item.custom_icon_path = None
                
            self._details_panel.set_item(item)
            
            # Reload data to ensure everything is fresh
            self._load_data_async()
        else:
            error_dialog = Adw.MessageDialog(
                transient_for=self,
                heading="Failed to revert icon",
                body="An error occurred while reverting the icon.",
            )
            error_dialog.add_response("ok", "OK")
            error_dialog.present()
        
        return False
    
    def _on_manual_search(self, widget, query: str) -> None:
        """Handle manual search from details panel."""
        if not self._selected_item:
            return
        
        self._details_panel.set_loading(True)
        
        def on_results(results: list[IconResult], error: str | None):
            GLib.idle_add(self._on_icon_results, results, error)
        
        # Force bypass cache for manual search with use_cache=False
        # Use desktop_id, uri, or mime_type as context
        if isinstance(self._selected_item, AppEntry):
            context_id = self._selected_item.desktop_id
        elif isinstance(self._selected_item, PlaceEntry):
            context_id = self._selected_item.uri
        else:
            context_id = self._selected_item.mime_type
            
        self._api.search_async(query, context_id, on_results)
