# Macish Icons

Replace your Ubuntu app icons with beautiful macOS-style icons from [macOSIcons.com](https://macosicons.com).

![Screenshot](docs/screenshot.png)

## Features

- **Application Icons**: Browse and replace icons for all installed apps (native, Flatpak, Snap)
- **Dock Favorites**: Quick access to your dock favorites
- **Places**: Customize folder and drive icons
- **File Types**: Change icons for file types (MIME types)
- **Search**: Search the macOSIcons.com database with thousands of beautiful icons
- **One-Click Replace**: Preview and apply icons with a single click
- **Revert Anytime**: Easily restore original icons

## Requirements

- Ubuntu 22.04+ or other GTK4-based Linux distribution
- Python 3.10+
- GTK4 and Libadwaita

## Installation

```bash
# Clone the repository
git clone https://github.com/nmcmil/macish-icons.git
cd macish-icons

# Create virtual environment
python3 -m venv venv
source venv/bin/activate

# Install dependencies
pip install -r requirements.txt

# Run the application
./run.sh
```

## API Key Setup

This application requires an API key from [macOSIcons.com](https://macosicons.com) to search for icons.

1. Visit macOSIcons.com and obtain an API key
2. Open the app and go to **Menu → Preferences**
3. Enter your API key in the settings

## Usage

1. Launch the app with `./run.sh`
2. Select an app, place, or file type from the sidebar
3. Browse the suggested icons or search for alternatives
4. Click an icon to preview and apply it
5. Log out/in or restart GNOME Shell to see changes everywhere

## License

MIT License - See [LICENSE](LICENSE) for details.

## Credits

- Icons provided by [macOSIcons.com](https://macosicons.com)
- Built with [GTK4](https://gtk.org/) and [Libadwaita](https://gnome.pages.gitlab.gnome.org/libadwaita/)

---

Made with ❤️ by [@nmcmil](https://github.com/nmcmil)
