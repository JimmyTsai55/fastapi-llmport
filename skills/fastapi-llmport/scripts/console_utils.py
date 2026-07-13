"""
Terminal pretty-printing utility

Provides colored output, tables, section display, and related functionality.
"""

import logging
import re
from dataclasses import dataclass
from typing import Any, Sequence


# ============================================================================
# ANSI color codes
# ============================================================================

RESET = "\033[0m"
BOLD = "\033[1m"
DIM = "\033[2m"


@dataclass
class ColorTheme:
    """Color theme"""
    primary: str = "\033[38;2;0;128;255m"      # Primary color
    secondary: str = "\033[38;2;128;128;128m"  # Secondary color
    success: str = "\033[38;2;50;205;50m"      # Success
    warning: str = "\033[38;2;255;165;0m"      # Warning
    error: str = "\033[38;2;255;69;0m"         # Error
    info: str = "\033[38;2;0;255;255m"         # Info
    white: str = "\033[38;2;255;255;255m"      # White
    gray: str = "\033[38;2;128;128;128m"       # Gray
    light_gray: str = "\033[38;2;180;180;180m" # Light gray


# Default theme
DEFAULT_THEME = ColorTheme()


# ============================================================================
# Text width calculation
# ============================================================================

def strip_ansi_codes(s: str) -> str:
    """
    Remove ANSI color codes from a string

    Args:
        s: A string containing ANSI codes

    Returns:
        str: Plain text with ANSI codes removed
    """
    ansi_escape = re.compile(r"\033\[[0-9;]*m")
    return ansi_escape.sub("", s)


def get_display_width(s: str) -> int:
    """
    Calculate the display width of a string (accounting for CJK characters and emoji)

    Args:
        s: The string to measure

    Returns:
        int: Display width
    """
    clean_s = strip_ansi_codes(s)

    width = 0
    for char in clean_s:
        # CJK characters, full-width characters, and emoji take up 2 character widths
        if ord(char) > 127:
            width += 2
        else:
            width += 1
    return width


def pad_to_width(s: str, target_width: int) -> str:
    """
    Pad a string to a specified display width

    Args:
        s: The original string
        target_width: Target width

    Returns:
        str: The padded string
    """
    current_width = get_display_width(s)
    padding = target_width - current_width
    if padding > 0:
        return s + " " * padding
    return s


# ============================================================================
# Gradient colors
# ============================================================================

def get_gradient_color(
    index: int,
    total: int,
    start_rgb: tuple[int, int, int] = (144, 238, 144),
    end_rgb: tuple[int, int, int] = (0, 100, 0),
) -> str:
    """
    Generate a gradient color based on an index

    Args:
        index: The current index
        total: The total count
        start_rgb: Starting color RGB
        end_rgb: Ending color RGB

    Returns:
        str: ANSI color code
    """
    ratio = index / max(total - 1, 1)

    r = int(start_rgb[0] + (end_rgb[0] - start_rgb[0]) * ratio)
    g = int(start_rgb[1] + (end_rgb[1] - start_rgb[1]) * ratio)
    b = int(start_rgb[2] + (end_rgb[2] - start_rgb[2]) * ratio)

    return f"\033[38;2;{r};{g};{b}m"


# ============================================================================
# Section display
# ============================================================================

def print_section_header(
    title: str,
    icon: str = "◆",
    theme: ColorTheme | None = None,
    logger_instance: logging.Logger | None = None,
) -> None:
    """
    Print a section header

    Args:
        title: Section title
        icon: Icon
        theme: Color theme
        logger_instance: Logger instance
    """
    if theme is None:
        theme = DEFAULT_THEME

    print(f"\n{theme.primary}{BOLD}  {icon} {title}{RESET}")
    print(f"{theme.gray}  {'─' * 50}{RESET}")

    if logger_instance:
        logger_instance.info(f"[{title}]")


def print_config_item(
    label: str,
    value: str,
    indent: int = 4,
    theme: ColorTheme | None = None,
    logger_instance: logging.Logger | None = None,
) -> None:
    """
    Print a config item

    Args:
        label: Label name
        value: Config value
        indent: Number of indent spaces
        theme: Color theme
        logger_instance: Logger instance
    """
    if theme is None:
        theme = DEFAULT_THEME

    spaces = " " * indent
    print(f"{spaces}{theme.light_gray}│ {label}: {RESET}{theme.info}{value}{RESET}")

    if logger_instance:
        logger_instance.info(f"  - {label}: {value}")


def print_section_footer(theme: ColorTheme | None = None) -> None:
    """Print a section footer"""
    if theme is None:
        theme = DEFAULT_THEME
    print(f"{theme.gray}  {'─' * 50}{RESET}")


# ============================================================================
# Table display
# ============================================================================

def print_table(
    headers: Sequence[str],
    rows: Sequence[Sequence[str]],
    col_widths: Sequence[int] | None = None,
    indent: int = 4,
    theme: ColorTheme | None = None,
) -> None:
    """
    Print a table

    Args:
        headers: Column headers
        rows: Data rows
        col_widths: Column widths (optional)
        indent: Number of indent spaces
        theme: Color theme
    """
    if theme is None:
        theme = DEFAULT_THEME

    spaces = " " * indent

    # Compute column widths
    if col_widths is None:
        col_widths = []
        for i, header in enumerate(headers):
            max_width = get_display_width(header)
            for row in rows:
                if i < len(row):
                    max_width = max(max_width, get_display_width(str(row[i])))
            col_widths.append(max_width + 2)

    # Separator line
    separator = "+" + "+".join("-" * w for w in col_widths) + "+"

    # Print the table
    print(f"{spaces}{theme.white}{BOLD}{separator}{RESET}")

    # Header row
    header_row = "|"
    for i, header in enumerate(headers):
        padded = pad_to_width(f" {header}", col_widths[i])
        header_row += padded + "|"
    print(f"{spaces}{theme.white}{BOLD}{header_row}{RESET}")
    print(f"{spaces}{theme.white}{BOLD}{separator}{RESET}")

    # Data rows
    for row in rows:
        data_row = "|"
        for i, col_width in enumerate(col_widths):
            value = str(row[i]) if i < len(row) else ""
            padded = pad_to_width(f" {value}", col_width)
            data_row += f"{theme.light_gray}{padded}{RESET}|"
        print(f"{spaces}{theme.white}{data_row}{RESET}")

    print(f"{spaces}{theme.white}{BOLD}{separator}{RESET}")


# ============================================================================
# Status display
# ============================================================================

@dataclass
class StatusItem:
    """Status item"""
    name: str
    status: str
    is_success: bool
    latency_ms: float | None = None
    error: str | None = None


def print_status_table(
    items: Sequence[StatusItem],
    title: str = "Status",
    indent: int = 4,
    theme: ColorTheme | None = None,
) -> None:
    """
    Print a status table

    Args:
        items: List of status items
        title: Table title
        indent: Number of indent spaces
        theme: Color theme
    """
    if theme is None:
        theme = DEFAULT_THEME

    spaces = " " * indent
    name_width = 20
    status_width = 10
    latency_width = 15
    total_width = name_width + status_width + latency_width + 2

    # Table header
    print(f"\n{spaces}{theme.white}{BOLD}+{'-' * name_width}+{'-' * status_width}+{'-' * latency_width}+{RESET}")
    title_padding = (total_width - len(title)) // 2
    print(f"{spaces}{theme.white}{BOLD}|{' ' * title_padding}{title}{' ' * (total_width - title_padding - len(title))}|{RESET}")
    print(f"{spaces}{theme.white}{BOLD}+{'-' * name_width}+{'-' * status_width}+{'-' * latency_width}+{RESET}")

    # Data rows
    for item in items:
        name_padded = f" {item.name}".ljust(name_width)
        status_color = theme.success if item.is_success else theme.error
        status_text = "[OK]" if item.is_success else "[FAIL]"
        status_padded = status_text.center(status_width)

        if item.latency_ms is not None:
            latency_str = f" {item.latency_ms:.2f}ms"
        else:
            latency_str = " -"
        latency_padded = latency_str.ljust(latency_width)

        print(
            f"{spaces}{theme.white}|{RESET}"
            f"{theme.light_gray}{name_padded}{RESET}"
            f"{theme.white}|{RESET}"
            f"{status_color}{BOLD}{status_padded}{RESET}"
            f"{theme.white}|{RESET}"
            f"{theme.gray}{latency_padded}{RESET}"
            f"{theme.white}|{RESET}"
        )

        # Error message
        if item.error:
            error_padded = f" -> {item.error[:total_width - 6]}".ljust(total_width)
            print(f"{spaces}{theme.white}|{RESET}{theme.error}{error_padded}{RESET}{theme.white}|{RESET}")

    # Table footer
    print(f"{spaces}{theme.white}{BOLD}+{'-' * name_width}+{'-' * status_width}+{'-' * latency_width}+{RESET}")


# ============================================================================
# Progress display
# ============================================================================

def print_info_line(
    content: str,
    icon: str = "├─",
    theme: ColorTheme | None = None,
) -> None:
    """Print an info line"""
    if theme is None:
        theme = DEFAULT_THEME
    print(f"      {theme.light_gray}{icon} {content}{RESET}")


def print_success_line(content: str, theme: ColorTheme | None = None) -> None:
    """Print a success line"""
    if theme is None:
        theme = DEFAULT_THEME
    print(f"      {theme.light_gray}└─ {theme.success}✓ {content}{RESET}")


def print_error_line(content: str, theme: ColorTheme | None = None) -> None:
    """Print an error line"""
    if theme is None:
        theme = DEFAULT_THEME
    print(f"      {theme.light_gray}└─ {theme.error}✗ {content}{RESET}")


def print_status_box(
    status: str,
    message: str,
    sub_message: str | None = None,
    is_success: bool | None = None,
    theme: ColorTheme | None = None,
) -> None:
    """
    Print a status box

    Args:
        status: Status label
        message: Main message
        sub_message: Secondary message
        is_success: Whether successful (used to determine the color)
        theme: Color theme
    """
    if theme is None:
        theme = DEFAULT_THEME

    width = 56
    indent = 4
    spaces = " " * indent

    # Determine the color
    if is_success is True:
        color = theme.success
    elif is_success is False:
        color = theme.error
    else:
        color = theme.warning

    print(f"\n{spaces}{color}{BOLD}+{'=' * width}+{RESET}")
    print(f"{spaces}{color}{BOLD}|{status:^{width}}|{RESET}")
    if sub_message:
        print(f"{spaces}{color}{BOLD}|{sub_message:^{width}}|{RESET}")
    print(f"{spaces}{color}{BOLD}+{'=' * width}+{RESET}")
