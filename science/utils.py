"""
Utilities for various scientific calculations and data validation used in the other science modules. 
"""
from uncertainties import ufloat
from typing import Dict, List
from config import PhysicsConstants

class ErrorResponseUtils:
    """Utility functions for standardized error responses."""
    
    @staticmethod
    def create_unavailable_response(missing_parameters: List[str]) -> Dict:
        """Create standard unavailable calculation response."""
        return {
            'available': False,
            'missing_parameters': missing_parameters
        }
    
    @staticmethod
    def create_error_response(error_message: str) -> Dict:
        """Create standard error response."""
        return {
            'available': False,
            'error': error_message
        }


class UncertaintyUtils:
    """Utility functions for handling uncertainties.ufloat objects."""
    
    @staticmethod
    def create_with_default_uncertainty(value: float, relative_uncertainty: float) -> ufloat:
        """Create ufloat with relative uncertainty."""
        return ufloat(value, abs(value) * relative_uncertainty)
    
    @staticmethod
    def create_correction_uncertainty(correction: float) -> ufloat:
        """Create ufloat for corrections with standard 20% uncertainty."""
        return ufloat(correction, abs(correction) * PhysicsConstants.CORRECTION_UNCERTAINTY)
    
    @staticmethod
    def extract_value_uncertainty(ufloat_obj) -> Dict:
        """Extract value and uncertainty from ufloat object."""
        if hasattr(ufloat_obj, 'nominal_value'):
            return {
                'value': ufloat_obj.nominal_value,
                'uncertainty': ufloat_obj.std_dev
            }
        else:
            # Handle case where it's just a number
            return {
                'value': float(ufloat_obj),
                'uncertainty': None
            }
        
class ValidationUtils:
    """Utilities for parameter validation with improved naming."""
    
    # Mapping from new descriptive names to database field names
    PARAMETER_MAPPING = {
        'right_ascension': 'raj',
        'declination': 'decj', 
        'parallax_distance': 'px',
        'dispersion_measure_distance': 'dist_dm',
        'orbital_period_days': 'pb',
        'orbital_period_derivative': 'pbdot',
        'spin_frequency': 'f0',
        'spin_frequency_derivative': 'f1',
        'proper_motion': 'pm'
    }
    
    @classmethod
    def validate_required_parameters(cls, pulsar, required_params: List[str]) -> Dict:
        """Validate that pulsar has required parameters.
        
        Args:
            pulsar: Pulsar database object
            required_params: List of required parameter names (using new descriptive names)
            
        Returns:
            Dictionary with validation results
        """
        missing_params = []
        
        for param_name in required_params:
            # Convert descriptive name to database field name
            db_field = cls.PARAMETER_MAPPING.get(param_name, param_name)
            
            if not hasattr(pulsar, db_field) or getattr(pulsar, db_field) is None:
                missing_params.append(param_name)  # Use descriptive name in error
                
        return {
            'valid': len(missing_params) == 0,
            'missing_parameters': missing_params
        }
    
    @classmethod
    def validate_position_parameters(cls, pulsar) -> Dict:
        """Validate position-related parameters."""
        position_params = ['right_ascension', 'declination']
        distance_params = ['parallax_distance', 'dispersion_measure_distance']
        
        # Check basic position parameters
        position_result = cls.validate_required_parameters(pulsar, position_params)
        
        # Check that at least one distance method is available
        has_px = pulsar.px is not None and float(pulsar.px) > 0
        has_dist_dm = pulsar.dist_dm is not None and float(pulsar.dist_dm) > 0
        
        missing_params = position_result['missing_parameters'].copy()
        
        if not (has_px or has_dist_dm):
            missing_params.extend(['parallax_distance_or_dispersion_measure_distance'])
            
        return {
            'valid': len(missing_params) == 0,
            'missing_parameters': missing_params,
            'has_position_coordinates': position_result['valid'],
            'has_distance': has_px or has_dist_dm,
            'distance_method': 'parallax' if has_px else 'dispersion_measure' if has_dist_dm else None
        }
    
    @classmethod
    def validate_binary_parameters(cls, pulsar) -> Dict:
        """Validate binary acceleration path parameters."""
        binary_params = ['orbital_period_days', 'orbital_period_derivative']
        
        # Check binary-specific parameters
        binary_result = cls.validate_required_parameters(pulsar, binary_params)
        
        # Also need position parameters
        position_result = cls.validate_position_parameters(pulsar)
        
        all_missing = binary_result['missing_parameters'] + position_result['missing_parameters']
        
        return {
            'valid': len(all_missing) == 0,
            'missing_parameters': list(set(all_missing)),  # Remove duplicates
            'has_binary_data': binary_result['valid'],
            'has_position_data': position_result['valid']
        }
    
    @classmethod
    def validate_spin_parameters(cls, pulsar) -> Dict:
        """Validate spin acceleration path parameters."""
        spin_params = ['spin_frequency', 'spin_frequency_derivative']
        
        # Check spin-specific parameters
        spin_result = cls.validate_required_parameters(pulsar, spin_params)
        
        # Also need position parameters
        position_result = cls.validate_position_parameters(pulsar)
        
        all_missing = spin_result['missing_parameters'] + position_result['missing_parameters']
        
        return {
            'valid': len(all_missing) == 0,
            'missing_parameters': list(set(all_missing)),  # Remove duplicates
            'has_spin_data': spin_result['valid'],
            'has_position_data': position_result['valid']
        }