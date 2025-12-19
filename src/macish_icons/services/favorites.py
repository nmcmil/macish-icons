"""
GNOME favorites integration service.
Reads favorite apps from gsettings.
"""
import subprocess
import shlex
from typing import Optional

from ..models.app_entry import AppEntry


class FavoritesService:
    """Service to retrieve and manage GNOME dock favorites."""
    
    GSETTINGS_SCHEMA = "org.gnome.shell"
    GSETTINGS_KEY = "favorite-apps"
    
    def __init__(self):
        self._favorites_ids: list[str] = []
        self._cached = False
    
    def get_favorite_ids(self, force_refresh: bool = False) -> list[str]:
        """
        Get list of favorite app desktop IDs from GNOME.
        
        Returns:
            List of desktop IDs (e.g., ["org.gnome.Nautilus.desktop", "firefox.desktop"])
        """
        if self._cached and not force_refresh:
            return self._favorites_ids
        
        try:
            # Run gsettings to get favorites
            result = subprocess.run(
                ["gsettings", "get", self.GSETTINGS_SCHEMA, self.GSETTINGS_KEY],
                capture_output=True,
                text=True,
                timeout=5
            )
            
            if result.returncode == 0:
                self._favorites_ids = self._parse_favorites_output(result.stdout)
                self._cached = True
        except (subprocess.TimeoutExpired, FileNotFoundError):
            self._favorites_ids = []
        
        return self._favorites_ids
    
    def _parse_favorites_output(self, output: str) -> list[str]:
        """Parse gsettings output into list of desktop IDs."""
        # Output format: ['app1.desktop', 'app2.desktop']
        output = output.strip()
        
        if not output or output == "@as []":
            return []
        
        # Remove brackets and quotes
        if output.startswith("[") and output.endswith("]"):
            output = output[1:-1]
        
        # Split and clean
        favorites = []
        for item in output.split(","):
            item = item.strip().strip("'\"")
            if item:
                favorites.append(item)
        
        return favorites
    
    def is_favorite(self, desktop_id: str) -> bool:
        """Check if an app is in favorites."""
        return desktop_id in self.get_favorite_ids()
    
    def mark_favorites(self, apps: list[AppEntry]) -> list[AppEntry]:
        """
        Mark which apps are favorites and return favorites in order.
        
        Args:
            apps: List of all discovered apps
            
        Returns:
            List of favorite apps in GNOME's order
        """
        favorite_ids = self.get_favorite_ids()
        
        # Create lookup dict
        apps_by_id = {app.desktop_id: app for app in apps}
        
        # Mark all apps
        for app in apps:
            app.is_favorite = app.desktop_id in favorite_ids
        
        # Return favorites in order
        favorites = []
        for fav_id in favorite_ids:
            if fav_id in apps_by_id:
                favorites.append(apps_by_id[fav_id])
        
        return favorites
