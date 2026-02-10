"""
Science modules for pulsar acceleration analysis.

This package contains:
- acceleration.py: Galactic acceleration calculations for pulsars
- coordinates.py: Coordinate system conversion utilities
- gpr_field.py: Gaussian Process Regression for acceleration field mapping
- plotting.py: Visualization functions
- utils.py: Utility functions for data validation and error handling
"""

__version__ = "1.0.0"
__author__ = "Thomas Donlon II"

# Import main classes for easier access
from .acceleration import AccelerationCalculator
from .coordinates import CoordinateConverter

__all__ = ['AccelerationCalculator', 'CoordinateConverter']