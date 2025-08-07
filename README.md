# pytest-result-bar

A pytest plugin that shows per-file progress bars with xdist support and narrow terminal handling.

## Features

- **Per-file progress bars** with static positioning - each test file gets its own persistent progress bar
- **Unicode block characters** for high-density test visualization in narrow terminals
- **Full pytest-xdist support** for parallel test execution
- **Smart terminal width adaptation** - gracefully handles narrow terminals
- **Intelligent filename truncation** - removes redundant prefixes and extensions
- **Color-coded results** - visual feedback with red (failed), yellow (skipped), green (passed)
- **Test count display** - shows `completed/total` for each file

## Installation

Install directly from GitHub:

```bash
pip install git+https://github.com/timblaktu/pytest-result-bar.git
```

Or add to your `pyproject.toml`:

```toml
[project.optional-dependencies]
test = [
    "pytest>=6.0.0",
    "pytest-result-bar @ git+https://github.com/timblaktu/pytest-result-bar.git",
]
```

## Usage

Enable the plugin with the `--result-bar` flag:

```bash
# Run tests with progress bars
pytest --result-bar

# Run tests in parallel with progress bars
pytest --result-bar -n auto
```

Add to `pytest.ini` or `pyproject.toml` to enable by default:

```ini
# pytest.ini
[tool:pytest]
addopts = --result-bar
```

```toml
# pyproject.toml
[tool.pytest.ini_options]
addopts = "--result-bar"
```

## How It Works

The plugin replaces pytest's default dot-matrix output with a more informative per-file progress display:

```
workspace_advanced ████████████████████     40/52
superproject_edge  ████████                 12/28
config            ████████████████████████  8/8
```

Each line represents a test file with:
- Truncated filename (intelligently shortened to fit narrow terminals)
- Progress bar with Unicode blocks showing completion
- Test count showing completed/total

### Terminal Width Handling

The plugin automatically adapts to terminal width:
- Filename field: Uses up to 2/3 of terminal width
- Progress bar: Uses remaining space
- Minimum widths enforced to remain usable in very narrow terminals (40+ columns)

### Parallel Execution Support

When using pytest-xdist, the plugin:
- Automatically switches to `loadfile` distribution for optimal per-file progress
- Maintains accurate progress bars as tests complete across multiple workers
- Properly handles test collection from distributed workers

## Development

Clone the repository:

```bash
git clone https://github.com/timblaktu/pytest-result-bar.git
cd pytest-result-bar
```

Install in development mode:

```bash
pip install -e .[dev]
```

Run tests:

```bash
pytest tests/
```

## License

MIT License - see LICENSE file for details.

## Contributing

Contributions are welcome! Please feel free to submit a Pull Request.

## Credits

Originally developed as part of the wt-super project for better visibility into test execution in narrow terminal environments.