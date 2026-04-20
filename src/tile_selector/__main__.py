"""Entry point for tile selector application."""

import argparse
import sys
from pathlib import Path

from .gui import run_gui


def main():
    """Main entry point for the application."""
    parser = argparse.ArgumentParser(
        description="GUI tool for selecting tiles without tissue in epifluorescence imaging experiments"
    )

    parser.add_argument(
        "--data-path",
        type=str,
        default=None,
        help="Path to directory containing downsampled tile images. If not provided, a dialog will prompt for selection.",
    )

    parser.add_argument(
        "--no-flip",
        action="store_true",
        help="Disable horizontal flipping of tiles (tiles are flipped left-right by default)",
    )

    parser.add_argument(
        "--percentile",
        type=float,
        default=99.0,
        help="Upper percentile for image normalization (default: 99.0, range: 0-100)",
    )

    parser.add_argument("--version", action="version", version="tile-selector 0.1.0")

    args = parser.parse_args()

    # Validate data path if provided
    data_path = None
    if args.data_path:
        path = Path(args.data_path)
        if not path.exists():
            print(f"Error: Data path does not exist: {args.data_path}", file=sys.stderr)
            sys.exit(1)
        if not path.is_dir():
            print(
                f"Error: Data path is not a directory: {args.data_path}",
                file=sys.stderr,
            )
            sys.exit(1)
        data_path = str(path)

    # Validate percentile
    if not (0 <= args.percentile <= 100):
        print(
            f"Error: Percentile must be between 0 and 100, got {args.percentile}",
            file=sys.stderr,
        )
        sys.exit(1)

    # Run GUI
    flip_tiles = not args.no_flip
    try:
        run_gui(data_path, flip_tiles, args.percentile)
    except KeyboardInterrupt:
        print("\nApplication interrupted by user")
        sys.exit(0)
    except Exception as e:
        print(f"Error: {e}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
