"""
Galaxy position plotting utilities for pulsar visualization.
Creates X-Y and X-Z galaxy projections with background images and position markers.
"""
import matplotlib.pyplot as plt
import matplotlib.image as mpimg
import numpy as np
import io
import base64
from pathlib import Path
import contextlib
from typing import Dict, Optional
from config import Config

# Plot configuration
PLOT_RANGE_KPC = Config.GALAXY_RANGE  # +/-15 kpc range
SUN_POSITION_KPC = Config.SUN_POSITION  # Sun position (X, Y, Z)
FIGURE_SIZE = (8, 6)  # Size in inches
DPI = 100

# Color scheme (matching UI design)
COLORS = {
    'background': '#0a0b0d',
    'text': '#ffffff', 
    'accent_blue': '#3b82f6',
    'sun_color': '#f59e0b',
    'pulsar_color': '#3b82f6',
    'grid_color': '#71717a'
}

def crop(image, x1, x2, y1, y2):
    """Crop an image to the specified coordinates."""
    return image[y1:y2, x1:x2]


class PlotStyleManager:
    """Manages matplotlib styling to prevent global state conflicts."""
    
    @staticmethod
    @contextlib.contextmanager
    def dark_theme():
        """Context manager for dark theme matplotlib styling."""
        # Store original rcParams
        original_params = plt.rcParams.copy()
        
        try:
            # Apply dark theme
            plt.style.use('dark_background')
            plt.rcParams.update({
                'figure.facecolor': COLORS['background'],
                'axes.facecolor': COLORS['background'],
                'text.color': COLORS['text'],
                'axes.labelcolor': COLORS['text'],
                'xtick.color': COLORS['text'],
                'ytick.color': COLORS['text'],
                'grid.color': COLORS['grid_color'],
                'grid.alpha': 0.3,
                'font.family': 'sans-serif',
                'font.size': 10,
                'axes.titlesize': 12,
                'axes.labelsize': 10,
                'xtick.labelsize': 9,
                'ytick.labelsize': 9
            })
            yield
        finally:
            # Restore original rcParams
            plt.rcParams.clear()
            plt.rcParams.update(original_params)
    
    @staticmethod
    @contextlib.contextmanager 
    def gpr_theme():
        """Context manager for GPR field mapping styling."""
        # Store original rcParams
        original_params = plt.rcParams.copy()
        
        try:
            # Apply GPR-specific dark theme
            plt.style.use('dark_background')
            plt.rcParams.update({
                'figure.facecolor': '#0a0b0d',
                'axes.facecolor': '#161a22',
                'axes.edgecolor': '#3b82f6',
                'axes.labelcolor': '#ffffff',
                'text.color': '#ffffff',
                'xtick.color': '#a1a1aa',
                'ytick.color': '#a1a1aa',
                'grid.color': '#1e2329',
                'font.size': 10,
                'axes.titlesize': 12,
                'axes.labelsize': 10,
                'font.family': 'sans-serif'
            })
            yield
        finally:
            # Restore original rcParams  
            plt.rcParams.clear()
            plt.rcParams.update(original_params)


class GalaxyPlotter(PlotStyleManager):
    """Creates galaxy position visualization plots."""
    
    def __init__(self, images_dir: str):
        """
        Initialize plotter with galaxy images directory.
        
        Args:
            images_dir: Path to directory containing galaxy images
        """
        self.images_dir = Path(images_dir)
        self.face_on_image = self.images_dir / "galaxy_face_on.png"
        self.edge_on_image = self.images_dir / "galaxy_edge_on.png"
    
    # Removed _setup_dark_style - now using PlotStyleManager context managers
    
    def _load_galaxy_image(self, image_path: Path) -> Optional[np.ndarray]:
        """
        Load and validate galaxy background image.
        
        Args:
            image_path: Path to galaxy image file
            
        Returns:
            Image array or None if loading fails
        """
        try:
            if image_path.exists():
                return mpimg.imread(image_path)
            else:
                print(f"Warning: Galaxy image not found at {image_path}")
                return None
        except Exception as e:
            print(f"Error loading galaxy image {image_path}: {e}")
            return None
    
    def _plot_galaxy_projection(self, 
                               position_data: Dict,
                               projection: str = "xy",
                               title: str = "") -> plt.Figure:
        """
        Create galaxy position plot for specified projection.
        
        Args:
            position_data: Position data dictionary from coordinates module
            projection: "xy" for face-on view, "xz" for edge-on view
            title: Plot title
            
        Returns:
            Matplotlib figure object
        """        
        # Use context manager for styling to prevent global state conflicts
        with self.dark_theme():
            fig, ax = plt.subplots(figsize=FIGURE_SIZE, dpi=DPI)
            
            # Define projection coordinates
            if projection == "xy":
                x_coord = position_data['coordinates']['x_kpc']
                y_coord = position_data['coordinates']['y_kpc']
                sun_x, sun_y = SUN_POSITION_KPC[0], SUN_POSITION_KPC[1]
                x_label, y_label = "X (kpc)", "Y (kpc)"
                image_path = self.face_on_image
            else:  # xz projection
                x_coord = position_data['coordinates']['x_kpc']
                y_coord = position_data['coordinates']['z_kpc']
                sun_x, sun_y = SUN_POSITION_KPC[0], SUN_POSITION_KPC[2]
                x_label, y_label = "X (kpc)", "Z (kpc)"
                image_path = self.edge_on_image
            
            # Load and display galaxy background image
            galaxy_img = self._load_galaxy_image(image_path)
            if galaxy_img is not None:
                # Display image with proper extent
                extent = [-PLOT_RANGE_KPC, PLOT_RANGE_KPC, 
                         -PLOT_RANGE_KPC, PLOT_RANGE_KPC]
                if projection == 'xy': #just fixing some scaling with the image I chose
                    galaxy_img = crop(galaxy_img, 100, galaxy_img.shape[1]-100, 100, galaxy_img.shape[0]-100)
                ax.imshow(galaxy_img, extent=extent, alpha=0.6, aspect='equal')
            
            # Plot Sun position
            ax.scatter(sun_x, sun_y, 
                      c=COLORS['sun_color'], 
                      s=120, 
                      marker='*', 
                      edgecolors='white',
                      linewidths=1,
                      label='Sun',
                      zorder=10)
            
            # Plot pulsar position
            ax.scatter(x_coord, y_coord,
                      c=COLORS['pulsar_color'],
                      s=100,
                      marker='o',
                      edgecolors='white',
                      linewidths=1.5,
                      label=f"Pulsar ({position_data['distance']['method']})",
                      zorder=10)
            
            # Styling
            ax.set_xlim(-PLOT_RANGE_KPC, PLOT_RANGE_KPC)
            ax.set_ylim(-PLOT_RANGE_KPC, PLOT_RANGE_KPC)
            ax.set_xlabel(x_label, fontweight='500')
            ax.set_ylabel(y_label, fontweight='500')
            ax.set_title(title, fontweight='600', pad=15)
            
            # Grid
            ax.grid(True, alpha=0.2)
            ax.set_aspect('equal')
            
            # Legend
            ax.legend(loc='upper right', 
                     frameon=True,
                     facecolor=COLORS['background'],
                     edgecolor=COLORS['grid_color'],
                     framealpha=0.8)
            
            # Tight layout
            plt.tight_layout()
            
            return fig
    
    def create_position_plots(self, pulsar_name: str, position_data: Dict) -> Dict[str, str]:
        """
        Create both X-Y and X-Z galaxy position plots.
        
        Args:
            pulsar_name: Name of pulsar for plot titles
            position_data: Position data from coordinate conversion
            
        Returns:
            Dictionary with base64 encoded plot images
        """
        plots = {}
        
        try:
            # X-Y projection (face-on view)
            fig_xy = self._plot_galaxy_projection(
                position_data, 
                projection="xy",
                title=f"{pulsar_name} - Galaxy Face-on View (X-Y)"
            )
            plots['xy_plot'] = self._figure_to_base64(fig_xy)
            plt.close(fig_xy)
            
            # X-Z projection (edge-on view) 
            fig_xz = self._plot_galaxy_projection(
                position_data,
                projection="xz", 
                title=f"{pulsar_name} - Galaxy Edge-on View (X-Z)"
            )
            plots['xz_plot'] = self._figure_to_base64(fig_xz)
            plt.close(fig_xz)
            
        except Exception as e:
            print(f"Error creating plots for {pulsar_name}: {e}")
            # Return error indication
            return {'error': f"Failed to generate plots: {str(e)}"}
        
        return plots
    
    def _figure_to_base64(self, fig: plt.Figure) -> str:
        """
        Convert matplotlib figure to base64 encoded PNG string.
        
        Args:
            fig: Matplotlib figure object
            
        Returns:
            Base64 encoded image string
        """
        buffer = io.BytesIO()
        fig.savefig(buffer, 
                   format='png',
                   facecolor=COLORS['background'],
                   edgecolor='none',
                   bbox_inches='tight',
                   dpi=DPI)
        buffer.seek(0)
        
        # Encode to base64
        image_base64 = base64.b64encode(buffer.getvalue()).decode('utf-8')
        buffer.close()
        
        return f"data:image/png;base64,{image_base64}"


def create_galaxy_plots(pulsar_name: str, position_data: Dict, images_dir: str) -> Dict:
    """
    Convenience function to create galaxy position plots.
    
    Args:
        pulsar_name: Name of pulsar
        position_data: Position data from coordinate conversion
        images_dir: Path to galaxy images directory
        
    Returns:
        Dictionary with plot data or error information
    """
    if position_data is None:
        return {'available': False, 'message': 'Position data not available'}
    
    try:
        plotter = GalaxyPlotter(images_dir)
        plots = plotter.create_position_plots(pulsar_name, position_data)
        
        if 'error' in plots:
            return {'available': False, 'error': plots['error']}
        
        return {
            'available': True,
            'plots': plots,
            'position_info': {
                'coordinates': position_data['coordinates'],
                'distance': position_data['distance'],
                'sun_reference': position_data['sun_position']
            }
        }
        
    except Exception as e:
        return {'available': False, 'error': f"Plot generation failed: {str(e)}"}
