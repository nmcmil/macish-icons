# Macish Icons - Developer Notes

## Overview

Macish Icons is a native Ubuntu GNOME application that allows users to browse installed applications and replace their icons using icons from macOSIcons.com.

## Directory Structure

### User Data Locations

All user data is stored in `~/.local/share/macish-icons/`:

```
~/.local/share/macish-icons/
├── cache.db              # SQLite database for API and icon caching
├── icons/                # Downloaded and normalized icons
│   └── <desktop-id>/     # One folder per app
│       ├── original.png  # Original downloaded icon
│       ├── icon-256.png  # Normalized 256x256
│       ├── icon-128.png  # Normalized 128x128
│       └── icon-64.png   # Normalized 64x64
└── backups/              # Backup of original .desktop files
    └── <desktop-id>.desktop.backup
```

### Desktop Entry Overrides

Modified apps have their `.desktop` files copied to:
```
~/.local/share/applications/<desktop-id>.desktop
```

The `Icon=` field is updated to point to:
```
~/.local/share/macish-icons/icons/<desktop-id>/icon-256.png
```

## How Icon Replacement Works

1. User selects an icon from macOSIcons.com results
2. Icon is downloaded and cached
3. Icon is normalized to standard sizes (256, 128, 64 pixels)
4. Original `.desktop` file is backed up
5. A copy of `.desktop` is created in user's applications folder
6. The `Icon=` field is updated to the absolute path of the new icon
7. Desktop database is updated: `update-desktop-database ~/.local/share/applications/`

## How Revert Works

1. Find the backup `.desktop` file
2. Copy it back to override the user's modified version
3. OR simply delete the user override (if original was a system file)
4. Update desktop database

## Clearing Cache

### Clear API Query Cache Only
```bash
sqlite3 ~/.local/share/macish-icons/cache.db "DELETE FROM query_cache;"
```

### Clear Downloaded Icons
```bash
rm -rf ~/.local/share/macish-icons/icons/
```

### Clear Everything (Full Reset)
```bash
rm -rf ~/.local/share/macish-icons/
```

Note: This does NOT revert any icon changes. Those .desktop overrides in
`~/.local/share/applications/` will remain. To fully reset, you would need to
either revert each app individually through the UI, or manually delete the
override desktop files.

## API Rate Limiting

- Maximum 30 requests per minute
- 300ms debounce on search queries
- Results cached for 14 days
- Downloaded icons cached indefinitely

## Icon Normalization

Icons from macOSIcons.com come in various sizes and formats. We normalize them:

1. Load image with Pillow
2. Convert to RGBA mode (preserve transparency)
3. Resize using LANCZOS resampling (high quality)
4. Generate 256x256, 128x128, and 64x64 versions
5. Save as PNG with transparency

## Known Limitations

1. GNOME Shell may cache icons aggressively. After replacing an icon, you may need to:
   - Log out and log back in
   - OR restart GNOME Shell (Alt+F2, type `r`, Enter - X11 only)
   - OR wait for the system to refresh naturally

2. Some Snap/Flatpak apps may have icons in locations that are harder to override.
   The user-level .desktop override approach works for most cases.

3. Icons that use theme names (e.g., `Icon=firefox`) rather than paths may need
   the icon theme cache to be rebuilt as well.
