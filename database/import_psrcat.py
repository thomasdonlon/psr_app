"""
PSRCAT database import script with ecliptic coordinate conversion.
Parses the ATNF psrcat.db downloadable file and imports pulsar data into the SQLAlchemy database.

Handles both equatorial (RAJ/DECJ) and ecliptic (ELONG/ELAT) coordinates,
converting ecliptic coordinates to equatorial using astropy.
"""

import re
from decimal import Decimal, InvalidOperation
from database.models import db, Pulsar
import logging
from astropy.coordinates import SkyCoord
from astropy import units as u
import warnings
from astropy.utils.exceptions import AstropyWarning
import sys
import os
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from flask import Flask
from config import Config

# Suppress astropy warnings for cleaner output
warnings.simplefilter('ignore', category=AstropyWarning)

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def convert_ecliptic_to_equatorial(elong_deg, elat_deg, epoch=2000.0):
    """
    Convert ecliptic coordinates to equatorial coordinates using astropy.
    
    Args:
        elong_deg (float): Ecliptic longitude in degrees
        elat_deg (float): Ecliptic latitude in degrees 
        epoch (float): Epoch for conversion (default 2000.0)
        
    Returns:
        tuple: (ra_deg, dec_deg) in J2000 equatorial coordinates
    """
    try:
        # Create ecliptic coordinate object
        ecliptic_coord = SkyCoord(
            lon=elong_deg * u.deg, 
            lat=elat_deg * u.deg, 
            frame='barycentrictrueecliptic',
            equinox=f'J{epoch}'
        )
        
        # Convert to ICRS (essentially J2000 equatorial)
        equatorial_coord = ecliptic_coord.icrs
        
        return float(equatorial_coord.ra.deg), float(equatorial_coord.dec.deg)
        
    except Exception as e:
        logger.warning(f"Failed to convert ecliptic coordinates ({elong_deg}, {elat_deg}): {e}")
        return None, None

def parse_coordinate_value(coord_str, coordinate_type=None):
    """
    Parse coordinate string which can be in various formats:
    - Decimal degrees: "123.456789"
    - Sexagesimal: "12:34:56.789" or "12h34m56.789s"
    
    Args:
        coord_str (str): Coordinate string to parse
        coordinate_type (str): 'RA' or 'DEC' to help with ambiguous cases
    
    Returns:
        float: Coordinate value in decimal degrees
    """
    if not coord_str or coord_str.strip() == '':
        return None
        
    coord_str = coord_str.strip()
    
    # Check if it's already in decimal format
    try:
        return float(coord_str)
    except ValueError:
        pass
    
    # Parse sexagesimal format (HH:MM:SS.sss or DDdMMmSS.sss)
    if ':' in coord_str or 'h' in coord_str or 'd' in coord_str:
        try:
            # Handle explicit hour/minute/second notation
            if 'h' in coord_str and 'm' in coord_str:
                # Parse format like "12h34m56.789s"
                coord = SkyCoord(coord_str, unit=(u.hourangle, u.deg))
                return float(coord.ra.deg if coordinate_type == 'RA' else coord.dec.deg)
        except:
            pass
        
        # Manual parsing for HH:MM:SS format
        parts = re.split(r'[:hms]', coord_str.replace('d', ':').replace('m', ':').replace('s', ''))
        parts = [p for p in parts if p.strip()]  # Remove empty parts
        
        if len(parts) >= 2:
            # Parse components (handling sign)
            first_part = parts[0]
            sign = -1 if first_part.startswith('-') else 1
            degrees_or_hours = abs(float(first_part))
            minutes = float(parts[1]) if parts[1] else 0
            seconds = float(parts[2]) if len(parts) > 2 and parts[2] else 0
            
            # Convert to decimal
            decimal = degrees_or_hours + minutes/60.0 + seconds/3600.0
            decimal *= sign
            
            # Determine if this is RA (hours) or DEC (degrees)
            is_ra_coordinate = False
            if coordinate_type == 'RA':
                is_ra_coordinate = True
            elif coordinate_type == 'DEC':
                is_ra_coordinate = False
            else:
                # Auto-detect: RA if explicitly marked with 'h' or if value suggests hours (0-24 range and positive)
                is_ra_coordinate = ('h' in coord_str or 
                                   (0 <= abs(decimal) <= 24 and not first_part.startswith('-')))
            
            # For RA, convert hours to degrees
            if is_ra_coordinate:
                decimal *= 15
                
            return decimal
    
    logger.warning(f"Could not parse coordinate: {coord_str}")
    return None

def safe_decimal_convert(value_str, precision=None):
    """
    Safely convert string to Decimal, handling scientific notation and errors.
    
    Args:
        value_str (str): String representation of number
        precision (int): Number of decimal places to round to
        
    Returns:
        Decimal or None: Converted value or None if conversion fails
    """
    if not value_str or value_str.strip() == '':
        return None
        
    try:
        # Handle scientific notation and clean up
        value_str = value_str.strip().upper()
        if 'E' in value_str:
            # Convert scientific notation
            value = float(value_str)
            result = Decimal(str(value))
        else:
            result = Decimal(value_str)
            
        # Round if precision specified
        if precision is not None:
            result = round(result, precision)
            
        return result
        
    except (InvalidOperation, ValueError) as e:
        logger.debug(f"Could not convert '{value_str}' to Decimal: {e}")
        return None

def parse_pulsar_block(lines):
    """
    Parse a single pulsar data block from psrcat.db format.
    
    Args:
        lines (list): List of lines for one pulsar
        
    Returns:
        dict: Parsed pulsar data with all fields
    """
    pulsar_data = {}
    
    for line in lines:
        # Skip comments and empty lines
        if line.startswith('#') or line.strip() == '' or line.startswith('@'):
            continue
            
        # Parse parameter lines: PARAM_NAME   value   uncertainty   reference
        if line and not line.startswith(' '):
            parts = line.split()
            if len(parts) >= 2:
                param_name = parts[0].upper()
                param_value = parts[1]
                
                # Special handling for different parameter types
                if param_name in ['PSRJ', 'PSRB', 'BINARY', 'TYPE', 'BINCOMP', 'ASSOC', 'SURVEY', 'EPHEM', 'CLK', 'UNITS']:
                    # String parameters 
                    pulsar_data[param_name.lower()] = param_value
                    
                elif param_name in ['RAJ', 'DECJ']:
                    # Coordinate parameters - need special parsing
                    coord_type = 'RA' if param_name == 'RAJ' else 'DEC'
                    coord_value = parse_coordinate_value(param_value, coord_type)
                    if coord_value is not None:
                        pulsar_data[param_name.lower()] = safe_decimal_convert(str(coord_value), 6)
                        
                elif param_name in ['ELONG', 'ELAT']:
                    # Ecliptic coordinates - store for conversion
                    coord_value = safe_decimal_convert(param_value, 6) 
                    if coord_value is not None:
                        pulsar_data[param_name.lower()] = coord_value
                        
                elif param_name in ['F0', 'F1', 'F2', 'PB', 'PBDOT', 'PX', 'ECC', 'A1', 'TASC', 'EPS1', 'EPS2', 'SINI', 'M2']:
                    # Numeric parameters with high precision
                    converted = safe_decimal_convert(param_value)
                    if converted is not None:
                        pulsar_data[param_name.lower()] = converted
                        
                elif param_name in ['PMRA', 'PMDEC', 'PMELONG', 'PMELAT', 'PM', 'DIST_DM', 'DIST_DM1']:
                    # Numeric parameters with moderate precision
                    converted = safe_decimal_convert(param_value, 4)
                    if converted is not None:
                        # Map DIST_DM1 to DIST_DM if DIST_DM not available
                        if param_name == 'DIST_DM1' and 'dist_dm' not in pulsar_data:
                            param_name = 'DIST_DM'
                        pulsar_data[param_name.lower()] = converted
    
    # Handle ecliptic to equatorial coordinate conversion
    if 'elong' in pulsar_data and 'elat' in pulsar_data and ('raj' not in pulsar_data or 'decj' not in pulsar_data):
        #logger.info(f"Converting ecliptic coordinates for {pulsar_data.get('psrj', 'unknown')}: ELONG={pulsar_data['elong']}, ELAT={pulsar_data['elat']}")
        
        ra_deg, dec_deg = convert_ecliptic_to_equatorial(
            float(pulsar_data['elong']), 
            float(pulsar_data['elat'])
        )
        
        if ra_deg is not None and dec_deg is not None:
            pulsar_data['raj'] = safe_decimal_convert(str(ra_deg), 6)
            pulsar_data['decj'] = safe_decimal_convert(str(dec_deg), 6)
            #logger.info(f"Converted to equatorial: RAJ={ra_deg:.6f}, DECJ={dec_deg:.6f}")
        else:
            logger.warning(f"Failed to convert ecliptic coordinates for {pulsar_data.get('psrj', 'unknown')}")
    
    return pulsar_data

def import_psrcat_data(db_filepath, app_context):
    """
    Import pulsar data from psrcat.db file.
    
    Args:
        db_filepath (str): Path to psrcat.db file
        app_context: Flask application context
        
    Returns:
        int: Number of pulsars imported
    """
    imported_count = 0
    conversion_count = 0
    error_count = 0
    
    with app_context:
        logger.info(f"Starting import from {db_filepath}")
        
        with open(db_filepath, 'r', encoding='utf-8', errors='ignore') as f:
            content = f.read()
            
        # Split into pulsar blocks (separated by @----- lines)
        pulsar_blocks = re.split(r'@-+', content)
        
        for block in pulsar_blocks:
            lines = block.strip().split('\n')
            
            if not lines or not any('PSRJ' in line for line in lines):
                continue
                
            try:
                pulsar_data = parse_pulsar_block(lines)
                
                if not pulsar_data.get('psrj'):
                    continue
                    
                # Check if this pulsar already exists
                existing = Pulsar.query.filter_by(psrj=pulsar_data['psrj']).first()
                if existing:
                    logger.debug(f"Pulsar {pulsar_data['psrj']} already exists, skipping")
                    continue
                    
                # Create new pulsar record
                pulsar = Pulsar(
                    psrj=pulsar_data.get('psrj'),
                    psrb=pulsar_data.get('psrb'),
                    raj=pulsar_data.get('raj'),
                    decj=pulsar_data.get('decj'),
                    pmra=pulsar_data.get('pmra'),
                    pmdec=pulsar_data.get('pmdec'), 
                    pmelong=pulsar_data.get('pmelong'),
                    pmelat=pulsar_data.get('pmelat'),
                    f0=pulsar_data.get('f0'),
                    f1=pulsar_data.get('f1'),
                    f2=pulsar_data.get('f2'),
                    px=pulsar_data.get('px'),
                    binary=pulsar_data.get('binary'),
                    ecc=pulsar_data.get('ecc'),
                    pb=pulsar_data.get('pb'),
                    pbdot=pulsar_data.get('pbdot'),
                    dist_dm=pulsar_data.get('dist_dm'),
                    bincomp=pulsar_data.get('bincomp'),
                    assoc=pulsar_data.get('assoc')
                )

                #set pm if pmra and pmdec are available
                try:
                    if (pulsar.pmra is not None and pulsar.pmdec is not None):
                        pmra_val = float(pulsar.pmra)
                        pmdec_val = float(pulsar.pmdec)
                        pulsar.pm = Decimal(str((pmra_val ** 2 + pmdec_val ** 2) ** 0.5))
                    elif (pulsar.pmelong is not None and pulsar.pmelat is not None):
                        pmelong_val = float(pulsar.pmelong)
                        pmelat_val = float(pulsar.pmelat)
                        pulsar.pm = Decimal(str((pmelong_val ** 2 + pmelat_val ** 2) ** 0.5))
                except (ValueError, TypeError) as e:
                    logger.warning(f"Failed to calculate total proper motion for {pulsar_data.get('psrj', 'unknown')}: {e}")
                    pulsar.pm = None
                
                db.session.add(pulsar)
                imported_count += 1
                
                # Track coordinate conversions
                if 'elong' in pulsar_data and pulsar_data.get('raj') is not None:
                    conversion_count += 1
                    
                if imported_count % 100 == 0:
                    logger.info(f"Imported {imported_count} pulsars (converted {conversion_count} from ecliptic)...")
                    
            except Exception as e:
                error_count += 1
                logger.error(f"Error parsing pulsar block: {e}")
                if error_count < 5:  # Show first few errors
                    logger.debug(f"Problematic block: {lines[:3]}")
                    
        # Commit all changes
        db.session.commit()
        
        logger.info(f"Import complete: {imported_count} pulsars imported")
        logger.info(f"Coordinate conversions: {conversion_count} ecliptic->equatorial")
        logger.info(f"Errors encountered: {error_count}")
        
        return imported_count

def main():
    """Standalone script to import psrcat data."""
    app = Flask(__name__)
    app.config.from_object(Config)
    
    from database.models import db
    db.init_app(app)
    
    psrcat_path = '/home/donlon/Desktop/code/psr_app/psrcat_tar/psrcat.db'
    
    with app.app_context():
        # Create tables
        db.create_all()
        
        # Clear existing data
        logger.info("Clearing existing pulsar data...")
        Pulsar.query.delete()
        db.session.commit()
        
        # Import new data
        import_psrcat_data(psrcat_path, app.app_context())
        
        # Show statistics
        total_count = Pulsar.query.count()
        with_coords = Pulsar.query.filter(
            (Pulsar.raj.isnot(None)) & (Pulsar.decj.isnot(None))
        ).count()
        
        logger.info(f"Final statistics:")
        logger.info(f"  Total pulsars: {total_count}")
        logger.info(f"  With equatorial coordinates: {with_coords}")
        logger.info(f"  Coordinate coverage: {100 * with_coords / total_count if total_count > 0 else 0:.1f}%")

if __name__ == '__main__':
    main()