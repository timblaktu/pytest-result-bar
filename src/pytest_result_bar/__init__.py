"""pytest-result-bar - A pytest plugin that shows per-file progress bars with xdist support.

This plugin provides visual progress tracking for pytest test execution with support for:
- Per-file progress bars with static positioning
- Unicode block characters for high-density test scenarios  
- Support for both serial and parallel execution (pytest-xdist)
- Robust handling of different test execution phases
- Terminal width adaptation and cursor management
"""

__version__ = "0.1.0"

from .display import DisplayManager
from .plugin import ResultBarReporter

__all__ = ["DisplayManager", "ResultBarReporter"]