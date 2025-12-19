"""
App name normalization for better icon search results.
"""
import re
import json
from pathlib import Path
from typing import Optional


class NameNormalizer:
    """Normalizes app names for better API search matching."""
    
    # Suffixes to strip
    STRIP_SUFFIXES = [
        "-Web-App", "(Web)", " Web App", " Web",
        "-Launcher", " Launcher",
        "-Desktop", " Desktop",
        "-App", " App",
        " Client",
        " for Linux",
        " for Ubuntu",
        " Edition",
        " Preview",
        " Beta",
        " Nightly",
    ]
    
    # Prefixes to strip
    STRIP_PREFIXES = [
        "GNU ", "GNOME ",
    ]
    
    def __init__(self, aliases_path: Optional[Path] = None):
        self._aliases: dict[str, list[str]] = {}
        self._load_aliases(aliases_path)
    
    def _load_aliases(self, path: Optional[Path]) -> None:
        """Load alias mappings from JSON file."""
        if path is None:
            # Default location
            path = Path(__file__).parent.parent.parent.parent / "aliases.json"
        
        if path.exists():
            try:
                with open(path) as f:
                    self._aliases = json.load(f)
            except (json.JSONDecodeError, IOError):
                pass
    
    def normalize(self, name: str, desktop_id: str = "") -> list[str]:
        """
        Generate search query candidates from an app name.
        
        Args:
            name: Human-readable app name
            desktop_id: Optional desktop ID for additional hints
            
        Returns:
            List of query candidates, ordered by specificity
        """
        candidates = []
        
        # Original name (cleaned)
        cleaned = self._clean_name(name)
        if cleaned:
            candidates.append(cleaned)
        
        # Strip suffixes/prefixes
        stripped = self._strip_affixes(cleaned)
        if stripped and stripped != cleaned:
            candidates.append(stripped)
        
        # Check aliases (both ways)
        alias_matches = self._get_aliases(stripped or cleaned)
        candidates.extend(alias_matches)
        
        # Handle reverse domain desktop IDs (e.g., com.spotify.Client)
        domain_name = self._extract_from_desktop_id(desktop_id)
        if domain_name and domain_name.lower() not in [c.lower() for c in candidates]:
            candidates.append(domain_name)
        
        # Split on common separators for multi-word search
        tokens = self._tokenize(stripped or cleaned)
        if len(tokens) > 1:
            # Use first significant token
            for token in tokens:
                if len(token) >= 3 and token.lower() not in [c.lower() for c in candidates]:
                    candidates.append(token)
                    break
        
        # Deduplicate while preserving order
        seen = set()
        unique = []
        for c in candidates:
            if c.lower() not in seen and c:
                seen.add(c.lower())
                unique.append(c)
        
        return unique if unique else [name]
    
    def _clean_name(self, name: str) -> str:
        """Basic cleaning of app name."""
        # Remove trademark symbols
        name = name.replace("™", "").replace("®", "").replace("©", "")
        # Trim whitespace
        name = name.strip()
        return name
    
    def _strip_affixes(self, name: str) -> str:
        """Strip common suffixes and prefixes."""
        result = name
        
        # Strip suffixes (case-insensitive)
        for suffix in self.STRIP_SUFFIXES:
            if result.lower().endswith(suffix.lower()):
                result = result[:-len(suffix)].strip()
        
        # Strip prefixes
        for prefix in self.STRIP_PREFIXES:
            if result.lower().startswith(prefix.lower()):
                result = result[len(prefix):].strip()
        
        return result
    
    def _get_aliases(self, name: str) -> list[str]:
        """Get alias matches for a name."""
        results = []
        
        # Check if name is a key in aliases
        name_upper = name.upper()
        if name_upper in self._aliases:
            results.extend(self._aliases[name_upper])
        
        # Check if name matches any alias value
        for key, values in self._aliases.items():
            if name.lower() in [v.lower() for v in values]:
                results.append(key)
            if name.lower() == key.lower():
                results.extend(values)
        
        return results
    
    def _extract_from_desktop_id(self, desktop_id: str) -> Optional[str]:
        """Extract app name from desktop ID."""
        if not desktop_id:
            return None
        
        # Remove .desktop extension
        name = desktop_id.replace(".desktop", "")
        
        # Handle reverse domain (e.g., com.spotify.Client -> Spotify)
        if "." in name:
            parts = name.split(".")
            # Find the most descriptive part (not com, org, io, etc.)
            for part in reversed(parts):
                if part.lower() not in ("com", "org", "io", "net", "app", "client", "desktop"):
                    return part.capitalize()
        
        # Handle simple names with dashes/underscores
        return name.replace("-", " ").replace("_", " ").title()
    
    def _tokenize(self, name: str) -> list[str]:
        """Split name into tokens."""
        # Split on dashes, underscores, spaces
        tokens = re.split(r'[-_\s]+', name)
        
        # Also split camelCase
        result = []
        for token in tokens:
            # Split on case changes
            parts = re.findall(r'[A-Z]?[a-z]+|[A-Z]+(?=[A-Z][a-z]|\d|\W|$)|\d+', token)
            if parts:
                result.extend(parts)
            else:
                result.append(token)
        
        return [t for t in result if t]
    
    def get_best_query(self, name: str, desktop_id: str = "") -> str:
        """Get the single best query for an app."""
        candidates = self.normalize(name, desktop_id)
        return candidates[0] if candidates else name
