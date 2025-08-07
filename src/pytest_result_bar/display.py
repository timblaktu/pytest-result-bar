"""Display management for pytest-result-bar plugin."""

import os
import sys
import threading


class DisplayManager:
    """Manages terminal display for progress bars."""
    
    # Field width constants for 2-field layout
    FILENAME_MIN = 3  # Minimum for distinguishable truncation
    COUNT_TEXT_MAX = 7  # "999/999" - fixed width for count text
    
    def __init__(self):
        self.file_positions = {}  # {filename: line_position}
        self.terminal_width = self._get_terminal_width()
        self._cursor_hidden = False
        self.lock = threading.Lock()
        # Layout dimensions - 2-field layout (filename + unified progress bar)
        self.filename_width = self.FILENAME_MIN
        self.progress_bar_width = 0  # Will extend to end of terminal
        self.layout_initialized = False
        
    def _get_terminal_width(self):
        """Get terminal width with robust fallback."""
        try:
            import shutil
            width = shutil.get_terminal_size().columns
            return max(40, min(200, width))
        except (OSError, AttributeError, ImportError):
            try:
                width = int(os.environ.get('COLUMNS', 80))
                return max(40, min(200, width))
            except (ValueError, TypeError):
                return 80
                
    def hide_cursor(self):
        """Hide terminal cursor."""
        if not self._cursor_hidden:
            try:
                sys.stdout.write('\033[?25l')
                sys.stdout.flush()
                self._cursor_hidden = True
            except (OSError, IOError):
                pass
                
    def show_cursor(self):
        """Show terminal cursor."""
        if self._cursor_hidden:
            try:
                sys.stdout.write('\033[?25h')
                sys.stdout.flush()
                self._cursor_hidden = False
            except (OSError, IOError):
                pass
    
    def calculate_layout(self, test_files_info):
        """Calculate 2-field layout: filename + unified progress bar with embedded count."""
        with self.lock:
            if self.layout_initialized:
                return
                
            # Update terminal width
            self.terminal_width = self._get_terminal_width()
            
            # Step 1: Calculate filename field width (max 2/3 of terminal)
            max_filename_width = (self.terminal_width * 2) // 3
            
            # Calculate actual needed filename width after smart truncation
            max_filename_len = 0
            for filename in test_files_info.keys():
                truncated = self._truncate_filename(filename, max_filename_width)
                max_filename_len = max(max_filename_len, len(truncated))
            
            # Filename width is the smaller of: what we need vs 2/3 maximum
            self.filename_width = min(max_filename_len, max_filename_width)
            self.filename_width = max(self.filename_width, self.FILENAME_MIN)
            
            # Step 2: Progress bar gets remaining space (typically 1/3+)
            # Layout: filename + space + progress_bar = terminal_width
            self.progress_bar_width = self.terminal_width - self.filename_width - 1
            self.progress_bar_width = max(self.progress_bar_width, self.COUNT_TEXT_MAX)
            
            # Step 3: Prevent line wrapping on narrow terminals
            # Ensure total width never exceeds terminal width
            total_width = self.filename_width + 1 + self.progress_bar_width
            if total_width > self.terminal_width:
                # Reduce filename width to prevent wrapping
                excess = total_width - self.terminal_width
                self.filename_width = max(self.FILENAME_MIN, self.filename_width - excess)
                # Recalculate progress bar width
                self.progress_bar_width = self.terminal_width - self.filename_width - 1
                self.progress_bar_width = max(self.progress_bar_width, 1)
            
            self.layout_initialized = True
                
    def update_progress(self, filename, counts, force_count_overlay=False):
        """Update progress display for a file."""
        with self.lock:
            try:
                # Hide cursor before updates
                self.hide_cursor()
                
                # Update terminal width for each render
                self.terminal_width = self._get_terminal_width()
                
                if filename not in self.file_positions:
                    # New file - assign next line position
                    self.file_positions[filename] = len(self.file_positions)
                    if len(self.file_positions) > 1:
                        sys.stdout.write('\n')  # Move to new line for new file
                        
                line_pos = self.file_positions[filename]
                progress_line = self._render_progress(filename, counts, force_count_overlay=force_count_overlay)
                
                # Simple relative cursor positioning (original working approach)
                if line_pos > 0:
                    sys.stdout.write(f'\033[{line_pos}A')  # Move up
                    
                sys.stdout.write(f'\r\033[K{progress_line}')  # Clear line and write
                
                if line_pos > 0:
                    sys.stdout.write(f'\033[{line_pos}B')  # Move back down
                    
                sys.stdout.flush()
                
            except (OSError, IOError, UnicodeEncodeError):
                # Graceful degradation if terminal issues
                pass
                
    def _truncate_filename(self, filename, max_length):
        """Truncate filename intelligently."""
        # Remove .py extension - it's redundant for test files
        if filename.endswith('.py'):
            filename = filename[:-3]
            
        # Remove test_ prefix if present
        if filename.startswith('test_'):
            filename = filename[5:]
            
        # If fits now, return it
        if len(filename) <= max_length:
            return filename
                
        # If still too long, truncate from center
        if len(filename) > max_length:
            # Need at least 3 chars (1 for ellipsis, 1 on each side)
            if max_length < 3:
                return filename[:max_length]
                
            # Calculate how many chars to keep on each side
            chars_to_keep = max_length - 1  # -1 for ellipsis
            left_chars = chars_to_keep // 2
            right_chars = chars_to_keep - left_chars
            
            return filename[:left_chars] + '\u2026' + filename[-right_chars:]
            
        return filename
    
    def _get_progress_char(self, percent_complete):
        """Return appropriate Unicode block character for progress bar."""
        # block_chars = ' ▁▂▃▄▅▆█'  # Vertical blocks (original)
        # Note: This method is kept for backward compatibility but the high-density mode
        # now handles character selection inline for better control
        block_chars = ' ▎▍▌▋▊▉██'  # Horizontal blocks - left-to-right progression
        percent_clamped = max(0.0, min(1.0, percent_complete))  # Clamp between 0 and 1
        index = round(percent_clamped * (len(block_chars) - 1))
        return block_chars[index]

    def _get_color_priority(self, outcomes, color_type='background'):
        """Determine color based on priority: failed > skipped > passed."""
        if 'failed' in outcomes:
            if color_type == 'foreground':
                return ('red', '\033[31m', '\033[0m')  # Red foreground
            else:
                return ('red', '\033[41m', '\033[0m')  # Red background
        elif 'skipped' in outcomes:
            if color_type == 'foreground':
                return ('yellow', '\033[33m', '\033[0m')  # Yellow foreground
            else:
                return ('yellow', '\033[43m', '\033[0m')  # Yellow background
        elif 'passed' in outcomes:
            if color_type == 'foreground':
                return ('green', '\033[32m', '\033[0m')  # Green foreground
            else:
                return ('green', '\033[42m', '\033[0m')  # Green background
        else:
            return (None, '', '')  # No color
    
    def _render_progress(self, filename, counts, force_count_overlay=False):
        """Render 2-field progress line: filename + unified progress bar with static positioning."""
        total = counts.get('total', 0)
        test_outcomes = counts.get('test_outcomes', [])
        completed = sum(1 for outcome in test_outcomes if outcome is not None)
        
        
        components = []
        
        # 1. Filename component
        if self.filename_width > 0:
            display_name = self._truncate_filename(filename, self.filename_width)
            padded_filename = display_name.ljust(self.filename_width)
            components.append(padded_filename)
        
        # 2. Static progress bar with Unicode blocks
        if self.progress_bar_width > 0:
            # Always show count text - we can overlay it properly now
            show_count = True
            count_text = ""
            count_start_pos = 0
            
            if show_count:
                if total == 0:
                    count_text = "[wait]"
                else:
                    count_text = f"{completed}/{total}"
                
                # Ensure count text fits
                if len(count_text) > self.progress_bar_width:
                    count_text = f"{completed}+"[:self.progress_bar_width]
                
                # Position count at right edge
                count_start_pos = self.progress_bar_width - len(count_text)
                if count_start_pos < 0:
                    count_start_pos = 0
            
            if total == 0:
                # Waiting state - empty blocks with optional count text
                bar_chars = [' '] * self.progress_bar_width
                if show_count:
                    for i, char in enumerate(count_text):
                        if count_start_pos + i < len(bar_chars):
                            bar_chars[count_start_pos + i] = char
                final_bar = ''.join(bar_chars)
            else:
                # UNIFIED left-to-right filling algorithm for both modes
                bar_chars = [' '] * self.progress_bar_width
                block_chars = ' ▎▍▌▋▊▉█'
                
                # Count completed tests and get recent outcomes for coloring
                total_completed = sum(1 for o in test_outcomes if o is not None)
                completed_outcomes = [o for o in test_outcomes if o is not None]
                
                # Calculate how much of the bar should be filled based on completion
                fill_ratio = float(total_completed) / total if total > 0 else 0
                filled_width = fill_ratio * self.progress_bar_width
                
                # Calculate position-aware color assignment
                # Each position should be colored based on the test outcomes that contributed to filling it
                def get_position_outcomes(pos, filled_width, total_outcomes):
                    """Get the outcomes that contributed to filling this position"""
                    if not total_outcomes:
                        return []
                    
                    # Calculate which test indices contribute to this position
                    tests_per_position = len(total_outcomes) / self.progress_bar_width
                    start_idx = int(pos * tests_per_position)
                    end_idx = int((pos + 1) * tests_per_position)
                    
                    # Handle edge case for last position
                    if pos == self.progress_bar_width - 1:
                        end_idx = len(total_outcomes)
                    
                    # Get outcomes for this position, filtering out None values
                    position_outcomes = []
                    for i in range(start_idx, min(end_idx, len(total_outcomes))):
                        if total_outcomes[i] is not None:
                            position_outcomes.append(total_outcomes[i])
                    
                    return position_outcomes
                
                # DEBUG: Log key metrics (disabled for now)
                # import sys
                # if total_completed % 5 == 0 or total_completed == total:  # Only log every 5th completion
                #     print(f"DEBUG: total={total}, completed={total_completed}, fill_ratio={fill_ratio:.3f}, filled_width={filled_width:.3f}", file=sys.stderr)
                
                # Fill the bar from left to right
                for char_pos in range(self.progress_bar_width):
                    if char_pos < filled_width:
                        # This position should be filled (either fully or partially)
                        # Use epsilon for floating-point comparison to handle edge cases
                        epsilon = 1e-9
                        is_fully_filled = (char_pos + 1) <= (filled_width + epsilon)
                        
                        # Get the outcomes that contributed to this position
                        position_outcomes = get_position_outcomes(char_pos, filled_width, test_outcomes)
                        
                        if is_fully_filled:
                            # Position is completely filled - use BACKGROUND COLOR + SPACE
                            if position_outcomes:
                                _, color_start, color_end = self._get_color_priority(position_outcomes, 'background')
                                bar_chars[char_pos] = (color_start, ' ', color_end)
                            else:
                                # Fallback to recent global outcomes for coloring
                                recent = completed_outcomes[-3:] if completed_outcomes else []
                                if recent:
                                    _, color_start, color_end = self._get_color_priority(recent, 'background')
                                    bar_chars[char_pos] = (color_start, ' ', color_end)
                                else:
                                    bar_chars[char_pos] = ' '
                        else:
                            # Position is partially filled - use FOREGROUND COLOR + UNICODE BLOCK
                            partial_fill = filled_width - char_pos
                            # Map partial fill to block character (1-6 for partials)
                            char_index = min(6, max(1, int(partial_fill * 7)))
                            block_char = block_chars[char_index]
                            
                            if position_outcomes:
                                _, color_start, color_end = self._get_color_priority(position_outcomes, 'foreground')
                                bar_chars[char_pos] = (color_start, block_char, color_end)
                            else:
                                # Fallback to recent global outcomes for coloring
                                recent = completed_outcomes[-3:] if completed_outcomes else []
                                if recent:
                                    _, color_start, color_end = self._get_color_priority(recent, 'foreground')
                                    bar_chars[char_pos] = (color_start, block_char, color_end)
                                else:
                                    bar_chars[char_pos] = block_char
                    # else: leave as empty space ' '
                
                # Add count text overlay if needed
                if show_count:
                    for i, char in enumerate(count_text):
                        pos = count_start_pos + i
                        if pos < len(bar_chars):
                            # Add high contrast text when overlapping colored backgrounds
                            if isinstance(bar_chars[pos], tuple):
                                color_start, _, color_end = bar_chars[pos]
                                # Add black text for contrast when there's a background color
                                count_color = color_start + '\033[30m' if color_start else ''
                                bar_chars[pos] = (count_color, char, color_end)
                            else:
                                # Plain character - use default foreground
                                bar_chars[pos] = ('', char, '')
                            
                
                # Build final bar string by grouping consecutive colors
                final_bar_parts = []
                current_color_start = None
                current_chars = []
                
                for item in bar_chars:
                    if isinstance(item, tuple):
                        color_start, char, color_end = item
                        if color_start != current_color_start:
                            # Color changed, flush previous group
                            if current_chars:
                                if current_color_start:
                                    final_bar_parts.append(f"{current_color_start}{''.join(current_chars)}\033[0m")
                                else:
                                    final_bar_parts.append(''.join(current_chars))
                                current_chars = []
                            current_color_start = color_start
                        current_chars.append(char)
                    else:
                        # Plain character, flush colored group first
                        if current_chars:
                            if current_color_start:
                                final_bar_parts.append(f"{current_color_start}{''.join(current_chars)}\033[0m")
                            else:
                                final_bar_parts.append(''.join(current_chars))
                            current_chars = []
                            current_color_start = None
                        final_bar_parts.append(item)
                
                # Flush remaining group
                if current_chars:
                    if current_color_start:
                        final_bar_parts.append(f"{current_color_start}{''.join(current_chars)}\033[0m")
                    else:
                        final_bar_parts.append(''.join(current_chars))
                
                final_bar = ''.join(final_bar_parts)
            
            components.append(final_bar)
            
        
        # Join with single space
        return ' '.join(components)
        
    def finalize_display(self):
        """Clean up display when done."""
        try:
            # DO NOT clear the display - leave progress bars visible
            # Just ensure cursor is positioned correctly
            # DO NOT add extra newline - cursor is already positioned properly
            sys.stdout.flush()
        except (OSError, IOError):
            pass