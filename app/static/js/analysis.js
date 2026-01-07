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
    let seriesLabel = 'Consommation (kWh)';
    
    if (filterType === 'day') {
        xAxisLabel = 'Heure';
        seriesLabel = 'Consommation horaire (kWh)';
    } else if (filterType === 'month') {
        xAxisLabel = 'Jour';
        seriesLabel = 'Consommation journalière (kWh)';
    } else if (filterType === 'year') {
        xAxisLabel = 'Mois';
        seriesLabel = 'Consommation mensuelle (kWh)';
    } else {
        if (data.stats.data_points <= 48) {
            xAxisLabel = 'Date/Heure';
            seriesLabel = 'Consommation horaire (kWh)';
        }
    }
    
    // GRAPHIQUE avec uPlot (ULTRA RAPIDE)
    const chartsResults = document.getElementById('chartsResults');
    chartsResults.innerHTML = '<div class="card"><div id="chart" style="height: 500px;"></div></div>';
    
    // Conversion des labels en timestamps pour uPlot
    const timestamps = data.chart_data.labels.map(label => {
        return new Date(label).getTime() / 1000;
    });
    
    const chartData = [
        timestamps,
        data.chart_data.values
    ];
    
    const opts = {
        width: document.getElementById('chart').offsetWidth - 40,
        height: 450,
        title: seriesLabel,
        series: [
            {},
            {
                label: seriesLabel,
                stroke: "rgb(52, 152, 219)",
                fill: "rgba(52, 152, 219, 0.1)",
                width: 2,
                points: { show: data.stats.data_points < 100 }
            }
        ],
        axes: [
            {
                space: 80,
                incrs: [
                    60,
                    60 * 5,
                    60 * 10,
                    60 * 15,
                    60 * 30,
                    3600,
                    3600 * 2,
                    3600 * 4,
                    3600 * 6,
                    3600 * 12,
                    86400,
                    86400 * 7,
                    86400 * 30
                ]
            },
            {
                label: "kWh",
                labelSize: 30,
                size: 50
            }
        ],
        scales: {
            x: {
                time: true
            }
        },
        hooks: {
            setCursor: [
                u => {
                    const idx = u.cursor.idx;
                    if (idx !== null && idx !== undefined) {
                        const consumption = data.chart_data.values[idx];
                        const cost = data.chart_data.costs[idx];
                        const label = data.chart_data.labels[idx];
                        
                        // Tooltip personnalisé
                        let tooltip = document.getElementById('uplot-tooltip');
                        if (!tooltip) {
                            tooltip = document.createElement('div');
                            tooltip.id = 'uplot-tooltip';
                            tooltip.style.cssText = `
                                position: absolute;
                                background: rgba(0,0,0,0.8);
                                color: white;
                                padding: 8px 12px;
                                border-radius: 4px;
                                font-size: 12px;
                                pointer-events: none;
                                z-index: 9999;
                            `;
                            document.body.appendChild(tooltip);
                        }
                        
                        tooltip.innerHTML = `
                            <div><strong>${label}</strong></div>
                            <div>Consommation: <strong>${consumption.toFixed(2)} kWh</strong></div>
                            <div>Coût: <strong>${cost.toFixed(2)} €</strong></div>
                        `;
                        
                        const rect = u.over.getBoundingClientRect();
                        tooltip.style.left = (rect.left + u.cursor.left + 10) + 'px';
                        tooltip.style.top = (rect.top + u.cursor.top - 50) + 'px';
                        tooltip.style.display = 'block';
                    }
                }
            ],
            setSelect: [
                u => {
                    const tooltip = document.getElementById('uplot-tooltip');
                    if (tooltip) tooltip.style.display = 'none';
                }
            ]
        }
    };
    
    // Destruction du graphique précédent
    if (window.uPlotInstance) {
        window.uPlotInstance.destroy();
    }
    
    window.uPlotInstance = new uPlot(opts, chartData, document.getElementById('chart'));
    
    // Redimensionnement responsive
    window.addEventListener('resize', () => {
        if (window.uPlotInstance) {
            window.uPlotInstance.setSize({
                width: document.getElementById('chart').offsetWidth - 40,
                height: 450
            });
        }
    });
}
