from flask_sqlalchemy import SQLAlchemy

db = SQLAlchemy()

class Pulsar(db.Model):
    __tablename__ = 'pulsars'
    
    id = db.Column(db.Integer, primary_key=True)
    psrj = db.Column(db.String(20), unique=True, nullable=False, index=True)
    psrb = db.Column(db.String(20))
    raj = db.Column(db.Numeric(10, 6))  # Right Ascension (J2000)
    decj = db.Column(db.Numeric(10, 6))  # Declination (J2000) 
    pmra = db.Column(db.Numeric(10, 4))  # Proper motion in RA
    pmdec = db.Column(db.Numeric(10, 4))  # Proper motion in DEC
    pmelong = db.Column(db.Numeric(10, 4))  # Proper motion in ecliptic longitude
    pmelat = db.Column(db.Numeric(10, 4))  # Proper motion in ecliptic latitude
    pm = db.Column(db.Numeric(10, 4))  # Total proper motion (mas/yr)
    f0 = db.Column(db.Numeric(15, 10))  # Spin frequency (Hz)
    f1 = db.Column(db.Numeric(20, 15))  # First derivative of frequency
    f2 = db.Column(db.Numeric(25, 20))  # Second derivative of frequency
    px = db.Column(db.Numeric(10, 6))  # Parallax (mas)
    binary = db.Column(db.String(10))  # Binary flag
    ecc = db.Column(db.Numeric(10, 8))  # Eccentricity
    pb = db.Column(db.Numeric(15, 10))  # Orbital period (days)
    pbdot = db.Column(db.Numeric(20, 15))  # Orbital period derivative
    dist_dm = db.Column(db.Numeric(10, 4))  # DM-derived distance (kpc)
    bincomp = db.Column(db.String(50))  # Binary companion type
    assoc = db.Column(db.String(100))  # Associations 
    
    def __repr__(self):
        return f'<Pulsar {self.psrj}>'
    
    def to_dict(self):
        """Convert pulsar to dictionary for JSON serialization"""
        return {
            'psrj': self.psrj,
            'psrb': self.psrb,
            'raj': float(self.raj) if self.raj else None,
            'decj': float(self.decj) if self.decj else None,
            'pmra': float(self.pmra) if self.pmra else None,
            'pmdec': float(self.pmdec) if self.pmdec else None,
            'pmelong': float(self.pmelong) if self.pmelong else None,
            'pmelat': float(self.pmelat) if self.pmelat else None,
            'pm': float(self.pm) if self.pm else None,
            'f0': float(self.f0) if self.f0 else None,
            'f1': float(self.f1) if self.f1 else None,
            'f2': float(self.f2) if self.f2 else None,
            'px': float(self.px) if self.px else None,
            'binary': self.binary,
            'ecc': float(self.ecc) if self.ecc else None,
            'pb': float(self.pb) if self.pb else None,
            'pbdot': float(self.pbdot) if self.pbdot else None,
            'dist_dm': float(self.dist_dm) if self.dist_dm else None,
            'bincomp': self.bincomp,
            'assoc': self.assoc
        }