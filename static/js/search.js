// Search functionality for pulsar webapp

class PulsarSearch {
    constructor() {
        this.searchInput = document.getElementById('pulsarInput');
        this.searchForm = document.getElementById('pulsarSearchForm');
        this.autocompleteResults = document.getElementById('autocompleteResults');
        this.searchResults = document.getElementById('searchResults');
        this.loadingState = document.getElementById('loadingState');
        
        this.selectedIndex = -1;
        this.autocompleteItems = [];
        
        this.initializeSearch();
    }
    
    initializeSearch() {
        if (!this.searchInput || !this.searchForm) return;
        
        // Form submission
        this.searchForm.addEventListener('submit', (e) => {
            e.preventDefault();
            this.performSearch();
        });
        
        // Input events for autocomplete
        this.searchInput.addEventListener('input', 
            window.pulsarApp.debounce((e) => this.handleAutocomplete(e), 300)
        );
        
        // Keyboard navigation
        this.searchInput.addEventListener('keydown', (e) => {
            this.handleKeyNavigation(e);
        });
        
        // Hide autocomplete when clicking outside
        document.addEventListener('click', (e) => {
            if (!this.searchInput.contains(e.target) && !this.autocompleteResults.contains(e.target)) {
                this.hideAutocomplete();
            }
        });
    }
    
    async handleAutocomplete(e) {
        const query = e.target.value.trim();
        
        if (query.length < 2) {
            this.hideAutocomplete();
            return;
        }
        
        try {
            const results = await window.pulsarApp.apiCall(`/search/autocomplete?q=${encodeURIComponent(query)}`);
            this.showAutocompleteResults(results);
        } catch (error) {
            console.error('Autocomplete error:', error);
            this.hideAutocomplete();
        }
    }
    
    showAutocompleteResults(results) {
        if (results.length === 0) {
            this.hideAutocomplete();
            return;
        }
        
        this.autocompleteItems = results;
        this.selectedIndex = -1;
        
        const html = results.map((result, index) => `
            <div class="autocomplete-item" data-index="${index}" data-value="${result.value}">
                ${result.label}
            </div>
        `).join('');
        
        this.autocompleteResults.innerHTML = html;
        this.autocompleteResults.style.display = 'block';
        
        // Add click handlers
        this.autocompleteResults.querySelectorAll('.autocomplete-item').forEach(item => {
            item.addEventListener('click', () => {
                this.selectAutocompleteItem(item.dataset.value);
            });
        });
    }
    
    hideAutocomplete() {
        this.autocompleteResults.style.display = 'none';
        this.selectedIndex = -1;
    }
    
    handleKeyNavigation(e) {
        const items = this.autocompleteResults.querySelectorAll('.autocomplete-item');
        
        switch (e.key) {
            case 'ArrowDown':
                e.preventDefault();
                this.selectedIndex = Math.min(this.selectedIndex + 1, items.length - 1);
                this.updateSelectedItem();
                break;
                
            case 'ArrowUp':
                e.preventDefault();
                this.selectedIndex = Math.max(this.selectedIndex - 1, -1);
                this.updateSelectedItem();
                break;
                
            case 'Enter':
                e.preventDefault();
                if (this.selectedIndex >= 0) {
                    const selectedItem = items[this.selectedIndex];
                    this.selectAutocompleteItem(selectedItem.dataset.value);
                } else {
                    this.performSearch();
                }
                break;
                
            case 'Escape':
                this.hideAutocomplete();
                break;
        }
    }
    
    updateSelectedItem() {
        const items = this.autocompleteResults.querySelectorAll('.autocomplete-item');
        
        items.forEach((item, index) => {
            if (index === this.selectedIndex) {
                item.classList.add('active');
            } else {
                item.classList.remove('active');
            }
        });
    }
    
    selectAutocompleteItem(value) {
        this.searchInput.value = value;
        this.hideAutocomplete();
        this.performSearch();
    }
    
    async performSearch() {
        const query = this.searchInput.value.trim();
        
        if (!query) {
            window.pulsarApp.showError('Please enter a pulsar name', 'searchResults');
            return;
        }
        
        this.hideAutocomplete();
        this.showLoading();
        
        try {
            const result = await window.pulsarApp.apiCall(`/search/pulsar/${encodeURIComponent(query)}`);
            
            if (result.success) {
                this.displaySearchResults(result.pulsar, result.calculations, result.galaxy_plots);
            } else {
                window.pulsarApp.showError(result.error || 'Pulsar not found', 'searchResults');
            }
        } catch (error) {
            console.error('Search error:', error);
            window.pulsarApp.showError('Error searching for pulsar. Please try again.', 'searchResults');
        } finally {
            this.hideLoading();
        }
    }
    
    showLoading() {
        this.loadingState.style.display = 'flex';
        this.searchResults.style.display = 'none';
    }
    
    hideLoading() {
        this.loadingState.style.display = 'none';
    }
    
    displaySearchResults(pulsar, calculations, galaxyPlots = null) {
        const html = `
            <div class="result-card">
                <h2 class="pulsar-name">${pulsar.psrj}${pulsar.psrb ? ` (${pulsar.psrb})` : ''}</h2>
                
                ${this.generateDataAvailability(pulsar, calculations)}
                
                <div class="copy-instructions">
                    Select text below to copy pulsar data:
                </div>
                
                <div class="pulsar-data-block">${this.generateDataText(pulsar)}</div>
                
                ${this.generateCalculationsSection(calculations)}
                
                ${this.generatePositionSection(calculations, galaxyPlots)}
            </div>
        `;
        
        this.searchResults.innerHTML = html;
        this.searchResults.style.display = 'block';
        
        // Trigger animation
        setTimeout(() => {
            this.searchResults.style.opacity = '1';
        }, 100);
    }
    
    generateDataAvailability(pulsar, calculations) {
        const status = calculations?.data_status || {};
        
        return `
            <div class="data-availability">
                <div class="availability-indicator ${status.position_available ? 'available' : ''}">
                    ${status.position_available ? '✓' : '✗'} Position
                </div>
                <div class="availability-indicator ${status.binary_path_available ? 'available' : ''}">
                    ${status.binary_path_available ? '✓' : '✗'} Binary Path
                </div>
                <div class="availability-indicator ${status.spin_path_available ? 'available' : ''}">
                    ${status.spin_path_available ? '✓' : '✗'} Spin Path
                </div>
            </div>
        `;
    }
    
    generateDataText(pulsar) {
        const formatValue = (value, precision = 6, unit = '') => {
            if (value === null || value === undefined) return 'N/A';
            return `${window.pulsarApp.formatNumber(value, precision)}${unit ? ' ' + unit : ''}`;
        };
        
        return [
            `PSRJ: ${pulsar.psrj}`,
            pulsar.psrb ? `PSRB: ${pulsar.psrb}` : null,
            `RA: ${formatValue(pulsar.raj, 6, 'deg')}`,
            `DEC: ${formatValue(pulsar.decj, 6, 'deg')}`,
            `F0: ${formatValue(pulsar.f0, 8, 'Hz')}`,
            `F1: ${formatValue(pulsar.f1, 2, 'Hz/s')}`,
            `PM: ${formatValue(pulsar.pm, 3, 'mas/yr')}`,
            `PX: ${formatValue(pulsar.px, 3, 'mas')}`,
            `DIST_DM: ${formatValue(pulsar.dist_dm, 3, 'kpc')}`,
            pulsar.binary ? `BINARY: ${pulsar.binary}` : null,
            pulsar.pb ? `PB: ${formatValue(pulsar.pb, 8, 'days')}` : null,
            pulsar.pbdot ? `PBDOT: ${formatValue(pulsar.pbdot, 10, 's/s')}` : null
        ].filter(line => line !== null).join('\n');
    }

    generateCalculationsSection(calculations) {
        if (!calculations) {
            return `
                <div class="error-message">
                    Calculation error - unable to process acceleration data
                </div>
            `;
        }

        const status = calculations.data_status || {};
        const binaryResults = calculations.binary_acceleration;
        const spinResults = calculations.spin_acceleration;

        let sectionsHtml = '';

        // Binary acceleration section
        if (binaryResults?.available) {
            sectionsHtml += this.generateAccelerationResults('Binary Orbital Period Path', binaryResults);
        } else if (status.binary_path_available === false && binaryResults?.missing_parameters) {
            sectionsHtml += this.generateInsufficientDataMessage('Binary Path', binaryResults.missing_parameters);
        }

        // Spin acceleration section  
        if (spinResults?.available) {
            sectionsHtml += this.generateAccelerationResults('Spin Frequency Path', spinResults);
        } else if (status.spin_path_available === false && spinResults?.missing_parameters) {
            sectionsHtml += this.generateInsufficientDataMessage('Spin Path', spinResults.missing_parameters);
        }

        // Overall status
        if (!binaryResults?.available && !spinResults?.available) {
            if (status.missing_parameters?.length > 0) {
                sectionsHtml += `
                    <div class="error-message">
                        Insufficient data for acceleration calculations<br>
                        <small>Missing: ${status.missing_parameters.join(', ')}</small>
                    </div>
                `;
            } else {
                sectionsHtml += `
                    <div class="error-message">
                        No acceleration calculations possible with current data
                    </div>
                `;
            }
        }

        return `
            <div class="calculations-section">
                <h3 class="section-title">Galactic Acceleration Analysis</h3>
                ${sectionsHtml}
            </div>
        `;
    }

    generateAccelerationResults(pathName, results) {
        const gal_pdot = results.galactic_pdot;
        const gal = results.galactic_acceleration;
        const components = results.components;

        // Determine the label for pdot based on path
        let pdotLabel;
        if (pathName.includes('Binary')) {
            pdotLabel = 'Galactic PBDOT';
        } else if (pathName.includes('Spin')) {
            pdotLabel = 'Galactic PSDOT';
        } else {
            pdotLabel = 'Galactic PDOT';
        }
        
        let componentsHtml = '';
        
        Object.entries(components).forEach(([key, comp]) => {
            const label = key.replace(/_/g, ' ').replace(/\b\w/g, l => l.toUpperCase());
            componentsHtml += `
                <div class="data-item">
                    <span class="data-label">${label}</span>
                    <span class="data-value">${this.formatValueWithUncertainty(comp)} ${comp.unit || ''}</span>
                </div>
            `;
        });

        return `
            <div class="acceleration-results">
                <h4 class="calculation-path-title">${pathName}</h4>
                
                <div class="galactic-pdot-result">
                    <div class="data-item primary-result">
                        <span class="data-label">${pdotLabel}</span>
                        <span class="data-value">${this.formatValueWithUncertainty(gal_pdot)} ${gal_pdot.unit || ''}</span>
                    </div>
                </div>

                <div class="galactic-acceleration-result" style="margin-top: 0.75rem;">
                    <div class="data-item primary-result">
                        <span class="data-label">Galactic Acceleration</span>
                        <span class="data-value">${this.formatValueWithUncertainty(gal)} ${gal.unit || ''}</span>
                    </div>
                </div>
                
                <div class="calculation-components">
                    <h5 style="color: var(--text-secondary); margin: 0.5rem 0; font-size: 0.9rem;">Component Breakdown:</h5>
                    <div class="data-grid">
                        ${componentsHtml}
                    </div>
                </div>
            </div>
        `;
    }

    generateInsufficientDataMessage(pathName, missingParams) {
        return `
            <div class="insufficient-data">
                <h4 class="calculation-path-title">${pathName}</h4>
                <div class="error-message">
                    Insufficient data for calculation<br>
                    <small>Missing: ${missingParams.join(', ')}</small>
                </div>
            </div>
        `;
    }

    generatePositionSection(calculations, galaxyPlots = null) {
        const position = calculations?.position;
        
        if (!position) {
            return `
                <div class="position-section">
                    <h3 class="section-title">Galaxy Position</h3>
                    <div class="error-message">
                        Insufficient data for position calculation
                    </div>
                </div>
            `;
        }

        const coords = position.coordinates;
        const distance = position.distance;
        
        let coordinateDataHtml = `
            <div class="data-grid">
                <div class="data-item">
                    <span class="data-label">X (Galactic)</span>
                    <span class="data-value">${window.pulsarApp.formatNumber(coords.x_kpc, 3)} kpc</span>
                </div>
                <div class="data-item">
                    <span class="data-label">Y (Galactic)</span>
                    <span class="data-value">${window.pulsarApp.formatNumber(coords.y_kpc, 3)} kpc</span>
                </div>
                <div class="data-item">
                    <span class="data-label">Z (Galactic)</span>
                    <span class="data-value">${window.pulsarApp.formatNumber(coords.z_kpc, 3)} kpc</span>
                </div>
                <div class="data-item">
                    <span class="data-label">Distance</span>
                    <span class="data-value">${window.pulsarApp.formatNumber(distance.value_kpc, 3)} kpc</span>
                </div>
                <div class="data-item">
                    <span class="data-label">Distance Method</span>
                    <span class="data-value">${distance.method}</span>
                </div>
            </div>
        `;

        // Add galaxy visualization if plots are available
        let galaxyVisualizationHtml = '';
        if (galaxyPlots && galaxyPlots.available && galaxyPlots.plots) {
            galaxyVisualizationHtml = `
                <div class="galaxy-viz-container">
                    <h4 class="viz-title">Galaxy Position Visualization</h4>
                    <div class="galaxy-panels">
                        <div class="galaxy-panel">
                            <img src="${galaxyPlots.plots.xy_plot}" alt="Galaxy X-Y view" class="galaxy-plot">
                        </div>
                        <div class="galaxy-panel">
                            <img src="${galaxyPlots.plots.xz_plot}" alt="Galaxy X-Z view" class="galaxy-plot">
                        </div>
                    </div>
                </div>
            `;
        } else if (galaxyPlots && !galaxyPlots.available) {
            galaxyVisualizationHtml = `
                <div class="error-message">
                    Galaxy visualization unavailable: ${galaxyPlots.error || 'Unknown error'}
                </div>
            `;
        }
        
        return `
            <div class="position-section">
                <h3 class="section-title">Galaxy Position</h3>
                ${coordinateDataHtml}
                ${galaxyVisualizationHtml}
            </div>
        `;
    }

    formatValueWithUncertainty(valueObj) {
        if (!valueObj || valueObj.value === null || valueObj.value === undefined) {
            return 'N/A';
        }
        
        const value = valueObj.value;
        const uncertainty = valueObj.uncertainty;
        
        if (uncertainty !== null && uncertainty !== undefined && uncertainty > 0) {
            const precision = this.determinePrecision(value, uncertainty);
            return `${window.pulsarApp.formatNumber(value, precision)} ± ${window.pulsarApp.formatNumber(uncertainty, precision)}`;
        } else {
            return window.pulsarApp.formatNumber(value, 6);
        }
    }

    determinePrecision(value, uncertainty) {
        if (!uncertainty || uncertainty === 0) return 6;
        
        // Determine precision based on uncertainty magnitude
        const uncertOrder = Math.floor(Math.log10(Math.abs(uncertainty)));
        
        if (uncertOrder >= 0) return 2;
        if (uncertOrder >= -3) return Math.abs(uncertOrder) + 1;
        
        return 6; // Default for very small uncertainties
    }
}

// Initialize search when DOM is ready
document.addEventListener('DOMContentLoaded', () => {
    new PulsarSearch();
});