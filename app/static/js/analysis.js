// Gestion des filtres
const filterType = document.getElementById('filterType');
const rangeFilter = document.getElementById('rangeFilter');
const yearFilter = document.getElementById('yearFilter');
const monthFilter = document.getElementById('monthFilter');
const dayFilter = document.getElementById('dayFilter');
const analyzeBtn = document.getElementById('analyzeBtn');
const resultsSection = document.getElementById('resultsSection');

// Toggle des filtres
filterType.addEventListener('change', (e) => {
    // Cacher tous les filtres
    rangeFilter.classList.add('hidden');
    yearFilter.classList.add('hidden');
    monthFilter.classList.add('hidden');
    dayFilter.classList.add('hidden');
    
    // Afficher le filtre sélectionné
    switch(e.target.value) {
        case 'range':
            rangeFilter.classList.remove('hidden');
            break;
        case 'year':
            yearFilter.classList.remove('hidden');
            break;
        case 'month':
            monthFilter.classList.remove('hidden');
            break;
        case 'day':
            dayFilter.classList.remove('hidden');
            break;
    }
});

// Charger les années disponibles
fetch('/api/stats')
    .then(response => response.json())
    .then(data => {
        if (data.success && data.date_range) {
            const minDate = new Date(data.date_range.min_date);
            const maxDate = new Date(data.date_range.max_date);
            
            const minYear = minDate.getFullYear();
            const maxYear = maxDate.getFullYear();
            
            // Remplir les sélecteurs d'année
            const yearSelect = document.getElementById('yearSelect');
            const monthYear = document.getElementById('monthYear');
            
            for (let year = minYear; year <= maxYear; year++) {
                const option1 = document.createElement('option');
                option1.value = year;
                option1.textContent = year;
                yearSelect.appendChild(option1);
                
                const option2 = document.createElement('option');
                option2.value = year;
                option2.textContent = year;
                monthYear.appendChild(option2);
            }
            
            // Sélectionner l'année courante par défaut
            const currentYear = new Date().getFullYear();
            if (currentYear >= minYear && currentYear <= maxYear) {
                yearSelect.value = currentYear;
                monthYear.value = currentYear;
            }
        }
    });

// Analyser la période sélectionnée
analyzeBtn.addEventListener('click', () => {
    const type = filterType.value;
    let filters = {};
    
    switch(type) {
        case 'range':
            filters.start_date = document.getElementById('startDate').value;
            filters.end_date = document.getElementById('endDate').value;
            break;
        case 'year':
            filters.year = parseInt(document.getElementById('yearSelect').value);
            break;
        case 'month':
            filters.year = parseInt(document.getElementById('monthYear').value);
            filters.month = parseInt(document.getElementById('monthSelect').value);
            break;
        case 'day':
            const dayValue = document.getElementById('daySelect').value;
            const dayDate = new Date(dayValue);
            filters.year = dayDate.getFullYear();
            filters.month = dayDate.getMonth() + 1;
            filters.day = dayDate.getDate();
            break;
    }
    
    analyzeBtn.disabled = true;
    analyzeBtn.innerHTML = '<div class="spinner" style="width: 20px; height: 20px; display: inline-block; margin-right: 10px;"></div>Analyse en cours...';
    
    fetch('/api/data', {
        method: 'POST',
        headers: {
            'Content-Type': 'application/json'
        },
        body: JSON.stringify(filters)
    })
    .then(response => response.json())
    .then(data => {
        if (data.success) {
            displayResults(data);
            resultsSection.classList.remove('hidden');
            resultsSection.scrollIntoView({ behavior: 'smooth' });
        } else {
            alert('❌ ' + data.error);
        }
        
        analyzeBtn.disabled = false;
        analyzeBtn.innerHTML = '🔍 Analyser cette période';
    })
    .catch(error => {
        alert('❌ Erreur: ' + error.message);
        analyzeBtn.disabled = false;
        analyzeBtn.innerHTML = '🔍 Analyser cette période';
    });
});

function displayResults(data) {
    // Afficher les statistiques
    const statsResults = document.getElementById('statsResults');
    const stats = data.stats;
    
    statsResults.innerHTML = `
        <div class="stat-card">
            <h3>Points de données</h3>
            <p class="stat-value">${data.data_points}</p>
        </div>
        <div class="stat-card">
            <h3>Consommation totale</h3>
            <p class="stat-value">${stats.total_consumption_kwh} kWh</p>
        </div>
        <div class="stat-card">
            <h3>Coût total</h3>
            <p class="stat-value">${stats.total_cost_euro} €</p>
        </div>
        <div class="stat-card">
            <h3>Moyenne journalière</h3>
            <p class="stat-value">${stats.avg_daily_kwh} kWh</p>
        </div>
        <div class="stat-card">
            <h3>Coût mensuel estimé</h3>
            <p class="stat-value">${stats.estimated_monthly_cost} €</p>
        </div>
        <div class="stat-card">
            <h3>Puissance max</h3>
            <p class="stat-value">${stats.max_power_kw} kW</p>
        </div>
    `;
    
    // Afficher les graphiques
    const chartsResults = document.getElementById('chartsResults');
    chartsResults.innerHTML = '';
    
    Object.entries(data.charts).forEach(([key, chartData]) => {
        const div = document.createElement('div');
        div.className = 'chart-container';
        div.id = `chart-${key}`;
        chartsResults.appendChild(div);
        
        Plotly.newPlot(div.id, chartData.data, chartData.layout, {responsive: true});
    });
}
