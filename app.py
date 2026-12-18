from flask import Flask, render_template, request, jsonify
from config import Config
import os
import logging

def create_app(config_class=Config):
    app = Flask(__name__)
    app.config.from_object(config_class)
    if app.config.get("TIMING_INVENTORY"):
        from catalog.web import register_catalog

        register_catalog(app)
        return app

    from flask_wtf.csrf import CSRFProtect
    from database.models import db, Pulsar
    from database.db_setup import init_db
    from science.acceleration import AccelerationCalculator
    from science.plotting import create_galaxy_plots
    from science.gpr_field import GPRFieldMapper
    
    # Initialize extensions
    db.init_app(app)
    csrf = CSRFProtect(app)
    
    # Initialize database
    init_db(app)
    
    @app.route('/')
    def index():
        return render_template('index.html')
    
    @app.route('/field-map')
    def field_map():
        return render_template('field_map.html')
    
    @app.route('/search/autocomplete')
    def search_autocomplete():
        """Autocomplete endpoint for pulsar names"""
        query = request.args.get('q', '').strip().upper()

        if len(query) < 2:
            return jsonify([])
        
        # Search by PSRJ and PSRB names
        pulsars = Pulsar.query.filter(
            (Pulsar.psrj.ilike(f'%{query}%')) |
            (Pulsar.psrb.ilike(f'%{query}%'))
        ).limit(10).all()

        if len(pulsars) < 2 and (pulsars[0].psrb == query or pulsars[0].psrj == query):
            return jsonify([])
        
        results = []
        for pulsar in pulsars:
            results.append({
                'value': pulsar.psrj,
                'label': f"{pulsar.psrj}" + (f" ({pulsar.psrb})" if pulsar.psrb else "")
            })
        
        return jsonify(results)
    
    @app.route('/search/pulsar/<psrj>')
    def search_pulsar(psrj):
        """Get pulsar data by PSRJ name with acceleration calculations and galaxy plots"""
        pulsar = Pulsar.query.filter(
            (Pulsar.psrj.ilike(psrj)) |
            (Pulsar.psrb.ilike(psrj))
        ).first()
        
        if not pulsar:
            return jsonify({'error': 'Pulsar not found'}), 404
        
        # Initialize acceleration calculator
        calc = AccelerationCalculator() #This may be a bit misnamed now, TODO? 
        
        # Perform acceleration calculations
        try:
            calculations = calc.calculate_all_accelerations(pulsar)
        except Exception as e:
            logging.error(f"Acceleration calculation failed for {psrj}: {e}")
            calculations = {
                'binary_acceleration': {'available': False, 'error': 'Calculation error'},
                'spin_acceleration': {'available': False, 'error': 'Calculation error'},
                'position': None,
                'data_status': {
                    'binary_path_available': False,
                    'spin_path_available': False,
                    'position_available': False,
                    'missing_parameters': ['calculation_error']
                }
            }
        
        # Generate galaxy position plots if position data available
        galaxy_plots = {'available': False}
        if calculations.get('position') is not None:
            try:
                images_dir = os.path.join(app.root_path, 'images')
                galaxy_plots = create_galaxy_plots(
                    pulsar.psrj, 
                    calculations['position'], 
                    images_dir
                )
            except Exception as e:
                logging.error(f"Galaxy plot generation failed for {psrj}: {e}")
                galaxy_plots = {
                    'available': False, 
                    'error': f'Plot generation error: {str(e)}'
                }
        
        return jsonify({
            'success': True,
            'pulsar': pulsar.to_dict(),
            'calculations': calculations,
            'galaxy_plots': galaxy_plots
        })
    
    @csrf.exempt #TODO: would need to set up actual CSRF tokens in frontend to use this securely, but for now we can disable for testing
    @app.route('/generate-field', methods=['POST'])
    def generate_field():
        """Generate acceleration field mapping using GPR for multiple pulsars"""
        try:
            # Parse request data
            data = request.get_json()
            if not data or 'pulsars' not in data:
                return jsonify({'error': 'Invalid request data'}), 400
            
            pulsar_names = data['pulsars']
            if not isinstance(pulsar_names, list) or len(pulsar_names) == 0:
                return jsonify({'error': 'No pulsar names provided'}), 400
            
            # Look up pulsars in database
            pulsars = []
            not_found = []
            
            for name in pulsar_names:
                pulsar = Pulsar.query.filter(
                    (Pulsar.psrj.ilike(name.strip())) |
                    (Pulsar.psrb.ilike(name.strip()))
                ).first()
                
                if pulsar:
                    pulsars.append(pulsar)
                else:
                    not_found.append(name.strip())
            
            if len(pulsars) == 0:
                return jsonify({
                    'error': 'No valid pulsars found in database',
                    'not_found': not_found
                }), 404
            
            # Initialize GPR field mapper
            gpr_mapper = GPRFieldMapper(config_class)
            
            # Process field mapping request
            logging.info(f"Starting GPR field mapping for {len(pulsars)} pulsars")
            results = gpr_mapper.process_field_mapping_request(pulsars)
            
            # Add not_found pulsars to response if any
            if not_found:
                results['not_found_pulsars'] = not_found
            
            return jsonify(results)
            
        except Exception as e:
            logging.error(f"Field generation failed: {e}")
            return jsonify({
                'success': False,
                'error': f'Internal server error: {str(e)}'
            }), 500
    
    @app.errorhandler(404)
    def not_found_error(error):
        return render_template('errors/404.html'), 404
    
    @app.errorhandler(500)
    def internal_error(error):
        db.session.rollback()
        return render_template('errors/500.html'), 500
    
    return app

def create_catalog_app(config_class=Config):
    """Public read-only entry point: never fall back to live legacy calculations."""
    if not getattr(config_class, 'TIMING_INVENTORY', None):
        raise ValueError('PSR_TIMING_INVENTORY is required for the compiled catalog host')
    return create_app(config_class)


if __name__ == '__main__':
    app = create_app()
    app.run()
