// Main JavaScript for Pulsar Acceleration Webapp

// Global utilities
class PulsarApp {
    constructor() {
        this.initializeApp();
    }
    
    initializeApp() {
        this.setupGlobalEventListeners();
        this.initializeAnimations();
    }
    
    setupGlobalEventListeners() {
        // Global error handling
        window.addEventListener('error', (e) => {
            console.error('Global error:', e.error);
            this.showError('An unexpected error occurred. Please refresh the page.');
        });
        
        // Navigation active states
        this.updateNavigation();
    }
    
    updateNavigation() {
        const currentPath = window.location.pathname;
        const navLinks = document.querySelectorAll('.nav-link');
        
        navLinks.forEach(link => {
            const href = link.getAttribute('href');
            if (href === currentPath) {
                link.classList.add('active');
            } else {
                link.classList.remove('active');
            }
        });
    }
    
    initializeAnimations() {
        // Fade in animations for content
        const observerOptions = {
            threshold: 0.1,
            rootMargin: '50px'
        };
        
        const observer = new IntersectionObserver((entries) => {
            entries.forEach(entry => {
                if (entry.isIntersecting) {
                    entry.target.style.opacity = '1';
                    entry.target.style.transform = 'translateY(0)';
                }
            });
        }, observerOptions);
        
        // Observe elements that should fade in
        document.querySelectorAll('.result-card, .input-section').forEach(el => {
            observer.observe(el);
        });
    }
    
    showLoading(containerId) {
        const container = document.getElementById(containerId);
        if (container) {
            container.style.display = 'flex';
        }
    }
    
    hideLoading(containerId) {
        const container = document.getElementById(containerId);
        if (container) {
            container.style.display = 'none';
        }
    }
    
    showError(message, containerId = null) {
        const errorHtml = `
            <div class="error-message">
                ${message}
            </div>
        `;
        
        if (containerId) {
            const container = document.getElementById(containerId);
            if (container) {
                container.innerHTML = errorHtml;
                container.style.display = 'block';
            }
        } else {
            // Show global error
            console.error(message);
        }
    }
    
    showSuccess(message, containerId) {
        const successHtml = `
            <div class="success-message">
                ${message}
            </div>
        `;
        
        const container = document.getElementById(containerId);
        if (container) {
            container.innerHTML = successHtml;
            container.style.display = 'block';
        }
    }
    
    async apiCall(url, options = {}) {
        try {
            const response = await fetch(url, {
                headers: {
                    'Content-Type': 'application/json',
                    ...options.headers
                },
                ...options
            });
            
            if (!response.ok) {
                throw new Error(`HTTP error! status: ${response.status}`);
            }
            
            return await response.json();
        } catch (error) {
            console.error('API call failed:', error);
            throw error;
        }
    }
    
    formatNumber(value, decimals = 3) {
        if (value === null || value === undefined) return 'N/A';
        
        const num = parseFloat(value);
        if (isNaN(num)) return 'N/A';
        
        // Handle scientific notation
        if (Math.abs(num) < 0.001 || Math.abs(num) > 1000) {
            return num.toExponential(decimals);
        }
        
        return num.toFixed(decimals);
    }
    
    debounce(func, wait) {
        let timeout;
        return function executedFunction(...args) {
            const later = () => {
                clearTimeout(timeout);
                func(...args);
            };
            clearTimeout(timeout);
            timeout = setTimeout(later, wait);
        };
    }
}

// Initialize the app when DOM is ready
document.addEventListener('DOMContentLoaded', () => {
    window.pulsarApp = new PulsarApp();
});