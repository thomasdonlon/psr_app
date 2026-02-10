from database.models import db, Pulsar

def init_db(app):
    """Initialize the database"""
    with app.app_context():
        db.create_all()
        print("Database tables created.")
        
        # Check if we already have data
        pulsar_count = Pulsar.query.count()
        if pulsar_count == 0:
            print("No pulsars found in database. Running import_psrcat.py to populate database.")
            from database.import_psrcat import main as import_psrcat
            import_psrcat()
        else:
            print(f"Database contains {pulsar_count} pulsars.")

def reset_db(app):
    """Reset the database (drop and recreate tables)"""
    with app.app_context():
        db.drop_all()
        db.create_all()
        print("Database reset complete.")