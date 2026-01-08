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
    
    // Configuration de l'axe X selon la granularité
    let xAxisConfig;
    
    if (filterType === 'day') {
        // Pour un jour : afficher "1h" au-dessus des 4 barres de 15min
        xAxisConfig = {
            type: 'category',
            data: data.chart_data.labels,
            name: xAxisLabel,
            nameLocation: 'middle',
            nameGap: 40,
            axisLabel: {
                formatter: function(value, idx) {
                    const date = new Date(value);
                    const hour = date.getHours();
                    const minutes = date.getMinutes();
                    const day = date.getDate();
                    const month = date.getMonth() + 1;
                    const year = date.getFullYear();
                    
                    // Afficher l'heure uniquement sur la 1ère barre de l'heure (xx:00)
                    if (minutes === 0) {
                        return `{hour|${hour}h}\n{date|${day}/${month}/${year}}`;
                    }
                    return '';
                },
                rich: {
                    hour: { fontSize: 11, color: '#333', fontWeight: 'bold' },
                    date: { fontSize: 9, color: '#666', padding: [4, 0, 0, 0] }
                },
                interval: 0,
                rotate: 0
            }
        };
    } else if (filterType === 'month') {
        // Pour un mois : afficher jour
        xAxisConfig = {
            type: 'category',
            data: data.chart_data.labels.map(label => label.split('-')[2] || label),
            name: xAxisLabel,
            nameLocation: 'middle',
            nameGap: 30,
            axisLabel: {
                rotate: 45,
                interval: 0,
                fontSize: 11
            }
        };
    } else if (filterType === 'year') {
        // Pour une année : afficher mois
        const monthNames = ['Jan', 'Fév', 'Mar', 'Avr', 'Mai', 'Juin', 'Juil', 'Août', 'Sep', 'Oct', 'Nov', 'Déc'];
        xAxisConfig = {
            type: 'category',
            data: data.chart_data.labels.map(label => {
                const month = label.split('-')[1];
                return monthNames[parseInt(month) - 1] || label;
            }),
            name: xAxisLabel,
            nameLocation: 'middle',
            nameGap: 30,
            axisLabel: {
                rotate: 45,
                interval: 0,
                fontSize: 11
            }
        };
    } else if (filterType === 'range' && data.stats.data_points > 50) {
        // Pour plages longues : affichage multi-niveaux
        xAxisConfig = {
            type: 'time',
            name: xAxisLabel,
            nameLocation: 'middle',
            nameGap: 40,
            axisLabel: {
                formatter: function(value) {
                    const date = new Date(value);
                    const hour = date.getHours();
                    const day = date.getDate();
                    const month = date.getMonth() + 1;
                    
                    if (hour === 0 || hour === 12) {
                        return `{hour|${hour}h}\n{day|${day}}\n{month|${month.toString().padStart(2, '0')}}`;
                    }
                    return '';
                },
                rich: {
                    hour: { fontSize: 10, color: '#333' },
                    day: { fontSize: 9, color: '#666', padding: [2, 0, 0, 0] },
                    month: { fontSize: 8, color: '#999', padding: [2, 0, 0, 0] }
                },
                interval: 0
            }
        };
    } else {
        // Pour plages courtes : heures
        xAxisConfig = {
            type: 'category',
            data: data.chart_data.labels.map(label => {
                const date = new Date(label);
                return date.getHours() + 'h';
            }),
            name: xAxisLabel,
            nameLocation: 'middle',
            nameGap: 30,
            axisLabel: {
                rotate: 45,
                interval: 0,
                fontSize: 11
            }
        };
    }
    
    // GRAPHIQUE avec Apache ECharts
    const chartsResults = document.getElementById('chartsResults');
    chartsResults.innerHTML = '<div class="card"><div id="chart" style="width:100%; height:500px;"></div></div>';
    
    // Détruire l'ancien graphique si existant
    if (window.myChart) {
        window.myChart.dispose();
    }
    
    // Initialiser ECharts
    const chartDom = document.getElementById('chart');
    window.myChart = echarts.init(chartDom);
    
    // Déterminer si on affiche les prix au-dessus (uniquement si < 30 barres visibles)
    const showPriceLabels = data.chart_data.values.length <= 30;
    
    // Configuration ECharts
    const option = {
        title: {
            text: seriesLabel,
            left: 'center',
            textStyle: {
                fontSize: 16,
                fontWeight: 'bold'
            }
        },
        tooltip: {
            trigger: 'axis',
            formatter: function(params) {
                const param = params[0];
                const originalLabel = data.chart_data.labels[param.dataIndex];
                const consumption = data.chart_data.values[param.dataIndex];
                const cost = data.chart_data.costs[param.dataIndex];
                return `<strong>${originalLabel}</strong><br/>` +
                       `Consommation: <strong>${consumption.toFixed(2)} kWh</strong><br/>` +
                       `Coût: <strong>${cost.toFixed(2)} €</strong>`;
            }
        },
        dataZoom: [{
            type: 'slider',
            start: 0,
            end: 100,
            height: 30,
            bottom: 10,
            filterMode: 'none'
        }, {
            type: 'inside',
            start: 0,
            end: 100,
            filterMode: 'none'
        }],
        grid: {
            left: '3%',
            right: '4%',
            bottom: '15%',
            top: showPriceLabels ? '20%' : '15%',
            containLabel: true
        },
        xAxis: xAxisConfig,
        yAxis: {
            type: 'value',
            name: 'kWh',
            nameLocation: 'middle',
            nameGap: 50
        },
        series: [{
            type: 'bar',
            data: data.chart_data.values,
            itemStyle: {
                color: '#3498db'
            },
            label: {
                show: showPriceLabels,
                position: 'top',
                formatter: function(params) {
                    const cost = data.chart_data.costs[params.dataIndex];
                    return cost.toFixed(2) + '€';
                },
                fontSize: 10,
                color: '#333'
            },
            barMaxWidth: 50
        }]
    };
    
    // Appliquer la configuration
    window.myChart.setOption(option);
    
    // Rendre le graphique responsive
    window.addEventListener('resize', function() {
        if (window.myChart) {
            window.myChart.resize();
        }
    });
}
