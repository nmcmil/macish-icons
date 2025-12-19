"""
Main application class.
"""
import sys
import os
import gi

gi.require_version('Gtk', '4.0')
gi.require_version('Adw', '1')
from gi.repository import Gtk, Adw, Gio, GLib, Gdk

from .window import MainWindow
from .services.settings import get_settings


class MacishIconsApp(Adw.Application):
    """Main GTK4/Libadwaita application."""
    
    def __init__(self):
        super().__init__(
            application_id="com.macish.icons",
            flags=Gio.ApplicationFlags.FLAGS_NONE
        )
        self._window = None
        self._icons_registered = False
        
        # Set up actions
        self._setup_actions()
    
    def _register_icon_theme(self) -> None:
        """Register the app's icon directory with the icon theme."""
        if self._icons_registered:
            return
            
        # Get path to data/icons relative to this file
        app_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        icons_dir = os.path.join(app_dir, "data", "icons")
        
        if os.path.isdir(icons_dir):
            display = Gdk.Display.get_default()
            if display:
                icon_theme = Gtk.IconTheme.get_for_display(display)
                icon_theme.add_search_path(icons_dir)
                self._icons_registered = True
    
    def _setup_actions(self) -> None:
        """Set up application actions."""
        # Quit action
        quit_action = Gio.SimpleAction.new("quit", None)
        quit_action.connect("activate", lambda *_: self.quit())
        self.add_action(quit_action)
        self.set_accels_for_action("app.quit", ["<Control>q"])
        
        # Preferences action
        prefs_action = Gio.SimpleAction.new("preferences", None)
        prefs_action.connect("activate", self._on_preferences)
        self.add_action(prefs_action)
        self.set_accels_for_action("app.preferences", ["<Control>comma"])
        
        # About action
        about_action = Gio.SimpleAction.new("about", None)
        about_action.connect("activate", self._on_about)
        self.add_action(about_action)
    
    def do_activate(self) -> None:
        """Handle application activation."""
        # Register icon theme now that display is available
        self._register_icon_theme()
        
        if not self._window:
            self._window = MainWindow(application=self)
        self._window.present()
    
    def _on_preferences(self, *args) -> None:
        """Show preferences dialog."""
        settings = get_settings()
        
        # Create preferences dialog
        dialog = Adw.PreferencesWindow(
            transient_for=self._window,
            title="Preferences",
        )
        
        # API page
        api_page = Adw.PreferencesPage(
            title="API",
            icon_name="network-server-symbolic",
        )
        dialog.add(api_page)
        
        # API group
        api_group = Adw.PreferencesGroup(
            title="macOSIcons.com API",
            description="Configure your API key for searching icons. Get an API key from macosicons.com.",
        )
        api_page.add(api_group)
        
        # API Key entry row
        api_key_row = Adw.EntryRow(
            title="API Key",
        )
        api_key_row.set_text(settings.get_api_key())
        api_group.add(api_key_row)
        
        # Save on text change and update banner
        def on_api_key_changed(*args):
            settings.set_api_key(api_key_row.get_text())
            # Update the main window's warning banner
            if self._window:
                self._window.update_api_warning_visibility()
        
        api_key_row.connect("changed", on_api_key_changed)
        
        dialog.present()
    
    def _on_about(self, *args) -> None:
        """Show about dialog."""
        about = Adw.AboutWindow(
            transient_for=self._window,
            application_name="Macish Icons",
            application_icon="com.macish.icons",
            developer_name="@nmcmil",
            version="0.9.0",
            copyright="© 2024",
            comments="Replace your Ubuntu app icons with beautiful macOS-style icons from macOSIcons.com",
            website="https://github.com/nmcmil/macish-icons",
            license_type=Gtk.License.MIT_X11,
        )
        
        # Hide the details button by not adding any details or credits
        # The button only shows when there are credits/acknowledgements
        
        # Add legal section for API usage
        about.add_legal_section(
            "macOSIcons.com API",
            "© macOSIcons.com",
            Gtk.License.CUSTOM,
            "Important Usage Guidelines:\n\n"
            "• You must give credit to macOSicons.com and the user who created each icon when using this API.\n\n"
            "• Commercial use is currently not allowed on the free tier."
        )
        
        about.present()


def main():
    """Application entry point."""
    app = MacishIconsApp()
    return app.run(sys.argv)
