"""Main GUI application."""

import tkinter as tk
from tkinter import filedialog, messagebox
from pathlib import Path
from typing import Optional

import customtkinter as ctk
from PIL import Image, ImageTk

from .file_parser import scan_data_directory, get_sorted_rois
from .data_model import TileDataModel
from .stitcher import load_or_create_stitched_image, draw_tile_overlays, clear_cache


class TileSelectorGUI(ctk.CTk):
    """Main GUI application for tile selection."""

    def __init__(
        self,
        data_path: Optional[str] = None,
        flip_tiles: bool = True,
        percentile: float = 99.0,
    ):
        """
        Initialize the GUI.

        Args:
            data_path: Optional path to data directory. If None, user will be prompted.
            flip_tiles: If True, flip tiles horizontally (default)
            percentile: Upper percentile for normalization (default: 99.0)
        """
        super().__init__()

        # Configure window
        self.title("Tile Selector")
        self.geometry("1400x900")

        # Set theme
        ctk.set_appearance_mode("dark")
        ctk.set_default_color_theme("blue")

        # Data attributes
        self.data_path: Optional[str] = None
        self.roi_data = None
        self.data_model: Optional[TileDataModel] = None
        self.current_roi: Optional[int] = None
        self.sorted_rois = []
        self.current_roi_index = 0
        self.flip_tiles = flip_tiles
        self.percentile = percentile

        # Image display attributes
        self.base_image: Optional[Image.Image] = (
            None  # Base stitched image without overlays
        )
        self.stitched_image: Optional[Image.Image] = None  # Image with overlays
        self.display_image: Optional[ImageTk.PhotoImage] = None
        self.image_original_dims: Optional[tuple] = None
        self.zoom_level = 1.0

        # Create GUI layout
        self._create_widgets()

        # Load data if path provided
        if data_path:
            self.load_data_directory(data_path)
        else:
            self.after(100, self.select_data_directory)

        # Handle window close
        self.protocol("WM_DELETE_WINDOW", self.on_closing)

    def _create_widgets(self):
        """Create all GUI widgets."""
        # Configure grid
        self.grid_rowconfigure(1, weight=1)
        self.grid_columnconfigure(0, weight=1)

        # Top panel - Navigation
        top_frame = ctk.CTkFrame(self)
        top_frame.grid(row=0, column=0, padx=10, pady=10, sticky="ew")

        # ROI navigation buttons
        self.prev_button = ctk.CTkButton(
            top_frame, text="← Previous ROI", command=self.previous_roi, width=150
        )
        self.prev_button.pack(side="left", padx=5, pady=5)

        self.roi_label = ctk.CTkLabel(
            top_frame, text="No data loaded", font=ctk.CTkFont(size=16, weight="bold")
        )
        self.roi_label.pack(side="left", padx=20, pady=5)

        self.next_button = ctk.CTkButton(
            top_frame, text="Next ROI →", command=self.next_roi, width=150
        )
        self.next_button.pack(side="left", padx=5, pady=5)

        # Spacer
        ctk.CTkLabel(top_frame, text="").pack(side="left", padx=50)

        # Change data path button
        self.change_path_button = ctk.CTkButton(
            top_frame,
            text="Change Data Path",
            command=self.select_data_directory,
            width=150,
        )
        self.change_path_button.pack(side="left", padx=5, pady=5)

        # Center panel - Image display with canvas
        center_frame = ctk.CTkFrame(self)
        center_frame.grid(row=1, column=0, padx=10, pady=10, sticky="nsew")
        center_frame.grid_rowconfigure(0, weight=1)
        center_frame.grid_columnconfigure(0, weight=1)

        # Create canvas for image display
        self.canvas = tk.Canvas(center_frame, bg="#2b2b2b", highlightthickness=0)
        self.canvas.grid(row=0, column=0, sticky="nsew")

        # Bind click event
        self.canvas.bind("<Button-1>", self.on_canvas_click)

        # Bind resize event
        self.bind("<Configure>", self.on_window_resize)

        # Bottom panel - Status and controls
        bottom_frame = ctk.CTkFrame(self)
        bottom_frame.grid(row=2, column=0, padx=10, pady=10, sticky="ew")

        self.status_label = ctk.CTkLabel(
            bottom_frame, text="Ready", font=ctk.CTkFont(size=12)
        )
        self.status_label.pack(side="left", padx=10, pady=5)

        # Spacer
        ctk.CTkLabel(bottom_frame, text="").pack(side="left", expand=True)

        # Save button
        self.save_button = ctk.CTkButton(
            bottom_frame,
            text="Save Selections",
            command=self.save_selections,
            width=150,
            fg_color="green",
            hover_color="darkgreen",
        )
        self.save_button.pack(side="right", padx=10, pady=5)

        # Initially disable navigation
        self.prev_button.configure(state="disabled")
        self.next_button.configure(state="disabled")
        self.save_button.configure(state="disabled")

    def select_data_directory(self):
        """Prompt user to select data directory."""
        directory = filedialog.askdirectory(
            title="Select Data Directory", initialdir=str(Path.home())
        )

        if directory:
            self.load_data_directory(directory)

    def load_data_directory(self, data_path: str):
        """
        Load and scan data directory.

        Args:
            data_path: Path to data directory
        """
        try:
            self.data_path = data_path

            # Clear cache on start
            self.status_label.configure(text="Clearing cache...")
            self.update()
            clear_cache(data_path)

            # Scan directory
            self.status_label.configure(text="Scanning directory...")
            self.update()

            self.roi_data = scan_data_directory(data_path)
            self.sorted_rois = get_sorted_rois(self.roi_data)

            if not self.sorted_rois:
                messagebox.showerror(
                    "No Data", "No valid tile files found in selected directory."
                )
                return

            # Initialize data model
            self.data_model = TileDataModel(self.roi_data)

            # Load existing selections if available
            selections_path = Path(data_path) / "tile_selections.json"
            if selections_path.exists():
                self.data_model.load_from_json(str(selections_path))
                self.status_label.configure(text="Loaded existing selections")

            # Display first ROI
            self.current_roi_index = 0
            self.current_roi = self.sorted_rois[0]
            self.display_roi(self.current_roi)

            # Enable controls
            self.prev_button.configure(state="normal")
            self.next_button.configure(state="normal")
            self.save_button.configure(state="normal")

            self.status_label.configure(
                text=f"Loaded {len(self.sorted_rois)} ROIs from {data_path}"
            )

        except Exception as e:
            messagebox.showerror("Error", f"Failed to load data directory:\n{str(e)}")
            self.status_label.configure(text="Error loading data")

    def display_roi(self, roi: int):
        """
        Display stitched image for an ROI.

        Args:
            roi: ROI number to display
        """
        if not self.roi_data or not self.data_model:
            return

        try:
            self.status_label.configure(text=f"Loading ROI {roi}...")
            self.update()

            # Load or create stitched image
            base_image, original_dims = load_or_create_stitched_image(
                self.roi_data,
                roi,
                self.data_path,
                flip_tiles=self.flip_tiles,
                percentile=self.percentile,
            )

            self.image_original_dims = original_dims
            self.base_image = base_image

            # Resize and display
            self.resize_and_display_image()

            # Update labels
            roi_idx = self.sorted_rois.index(roi)
            total_rois = len(self.sorted_rois)
            self.roi_label.configure(text=f"ROI {roi} ({roi_idx + 1}/{total_rois})")

            # Update status
            no_tissue_count, total_count = self.data_model.get_stats_for_roi(roi)
            self.status_label.configure(
                text=f"ROI {roi}: {no_tissue_count}/{total_count} tiles marked without tissue"
            )

        except Exception as e:
            messagebox.showerror("Error", f"Failed to display ROI {roi}:\n{str(e)}")

    def resize_and_display_image(self):
        """Resize image to fit canvas and display with overlays."""
        if not self.base_image or not self.data_model or not self.current_roi:
            return

        # Get canvas dimensions
        self.update_idletasks()  # Ensure geometry is updated
        canvas_width = self.canvas.winfo_width()
        canvas_height = self.canvas.winfo_height()

        # Use minimum size if canvas not yet rendered
        if canvas_width < 10:
            canvas_width = 1200
        if canvas_height < 10:
            canvas_height = 700

        # Calculate scaling to fit canvas while maintaining aspect ratio
        img_width, img_height = self.base_image.size
        scale_w = canvas_width / img_width
        scale_h = canvas_height / img_height
        scale = min(scale_w, scale_h, 1.0)  # Don't upscale beyond original size

        # Resize base image
        new_width = int(img_width * scale)
        new_height = int(img_height * scale)
        resized_base = self.base_image.resize((new_width, new_height), Image.LANCZOS)

        # Draw overlays on resized image
        no_tissue_tiles = self.data_model.get_no_tissue_tiles(self.current_roi)
        grid_dims = self.roi_data[self.current_roi]["grid_dims"]

        self.stitched_image = draw_tile_overlays(
            resized_base, grid_dims, no_tissue_tiles
        )

        # Display on canvas
        self.update_canvas_image()

    def update_canvas_image(self):
        """Update canvas with current stitched image."""
        if not self.stitched_image:
            return

        # Convert to PhotoImage
        self.display_image = ImageTk.PhotoImage(self.stitched_image)

        # Clear canvas
        self.canvas.delete("all")

        # Center image on canvas
        canvas_width = self.canvas.winfo_width()
        canvas_height = self.canvas.winfo_height()

        # Calculate position to center image
        x = max((canvas_width - self.stitched_image.width) // 2, 0)
        y = max((canvas_height - self.stitched_image.height) // 2, 0)

        # Add image to canvas
        self.canvas.create_image(
            x, y, anchor="nw", image=self.display_image, tags="image"
        )

    def on_window_resize(self, event):
        """Handle window resize events."""
        # Only resize if we have a base image and the event is for the main window
        if event.widget == self and self.base_image:
            # Debounce resize events
            if hasattr(self, "_resize_after_id"):
                self.after_cancel(self._resize_after_id)
            self._resize_after_id = self.after(100, self.resize_and_display_image)

    def on_canvas_click(self, event):
        """
        Handle click on canvas to toggle tile tissue status.

        Args:
            event: Click event
        """
        if not self.data_model or not self.current_roi:
            return

        # Get click coordinates relative to the image
        # Find the image position on canvas
        canvas_items = self.canvas.find_withtag("image")
        if not canvas_items:
            return

        bbox = self.canvas.bbox(canvas_items[0])
        if not bbox:
            return

        img_x = bbox[0]
        img_y = bbox[1]

        # Calculate click position relative to image
        canvas_x = event.x - img_x
        canvas_y = event.y - img_y

        # Check if click is within image bounds
        if not self.stitched_image:
            return

        if (
            canvas_x < 0
            or canvas_y < 0
            or canvas_x >= self.stitched_image.width
            or canvas_y >= self.stitched_image.height
        ):
            return

        tile_coords = self.data_model.get_tile_from_coords(
            self.current_roi,
            int(canvas_x),
            int(canvas_y),
            self.stitched_image.width,
            self.stitched_image.height,
        )

        if tile_coords:
            tile_x, tile_y = tile_coords

            # Toggle tissue status
            has_tissue = self.data_model.toggle_tissue(self.current_roi, tile_x, tile_y)

            # Refresh display without reloading image
            self.resize_and_display_image()

    def previous_roi(self):
        """Navigate to previous ROI."""
        if self.current_roi_index > 0:
            self.current_roi_index -= 1
            self.current_roi = self.sorted_rois[self.current_roi_index]
            self.display_roi(self.current_roi)

    def next_roi(self):
        """Navigate to next ROI."""
        if self.current_roi_index < len(self.sorted_rois) - 1:
            self.current_roi_index += 1
            self.current_roi = self.sorted_rois[self.current_roi_index]
            self.display_roi(self.current_roi)

    def save_selections(self):
        """Save tile selections to JSON file."""
        if not self.data_model or not self.data_path:
            return

        try:
            output_path = Path(self.data_path) / "tile_selections.json"
            self.data_model.save_to_json(str(output_path))

            self.status_label.configure(text=f"Saved selections to {output_path.name}")
            messagebox.showinfo("Saved", f"Tile selections saved to:\n{output_path}")

        except Exception as e:
            messagebox.showerror("Error", f"Failed to save selections:\n{str(e)}")

    def on_closing(self):
        """Handle window close event."""
        if self.data_model and self.data_path:
            # Ask to save
            response = messagebox.askyesnocancel(
                "Save Changes",
                "Do you want to save your tile selections before closing?",
            )

            if response is None:  # Cancel
                return
            elif response:  # Yes
                self.save_selections()

        self.destroy()


def run_gui(
    data_path: Optional[str] = None, flip_tiles: bool = True, percentile: float = 99.0
):
    """
    Run the GUI application.

    Args:
        data_path: Optional path to data directory
        flip_tiles: If True, flip tiles horizontally (default)
        percentile: Upper percentile for normalization (default: 99.0)
    """
    app = TileSelectorGUI(data_path, flip_tiles, percentile)
    app.mainloop()
