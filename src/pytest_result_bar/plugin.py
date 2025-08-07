"""Main plugin module for pytest-result-bar."""

import os
import threading
from pathlib import Path

from .display import DisplayManager

# Global storage for our reporter
_reporter = None
_lock = threading.Lock()


class ResultBarReporter:
    """Main reporter class for progress bars."""
    
    def __init__(self, config):
        self.config = config
        self.is_controller = not hasattr(config, 'workerinput')
        self.test_counts = {}  # {filename: {total, passed, failed, skipped, test_outcomes: [], test_id_map: {}}}
        
        # Only controller handles display
        if self.is_controller:
            self.display_manager = DisplayManager()
        else:
            self.display_manager = None
            
    def start_collection(self):
        """Initialize display at start of collection."""
        if self.is_controller and self.display_manager:
            self.display_manager.hide_cursor()
            
    def finish_collection(self, session):
        """Count tests per file after collection."""
        if not self.is_controller:
            return

        # Count tests by file (only used in single mode, xdist uses node collection hook)
        for item in session.items:
            # Handle both fspath (older pytest) and path (newer pytest)
            if hasattr(item, 'fspath') and item.fspath:
                filename = os.path.basename(str(item.fspath))
            elif hasattr(item, 'path') and item.path:
                filename = os.path.basename(str(item.path))
            else:
                # Fall back to extracting from nodeid
                nodeid = getattr(item, 'nodeid', '')
                if '::' in nodeid:
                    filename = os.path.basename(nodeid.split('::')[0])
                else:
                    continue  # Can't determine filename
                    
            if filename not in self.test_counts:
                self.test_counts[filename] = {
                    'total': 0, 'passed': 0, 'failed': 0, 'skipped': 0,
                    'test_outcomes': [],  # Track outcomes in order
                    'test_id_map': {}     # Map test_id -> index
                }
            
            # Map test ID to its order index
            test_id = getattr(item, 'nodeid', '')
            if test_id:
                index = self.test_counts[filename]['total']
                self.test_counts[filename]['test_id_map'][test_id] = index
                self.test_counts[filename]['test_outcomes'].append(None)  # Not run yet
            
            self.test_counts[filename]['total'] += 1
        
        # Calculate layout after collection
        if self.display_manager:
            self.display_manager.calculate_layout(self.test_counts)
            
    def update_test_result(self, report):
        """Process a test result."""
        if not self.is_controller:
            return
        
        # Handle different phases - skipped tests might come from setup phase
        if report.when not in ('call', 'setup', 'teardown'):
            return
        
        # For skipped tests, we might see them in setup phase, not call phase
        if report.when == 'setup' and not report.skipped:
            return
            
        # Handle teardown phase - some tests (e.g., subprocess tests) only report in teardown
        if report.when == 'teardown':
            # Only process successful teardowns as test completions
            if not report.passed:
                return
            # Check if we already processed this test in call phase
            test_id = getattr(report, 'nodeid', '')
            if hasattr(self, '_processed_tests'):
                if test_id in self._processed_tests:
                    return  # Already processed in call phase
            else:
                self._processed_tests = set()
            self._processed_tests.add(test_id)
        
        # Track processed tests for call phase too
        if report.when == 'call':
            if not hasattr(self, '_processed_tests'):
                self._processed_tests = set()
            test_id = getattr(report, 'nodeid', '')
            self._processed_tests.add(test_id)
            
            
        # Handle both fspath (older pytest) and path (newer pytest)
        if hasattr(report, 'fspath') and report.fspath:
            filename = os.path.basename(str(report.fspath))
        elif hasattr(report, 'path') and report.path:
            filename = os.path.basename(str(report.path))
        else:
            # Fall back to extracting from nodeid
            nodeid = getattr(report, 'nodeid', '')
            if '::' in nodeid:
                filename = os.path.basename(nodeid.split('::')[0])
            else:
                return  # Can't determine filename
        
        # Map test outcome
        if report.passed:
            outcome = 'passed'
        elif report.failed:
            outcome = 'failed'
        elif report.skipped:
            outcome = 'skipped'
        else:
            return  # Unknown outcome
            
        # Initialize file if not seen
        if filename not in self.test_counts:
            self.test_counts[filename] = {
                'total': 0, 'passed': 0, 'failed': 0, 'skipped': 0,
                'test_outcomes': [],
                'test_id_map': {}
            }
            
        # Update counts
        self.test_counts[filename][outcome] += 1
        
        # Update ordered outcomes tracking
        test_id = getattr(report, 'nodeid', '')
        if test_id in self.test_counts[filename]['test_id_map']:
            # Update the outcome at the correct index
            index = self.test_counts[filename]['test_id_map'][test_id]
            # Expand outcomes list if needed
            while len(self.test_counts[filename]['test_outcomes']) <= index:
                self.test_counts[filename]['test_outcomes'].append(None)
            self.test_counts[filename]['test_outcomes'][index] = outcome
        else:
            # Test not in map (parallel mode race condition) - add to end
            # This ensures we don't lose test outcomes even if mapping failed
            index = len(self.test_counts[filename]['test_outcomes'])
            self.test_counts[filename]['test_outcomes'].append(outcome)
            self.test_counts[filename]['test_id_map'][test_id] = index
        
        # Keep total as maximum of current total and completed count
        completed = (self.test_counts[filename]['passed'] + 
                    self.test_counts[filename]['failed'] + 
                    self.test_counts[filename]['skipped'])
        
        # Dynamically update total - this will grow as we see more tests
        # Also ensure total matches the actual outcomes array length
        outcomes_length = len(self.test_counts[filename]['test_outcomes'])
        self.test_counts[filename]['total'] = max(
            self.test_counts[filename]['total'], 
            completed,
            outcomes_length
        )
        
        # Update display
        if self.display_manager:
            self.display_manager.update_progress(filename, self.test_counts[filename])
            
    def finalize(self):
        """Clean up at end of session."""
        if self.is_controller and self.display_manager:
            # Ensure all progress bars show final completed state
            for filename, counts in self.test_counts.items():
                # Force final render with completed state and count text overlay
                self.display_manager.update_progress(filename, counts, force_count_overlay=True)
                
            self.display_manager.finalize_display()
            self.display_manager.show_cursor()


def pytest_addoption(parser):
    """Add plugin options."""
    group = parser.getgroup('terminal reporting')
    group.addoption(
        '--result-bar',
        action='store_true',
        default=False,
        help='Show per-file progress bars instead of dots'
    )


def pytest_configure(config):
    """Configure the plugin."""
    global _reporter
    
    # Enforce loadfile distribution mode for optimal per-file progress
    if not hasattr(config, 'workerinput'):  # Only in controller
        if (hasattr(config.option, 'numprocesses') and 
            config.option.numprocesses and 
            hasattr(config.option, 'dist')):
            config.option.dist = 'loadfile'
    
    # Enable plugin if --result-bar is set
    if config.getoption('--result-bar'):
        with _lock:
            _reporter = ResultBarReporter(config)
            config._result_bar_reporter = _reporter
            config._result_bar_enabled = True
            
        # Suppress default output to avoid interference
        if not hasattr(config, 'workerinput'):  # Only in controller
            config.option.verbose = -1
            config.option.no_header = True
            
            # Disable terminal reporter features
            terminal_reporter = config.pluginmanager.get_plugin('terminalreporter')
            if terminal_reporter:
                terminal_reporter.showfspath = False
                terminal_reporter.showlongtestinfo = False
                terminal_reporter.reportchars = ''


def pytest_collection_finish(session):
    """Called after collection is finished."""
    global _reporter
    if _reporter:
        _reporter.start_collection()
        _reporter.finish_collection(session)


def pytest_runtest_logreport(report):
    """Process test results in real-time."""
    global _reporter
    if _reporter:
        _reporter.update_test_result(report)


def pytest_sessionfinish(session):
    """Handle session finish."""
    global _reporter
    if _reporter:
        _reporter.finalize()


def pytest_report_teststatus(report, config):
    """Suppress default test status output."""
    if hasattr(config, '_result_bar_enabled'):
        # Return empty strings to suppress dots/letters
        return report.outcome, '', ''


def pytest_xdist_node_collection_finished(node, ids):
    """Called when a worker node finishes collecting tests."""
    global _reporter
    if _reporter and _reporter.is_controller:
        # Only use the first worker's collection to avoid double counting
        # All workers collect the same tests, so we only need one
        if not hasattr(_reporter, '_collection_initialized'):
            _reporter._collection_initialized = True
            
            # Count tests by file from the collected IDs
            for test_id in ids:
                if '::' in test_id:
                    filename = os.path.basename(test_id.split('::')[0])
                    if filename not in _reporter.test_counts:
                        _reporter.test_counts[filename] = {
                            'total': 0, 'passed': 0, 'failed': 0, 'skipped': 0,
                            'test_outcomes': [],
                            'test_id_map': {}
                        }
                    
                    # Map test ID to its order index
                    index = _reporter.test_counts[filename]['total']
                    _reporter.test_counts[filename]['test_id_map'][test_id] = index
                    _reporter.test_counts[filename]['test_outcomes'].append(None)  # Not run yet
                    _reporter.test_counts[filename]['total'] += 1
            
            # Calculate layout after collecting all tests in xdist mode
            if _reporter.display_manager:
                _reporter.display_manager.calculate_layout(_reporter.test_counts)


def pytest_terminal_summary(terminalreporter):
    """Print final test summary."""
    global _reporter
    
    if not _reporter or not _reporter.is_controller:
        return
        
    # Calculate totals
    total_passed = sum(counts.get('passed', 0) for counts in _reporter.test_counts.values())
    total_failed = sum(counts.get('failed', 0) for counts in _reporter.test_counts.values())
    total_skipped = sum(counts.get('skipped', 0) for counts in _reporter.test_counts.values())
    
    # Print summary
    parts = []
    if total_passed:
        parts.append(f"{total_passed} passed")
    if total_failed:
        parts.append(f"{total_failed} failed")
    if total_skipped:
        parts.append(f"{total_skipped} skipped")
        
    if parts:
        try:
            print(f"\nResults: {', '.join(parts)}")
        except (OSError, IOError):
            pass