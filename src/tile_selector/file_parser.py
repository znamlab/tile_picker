"""File discovery and parsing for tile images."""

import re
from pathlib import Path
from typing import Dict, Tuple, List


def parse_filename(filename: str) -> Tuple[str, int, int, int]:
    """
    Parse tile filename to extract ROI and tile coordinates.

    Expected format: <ACQUISITION_NAME>_MMStack_<ROI>-Pos<TILE_X>_<TILE_Y>_max_downsampled.tif
    Example: barcodes_round_3_1_MMStack_25-Pos000_004_max_downsampled.tif

    Args:
        filename: The filename to parse

    Returns:
        Tuple of (acquisition_name, roi, tile_x, tile_y)

    Raises:
        ValueError: If filename doesn't match expected pattern
    """
    pattern = r"^(.+)_MMStack_(\d+)-Pos(\d+)_(\d+)_max_downsampled\.tif$"
    match = re.match(pattern, filename)

    if not match:
        raise ValueError(f"Filename '{filename}' does not match expected pattern")

    acquisition_name = match.group(1)
    roi = int(match.group(2))
    tile_x = int(match.group(3))
    tile_y = int(match.group(4))

    return acquisition_name, roi, tile_x, tile_y


def scan_data_directory(data_path: str) -> Dict[int, Dict]:
    """
    Scan directory for downsampled tile images and organize by ROI.

    Args:
        data_path: Path to directory containing tile images

    Returns:
        Dictionary mapping ROI number to:
        {
            'tiles': {(tile_x, tile_y): filepath},
            'grid_dims': (width, height),
            'acquisition_name': str
        }
    """
    data_dir = Path(data_path)

    if not data_dir.exists():
        raise FileNotFoundError(f"Data directory not found: {data_path}")

    # Find all matching TIF files
    pattern = "*_max_downsampled.tif"
    tif_files = list(data_dir.glob(pattern))

    if not tif_files:
        raise ValueError(f"No files matching pattern '{pattern}' found in {data_path}")

    # Organize tiles by ROI
    roi_data = {}

    for tif_path in tif_files:
        try:
            acquisition_name, roi, tile_x, tile_y = parse_filename(tif_path.name)

            # Initialize ROI data if first tile for this ROI
            if roi not in roi_data:
                roi_data[roi] = {
                    "tiles": {},
                    "acquisition_name": acquisition_name,
                    "max_x": 0,
                    "max_y": 0,
                }

            # Store tile info
            roi_data[roi]["tiles"][(tile_x, tile_y)] = str(tif_path)

            # Track maximum coordinates to infer grid dimensions
            roi_data[roi]["max_x"] = max(roi_data[roi]["max_x"], tile_x)
            roi_data[roi]["max_y"] = max(roi_data[roi]["max_y"], tile_y)

        except ValueError as e:
            print(f"Warning: Skipping file {tif_path.name}: {e}")
            continue

    # Calculate grid dimensions for each ROI (add 1 since coordinates are 0-indexed)
    for roi in roi_data:
        grid_width = roi_data[roi]["max_x"] + 1
        grid_height = roi_data[roi]["max_y"] + 1
        roi_data[roi]["grid_dims"] = (grid_width, grid_height)

        # Clean up temporary max tracking
        del roi_data[roi]["max_x"]
        del roi_data[roi]["max_y"]

    return roi_data


def get_sorted_rois(roi_data: Dict[int, Dict]) -> List[int]:
    """
    Get sorted list of ROI numbers.

    Args:
        roi_data: Dictionary from scan_data_directory

    Returns:
        Sorted list of ROI numbers
    """
    return sorted(roi_data.keys())
