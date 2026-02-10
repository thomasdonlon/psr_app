"""
Coordinate conversion utilities for pulsar position calculations.
Implements proper RA/DEC to Galactic Cartesian coordinate transformation using astropy.
"""
import numpy as np
from uncertainties import ufloat
from typing import Tuple, Optional, Union, Dict, List
from astropy.coordinates import SkyCoord, Galactocentric, ICRS
from astropy import units as u
from config import Config
from .utils import ValidationUtils

class CoordinateConverter:
    """Handles coordinate system conversions for pulsar positions."""
    
    @staticmethod
    def get_distance(pulsar) -> Optional[Tuple[float, str]]:
        """
        Get pulsar distance using priority: parallax -> DIST_DM -> None
        
        Args:
            pulsar: Pulsar database object
            
        Returns:
            Tuple of (distance_kpc, method) or None if no distance available
        """
        # Priority 1: Parallax distance
        if pulsar.px is not None and float(pulsar.px) > 0:
            px_mas = float(pulsar.px)
            distance_kpc = 1.0 / px_mas  # Convert mas to kpc
            return distance_kpc, "parallax"
        
        # Priority 2: DM-derived distance 
        if pulsar.dist_dm is not None and float(pulsar.dist_dm) > 0:
            return float(pulsar.dist_dm), "dist_dm"
        
        # No distance available
        return None
    
    @staticmethod
    def radec_to_cartesian(raj: float, decj: float, distance_kpc: float) -> Tuple[float, float, float]:
        """
        Convert RA/DEC coordinates to Cartesian galactic coordinates using astropy.
        
        Performs proper coordinate transformation from ICRS (J2000) to 
        Galactocentric Cartesian coordinates.
        
        Args:
            raj: Right Ascension in degrees (J2000)
            decj: Declination in degrees (J2000) 
            distance_kpc: Distance in kiloparsecs
            
        Returns:
            (x, y, z) coordinates in kpc relative to galactic center
        """
        # Create SkyCoord object in ICRS (J2000)
        coord = SkyCoord(
            ra=raj * u.deg,
            dec=decj * u.deg, 
            distance=distance_kpc * u.kpc,
            frame='icrs'
        )
        
        # Transform to Galactocentric frame
        # Uses default galactocentric parameters (Sun at 8 kpc from center)
        galcen_coord = coord.transform_to(Galactocentric())
        
        # Extract Cartesian coordinates in kpc
        x = galcen_coord.x.to(u.kpc).value
        y = galcen_coord.y.to(u.kpc).value  
        z = galcen_coord.z.to(u.kpc).value
        
        return x, y, z
    
    @staticmethod
    def get_pulsar_position(pulsar) -> Optional[dict]:
        """
        Calculate galactic Cartesian coordinates for a pulsar.
        
        Args:
            pulsar: Pulsar database object
            
        Returns:
            Dictionary with position data or None if insufficient data
        """
        # Check required coordinate data
        if pulsar.raj is None or pulsar.decj is None:
            return None
            
        # Get distance
        distance_info = CoordinateConverter.get_distance(pulsar)
        if distance_info is None:
            return None
            
        distance_kpc, distance_method = distance_info
        
        try:
            # Convert to Galactocentric Cartesian coordinates
            x, y, z = CoordinateConverter.radec_to_cartesian(
                float(pulsar.raj), float(pulsar.decj), distance_kpc
            )
            
            return {
                'coordinates': {
                    'x_kpc': x,
                    'y_kpc': y, 
                    'z_kpc': z
                },
                'distance': {
                    'value_kpc': distance_kpc,
                    'method': distance_method
                },
                'sun_position': {
                    'x_kpc': Config.SUN_POSITION[0],
                    'y_kpc': Config.SUN_POSITION[1],
                    'z_kpc': Config.SUN_POSITION[2]
                }
            }
        except Exception as e:
            # Coordinate transformation failed
            return None
