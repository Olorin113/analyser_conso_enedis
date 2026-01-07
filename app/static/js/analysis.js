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

// Charger les années disponibles ET lancer l'analyse de la dernière semaine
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
            
            // Lancer automatiquement l'analyse de la dernière semaine
            const today = new Date(maxDate);
            const lastWeek = new Date(today);
            lastWeek.setDate(today.getDate() - 7);
            
            // Mettre à jour les champs de date
            document.getElementById('startDate').value = lastWeek.toISOString().split('T')[0];
            document.getElementById('endDate').value = today.toISOString().split('T')[0];
            
            // Lancer l'analyse automatiquement
            setTimeout(() => analyzeBtn.click(), 100);
        }
    });

// Analyser la période sélectionnée
analyzeBtn.addEventListener('click', () => {
    const type = filterType.value;
    let filters = { filter_type: type };
    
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
            displayResults(data, type);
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

function displayResults(data, filterType) {
    // Afficher les statistiques
    const statsResults = document.getElementById('statsResults');
    const stats = data.stats;
    
    statsResults.innerHTML = `
        <div class="stat-card">
            <h3>Consommation totale</h3>
            <p class="stat-value">${stats.total_consumption_kwh} kWh</p>
        </div>
        <div class="stat-card">
            <h3>Coût total</h3>
            <p class="stat-value">${stats.total_cost_euro} €</p>
        </div>
        <div class="stat-card">
            <h3>Prix moyen/kWh</h3>
            <p class="stat-value">${stats.avg_price_per_kwh} €</p>
        </div>
        <div class="stat-card">
            <h3>Nombre de points</h3>
            <p class="stat-value">${stats.data_points}</p>
        </div>
    `;
    
    // Déterminer le label selon la granularité
    let xAxisLabel = 'Date';
    let datasetLabel = 'Consommation (kWh)';
    
    if (filterType === 'day') {
        xAxisLabel = 'Heure';
        datasetLabel = 'Consommation horaire (kWh)';
    } else if (filterType === 'month') {
        xAxisLabel = 'Jour';
        datasetLabel = 'Consommation journalière (kWh)';
    } else if (filterType === 'year') {
        xAxisLabel = 'Mois';
        datasetLabel = 'Consommation mensuelle (kWh)';
    } else {
        // range - déterminer selon nombre de points
        if (data.stats.data_points <= 48) {
            xAxisLabel = 'Date/Heure';
            datasetLabel = 'Consommation horaire (kWh)';
        } else {
            xAxisLabel = 'Date';
            datasetLabel = 'Consommation (kWh)';
        }
    }
    
    // GRAPHIQUE EN BARRES
    const chartsResults = document.getElementById('chartsResults');
    chartsResults.innerHTML = '<div class="card"><canvas id="dailyChart" style="max-height: 500px;"></canvas></div>';
    
    const ctx = document.getElementById('dailyChart').getContext('2d');
    
    // Destruction du graphique précédent si existe
    if (window.myChart) {
        window.myChart.destroy();
    }
    
    window.myChart = new Chart(ctx, {
        type: 'bar',
        data: {
            labels: data.chart_data.labels,
            datasets: [{
                label: datasetLabel,
                data: data.chart_data.values,
                backgroundColor: 'rgba(52, 152, 219, 0.6)',
                borderColor: 'rgba(52, 152, 219, 1)',
                borderWidth: 1
            }]
        },
        options: {
            responsive: true,
            maintainAspectRatio: true,
            scales: {
                y: {
                    beginAtZero: true,
                    title: {
                        display: true,
                        text: 'Consommation (kWh)'
                    }
                },
                x: {
                    title: {
                        display: true,
                        text: xAxisLabel
                    },
                    ticks: {
                        maxRotation: 45,
                        minRotation: 45
                    }
                }
            },
            plugins: {
                legend: {
                    display: true,
                    position: 'top'
                },
                tooltip: {
                    callbacks: {
                        label: function(context) {
                            const cost = data.chart_data.costs[context.dataIndex];
                            return [
                                context.parsed.y.toFixed(2) + ' kWh',
                                'Coût: ' + cost.toFixed(2) + ' €'
                            ];
                        }
                    }
                }
            }
        }
    });
}
