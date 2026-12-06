"""Shared colours so the dashboard (Plotly) and the PDF (matplotlib) match.

Spending charts use ONE hue (blue): with 15+ categories, giving each its own
colour would make them impossible to tell apart. Colour is reserved for
budget *status*, and status always comes with an icon + text label.
"""

# Ink and chart chrome
INK = "#191919"            # primary text
INK_2 = "#666666"          # secondary text: axis labels, captions
GRID = "#e7e7e7"           # hairline gridlines, empty meter track
AXIS = "#c2c2c2"           # baseline / axis line
SURFACE = "#ffffff"
SURFACE_2 = "#f6f7f9"      # subtle card background

# Data colours
BLUE = "#257de0"           # main series (spending)
BLUE_LIGHT = "#9dc8f7"     # de-emphasised months in the trend chart
BUDGET_LINE = "#666666"    # budget reference line (neutral, it's context)

# Budget status (fixed meaning - never used for anything else)
STATUS_COLORS = {
    "On track": "#0aac23",
    "Near limit": "#fbb315",
    "Over budget": "#dc3c3d",
    "No budget": "#9c9c9c",
}
STATUS_ICONS = {
    "On track": "✓",
    "Near limit": "!",
    "Over budget": "✕",
    "No budget": "–",
}

FONT_FAMILY = 'system-ui, -apple-system, "Segoe UI", Roboto, sans-serif'


def hex_to_rgb(hex_color: str) -> tuple[int, int, int]:
    """'#257de0' -> (37, 125, 224). Used by the PDF builder."""
    h = hex_color.lstrip("#")
    return int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
