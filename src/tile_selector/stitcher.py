"""Image stitching and overlay rendering."""

import hashlib
from pathlib import Path
from typing import Dict, Set, Tuple, Optional

import numpy as np
from PIL import Image, ImageDraw
import tifffile


def load_tile_image(filepath: str, flip_horizontal: bool = True) -> np.ndarray:
    """
    Load a tile image from TIF file.

    Args:
        filepath: Path to TIF file
        flip_horizontal: If True, flip image horizontally (left-right)

    Returns:
        Image as numpy array
    """
    try:
        # Try loading with tifffile (handles scientific TIF formats)
        img = tifffile.imread(filepath)

        # If multi-frame, take first frame
        if img.ndim == 3 and img.shape[0] > 1:
            img = img[0]

        # Flip horizontally if requested
        if flip_horizontal:
            img = np.fliplr(img)

        return img
    except Exception:
        # Fallback to PIL
        with Image.open(filepath) as pil_img:
            img_array = np.array(pil_img)
            if flip_horizontal:
                img_array = np.fliplr(img_array)
            return img_array


def normalize_image(img: np.ndarray, percentile: float = 99.0) -> np.ndarray:
    """
    Normalize image to 0-255 range for display using percentile clipping.

    Args:
        img: Input image array
        percentile: Upper percentile for normalization (default: 99.0)

    Returns:
        Normalized image as uint8
    """
    if img.dtype == np.uint8:
        return img

    # Use percentile for normalization to handle outliers
    img_min = np.percentile(img, 0)
    img_max = np.percentile(img, percentile)

    if img_max > img_min:
        # Clip values to percentile range before normalizing
        img_clipped = np.clip(img, img_min, img_max)
        normalized = ((img_clipped - img_min) / (img_max - img_min) * 255).astype(
            np.uint8
        )
    else:
        normalized = np.zeros_like(img, dtype=np.uint8)

    return normalized


def create_stitched_image(
    roi_data: Dict,
    roi: int,
    max_size: int = 1200,
    flip_tiles: bool = True,
    percentile: float = 99.0,
) -> Tuple[Image.Image, Tuple[int, int]]:
    """
    Stitch tiles into a single composite image for an ROI.

    Args:
        roi_data: Dictionary from file_parser.scan_data_directory
        roi: ROI number to stitch
        max_size: Maximum dimension (width or height) for the stitched image
        flip_tiles: If True, flip tiles horizontally before stitching (default)
        percentile: Upper percentile for normalization (default: 99.0)

    Returns:
        Tuple of (stitched PIL Image, original_dimensions before downsampling)
    """
    if roi not in roi_data:
        raise ValueError(f"ROI {roi} not found in data")

    tiles = roi_data[roi]["tiles"]
    grid_width, grid_height = roi_data[roi]["grid_dims"]

    # Load a sample tile to get dimensions
    sample_tile_path = next(iter(tiles.values()))
    sample_img = load_tile_image(sample_tile_path, flip_horizontal=flip_tiles)

    # Handle grayscale vs RGB
    if sample_img.ndim == 2:
        tile_height, tile_width = sample_img.shape
        channels = 1
    else:
        tile_height, tile_width = sample_img.shape[:2]
        channels = sample_img.shape[2] if sample_img.ndim == 3 else 1

    # Create full-resolution stitched array
    full_height = grid_height * tile_height
    full_width = grid_width * tile_width

    # Use float32 for accumulation to preserve dynamic range before normalization
    if channels == 1:
        stitched_array = np.zeros((full_height, full_width), dtype=np.float32)
    else:
        stitched_array = np.zeros((full_height, full_width, channels), dtype=np.float32)

    # Place each tile in the grid (without normalization)
    for (tile_x, tile_y), tile_path in tiles.items():
        try:
            tile_img = load_tile_image(tile_path, flip_horizontal=flip_tiles)
            # Convert to float32 to preserve dynamic range
            if tile_img.dtype != np.float32:
                tile_img = tile_img.astype(np.float32)

            # Calculate position in stitched image
            y_start = tile_y * tile_height
            y_end = y_start + tile_height
            x_start = tile_x * tile_width
            x_end = x_start + tile_width

            # Place tile
            if tile_img.shape[:2] == (tile_height, tile_width):
                stitched_array[y_start:y_end, x_start:x_end] = tile_img
            else:
                print(f"Warning: Tile {tile_path} has unexpected dimensions, skipping")

        except Exception as e:
            print(f"Warning: Failed to load tile {tile_path}: {e}")
            # Leave as black/placeholder
            continue

    # Normalize the entire stitched array
    stitched_array = normalize_image(stitched_array, percentile=percentile)

    # Convert to PIL Image
    if channels == 1:
        stitched_pil = Image.fromarray(stitched_array, mode="L")
        # Convert grayscale to RGB for overlay drawing
        stitched_pil = stitched_pil.convert("RGB")
    else:
        stitched_pil = Image.fromarray(stitched_array, mode="RGB")

    # Downsample if needed
    original_dims = (full_width, full_height)

    if max(full_width, full_height) > max_size:
        # Calculate scaling factor
        scale = max_size / max(full_width, full_height)
        new_width = int(full_width * scale)
        new_height = int(full_height * scale)

        stitched_pil = stitched_pil.resize((new_width, new_height), Image.LANCZOS)

    return stitched_pil, original_dims


def draw_tile_overlays(
    image: Image.Image,
    grid_dims: Tuple[int, int],
    no_tissue_tiles: Set[Tuple[int, int]],
    border_width: int = 3,
    border_color: str = "red",
) -> Image.Image:
    """
    Draw borders around tiles marked as "no tissue".

    Args:
        image: Base stitched image
        grid_dims: (grid_width, grid_height) tuple
        no_tissue_tiles: Set of (tile_x, tile_y) coordinates to mark
        border_width: Width of border in pixels
        border_color: Color of border

    Returns:
        Image with overlays drawn
    """
    # Create a copy to draw on
    overlay_image = image.copy()
    draw = ImageDraw.Draw(overlay_image)

    grid_width, grid_height = grid_dims
    img_width, img_height = image.size

    # Calculate tile dimensions in pixels
    tile_width_px = img_width / grid_width
    tile_height_px = img_height / grid_height

    # Draw border for each no-tissue tile
    for tile_x, tile_y in no_tissue_tiles:
        # Calculate tile boundaries
        x1 = int(tile_x * tile_width_px)
        y1 = int(tile_y * tile_height_px)
        x2 = int((tile_x + 1) * tile_width_px)
        y2 = int((tile_y + 1) * tile_height_px)

        # Draw rectangle border
        for i in range(border_width):
            draw.rectangle(
                [x1 + i, y1 + i, x2 - i, y2 - i], outline=border_color, width=1
            )

    return overlay_image


def get_cache_path(data_path: str, roi: int) -> Path:
    """
    Get cache file path for a stitched ROI image.

    Args:
        data_path: Base data directory
        roi: ROI number

    Returns:
        Path to cache file
    """
    cache_dir = Path(data_path) / ".cache"
    cache_dir.mkdir(exist_ok=True)

    return cache_dir / f"roi_{roi}_stitched.png"


def clear_cache(data_path: str):
    """
    Clear all cached stitched images.

    Args:
        data_path: Base data directory
    """
    cache_dir = Path(data_path) / ".cache"
    if cache_dir.exists():
        import shutil

        shutil.rmtree(cache_dir)
        print(f"Cleared cache directory: {cache_dir}")


def load_or_create_stitched_image(
    roi_data: Dict,
    roi: int,
    data_path: str,
    force_regenerate: bool = False,
    max_size: int = 1200,
    flip_tiles: bool = True,
    percentile: float = 99.0,
) -> Tuple[Image.Image, Tuple[int, int]]:
    """
    Load stitched image from cache or create it if needed.

    Args:
        roi_data: Dictionary from file_parser.scan_data_directory
        roi: ROI number
        data_path: Base data directory path
        force_regenerate: If True, regenerate even if cache exists
        max_size: Maximum dimension for stitched image
        flip_tiles: If True, flip tiles horizontally before stitching (default)
        percentile: Upper percentile for normalization (default: 99.0)

    Returns:
        Tuple of (stitched PIL Image, original_dimensions)
    """
    cache_path = get_cache_path(data_path, roi)

    # Check if cache exists and is valid
    if not force_regenerate and cache_path.exists():
        try:
            cached_image = Image.open(cache_path)
            # Original dimensions stored in image info if available
            # For now, we'll recalculate from grid
            tiles = roi_data[roi]["tiles"]
            sample_tile_path = next(iter(tiles.values()))
            sample_img = load_tile_image(sample_tile_path, flip_horizontal=flip_tiles)

            if sample_img.ndim == 2:
                tile_height, tile_width = sample_img.shape
            else:
                tile_height, tile_width = sample_img.shape[:2]

            grid_width, grid_height = roi_data[roi]["grid_dims"]
            original_dims = (grid_width * tile_width, grid_height * tile_height)

            return cached_image, original_dims
        except Exception as e:
            print(f"Warning: Failed to load cached image: {e}, regenerating...")

    # Generate stitched image
    stitched_image, original_dims = create_stitched_image(
        roi_data, roi, max_size, flip_tiles, percentile
    )

    # Save to cache
    try:
        stitched_image.save(cache_path, "PNG")
    except Exception as e:
        print(f"Warning: Failed to save cache: {e}")

    return stitched_image, original_dims
