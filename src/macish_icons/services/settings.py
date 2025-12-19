"""
Application settings service using GLib keyfile.
"""
import os
from pathlib import Path
from gi.repository import GLib


class SettingsService:
    """Manages application settings persistence."""
    
    CONFIG_DIR = Path(GLib.get_user_config_dir()) / "macish-icons"
    CONFIG_FILE = CONFIG_DIR / "settings.ini"
    GROUP_NAME = "General"
    
    def __init__(self):
        self._keyfile = GLib.KeyFile()
        self._ensure_config_dir()
        self._load()
    
    def _ensure_config_dir(self) -> None:
        """Ensure the config directory exists."""
        self.CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    
    def _load(self) -> None:
        """Load settings from file."""
        if self.CONFIG_FILE.exists():
            try:
                self._keyfile.load_from_file(
                    str(self.CONFIG_FILE),
                    GLib.KeyFileFlags.NONE
                )
            except GLib.Error:
                pass  # Start fresh if file is corrupt
    
    def _save(self) -> None:
        """Save settings to file."""
        try:
            self._keyfile.save_to_file(str(self.CONFIG_FILE))
        except GLib.Error as e:
            print(f"Failed to save settings: {e}")
    
    def get_api_key(self) -> str:
        """Get the stored API key, or empty string if not set."""
        try:
            return self._keyfile.get_string(self.GROUP_NAME, "api_key")
        except GLib.Error:
            return ""
    
    def set_api_key(self, api_key: str) -> None:
        """Store the API key."""
        self._keyfile.set_string(self.GROUP_NAME, "api_key", api_key)
        self._save()
    
    def has_api_key(self) -> bool:
        """Check if an API key is configured."""
        return bool(self.get_api_key().strip())


# Singleton instance
_settings_instance: SettingsService | None = None


def get_settings() -> SettingsService:
    """Get the singleton settings instance."""
    global _settings_instance
    if _settings_instance is None:
        _settings_instance = SettingsService()
    return _settings_instance
