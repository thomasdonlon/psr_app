"""
Acceleration calculations for pulsar galactic acceleration analysis.
Implements binary and spin acceleration paths with uncertainty propagation.
"""
import numpy as np
from uncertainties import ufloat
from typing import Dict, Optional
import logging

from .coordinates import CoordinateConverter
from .utils import ErrorResponseUtils, UncertaintyUtils, ValidationUtils
from config import PhysicsConstants

class AccelerationCalculator:
    """Calculates galactic acceleration effects for pulsars."""
    
    def __init__(self):
        self.logger = logging.getLogger(__name__)
    
    def validate_binary_data(self, pulsar) -> Dict:
        """
        Validate data availability for binary acceleration calculation path.
        
        Required: orbital_period_days, orbital_period_derivative, position data
        
        Args:
            pulsar: Pulsar database object
            
        Returns:
            Dictionary with validation results
        """
        return ValidationUtils.validate_binary_parameters(pulsar)
    
    def validate_spin_data(self, pulsar) -> Dict:
        """
        Validate data availability for spin acceleration calculation path.
        
        Required: spin_frequency, spin_frequency_derivative, position data
        
        Args:
            pulsar: Pulsar database object
            
        Returns:
            Dictionary with validation results
        """
        return ValidationUtils.validate_spin_parameters(pulsar)
    
    def calculate_shklovskii_correction_binary(self, pulsar, distance_kpc: float) -> Optional[float]:
        """
        Calculate Shklovskii effect correction (Donlon et al. 2025).
        
        Args:
            pulsar: Pulsar database object
            distance_kpc: Distance to pulsar in kiloparsecs
            
        Returns:
            Shklovskii correction value or None if calculation fails
        """
        if pulsar.pm is not None:
            # Convert mas/yr to rad/s using physics constants
            pm_rad_s = float(pulsar.pm) * (PhysicsConstants.RAD_PER_DEG / 
                       (PhysicsConstants.ARCSEC_PER_DEG * PhysicsConstants.MAS_PER_ARCSEC)) / \
                       (PhysicsConstants.DAYS_PER_YEAR * PhysicsConstants.HOURS_PER_DAY * 3600)
            shklovskii_correction = (float(pulsar.pb) * PhysicsConstants.SECONDS_PER_DAY) * \
                                   (pm_rad_s ** 2) * distance_kpc / PhysicsConstants.SPEED_OF_LIGHT_KPC_S
            return shklovskii_correction
        return 0.0
    
    def calculate_shklovskii_correction_spin(self, pulsar, distance_kpc: float) -> Optional[float]:
        """
        Calculate Shklovskii effect correction (Donlon et al. 2025).
        
        Args:
            pulsar: Pulsar database object
            distance_kpc: Distance to pulsar in kiloparsecs
            
        Returns:
            Shklovskii correction value or None if calculation fails
        """
        if pulsar.pm is not None:
            # Convert mas/yr to rad/s using physics constants  
            pm_rad_s = float(pulsar.pm) * (PhysicsConstants.RAD_PER_DEG / 
                       (PhysicsConstants.ARCSEC_PER_DEG * PhysicsConstants.MAS_PER_ARCSEC)) / \
                       (PhysicsConstants.DAYS_PER_YEAR * PhysicsConstants.HOURS_PER_DAY * 3600)
            spin_period = 1.0 / float(pulsar.f0)  # Convert frequency to period
            shklovskii_correction = spin_period * (pm_rad_s ** 2) * distance_kpc / PhysicsConstants.SPEED_OF_LIGHT_KPC_S
            return shklovskii_correction
        return 0.0
    
    def calculate_gr_correction(self, pulsar) -> Optional[float]:
        """
        Calculate gravitational wave emission correction (Donlon et al. 2025).
        
        Args:
            pulsar: Pulsar database object
            
        Returns:
            GR correction value or None if calculation fails
        """
        if pulsar.pb is not None and pulsar.ecc is not None:
            pb_days = float(pulsar.pb)
            ecc = float(pulsar.ecc) if pulsar.ecc is not None else 0.0

            # Use physics constants
            G = PhysicsConstants.GRAVITATIONAL_CONSTANT  # [m³/(kg⋅s²)]
            c = PhysicsConstants.SPEED_OF_LIGHT_M_S  # [m/s]
            m_sun_kg = PhysicsConstants.SOLAR_MASS_KG  # [kg]

            period_part = -192 * np.pi * G**(5/3) / (5 * c**5) * \
                         (pb_days * PhysicsConstants.SECONDS_PER_DAY / (2 * np.pi)) ** (-5/3)
            ecc_part = (1 - ecc**2) ** (-7/2) * (1 + (73/24) * ecc**2 + (37/96) * ecc**4)

            # Using placeholder masses until we can port in a complete list of binary data
            # since it isn't in the ATNF catalog
            mass_psr = 1.4 * m_sun_kg  # Solar masses
            mass_companion = 1.4 * m_sun_kg  # Solar masses
            mass_part = mass_psr * mass_companion / ((mass_psr + mass_companion) ** (1/3))

            gr_correction = period_part * ecc_part * mass_part
            return gr_correction
        return 0.0
    
    def calculate_magnetic_spindown(self, pulsar, shklovskii_corr) -> Optional[float]:
        """
        Calculate magnetic spindown correction (Donlon et al. 2025).
        
        Args:
            pulsar: Pulsar database object
            shklovskii_corr: Shklovskii correction value
        Returns:
            Magnetic spindown correction or None if calculation fails
        """
        if pulsar.f0 is not None:
            spin_period = 1.0 / float(pulsar.f0)  # Convert frequency to period
            psdot = -float(pulsar.f1) / (float(pulsar.f0) ** 2)  # Convert frequency derivative to period derivative
            
            if shklovskii_corr > psdot:
                return 0.0  # negative psdot_B, no physical interpretation for calibration
            
            # Use physics constants for empirical calibration
            Bsurf = PhysicsConstants.MAGNETIC_FIELD_COEFF * np.sqrt(spin_period * (psdot - shklovskii_corr))  # Surface magnetic field in Gauss
            spindown_correction = PhysicsConstants.SPINDOWN_CORRECTION_SLOPE * Bsurf + PhysicsConstants.SPINDOWN_CORRECTION_INTERCEPT  # Empirical correction
            return spindown_correction
        return 0.0
    
    def calculate_binary_acceleration(self, pulsar) -> Optional[Dict]:
        """
        Calculate galactic acceleration using binary orbital period derivative path.
        
        Formula: Pbdot_Gal = Pbdot_obs - Pbdot_Shk - Pbdot_GR
        
        Args:
            pulsar: Pulsar database object
            
        Returns:
            Dictionary with calculation results or None if insufficient data
        """
        try:
            # Validate data availability
            validation = self.validate_binary_data(pulsar)
            if not validation['valid']:
                return ErrorResponseUtils.create_unavailable_response(validation['missing_parameters'])
            
            # Get distance for calculations
            distance_info = CoordinateConverter.get_distance(pulsar)
            distance_kpc = distance_info[0]
            
            # Observed values with uncertainties
            pbdot_obs = UncertaintyUtils.create_with_default_uncertainty(
                float(pulsar.pbdot), PhysicsConstants.DEFAULT_PBDOT_UNCERTAINTY
            )
            
            # Calculate corrections
            shklovskii_corr = self.calculate_shklovskii_correction_binary(pulsar, distance_kpc)
            gr_corr = self.calculate_gr_correction(pulsar)
            
            if shklovskii_corr is None or gr_corr is None:
                return ErrorResponseUtils.create_error_response('Correction calculations failed')
            
            # Convert corrections to uncertainties
            pbdot_shk = UncertaintyUtils.create_correction_uncertainty(shklovskii_corr)
            pbdot_gr = UncertaintyUtils.create_correction_uncertainty(gr_corr)
            
            # Calculate galactic acceleration
            pbdot_gal = pbdot_obs - pbdot_shk - pbdot_gr
            alos_gal = pbdot_gal / (float(pulsar.pb) * PhysicsConstants.SECONDS_PER_DAY) * PhysicsConstants.ACCELERATION_CONVERSION
            
            return {
                'available': True,
                'galactic_pdot': UncertaintyUtils.extract_value_uncertainty(pbdot_gal),
                'galactic_acceleration': UncertaintyUtils.extract_value_uncertainty(alos_gal),
                'components': {
                    'observed_pbdot': UncertaintyUtils.extract_value_uncertainty(pbdot_obs),
                    'shklovskii_correction': UncertaintyUtils.extract_value_uncertainty(pbdot_shk),
                    'gr_correction': UncertaintyUtils.extract_value_uncertainty(pbdot_gr)
                }
            }
            
        except Exception as e:
            self.logger.error(f"Binary acceleration calculation failed: {e}")
            return ErrorResponseUtils.create_error_response(str(e))
    
    def calculate_spin_acceleration(self, pulsar) -> Optional[Dict]:
        """
        Calculate galactic acceleration using spin frequency derivative path.
        
        Formula: Psdot_Gal = Psdot_obs - Psdot_Shk - Psdot_B
        
        Args:
            pulsar: Pulsar database object
            
        Returns:
            Dictionary with calculation results or None if insufficient data
        """
        try:
            # Validate data availability
            validation = self.validate_spin_data(pulsar)
            if not validation['valid']:
                return ErrorResponseUtils.create_unavailable_response(validation['missing_parameters'])
            
            # Get distance for calculations
            distance_info = CoordinateConverter.get_distance(pulsar)
            distance_kpc = distance_info[0]
            
            # Convert frequency derivatives to period derivatives
            f0 = float(pulsar.f0)
            f1 = float(pulsar.f1)
            
            # Period and period derivative from frequency data
            period = 1.0 / f0
            pdot_obs = -f1 / (f0 ** 2)
            
            # Create uncertainties
            pdot_obs_u = UncertaintyUtils.create_with_default_uncertainty(
                pdot_obs, PhysicsConstants.DEFAULT_F1_UNCERTAINTY
            )
            
            # Calculate corrections
            shklovskii_corr = self.calculate_shklovskii_correction_spin(pulsar, distance_kpc)
            magnetic_corr = self.calculate_magnetic_spindown(pulsar, shklovskii_corr)
            
            if shklovskii_corr is None or magnetic_corr is None:
                return ErrorResponseUtils.create_error_response('Correction calculations failed')
            
            # Convert to period derivative corrections
            pdot_shk = UncertaintyUtils.create_correction_uncertainty(shklovskii_corr)
            pdot_magnetic = UncertaintyUtils.create_correction_uncertainty(magnetic_corr)
            
            # Calculate galactic acceleration
            pdot_gal = pdot_obs_u - pdot_shk - pdot_magnetic
            alos_gal = pdot_gal / period * PhysicsConstants.ACCELERATION_CONVERSION
            
            return {
                'available': True,
                'galactic_pdot': UncertaintyUtils.extract_value_uncertainty(pdot_gal),
                'galactic_acceleration': UncertaintyUtils.extract_value_uncertainty(alos_gal),
                'components': {
                    'observed_pdot': UncertaintyUtils.extract_value_uncertainty(pdot_obs_u),
                    'shklovskii_correction': UncertaintyUtils.extract_value_uncertainty(pdot_shk),
                    'magnetic_correction': UncertaintyUtils.extract_value_uncertainty(pdot_magnetic)
                },
                'derived_from_frequency': {
                    'period': period,
                    'f0': f0,
                    'f1': f1
                }
            }
            
        except Exception as e:
            self.logger.error(f"Spin acceleration calculation failed: {e}")
            return ErrorResponseUtils.create_error_response(str(e))
    
    def calculate_all_accelerations(self, pulsar) -> Dict:
        """
        Calculate all available acceleration paths for a pulsar.
        
        Args:
            pulsar: Pulsar database object
            
        Returns:
            Dictionary with all calculation results and data status
        """
        results = {
            'binary_acceleration': self.calculate_binary_acceleration(pulsar),
            'spin_acceleration': self.calculate_spin_acceleration(pulsar),
            'position': CoordinateConverter.get_pulsar_position(pulsar)
        }
        
        # Determine data availability status
        all_missing = []
        if results['binary_acceleration'] and not results['binary_acceleration'].get('available', False):
            all_missing.extend(results['binary_acceleration'].get('missing_parameters', []))
        if results['spin_acceleration'] and not results['spin_acceleration'].get('available', False):
            all_missing.extend(results['spin_acceleration'].get('missing_parameters', []))
        
        results['data_status'] = {
            'binary_path_available': results['binary_acceleration'] and results['binary_acceleration'].get('available', False),
            'spin_path_available': results['spin_acceleration'] and results['spin_acceleration'].get('available', False),
            'position_available': results['position'] is not None,
            'missing_parameters': list(set(all_missing))  # Remove duplicates
        }
        
        return results
