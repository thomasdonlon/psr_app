import os

class Config:
    TIMING_INVENTORY = os.environ.get("PSR_TIMING_INVENTORY")
    DISCOVERY_ROSTER = os.environ.get("PSR_DISCOVERY_ROSTER")
    CORRELATION_INVENTORY = os.environ.get("PSR_CORRELATION_INVENTORY")
    FIELD_LINEAGE = os.environ.get("PSR_FIELD_LINEAGE")
    ACCELERATION_RELEASE = os.environ.get("PAD_ACCELERATION_RELEASE")
    ACCELERATION_RELEASES = os.environ.get("PAD_RELEASE_ARCHIVE")
    COMPILED_MAPS = os.environ.get('PAD_MAP_PRODUCTS')
    SQLALCHEMY_DATABASE_URI = os.environ.get('DATABASE_URL') or 'sqlite:///' + os.path.join(os.path.dirname(os.path.abspath(__file__)), 'app.db')
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    
    # Galaxy parameters
    SUN_POSITION = (-8.0, 0.0, 0.0)  # kpc
    GALAXY_RANGE = 15.0  # kpc, used for setting the scale of plotting and GPR field mapping
    
    # Calculation settings
    DEFAULT_GRID_RESOLUTION = 0.25  # kpc (set lower for better plots, higher for speed) #TODO: Toggle this on the app side for user control
    GPR_BUFFER = 0.5  # kpc, sets buffer around pulsar positions for GPR field mapping to ensure coverage of nearby regions
    
    # GPR-specific settings
    GPR_MIN_PULSARS = 3  # Minimum allowed pulsars for field mapping
    GPR_KERNEL_FALLBACK = 0.5  # kpc fallback length scale for poor optimization

# Physics Constants (Donlon et al. 2025 methodology, give or take)
class PhysicsConstants:
    """
    Physics constants used in pulsar acceleration calculations.
    All values and uncertainties based on Donlon et al. 2025 methodology.
    """
    
    # Conversion factors
    ACCELERATION_CONVERSION = 9.454e18  # [mm/s/yr] / [s/s] - c*sec_per_year*mm_per_m / (sec_per_day*days_in_year), puts acceleration in units of mm/s/yr for easier interpretation and comparison to typical pulsar accelerations
    
    # Time conversions
    SECONDS_PER_DAY = 86400.0  # [s/day] 
    DAYS_PER_YEAR = 365.24  # [days/year] - Julian year
    HOURS_PER_DAY = 24.0  # [hours/day]
    
    # Angular conversions  
    ARCSEC_PER_DEG = 3600.0  # [arcsec/deg]
    MAS_PER_ARCSEC = 1000.0  # [milliarcsec/arcsec] 
    RAD_PER_DEG = 3.141592653589793 / 180.0  # [rad/deg]
    
    # Physical constants
    SPEED_OF_LIGHT_KPC_S = 9.716e-12  # [kpc/s]
    GRAVITATIONAL_CONSTANT = 6.67430e-11  # [m^3/(kg s^2)]
    SPEED_OF_LIGHT_M_S = 299792458  # [m/s]
    SOLAR_MASS_KG = 1.989e30  # [kg]
    
    # Default uncertainty assumptions (Donlon et al. 2025) #TODO: Actually implement uncertainty handling rather than using these placeholders
    DEFAULT_PBDOT_UNCERTAINTY = 0.1  # 10% relative uncertainty
    DEFAULT_F1_UNCERTAINTY = 0.1  # 10% relative uncertainty
    CORRECTION_UNCERTAINTY = 0.2  # 20% relative uncertainty
    FALLBACK_ACCEL_UNCERTAINTY = 0.1  # 10% fallback uncertainty
    
    # Empirical calibration constants (Donlon et al. 2025)
    MAGNETIC_FIELD_COEFF = 3.2e19  # [Gauss s^-1/2] - coefficient for Bsurf calculation
    SPINDOWN_CORRECTION_SLOPE = 5.9e-29  # [1/Gauss] - empirical correction slope 
    SPINDOWN_CORRECTION_INTERCEPT = -2.8e-21  # [s/s] - empirical correction intercept
