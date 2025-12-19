"""
Data model for icon search results from macOSIcons.com.
"""
from dataclasses import dataclass
from typing import Optional


@dataclass
class IconResult:
    """Represents an icon result from macOSIcons.com API."""
    
    # Core fields from API response
    app_name: str
    icns_url: str  # Full resolution .icns file
    ios_url: str  # High-res PNG (iOS style)
    low_res_png_url: str  # Low-res preview PNG
    
    # Metadata
    downloads: int = 0
    timestamp: int = 0  # Unix timestamp
    category: str = ""
    credit: str = ""
    uploaded_by: str = ""
    
    # Local cache info (populated after download)
    cached_path: Optional[str] = None
    
    @property
    def best_download_url(self) -> str:
        """Return the best URL to download (prefer ICNS for correct shape/transparency)."""
        if self.icns_url:
            return self.icns_url
        return self.ios_url if self.ios_url else self.low_res_png_url
    
    @property
    def best_png_url(self) -> str:
        """Kept for compatibility, returns download url."""
        return self.best_download_url
    
    @property
    def preview_url(self) -> str:
        """Return URL for preview thumbnail."""
        return self.low_res_png_url
    
    @classmethod
    def from_api_response(cls, data: dict) -> "IconResult":
        """Create IconResult from API JSON response."""
        return cls(
            app_name=data.get("appName", "Unknown"),
            icns_url=data.get("icnsUrl", ""),
            ios_url=data.get("iOSUrl", ""),
            low_res_png_url=data.get("lowResPngUrl", ""),
            downloads=data.get("downloads", 0),
            timestamp=data.get("timeStamp", 0),
            category=data.get("category", ""),
            credit=data.get("credit", ""),
            uploaded_by=data.get("uploadedBy", ""),
        )
