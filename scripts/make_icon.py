"""
Draws the app icon and saves it as assets/app.ico and app/static/favicon.png.

The icon is a rounded square with a blue-to-teal gradient and two white
arrows that point in opposite directions: things go both ways between devices.
The blue is the same as --accent in app/static/style.css.
It is drawn with plain Python, so no image library is needed. An .ico file
holds the same picture in several sizes; Windows picks the size it needs
(16 px in lists, 256 px on a large desktop). The web page uses the PNG as
its tab icon (favicon).

The finished files are kept with the project, so this script only needs to
run again when the icon should change:
    .venv\\Scripts\\python.exe scripts\\make_icon.py
"""

import math
import struct
import zlib
from pathlib import Path

PROJECT_FOLDER = Path(__file__).resolve().parent.parent
ICON_PATH = PROJECT_FOLDER / "assets" / "app.ico"
FAVICON_PATH = PROJECT_FOLDER / "app" / "static" / "favicon.png"

ICON_SIZES_IN_PIXELS = [16, 24, 32, 48, 64, 128, 256]
# The browser tab icon does not need the largest size.
FAVICON_SIZE_IN_PIXELS = 64
# Each pixel is measured at SAMPLES_PER_SIDE x SAMPLES_PER_SIDE points, so the
# edges are smooth (anti-aliased) instead of jagged.
SAMPLES_PER_SIDE = 4

# The start color is --accent in app/static/style.css.
GRADIENT_START_COLOR = (0x25, 0x63, 0xEB)
GRADIENT_END_COLOR = (0x14, 0xB8, 0xA6)
ARROW_COLOR = (255, 255, 255)

# Shapes are described on a 1 x 1 square; (0, 0) is the top left corner.
SQUARE_MARGIN = 0.04
SQUARE_CORNER_RADIUS = 0.22
ARROW_STROKE_WIDTH = 0.085
# Two arrows drawn on a 24 x 24 grid: the top one points right, the bottom one left.
# Each pair of points is one stroke (a line with round ends).
ARROW_GRID_SIZE = 24
ARROW_STROKES_IN_GRID_UNITS = [
    ((4.5, 8), (19.5, 8)),
    ((15.5, 4), (19.5, 8)),
    ((15.5, 12), (19.5, 8)),
    ((19.5, 16), (4.5, 16)),
    ((8.5, 12), (4.5, 16)),
    ((8.5, 20), (4.5, 16)),
]
ARROW_SCALE = 0.72  # How much of the square the 24 x 24 drawing fills.

PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"
PNG_COLOR_TYPE_RGBA = 6
ICO_LARGEST_SIZE_STORED_AS_ZERO = 256
FULLY_OPAQUE = 255


def convert_grid_point(grid_point):
    """Move a point of the 24 x 24 drawing onto the 1 x 1 square, centered."""
    offset = (1 - ARROW_SCALE) / 2
    return tuple(offset + coordinate / ARROW_GRID_SIZE * ARROW_SCALE for coordinate in grid_point)


ARROW_STROKES = [(convert_grid_point(start), convert_grid_point(end)) for start, end in ARROW_STROKES_IN_GRID_UNITS]


def is_inside_rounded_square(x, y):
    low_edge = SQUARE_MARGIN
    high_edge = 1 - SQUARE_MARGIN
    if not (low_edge <= x <= high_edge and low_edge <= y <= high_edge):
        return False
    # Find the nearest point of the square's "inner" part; at the corners,
    # a point counts only when it is within the corner radius of that point.
    nearest_x = min(max(x, low_edge + SQUARE_CORNER_RADIUS), high_edge - SQUARE_CORNER_RADIUS)
    nearest_y = min(max(y, low_edge + SQUARE_CORNER_RADIUS), high_edge - SQUARE_CORNER_RADIUS)
    return math.hypot(x - nearest_x, y - nearest_y) <= SQUARE_CORNER_RADIUS


def distance_to_stroke(x, y, stroke):
    (start_x, start_y), (end_x, end_y) = stroke
    stroke_x, stroke_y = end_x - start_x, end_y - start_y
    length_squared = stroke_x * stroke_x + stroke_y * stroke_y
    # How far along the stroke the nearest point is, from 0 (start) to 1 (end).
    position = ((x - start_x) * stroke_x + (y - start_y) * stroke_y) / length_squared
    position = min(max(position, 0), 1)
    nearest_x = start_x + position * stroke_x
    nearest_y = start_y + position * stroke_y
    return math.hypot(x - nearest_x, y - nearest_y)


def is_on_arrow(x, y):
    half_width = ARROW_STROKE_WIDTH / 2
    return any(distance_to_stroke(x, y, stroke) <= half_width for stroke in ARROW_STROKES)


def gradient_color_at(x, y):
    # The gradient runs from the top left corner to the bottom right.
    amount = min(max((x + y) / 2, 0), 1)
    return tuple(
        round(start + (end - start) * amount)
        for start, end in zip(GRADIENT_START_COLOR, GRADIENT_END_COLOR)
    )


def draw_pixel(pixel_x, pixel_y, size_in_pixels):
    """Return the (red, green, blue, alpha) color of one pixel."""
    square_hits = 0
    arrow_hits = 0
    for sample_row in range(SAMPLES_PER_SIDE):
        for sample_column in range(SAMPLES_PER_SIDE):
            x = (pixel_x + (sample_column + 0.5) / SAMPLES_PER_SIDE) / size_in_pixels
            y = (pixel_y + (sample_row + 0.5) / SAMPLES_PER_SIDE) / size_in_pixels
            if is_inside_rounded_square(x, y):
                square_hits += 1
                if is_on_arrow(x, y):
                    arrow_hits += 1
    if square_hits == 0:
        return (0, 0, 0, 0)
    center_x = (pixel_x + 0.5) / size_in_pixels
    center_y = (pixel_y + 0.5) / size_in_pixels
    background = gradient_color_at(center_x, center_y)
    arrow_share = arrow_hits / square_hits
    color = tuple(round(back + (front - back) * arrow_share) for back, front in zip(background, ARROW_COLOR))
    alpha = round(FULLY_OPAQUE * square_hits / SAMPLES_PER_SIDE ** 2)
    return color + (alpha,)


def draw_icon_rows(size_in_pixels):
    rows = []
    for pixel_y in range(size_in_pixels):
        row = bytearray()
        for pixel_x in range(size_in_pixels):
            row.extend(draw_pixel(pixel_x, pixel_y, size_in_pixels))
        rows.append(bytes(row))
    return rows


def make_png_chunk(chunk_type, chunk_data):
    checksum = zlib.crc32(chunk_type + chunk_data)
    return struct.pack(">I", len(chunk_data)) + chunk_type + chunk_data + struct.pack(">I", checksum)


def encode_png(rows, size_in_pixels):
    bit_depth = 8
    header = struct.pack(">IIBBBBB", size_in_pixels, size_in_pixels, bit_depth, PNG_COLOR_TYPE_RGBA, 0, 0, 0)
    # Each row starts with a "filter type" byte; 0 means the row is stored as it is.
    raw_image = b"".join(b"\x00" + row for row in rows)
    return (
        PNG_SIGNATURE
        + make_png_chunk(b"IHDR", header)
        + make_png_chunk(b"IDAT", zlib.compress(raw_image, 9))
        + make_png_chunk(b"IEND", b"")
    )


def build_ico_file(png_images_by_size):
    """An .ico file: a short header, one directory entry per size, then the PNG pictures."""
    header_size = 6
    entry_size = 16
    icon_type = 1
    file_header = struct.pack("<HHH", 0, icon_type, len(png_images_by_size))
    entries = b""
    pictures = b""
    picture_offset = header_size + entry_size * len(png_images_by_size)
    for size_in_pixels, png_bytes in png_images_by_size:
        # The format has one byte for the size, so 256 is written as 0.
        stored_size = 0 if size_in_pixels == ICO_LARGEST_SIZE_STORED_AS_ZERO else size_in_pixels
        color_planes = 1
        bits_per_pixel = 32
        entries += struct.pack("<BBBBHHII", stored_size, stored_size, 0, 0, color_planes,
                               bits_per_pixel, len(png_bytes), picture_offset)
        pictures += png_bytes
        picture_offset += len(png_bytes)
    return file_header + entries + pictures


def main():
    png_images_by_size = []
    for size_in_pixels in ICON_SIZES_IN_PIXELS:
        print(f"Drawing {size_in_pixels} x {size_in_pixels} ...")
        png_images_by_size.append((size_in_pixels, encode_png(draw_icon_rows(size_in_pixels), size_in_pixels)))
    ICON_PATH.parent.mkdir(exist_ok=True)
    ICON_PATH.write_bytes(build_ico_file(png_images_by_size))
    # A large PNG copy is handy for checking how the icon looks.
    ICON_PATH.with_suffix(".png").write_bytes(png_images_by_size[-1][1])
    FAVICON_PATH.write_bytes(dict(png_images_by_size)[FAVICON_SIZE_IN_PIXELS])
    print(f"Saved {ICON_PATH} and {FAVICON_PATH}")


if __name__ == "__main__":
    main()
