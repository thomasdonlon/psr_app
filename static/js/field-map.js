// Field mapping functionality for pulsar webapp

class FieldMapping {
    constructor() {
        this.form = document.getElementById('fieldMapForm');
        this.pulsarList = document.getElementById('pulsarList');
        this.generateButton = document.getElementById('generateButton');
        this.fieldResults = document.getElementById('fieldResults');
        this.loadingState = document.getElementById('fieldLoadingState');
        
        this.initializeFieldMapping();
    }
    
    initializeFieldMapping() {
        if (!this.form) return;
        
        this.form.addEventListener('submit', (e) => {
            e.preventDefault();
            this.generateFieldMap();
        });
        
        // Real-time validation of pulsar names
        this.pulsarList.addEventListener('input', 
            window.pulsarApp.debounce(() => this.validatePulsarNames(), 500)
        );
    }
    
    async validatePulsarNames() {
        const pulsarNames = this.getPulsarNames();
        
        if (pulsarNames.length === 0) {
            this.generateButton.disabled = false;
            return;
        }
        
        // For MVP Phase 1, just enable the button if we have names
        this.generateButton.disabled = false;
        
        // In future phases, we would validate each name against the database
    }
    
    getPulsarNames() {
        const text = this.pulsarList.value.trim();
        if (!text) return [];
        
        return text.split('\n')
            .map(line => line.trim())
            .filter(line => line.length > 0);
    }
    
    async generateFieldMap() {
        const pulsarNames = this.getPulsarNames();
        
        if (pulsarNames.length === 0) {
            window.pulsarApp.showError('Please enter at least one pulsar name', 'fieldResults');
            return;
        }
        
        this.showLoading();
        this.generateButton.disabled = true;
        
        try {
            await this.processFieldGeneration(pulsarNames);
            
        } catch (error) {
            console.error('Field generation error:', error);
            window.pulsarApp.showError('Error generating acceleration field. Please try again.', 'fieldResults');
        } finally {
            this.hideLoading();
            this.generateButton.disabled = false;
        }
    }
    
    async processFieldGeneration(pulsarNames) {
        // Update loading message
        this.updateLoadingMessage('Processing pulsar list...');
        
        // Make the API call to generate field
        const response = await fetch('/generate-field', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
            },
            body: JSON.stringify({
                pulsars: pulsarNames
            })
        });
        
        if (!response.ok) {
            throw new Error(`HTTP ${response.status}: ${response.statusText}`);
        }
        
        const result = await response.json();
        
        if (!result.success) {
            throw new Error(result.error || 'Field generation failed');
        }
        
        // Display results
        this.displayFieldResults(result);
    }
    
    updateLoadingMessage(message) {
        const loadingText = this.loadingState.querySelector('.loading-text');
        if (loadingText) {
            loadingText.textContent = message;
        }
    }
    
    showLoading() {
        this.loadingState.style.display = 'flex';
        this.fieldResults.style.display = 'none';
    }
    
    hideLoading() {
        this.loadingState.style.display = 'none';
    }
    
    displayFieldResults(result) {
        let html = '';
        
        // Show warnings for not found pulsars
        if (result.not_found_pulsars && result.not_found_pulsars.length > 0) {
            html += `
                <div class="error-message">
                    The following pulsars were not found: ${result.not_found_pulsars.join(', ')}
                </div>
            `;
        }
        
        const validationResults = result.validation_results;
        const validCount = validationResults.total_valid;
        const invalidCount = validationResults.total_invalid;
        
        // Show validation summary
        if (validCount === 0) {
            html += `
                <div class="error-message">
                    No pulsars with sufficient data for field mapping. 
                    Position and acceleration data are required.
                </div>
            `;
        } else {
            // Success message with counts
            html += `
                <div class="success-message">
                    Successfully processed ${validCount} pulsars for field mapping
                    ${invalidCount > 0 ? ` (${invalidCount} pulsars excluded due to insufficient data)` : ''}
                </div>
            `;
            
            // Show field visualizations if available
            if (result.field_visualizations) {
                html += this.createFieldVisualizationsDisplay(result.field_visualizations, result.grid_info);
            }
            
            // Show pulsar data preview below the field maps
            if (result.pulsar_summary && result.pulsar_summary.length > 0) {
                html += this.createPulsarDataPreview(result.pulsar_summary);
            } else if (validCount < 2) {
                html += `
                    <div class="warning-message">
                        At least 2 pulsars with valid data are required for field mapping.
                        Currently have ${validCount} valid pulsar${validCount === 1 ? '' : 's'}.
                    </div>
                `;
            }
            
            // Show invalid pulsars if any
            if (invalidCount > 0) {
                html += this.createInvalidPulsarsDisplay(validationResults.invalid_pulsars);
            }
        }
        
        this.fieldResults.innerHTML = html;
        this.fieldResults.style.display = 'block';
        
        // Scroll to results
        this.fieldResults.scrollIntoView({ behavior: 'smooth' });
    }
    
    createPulsarDataPreview(pulsarSummary) {
        return `
            <div class="pulsar-data-section">
                <h3 class="section-title">
                    Pulsar Acceleration Data
                    <span class="pulsar-count">(${pulsarSummary.length} pulsar${pulsarSummary.length === 1 ? '' : 's'})</span>
                </h3>
                
                <div class="table-container">
                    <table class="pulsar-data-table">
                        <thead class="table-header">
                            <tr>
                                <th>Pulsar Name</th>
                                <th>Galactic Acceleration</th>
                                <th>Uncertainty</th>
                                <th>Type</th>
                                <th>X Position</th>
                                <th>Y Position</th>
                                <th>Z Position</th>
                            </tr>
                        </thead>
                        <tbody>
                            ${pulsarSummary.length > 0 ? pulsarSummary.map(pulsar => `
                                <tr>
                                    <td class="data-cell-name">${pulsar.psrj}</td>
                                    <td class="data-cell-numeric">${this.formatScientific(pulsar.galactic_accel_mm_s_yr)} mm/s/yr</td>
                                    <td class="data-cell-numeric">±${this.formatScientific(pulsar.uncertainty_mm_s_yr)} mm/s/yr</td>
                                    <td>
                                        <span class="calculation-type-badge calculation-type-${pulsar.acceleration_type.toLowerCase()}">
                                            ${pulsar.acceleration_type}
                                        </span>
                                    </td>
                                    <td class="data-cell-position">${parseFloat(pulsar.x_kpc).toFixed(2)} kpc</td>
                                    <td class="data-cell-position">${parseFloat(pulsar.y_kpc).toFixed(2)} kpc</td>
                                    <td class="data-cell-position">${parseFloat(pulsar.z_kpc).toFixed(2)} kpc</td>
                                </tr>
                            `).join('') : `
                                <tr>
                                    <td colspan="7" class="table-empty-state">
                                        No pulsar data available
                                    </td>
                                </tr>
                            `}
                        </tbody>
                    </table>
                </div>
            </div>
        `;
    }
    
    createFieldVisualizationsDisplay(visualizations, gridInfo) {
        return `
            <div class="result-card" style="margin-top: 2rem;">
                <h3 style="color: var(--accent-blue); margin-bottom: 1rem; font-family: var(--font-display);">
                    Galactic Acceleration Field Maps
                </h3>
                
                <div class="grid-info" style="
                    background: var(--bg-tertiary); 
                    border-radius: 6px; 
                    padding: 1rem; 
                    margin-bottom: 1.5rem; 
                    font-size: 0.85rem;
                ">
                    <div style="color: var(--text-secondary); margin-bottom: 0.5rem;">Grid Information:</div>
                    <div style="display: grid; grid-template-columns: repeat(auto-fit, minmax(150px, 1fr)); gap: 0.5rem;">
                        <span style="color: var(--text-primary);">
                            Resolution: <strong>${gridInfo.resolution_kpc} kpc</strong>
                        </span>
                        <span style="color: var(--text-primary);">
                            X Range: <strong>[${gridInfo.x_range[0].toFixed(1)}, ${gridInfo.x_range[1].toFixed(1)}] kpc</strong>
                        </span>
                        <span style="color: var(--text-primary);">
                            Y Range: <strong>[${gridInfo.y_range[0].toFixed(1)}, ${gridInfo.y_range[1].toFixed(1)}] kpc</strong>
                        </span>
                        <span style="color: var(--text-primary);">
                            Z Range: <strong>[${gridInfo.z_range[0].toFixed(1)}, ${gridInfo.z_range[1].toFixed(1)}] kpc</strong>
                        </span>
                    </div>
                </div>
                
                <div class="field-plots" style="display: grid; grid-template-columns: 1fr 1fr; gap: 2rem;">
                    <div class="field-plot">
                        <h4 style="color: var(--text-primary); margin-bottom: 1rem; text-align: center;">
                            ${visualizations.xy_plot.title}
                        </h4>
                        <div style="text-align: center;">
                            <img src="data:image/png;base64,${visualizations.xy_plot.image}" 
                                 style="max-width: 100%; height: auto; border-radius: 6px; border: 1px solid var(--accent-blue-light);"
                                 alt="${visualizations.xy_plot.description}" />
                        </div>
                    </div>
                    
                    <div class="field-plot">
                        <h4 style="color: var(--text-primary); margin-bottom: 1rem; text-align: center;">
                            ${visualizations.xz_plot.title}
                        </h4>
                        <div style="text-align: center;">
                            <img src="data:image/png;base64,${visualizations.xz_plot.image}" 
                                 style="max-width: 100%; height: auto; border-radius: 6px; border: 1px solid var(--accent-blue-light);"
                                 alt="${visualizations.xz_plot.description}" />
                        </div>
                    </div>
                </div>
                
                <div class="color-scale-info" style="
                    margin-top: 1.5rem; 
                    padding: 1rem; 
                    background: var(--bg-tertiary); 
                    border-radius: 6px; 
                    text-align: center; 
                    font-size: 0.9rem;
                ">
                    <div style="color: var(--text-secondary); margin-bottom: 0.5rem;">Color Scale:</div>
                    <div style="color: var(--text-primary);">
                        <strong style="color: #2563eb;">Blue</strong> = Negative Acceleration | 
                        <strong style="color: #dc2626;">Red</strong> = Positive Acceleration
                    </div>
                    <div style="color: var(--text-muted); margin-top: 0.3rem;">
                        Range: ${visualizations.color_range.min.toFixed(2)} to ${visualizations.color_range.max.toFixed(2)} ${visualizations.units}
                    </div>
                </div>
            </div>
        `;
    }
    
    createInvalidPulsarsDisplay(invalidPulsars) {
        if (invalidPulsars.length === 0) return '';
        
        return `
            <div class="result-card" style="margin-top: 2rem;">
                <h3 style="color: var(--warning); margin-bottom: 1rem; font-family: var(--font-display);">
                    Excluded Pulsars
                </h3>
                <p style="color: var(--text-secondary); margin-bottom: 1rem; font-size: 0.9rem;">
                    The following pulsars were excluded due to insufficient data:
                </p>
                
                <div class="invalid-pulsars-list">
                    ${invalidPulsars.map(item => `
                        <div style="
                            background: var(--bg-tertiary); 
                            border: 1px solid var(--warning); 
                            border-radius: 6px; 
                            padding: 0.75rem; 
                            margin-bottom: 0.5rem; 
                            font-size: 0.85rem;
                        ">
                            <div style="color: var(--text-primary); font-weight: 600;">
                                ${item.pulsar.psrj}
                            </div>
                            <div style="color: var(--text-secondary); margin-top: 0.3rem;">
                                Missing: ${item.missing_data.join(', ')}
                            </div>
                        </div>
                    `).join('')}
                </div>
            </div>
        `;
    }
    
    formatScientific(value) {
        // Format numbers in proper scientific notation for display
        if (value === null || value === undefined || isNaN(value)) {
            return '—';
        }
        
        const num = parseFloat(value);
        if (num === 0) {
            return '0.00';
        }
        
        // For very small or large numbers, use scientific notation
        if (Math.abs(num) < 0.01 || Math.abs(num) >= 1000) {
            return num.toExponential(2);
        }
        
        // For normal range numbers, use fixed decimal
        return num.toFixed(3);
    }
}

// Initialize field mapping when DOM is ready
document.addEventListener('DOMContentLoaded', () => {
    new FieldMapping();
});