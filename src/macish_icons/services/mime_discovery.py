import os
from pathlib import Path
from typing import List, Optional
from ..models.mime_entry import MimeEntry


class MimeDiscoveryService:
    """Provides a curated list of MIME types and checks for custom icons."""
    
    def __init__(self):
        self._user_icons_dir = Path.home() / ".local/share/icons/hicolor"
    
    def get_mime_types(self) -> List[MimeEntry]:
        """Get curated list of MIME types."""
        # Curated list of common types
        # format: (name, mime_type, icon_name, group)
        types = [
            # Developer
            ("Python", "text/x-python", "text-x-python", "Developer"),
            ("JavaScript", "application/javascript", "application-javascript", "Developer"),
            ("TypeScript", "application/typescript", "application-typescript", "Developer"),
            ("HTML", "text/html", "text-html", "Developer"),
            ("CSS", "text/css", "text-css", "Developer"),
            ("C/C++", "text/x-c++src", "text-x-c++src", "Developer"),
            ("Java", "text/x-java", "text-x-java", "Developer"),
            ("Rust", "text/rust", "text-rust", "Developer"),
            ("Go", "text/x-go", "text-x-go", "Developer"),
            ("JSON", "application/json", "application-json", "Developer"),
            ("XML", "application/xml", "text-xml", "Developer"),
            ("YAML", "application/x-yaml", "application-x-yaml", "Developer"),
            ("Markdown", "text/markdown", "text-markdown", "Developer"),
            ("Shell Script", "application/x-shellscript", "text-x-script", "Developer"),
            ("Executable / Binary", "application/x-executable", "application-x-executable", "Developer"),
            
            # Documents
            ("PDF", "application/pdf", "application-pdf", "Documents"),
            ("Text File", "text/plain", "text-plain", "Documents"),
            ("Rich Text", "application/rtf", "application-rtf", "Documents"),
            ("LibreOffice/Word", "application/vnd.oasis.opendocument.text", "x-office-document", "Documents"),
            ("Spreadsheet", "application/vnd.oasis.opendocument.spreadsheet", "x-office-spreadsheet", "Documents"),
            ("Presentation", "application/vnd.oasis.opendocument.presentation", "x-office-presentation", "Documents"),
            
            # Archives
            ("Zip Archive", "application/zip", "package-x-generic", "Archives"),
            ("GZip Archive", "application/gzip", "package-x-generic", "Archives"),
            ("Tar Archive", "application/x-tar", "package-x-generic", "Archives"),
            ("7Zip Archive", "application/x-7z-compressed", "package-x-generic", "Archives"),
            
            # Media
            ("Image (JPEG)", "image/jpeg", "image-x-generic", "Media"),
            ("Image (PNG)", "image/png", "image-x-generic", "Media"),
            ("Video (MP4)", "video/mp4", "video-x-generic", "Media"),
            ("Video (MKV)", "video/x-matroska", "video-x-generic", "Media"),
            ("Audio (MP3)", "audio/mpeg", "audio-x-generic", "Media"),
            ("Audio (FLAC)", "audio/flac", "audio-x-generic", "Media"),
        ]
        
        entries = []
        for name, mime, icon, group in types:
            custom_path = self._check_custom_icon(icon)
            entries.append(MimeEntry(
                name=name,
                mime_type=mime,
                icon=icon,
                group=group,
                custom_icon_path=custom_path,
                is_modified=bool(custom_path)
            ))
            
        return entries
    
    def _check_custom_icon(self, icon_name: str) -> Optional[Path]:
        """Check if a custom icon exists in the user's hicolor theme."""
        # We check the 'scalable' directory or '256x256' as a proxy for existence
        # Real existence check should probably look for the file we write
        
        # We typically write to ~/.local/share/icons/hicolor/scalable/mimetypes/<name>.svg
        # or pngs in sized dirs.
        # Let's verify if our specific override exists.
        
        # Check specifically for the file we would have created (e.g. at max size)
        check_path = self._user_icons_dir / "256x256/mimetypes" / f"{icon_name}.png"
        if check_path.exists():
            return check_path
            
        # Fallback to scalable
        check_path = self._user_icons_dir / "scalable/mimetypes" / f"{icon_name}.png"
        if check_path.exists():
            return check_path
            
        return None
