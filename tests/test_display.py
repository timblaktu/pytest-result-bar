"""Tests for the DisplayManager class."""

import sys
from io import StringIO
from unittest.mock import patch, MagicMock

import pytest

from pytest_result_bar.display import DisplayManager


class TestDisplayManager:
    """Test the DisplayManager class."""
    
    def test_init(self):
        """Test DisplayManager initialization."""
        dm = DisplayManager()
        assert dm.file_positions == {}
        assert dm.terminal_width >= 40
        assert not dm._cursor_hidden
        assert dm.filename_width == DisplayManager.FILENAME_MIN
        assert dm.progress_bar_width == 0
        assert not dm.layout_initialized
        
    def test_terminal_width_detection(self):
        """Test terminal width detection with various fallbacks."""
        dm = DisplayManager()
        
        # Test with valid terminal
        width = dm._get_terminal_width()
        assert 40 <= width <= 200
        
        # Test with COLUMNS env var
        with patch.dict('os.environ', {'COLUMNS': '120'}):
            dm2 = DisplayManager()
            assert dm2.terminal_width == 120
            
        # Test with invalid COLUMNS
        with patch.dict('os.environ', {'COLUMNS': 'invalid'}):
            dm3 = DisplayManager()
            assert dm3.terminal_width == 80  # Fallback
            
    def test_cursor_management(self):
        """Test cursor hide/show functionality."""
        dm = DisplayManager()
        
        with patch('sys.stdout', new_callable=StringIO) as mock_stdout:
            # Test hiding cursor
            dm.hide_cursor()
            assert dm._cursor_hidden
            assert '\033[?25l' in mock_stdout.getvalue()
            
            # Test hiding again (should be no-op)
            mock_stdout.truncate(0)
            dm.hide_cursor()
            assert mock_stdout.getvalue() == ''
            
            # Test showing cursor
            dm.show_cursor()
            assert not dm._cursor_hidden
            assert '\033[?25h' in mock_stdout.getvalue()
            
    def test_filename_truncation(self):
        """Test intelligent filename truncation."""
        dm = DisplayManager()
        
        # Test .py extension removal
        assert dm._truncate_filename('test_example.py', 20) == 'example'
        
        # Test test_ prefix removal
        assert dm._truncate_filename('test_module.py', 20) == 'module'
        
        # Test long filename truncation
        long_name = 'test_very_long_module_name.py'
        truncated = dm._truncate_filename(long_name, 10)
        assert len(truncated) <= 10
        assert '\u2026' in truncated  # Contains ellipsis
        
        # Test short filename (no truncation needed)
        assert dm._truncate_filename('short.py', 20) == 'short'
        
    def test_color_priority(self):
        """Test color priority logic."""
        dm = DisplayManager()
        
        # Test failed priority (highest)
        outcomes = ['passed', 'failed', 'skipped']
        color_name, start, end = dm._get_color_priority(outcomes, 'background')
        assert color_name == 'red'
        assert start == '\033[41m'
        
        # Test skipped priority (medium)
        outcomes = ['passed', 'skipped']
        color_name, start, end = dm._get_color_priority(outcomes, 'background')
        assert color_name == 'yellow'
        assert start == '\033[43m'
        
        # Test passed priority (lowest)
        outcomes = ['passed']
        color_name, start, end = dm._get_color_priority(outcomes, 'foreground')
        assert color_name == 'green'
        assert start == '\033[32m'
        
        # Test no outcomes
        outcomes = []
        color_name, start, end = dm._get_color_priority(outcomes)
        assert color_name is None
        assert start == ''
        
    def test_calculate_layout(self):
        """Test layout calculation."""
        dm = DisplayManager()
        dm.terminal_width = 80
        
        test_files = {
            'test_short.py': {'total': 10},
            'test_very_long_module_name.py': {'total': 20},
            'test_another.py': {'total': 15},
        }
        
        dm.calculate_layout(test_files)
        
        assert dm.layout_initialized
        assert dm.filename_width >= DisplayManager.FILENAME_MIN
        assert dm.progress_bar_width >= DisplayManager.COUNT_TEXT_MAX
        assert dm.filename_width + 1 + dm.progress_bar_width <= dm.terminal_width
        
        # Test that layout is not recalculated
        original_filename_width = dm.filename_width
        dm.calculate_layout(test_files)
        assert dm.filename_width == original_filename_width
        
    def test_progress_char_selection(self):
        """Test Unicode block character selection."""
        dm = DisplayManager()
        
        # Test various completion percentages
        assert dm._get_progress_char(0.0) == ' '
        assert dm._get_progress_char(0.1) == '▎'
        assert dm._get_progress_char(0.5) == '▋'
        assert dm._get_progress_char(1.0) in ('█', '█')
        
        # Test clamping
        assert dm._get_progress_char(-0.5) == ' '
        assert dm._get_progress_char(1.5) in ('█', '█')