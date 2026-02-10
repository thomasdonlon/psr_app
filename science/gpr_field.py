"""
Gaussian Process Regression for galactic acceleration field mapping.
Implements adaptive grid generation and field visualization for multi-pulsar analysis.
"""
import numpy as np
import matplotlib.pyplot as plt
from sklearn.gaussian_process import GaussianProcessRegressor
from sklearn.gaussian_process.kernels import RBF, WhiteKernel
from typing import Dict, List, Tuple, Optional
import logging
import io
import base64

from .acceleration import AccelerationCalculator
from .coordinates import CoordinateConverter
from .plotting import PlotStyleManager


class GPRFieldMapper(PlotStyleManager):
    """Gaussian Process Regression for galactic acceleration field mapping."""
    
    def __init__(self, config):
        self.config = config
        self.logger = logging.getLogger(__name__)
        self.acceleration_calc = AccelerationCalculator()
        self.coord_converter = CoordinateConverter()
        
    def validate_pulsar_data(self, pulsars: List) -> Dict:
        """
        Validate pulsar data for GPR field mapping.
        
        Args:
            pulsars: List of Pulsar database objects
            
        Returns:
            Dictionary with validation results and processed data
        """
        valid_pulsars = []
        pulsar_data = []
        invalid_pulsars = []
        
        for pulsar in pulsars:
            try:
                # Calculate acceleration and position for this pulsar
                calculations = self.acceleration_calc.calculate_all_accelerations(pulsar)
                
                # Check if we have both position and acceleration
                position = calculations.get('position')
                acceleration_data = self._extract_best_acceleration(calculations)
                
                if position is not None and acceleration_data is not None:
                    # Extract coordinates from position dictionary
                    if isinstance(position, dict) and 'coordinates' in position:
                        position_coords = (
                            position['coordinates']['x_kpc'],
                            position['coordinates']['y_kpc'], 
                            position['coordinates']['z_kpc']
                        )
                    else:
                        # Fallback if position is already a tuple/list
                        position_coords = position
                    
                    # Store the data for GPR
                    pulsar_info = {
                        'pulsar': pulsar.to_dict(),
                        'position': position_coords,  # (x, y, z) in kpc as tuple
                        'acceleration': acceleration_data['value'],  # mm/s/yr
                        'uncertainty': acceleration_data['uncertainty'],  # mm/s/yr
                        'acceleration_type': acceleration_data['type']
                    }
                    valid_pulsars.append(pulsar.to_dict())
                    pulsar_data.append(pulsar_info)
                else:
                    invalid_pulsars.append({
                        'pulsar': pulsar.to_dict(),
                        'missing_data': self._identify_missing_data(calculations)
                    })
                    
            except Exception as e:
                self.logger.error(f"Error processing pulsar {pulsar.psrj}: {e}")
                invalid_pulsars.append({
                    'pulsar': pulsar.to_dict(),
                    'missing_data': ['calculation_error']
                })
        
        return {
            'valid_pulsars': valid_pulsars,
            'pulsar_data': pulsar_data,
            'invalid_pulsars': invalid_pulsars,
            'total_valid': len(valid_pulsars),
            'total_invalid': len(invalid_pulsars)
        }
    
    def _extract_acceleration_from_path(self, acceleration_data: Dict, path_type: str) -> Optional[Dict]:
        """Extract acceleration data from a specific calculation path.
        
        Args:
            acceleration_data: Acceleration calculation results
            path_type: 'binary' or 'spin'
            
        Returns:
            Acceleration data dict or None if not available
        """
        if not acceleration_data.get('available'):
            return None
            
        galactic_accel = acceleration_data.get('galactic_acceleration')
        if galactic_accel is None:
            return None
        
        # Handle different formats of galactic acceleration data    
        if isinstance(galactic_accel, dict):
            # Already in dictionary format with value/uncertainty
            return {
                'value': galactic_accel.get('value'),
                'uncertainty': galactic_accel.get('uncertainty'),
                'type': path_type
            }
        else:
            # uncertainties.ufloat or simple numeric value
            return {
                'value': galactic_accel.nominal_value if hasattr(galactic_accel, 'nominal_value') else galactic_accel,
                'uncertainty': galactic_accel.std_dev if hasattr(galactic_accel, 'std_dev') else None,
                'type': path_type
            }
    
    def _extract_best_acceleration(self, calculations: Dict) -> Optional[Dict]:
        """Extract the best available acceleration value (binary preferred, spin fallback)."""
        
        # Try binary path first (preferred)
        binary_accel = calculations.get('binary_acceleration', {})
        binary_result = self._extract_acceleration_from_path(binary_accel, 'binary')
        if binary_result is not None:
            return binary_result
        
        # Fallback to spin path
        spin_accel = calculations.get('spin_acceleration', {})
        spin_result = self._extract_acceleration_from_path(spin_accel, 'spin')
        if spin_result is not None:
            return spin_result
        
        return None
    
    def _identify_missing_data(self, calculations: Dict) -> List[str]:
        """Identify what data is missing for a pulsar."""
        missing = []
        
        if calculations.get('position') is None:
            missing.append('position_data')
        
        binary_accel = calculations.get('binary_acceleration', {})
        spin_accel = calculations.get('spin_acceleration', {})
        
        if not binary_accel.get('available') and not spin_accel.get('available'):
            missing.append('acceleration_data')
            
        return missing
    
    def create_adaptive_grid(self, pulsar_data: List[Dict]) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
        """
        Create adaptive grid based on pulsar positions + buffer.
        
        Args:
            pulsar_data: List of pulsar data dictionaries
            
        Returns:
            Tuple of (x_coords, y_coords, z_coords) for grid generation
        """
        # Extract all positions
        positions = np.array([data['position'] for data in pulsar_data])
        
        # Find extent in each dimension
        x_min, x_max = positions[:, 0].min(), positions[:, 0].max()
        y_min, y_max = positions[:, 1].min(), positions[:, 1].max()
        z_min, z_max = positions[:, 2].min(), positions[:, 2].max()
        
        # Add buffer
        buffer = self.config.GPR_BUFFER
        x_min -= buffer
        x_max += buffer
        y_min -= buffer
        y_max += buffer
        z_min -= buffer
        z_max += buffer
        
        # Create grid coordinates
        resolution = self.config.DEFAULT_GRID_RESOLUTION
        
        x_coords = np.arange(x_min, x_max + resolution, resolution)
        y_coords = np.arange(y_min, y_max + resolution, resolution)
        z_coords = np.arange(z_min, z_max + resolution, resolution)
        
        self.logger.info(f"Created adaptive grid: X=[{x_min:.1f}, {x_max:.1f}], "
                        f"Y=[{y_min:.1f}, {y_max:.1f}], Z=[{z_min:.1f}, {z_max:.1f}] kpc")
        self.logger.info(f"Grid resolution: {resolution} kpc, "
                        f"Grid size: {len(x_coords)}x{len(y_coords)}x{len(z_coords)}")
        
        return x_coords, y_coords, z_coords
    
    def fit_gpr_model(self, pulsar_data: List[Dict]) -> GaussianProcessRegressor:
        """
        Fit Gaussian Process Regression model to pulsar acceleration data.
        
        Args:
            pulsar_data: List of pulsar data dictionaries
            
        Returns:
            Fitted GaussianProcessRegressor model
        """
        # Prepare training data
        X = np.array([data['position'] for data in pulsar_data])  # (x, y, z) positions
        y = np.array([data['acceleration'] for data in pulsar_data])  # acceleration values
        
        # Prepare noise levels (uncertainties)
        noise_levels = []
        for data in pulsar_data:
            uncertainty = data['uncertainty']
            if uncertainty is not None and uncertainty > 0:
                noise_levels.append(uncertainty)
            else:
                # Use 10% of acceleration value as default uncertainty
                noise_levels.append(abs(data['acceleration']) * 0.1)
        
        # Define kernel with reasonable initial parameters
        length_scale = 1.0  # kpc
        noise_level = np.mean(noise_levels)
        
        kernel = RBF(length_scale=length_scale) + WhiteKernel(noise_level=noise_level**2)
        
        # Create and fit GPR model
        gpr = GaussianProcessRegressor(
            kernel=kernel,
            alpha=np.array(noise_levels)**2,  # noise variance
            optimizer='fmin_l_bfgs_b',
            n_restarts_optimizer=3,
            random_state=42
        )
        
        self.logger.info(f"Fitting GPR model with {len(X)} pulsars")
        gpr.fit(X, y)
        
        self.logger.info(f"GPR kernel after optimization: {gpr.kernel_}")
        
        return gpr
    
    def generate_field_slices(self, gpr: GaussianProcessRegressor, 
                            x_coords: np.ndarray, y_coords: np.ndarray, z_coords: np.ndarray,
                            pulsar_data: List[Dict]) -> Dict:
        """
        Generate X-Y and X-Z acceleration field slices.
        
        Args:
            gpr: Fitted GPR model
            x_coords, y_coords, z_coords: Grid coordinates
            pulsar_data: Original pulsar data for reference
            
        Returns:
            Dictionary with field slice results
        """
        # Choose slice planes (centered on pulsar distribution)
        # Initially was centered on the median position of pulsars, but for simplicity just show Y = Z = 0 slices
        # positions = np.array([data['position'] for data in pulsar_data])
        z_center = 0. #np.median(positions[:, 2])
        y_center = 0. #np.median(positions[:, 1])
        
        self.logger.info(f"Generating field slices at Y={y_center:.1f} kpc (X-Z) and Z={z_center:.1f} kpc (X-Y)")
        
        # Generate X-Y slice (constant Z)
        xy_grid_x, xy_grid_y = np.meshgrid(x_coords, y_coords)
        xy_points = np.column_stack([
            xy_grid_x.ravel(),
            xy_grid_y.ravel(),
            np.full(xy_grid_x.size, z_center)
        ])
        
        xy_predictions, xy_uncertainties = gpr.predict(xy_points, return_std=True)
        xy_field = xy_predictions.reshape(xy_grid_x.shape)
        xy_std = xy_uncertainties.reshape(xy_grid_x.shape)
        
        # Generate X-Z slice (constant Y)
        xz_grid_x, xz_grid_z = np.meshgrid(x_coords, z_coords)
        xz_points = np.column_stack([
            xz_grid_x.ravel(),
            np.full(xz_grid_x.size, y_center),
            xz_grid_z.ravel()
        ])
        
        xz_predictions, xz_uncertainties = gpr.predict(xz_points, return_std=True)
        xz_field = xz_predictions.reshape(xz_grid_x.shape)
        xz_std = xz_uncertainties.reshape(xz_grid_x.shape)
        
        return {
            'xy_slice': {
                'field': xy_field,
                'uncertainty': xy_std,
                'x_coords': x_coords,
                'y_coords': y_coords,
                'z_value': z_center,
                'grid_x': xy_grid_x,
                'grid_y': xy_grid_y
            },
            'xz_slice': {
                'field': xz_field,
                'uncertainty': xz_std,
                'x_coords': x_coords,
                'z_coords': z_coords,
                'y_value': y_center,
                'grid_x': xz_grid_x,
                'grid_z': xz_grid_z
            }
        }
    
    def create_field_visualizations(self, field_slices: Dict, pulsar_data: List[Dict]) -> Dict:
        """
        Create heatmap visualizations of acceleration fields.
        
        Args:
            field_slices: Field slice data from generate_field_slices
            pulsar_data: Original pulsar data for overlaying pulsar positions
            
        Returns:
            Dictionary with base64-encoded plot images
        """
        # Use context manager for styling to prevent global state conflicts
        with self.gpr_theme():
            # Create custom colormap (blue negative, red positive)
            # Actually, just use a default now
            #colors = ['#2563eb', '#93c5fd', '#ffffff', '#fca5a5', '#dc2626']  # Blue to white to red
            #n_bins = 256
            cmap = 'RdBu_r' #LinearSegmentedColormap.from_list('acceleration', colors, N=n_bins)
            
            # Extract pulsar positions
            positions = np.array([data['position'] for data in pulsar_data])
            
            # Create X-Y plot
            fig_xy, ax_xy = plt.subplots(figsize=(10, 8))
            xy_data = field_slices['xy_slice']
            
            # Determine symmetric color scale
            vmax = np.max(np.abs(xy_data['field']))
            vmin = -vmax
            
            # Create heatmap
            im_xy = ax_xy.contourf(
                xy_data['grid_x'], xy_data['grid_y'], xy_data['field'],
                levels=50, cmap=cmap, vmin=vmin, vmax=vmax)
            
            # Overlay pulsar positions
            ax_xy.scatter(positions[:, 0], positions[:, 1], 
                         c='#ffffff', s=100, marker='*', edgecolors='#000000', 
                         linewidth=0.5, alpha=0.9, zorder=10)
            
            # Styling
            ax_xy.set_xlabel('X (kpc)', color='#ffffff', fontweight='bold')
            ax_xy.set_ylabel('Y (kpc)', color='#ffffff', fontweight='bold')
            ax_xy.set_title(f'Galactic Acceleration Field (X-Y plane, Z = {xy_data["z_value"]:.1f} kpc)', 
                           color='#3b82f6', fontweight='bold', pad=20)
            ax_xy.grid(True, alpha=0.3, color='#1e2329')
            
            # Colorbar
            cbar_xy = plt.colorbar(im_xy, ax=ax_xy, shrink=0.8)
            cbar_xy.set_label('Galactic Acceleration (mm/s/yr)', color='#ffffff', fontweight='bold')
            cbar_xy.ax.tick_params(colors='#a1a1aa')
            
            # Save X-Y plot
            xy_buffer = io.BytesIO()
            fig_xy.savefig(xy_buffer, format='png', facecolor='#0a0b0d', 
                          edgecolor='none', bbox_inches='tight', dpi=120)
            xy_buffer.seek(0)
            xy_image = base64.b64encode(xy_buffer.read()).decode()
            plt.close(fig_xy)
            
            # Create X-Z plot
            fig_xz, ax_xz = plt.subplots(figsize=(10, 8))
            xz_data = field_slices['xz_slice']

            # Determine symmetric color scale
            vmax = np.max(np.abs(xz_data['field']))
            vmin = -vmax
            
            # Create heatmap
            im_xz = ax_xz.contourf(
                xz_data['grid_x'], xz_data['grid_z'], xz_data['field'],
                levels=50, cmap=cmap, vmin=vmin, vmax=vmax)
            
            # Overlay pulsar positions
            ax_xz.scatter(positions[:, 0], positions[:, 2], 
                         c='#ffffff', s=100, marker='*', edgecolors='#000000', 
                         linewidth=0.5, alpha=0.9, zorder=10)
            
            # Styling
            ax_xz.set_xlabel('X (kpc)', color='#ffffff', fontweight='bold')
            ax_xz.set_ylabel('Z (kpc)', color='#ffffff', fontweight='bold')
            ax_xz.set_title(f'Galactic Acceleration Field (X-Z plane, Y = {xz_data["y_value"]:.1f} kpc)', 
                           color='#3b82f6', fontweight='bold', pad=20)
            ax_xz.grid(True, alpha=0.3, color='#1e2329')
            
            # Colorbar
            cbar_xz = plt.colorbar(im_xz, ax=ax_xz, shrink=0.8)
            cbar_xz.set_label('Galactic Acceleration (mm/s/yr)', color='#ffffff', fontweight='bold')
            cbar_xz.ax.tick_params(colors='#a1a1aa')
            
            # Save X-Z plot
            xz_buffer = io.BytesIO()
            fig_xz.savefig(xz_buffer, format='png', facecolor='#0a0b0d', 
                          edgecolor='none', bbox_inches='tight', dpi=120)
            xz_buffer.seek(0)
            xz_image = base64.b64encode(xz_buffer.read()).decode()
            plt.close(fig_xz)
            
            return {
                'xy_plot': {
                    'image': xy_image,
                    'title': f'X-Y Field (Z = {xy_data["z_value"]:.1f} kpc)',
                    'description': f'Acceleration field in the X-Y plane at Z = {xy_data["z_value"]:.1f} kpc'
                },
                'xz_plot': {
                    'image': xz_image,
                    'title': f'X-Z Field (Y = {xz_data["y_value"]:.1f} kpc)',
                    'description': f'Acceleration field in the X-Z plane at Y = {xz_data["y_value"]:.1f} kpc'
                },
                'color_range': {'min': vmin, 'max': vmax},
                'units': 'mm/s/yr'
            }
    
    def generate_pulsar_summary(self, pulsar_data: List[Dict]) -> List[Dict]:
        """
        Generate summary of pulsar acceleration and position data for preview.
        
        Args:
            pulsar_data: List of processed pulsar data dictionaries
            
        Returns:
            List of summary dictionaries for each pulsar
        """
        summary = []
        
        for data in pulsar_data:
            pulsar = data['pulsar']  # This is now a dictionary from pulsar.to_dict()
            position = data['position']
            acceleration = data['acceleration']
            uncertainty = data['uncertainty']
            accel_type = data['acceleration_type']
            
            summary.append({
                'psrj': pulsar['psrj'],
                'psrb': pulsar['psrb'] if pulsar['psrb'] else 'N/A',
                'x_kpc': round(position[0], 2),
                'y_kpc': round(position[1], 2),
                'z_kpc': round(position[2], 2),
                'galactic_accel_mm_s_yr': round(acceleration, 2),
                'uncertainty_mm_s_yr': round(uncertainty, 2) if uncertainty else 'N/A',
                'acceleration_type': accel_type.title()
            })
        
        return summary
        
    def _validate_minimum_pulsars(self, validation_results: Dict) -> Optional[Dict]:
        """Check if we have minimum required pulsars for GPR.
        
        Args:
            validation_results: Results from validate_pulsar_data
            
        Returns:
            Error response dict if insufficient pulsars, None if OK
        """
        # Need at least 2 pulsars for field mapping (original requirement)
        min_required = 2
        if validation_results['total_valid'] < min_required:
            return {
                'success': False, 
                'error': f'Insufficient data: At least {min_required} pulsars with position and acceleration data required',
                'validation_results': validation_results
            }
        return None
    
    def _create_gpr_model_and_grid(self, pulsar_data: List[Dict]) -> Tuple[GaussianProcessRegressor, Tuple, Dict]:
        """Create GPR model and grid coordinates.
        
        Args:
            pulsar_data: Validated pulsar data
            
        Returns:
            Tuple of (gpr_model, (x_coords, y_coords, z_coords), grid_info)
        """
        # Create adaptive grid
        x_coords, y_coords, z_coords = self.create_adaptive_grid(pulsar_data)
        
        # Fit GPR model
        gpr_model = self.fit_gpr_model(pulsar_data)
        
        # Create grid info
        grid_info = {
            'x_range': [float(x_coords.min()), float(x_coords.max())],
            'y_range': [float(y_coords.min()), float(y_coords.max())],
            'z_range': [float(z_coords.min()), float(z_coords.max())],
            'resolution_kpc': self.config.DEFAULT_GRID_RESOLUTION,
            'grid_points': len(x_coords) * len(y_coords) * len(z_coords)
        }
        
        return gpr_model, (x_coords, y_coords, z_coords), grid_info
    
    def _create_success_response(self, validation_results: Dict, pulsar_summary: List[Dict], 
                                visualizations: Dict, grid_info: Dict, gpr_model: GaussianProcessRegressor) -> Dict:
        """Create successful GPR response.
        
        Args:
            validation_results: Validation results
            pulsar_summary: Pulsar summary data
            visualizations: Field visualizations
            grid_info: Grid information
            gpr_model: Fitted GPR model
            
        Returns:
            Success response dictionary
        """
        return {
            'success': True,
            'validation_results': validation_results,
            'pulsar_summary': pulsar_summary,
            'field_visualizations': visualizations,
            'grid_info': grid_info,
            'model_info': {
                'kernel': str(gpr_model.kernel_),
                'log_marginal_likelihood': float(gpr_model.log_marginal_likelihood_value_)
            }
        }
    
    def _create_error_response(self, error: Exception, validation_results: Dict, 
                              pulsar_summary: List[Dict]) -> Dict:
        """Create error response for GPR failure.
        
        Args:
            error: Exception that occurred
            validation_results: Validation results
            pulsar_summary: Pulsar summary data
            
        Returns:
            Error response dictionary
        """
        self.logger.error(f"GPR field mapping failed: {error}")
        return {
            'success': False,
            'error': f'Field mapping calculation failed: {str(error)}',
            'validation_results': validation_results,
            'pulsar_summary': pulsar_summary
        }
    
    def process_field_mapping_request(self, pulsars: List) -> Dict:
        """Complete field mapping pipeline from pulsar list to visualizations.
        
        Args:
            pulsars: List of Pulsar database objects
            
        Returns:
            Comprehensive results dictionary
        """
        self.logger.info(f"Starting GPR field mapping for {len(pulsars)} pulsars")
        
        # Step 1: Validate and process pulsar data
        validation_results = self.validate_pulsar_data(pulsars)
        
        # Step 2: Check minimum pulsar requirement
        min_check = self._validate_minimum_pulsars(validation_results)
        if min_check is not None:
            return min_check
        
        # Step 3: Generate pulsar summary for preview
        pulsar_summary = self.generate_pulsar_summary(validation_results['pulsar_data'])
        
        try:
            # Step 4: Create GPR model and grid
            gpr_model, grid_coords, grid_info = self._create_gpr_model_and_grid(validation_results['pulsar_data'])
            x_coords, y_coords, z_coords = grid_coords
            
            # Step 5: Generate field slices
            field_slices = self.generate_field_slices(
                gpr_model, x_coords, y_coords, z_coords, validation_results['pulsar_data']
            )
            
            # Step 6: Create visualizations
            visualizations = self.create_field_visualizations(field_slices, validation_results['pulsar_data'])
            
            self.logger.info("GPR field mapping completed successfully")
            
            return self._create_success_response(
                validation_results, pulsar_summary, visualizations, grid_info, gpr_model
            )
            
        except Exception as e:
            return self._create_error_response(e, validation_results, pulsar_summary)
