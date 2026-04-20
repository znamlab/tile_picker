# Tile Selector

A GUI tool for selecting tiles without tissue in large-scale epifluorescence imaging experiments.

## Overview

Tile Selector provides an intuitive interface for reviewing multi-tile regions of interest (ROIs) and marking tiles that do not contain tissue. The tool automatically stitches individual tile images into composite ROI images, allowing you to click directly on tiles to toggle their tissue status. This is useful for optimizing subsequent imaging rounds by skipping empty tiles.

## Features

- **Automatic Image Stitching**: Combines individual tile images into composite ROI views
- **Interactive Selection**: Click tiles directly on the stitched image to toggle tissue status
- **Visual Feedback**: Red borders highlight tiles marked as "no tissue"
- **Hybrid Caching**: Caches stitched images for faster navigation
- **Persistent Storage**: Saves selections to JSON for use in downstream workflows
- **ROI Navigation**: Easily navigate between multiple ROIs
- **Flexible Data Path**: Specify data directory via command line or GUI dialog

## Installation

### Requirements

- Python 3.8 or higher
- pip

### Install from Source

1. Clone or download the repository
2. Navigate to the project directory:
   ```bash
   cd /Users/znamenp/code/tile_picker
   ```
3. Install in editable mode:
   ```bash
   pip install -e .
   ```

This will install all dependencies and create the `tile-selector` command.

## Usage

### Launch GUI

**With folder dialog (recommended for first use):**
```bash
tile-selector
```
A dialog will prompt you to select the data directory containing your tile images.

**With data path specified:**
```bash
tile-selector --data-path /path/to/your/data/downsampled_tiles
```

**Disable tile flipping:**
```bash
tile-selector --data-path /path/to/your/data/downsampled_tiles --no-flip
```

**Adjust normalization percentile:**
```bash
tile-selector --data-path /path/to/your/data/downsampled_tiles --percentile 95.0
```

> **Note:** By default, tiles are flipped horizontally (left-right) before stitching. Use `--no-flip` to disable this behavior if your tiles are already correctly oriented.

> **Note:** Image normalization uses the 99th percentile by default to handle outliers. Adjust with `--percentile` (0-100) for different contrast. Lower values (e.g., 95) increase contrast; higher values (e.g., 99.9) preserve more dynamic range.

### File Format

The tool expects tile images with the following naming convention:
```
<ACQUISITION_NAME>_MMStack_<ROI>-Pos<TILE_X>_<TILE_Y>_max_downsampled.tif
```

**Example:**
```
barcodes_round_3_1_MMStack_25-Pos000_004_max_downsampled.tif
```

This represents:
- Acquisition: `barcodes_round_3_1`
- ROI: `25`
- Tile position: `(0, 4)` (X=0, Y=4)

### GUI Controls

- **Previous/Next ROI Buttons**: Navigate between ROIs
- **Change Data Path**: Select a different data directory
- **Click on Image**: Toggle tissue status for the clicked tile
- **Save Selections**: Save current selections to JSON file
- **Window Close**: Prompts to save before closing

### Output Format

Selections are saved to `tile_selections.json` in the data directory. The file contains only tiles marked as "no tissue" (all other tiles default to having tissue).

#### JSON Format Specification

**File Location:** `<data_directory>/tile_selections.json`

**Structure:** JSON array of objects, where each object represents a tile without tissue.

**Field Specifications:**

| Field | Type | Description | Example |
|-------|------|-------------|---------|
| `roi` | integer | ROI number extracted from filename | `25` |
| `tile_x` | integer | Tile X coordinate (0-indexed) | `0` |
| `tile_y` | integer | Tile Y coordinate (0-indexed) | `4` |

**Important Notes:**
- **Only tiles WITHOUT tissue are saved** - if a tile is not in this file, it is assumed to have tissue
- Coordinates are 0-indexed and match the filename pattern `Pos<TILE_X>_<TILE_Y>`
- The file is regenerated completely on each save (previous contents are replaced)
- Empty array `[]` means all tiles have tissue

**Example JSON:**
```json
[
  {
    "roi": 25,
    "tile_x": 0,
    "tile_y": 4
  },
  {
    "roi": 25,
    "tile_x": 2,
    "tile_y": 3
  },
  {
    "roi": 26,
    "tile_x": 1,
    "tile_y": 1
  }
]
```

**Using the Output:**

To check if a specific tile should be skipped in downstream processing:

```python
import json

# Load selections
with open('tile_selections.json', 'r') as f:
    no_tissue_tiles = json.load(f)

# Check if a tile should be skipped
def should_skip_tile(roi, tile_x, tile_y):
    return any(
        t['roi'] == roi and t['tile_x'] == tile_x and t['tile_y'] == tile_y
        for t in no_tissue_tiles
    )

# Example usage
if should_skip_tile(25, 0, 4):
    print("Skip this tile - no tissue")
```

### Cache Directory

Stitched images are cached in a `.cache/` subdirectory within your data directory:
```
/path/to/data/
├── .cache/
│   ├── roi_25_stitched.png
│   ├── roi_26_stitched.png
│   └── ...
├── tile_selections.json
└── <your TIF files>
```

You can safely delete the `.cache/` directory if you need to regenerate stitched images.

## Workflow

1. **Launch the application** with or without specifying the data path
2. **Review the first ROI** - the stitched image will be displayed with all tiles defaulting to "has tissue"
3. **Click on tiles** that do not contain tissue - they will be highlighted with a red border
4. **Navigate to next ROI** using the "Next ROI" button
5. **Repeat** for all ROIs
6. **Save selections** using the "Save Selections" button
7. **Use the JSON file** in your downstream analysis/imaging pipeline to skip tiles without tissue

## Development

### Project Structure

```
tile_picker/
├── pyproject.toml          # Package configuration
├── README.md               # This file
└── src/
    └── tile_selector/
        ├── __init__.py     # Package initialization
        ├── __main__.py     # CLI entry point
        ├── gui.py          # Main GUI application
        ├── file_parser.py  # File scanning and parsing
        ├── stitcher.py     # Image stitching and caching
        └── data_model.py   # Data model and JSON I/O
```

### Dependencies

- **customtkinter**: Modern GUI framework
- **Pillow**: Image processing
- **tifffile**: Scientific TIF file support
- **numpy**: Array operations

## Troubleshooting

### No files found
Ensure your TIF files follow the expected naming pattern and are in the selected directory.

### Image loading errors
The tool supports both standard and scientific TIF formats. If a tile fails to load, it will be displayed as a black placeholder and a warning will be printed to the console.

### Cache issues
If stitched images appear corrupted, delete the `.cache/` directory and restart the application.

## License

This project is provided as-is for research use.

## Version

Current version: 0.1.0
