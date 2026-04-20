"""Data model for tracking tile tissue status."""

import json
from pathlib import Path
from typing import Dict, Set, Tuple, Optional


class TileDataModel:
    """Manages tile tissue status across ROIs."""

    def __init__(self, roi_data: Dict[int, Dict]):
        """
        Initialize data model.

        Args:
            roi_data: Dictionary from file_parser.scan_data_directory
        """
        self.roi_data = roi_data

        # Track tiles WITHOUT tissue (default is WITH tissue)
        # Structure: {roi: {(tile_x, tile_y), ...}}
        self.no_tissue_tiles: Dict[int, Set[Tuple[int, int]]] = {
            roi: set() for roi in roi_data.keys()
        }

    def toggle_tissue(self, roi: int, tile_x: int, tile_y: int) -> bool:
        """
        Toggle tissue status for a tile.

        Args:
            roi: ROI number
            tile_x: Tile X coordinate
            tile_y: Tile Y coordinate

        Returns:
            New tissue status (True if has tissue, False if no tissue)
        """
        if roi not in self.no_tissue_tiles:
            self.no_tissue_tiles[roi] = set()

        tile_coords = (tile_x, tile_y)

        if tile_coords in self.no_tissue_tiles[roi]:
            # Currently marked as no tissue, toggle to has tissue
            self.no_tissue_tiles[roi].remove(tile_coords)
            return True
        else:
            # Currently has tissue, toggle to no tissue
            self.no_tissue_tiles[roi].add(tile_coords)
            return False

    def has_tissue(self, roi: int, tile_x: int, tile_y: int) -> bool:
        """
        Check if a tile has tissue.

        Args:
            roi: ROI number
            tile_x: Tile X coordinate
            tile_y: Tile Y coordinate

        Returns:
            True if tile has tissue, False otherwise
        """
        if roi not in self.no_tissue_tiles:
            return True

        return (tile_x, tile_y) not in self.no_tissue_tiles[roi]

    def get_no_tissue_tiles(self, roi: int) -> Set[Tuple[int, int]]:
        """
        Get set of tiles without tissue for a given ROI.

        Args:
            roi: ROI number

        Returns:
            Set of (tile_x, tile_y) tuples for tiles without tissue
        """
        return self.no_tissue_tiles.get(roi, set())

    def get_stats_for_roi(self, roi: int) -> Tuple[int, int]:
        """
        Get tile statistics for an ROI.

        Args:
            roi: ROI number

        Returns:
            Tuple of (no_tissue_count, total_count)
        """
        if roi not in self.roi_data:
            return (0, 0)

        total_count = len(self.roi_data[roi]["tiles"])
        no_tissue_count = len(self.no_tissue_tiles.get(roi, set()))

        return (no_tissue_count, total_count)

    def get_tile_from_coords(
        self, roi: int, click_x: int, click_y: int, image_width: int, image_height: int
    ) -> Optional[Tuple[int, int]]:
        """
        Map click coordinates on stitched image to tile coordinates.

        Args:
            roi: ROI number
            click_x: X coordinate of click on stitched image
            click_y: Y coordinate of click on stitched image
            image_width: Width of stitched image in pixels
            image_height: Height of stitched image in pixels

        Returns:
            Tuple of (tile_x, tile_y) or None if click is outside valid tiles
        """
        if roi not in self.roi_data:
            return None

        grid_width, grid_height = self.roi_data[roi]["grid_dims"]

        # Calculate tile dimensions in pixels
        tile_width_px = image_width / grid_width
        tile_height_px = image_height / grid_height

        # Calculate which tile was clicked
        tile_x = int(click_x / tile_width_px)
        tile_y = int(click_y / tile_height_px)

        # Validate tile exists in the data
        if (tile_x, tile_y) in self.roi_data[roi]["tiles"]:
            return (tile_x, tile_y)

        return None

    def save_to_json(self, filepath: str):
        """
        Save tile selections to JSON file.
        Only saves tiles marked as "no tissue" (exceptions only).

        Args:
            filepath: Path to JSON file
        """
        # Convert to list format for JSON
        data = []
        for roi, tiles in self.no_tissue_tiles.items():
            for tile_x, tile_y in tiles:
                data.append({"roi": roi, "tile_x": tile_x, "tile_y": tile_y})

        with open(filepath, "w") as f:
            json.dump(data, f, indent=2)

    def load_from_json(self, filepath: str):
        """
        Load tile selections from JSON file.

        Args:
            filepath: Path to JSON file
        """
        json_path = Path(filepath)

        if not json_path.exists():
            return

        with open(filepath, "r") as f:
            data = json.load(f)

        # Clear existing data
        self.no_tissue_tiles = {roi: set() for roi in self.roi_data.keys()}

        # Load no-tissue tiles
        for entry in data:
            roi = entry["roi"]
            tile_x = entry["tile_x"]
            tile_y = entry["tile_y"]

            if roi in self.no_tissue_tiles:
                self.no_tissue_tiles[roi].add((tile_x, tile_y))
