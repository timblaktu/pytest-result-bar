"""Configuration handling for pytest-result-bar plugin."""

import os
from typing import Optional, Dict, Any


class Config:
    """Configuration manager for pytest-result-bar plugin."""
    
    # Default configuration values
    DEFAULTS = {
        'enabled': False,
        'width': None,  # Auto-detect terminal width
        'show_count': True,
        'unicode_blocks': True,
        'filename_width': None,  # Auto-calculate
        'color_priority': ['failed', 'skipped', 'passed'],
        'suppress_output': True,
        'xdist_loadfile': True,  # Force loadfile distribution for xdist
    }
    
    def __init__(self):
        """Initialize configuration with defaults."""
        self.settings = self.DEFAULTS.copy()
        
    def load_from_pytest_config(self, pytest_config):
        """Load configuration from pytest config object."""
        # Check if plugin is enabled
        self.settings['enabled'] = pytest_config.getoption('--result-bar', False)
        
        # Future: Load additional options from pytest.ini, pyproject.toml, etc.
        # Example:
        # if hasattr(pytest_config, 'inicfg'):
        #     ini_config = pytest_config.inicfg
        #     self.settings['width'] = ini_config.get('result_bar_width', self.settings['width'])
        
        # Load from environment variables
        self._load_from_env()
        
    def _load_from_env(self):
        """Load configuration from environment variables."""
        # Example environment variable support
        if 'PYTEST_RESULT_BAR' in os.environ:
            self.settings['enabled'] = os.environ['PYTEST_RESULT_BAR'].lower() in ('1', 'true', 'yes')
            
        if 'PYTEST_RESULT_BAR_WIDTH' in os.environ:
            try:
                self.settings['width'] = int(os.environ['PYTEST_RESULT_BAR_WIDTH'])
            except ValueError:
                pass  # Keep default
                
    def get(self, key: str, default: Any = None) -> Any:
        """Get a configuration value."""
        return self.settings.get(key, default)
        
    def set(self, key: str, value: Any):
        """Set a configuration value."""
        self.settings[key] = value
        
    def update(self, updates: Dict[str, Any]):
        """Update multiple configuration values."""
        self.settings.update(updates)
        
    @property
    def enabled(self) -> bool:
        """Check if plugin is enabled."""
        return self.settings['enabled']
        
    @property
    def width(self) -> Optional[int]:
        """Get configured terminal width."""
        return self.settings['width']
        
    @property  
    def show_count(self) -> bool:
        """Check if test count should be shown."""
        return self.settings['show_count']
        
    @property
    def unicode_blocks(self) -> bool:
        """Check if Unicode block characters should be used."""
        return self.settings['unicode_blocks']