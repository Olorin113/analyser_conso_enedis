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
    if (monthFilter) monthFilter.classList.add('hidden');
    if (dayFilter) dayFilter.classList.add('hidden');
    
    // Afficher le filtre sélectionné
    switch(e.target.value) {
        case 'range':
            rangeFilter.classList.remove('hidden');
            break;
        case 'year':
            yearFilter.classList.remove('hidden');
            break;
        case 'month':
            if (monthFilter) monthFilter.classList.remove('hidden');
            break;
        case 'day':
            if (dayFilter) dayFilter.classList.remove('hidden');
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
            
            // Remplir les sélecteurs d'année (seulement s'ils existent)
            const yearSelect = document.getElementById('yearSelect');
            const monthYear = document.getElementById('monthYear');
            const dayYearSelect = document.getElementById('dayYearSelect');
            if (yearSelect || monthYear || dayYearSelect) {
                for (let year = minYear; year <= maxYear; year++) {
                    if (yearSelect) {
                        const option1 = document.createElement('option');
                        option1.value = year;
                        option1.textContent = year;
                        yearSelect.appendChild(option1);
                    }
                    if (monthYear) {
                        const option2 = document.createElement('option');
                        option2.value = year;
                        option2.textContent = year;
                        monthYear.appendChild(option2);
                    }
                    if (dayYearSelect) {
                        const option3 = document.createElement('option');
                        option3.value = year;
                        option3.textContent = year;
                        dayYearSelect.appendChild(option3);
                    }
                }
                // Sélectionner l'année courante par défaut
                const currentYear = new Date().getFullYear();
                if (currentYear >= minYear && currentYear <= maxYear) {
                    if (yearSelect) yearSelect.value = currentYear;
                    if (monthYear) monthYear.value = currentYear;
                    if (dayYearSelect) dayYearSelect.value = currentYear;
                }
            }
            // Lancer automatiquement l'analyse de la dernière semaine
            const today = new Date(maxDate);
            const lastWeek = new Date(today);
            lastWeek.setDate(today.getDate() - 7);
            // Mettre à jour les champs de date
            document.getElementById('startDate').value = lastWeek.toISOString().split('T')[0];
            document.getElementById('endDate').value = today.toISOString().split('T')[0];
            // Lancer l'analyse automatiquement
            //setTimeout(() => analyzeBtn.click(), 100);
        }
    });

// Analyser la période sélectionnée
let lastAnalysisData = null;
let lastFilterType = null;

analyzeBtn.addEventListener('click', () => {
    const type = filterType.value;
    let filters = { filter_type: type };
    switch(type) {
        case 'range':
            filters.start_date = document.getElementById('startDate').value;
            filters.end_date = document.getElementById('endDate').value;
            // Limiter à 15 jours
            const start = new Date(filters.start_date);
            const end = new Date(filters.end_date);
            const diffDays = Math.ceil((end - start) / (1000 * 60 * 60 * 24)) + 1;
            if (diffDays > 15) {
                alert('❌ La période sélectionnée ne doit pas dépasser 15 jours.');
                return;
            }
            break;
        case 'year':
            // Toutes les années seront comparées
            break;
        case 'month':
            // Tous les 12 mois comparés entre années
            break;
        case 'day':
            // Comparaison des jours d'un mois entre années
            const dayMonth = document.getElementById('dayMonthSelect').value;
            filters.month = parseInt(dayMonth, 10);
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
            lastAnalysisData = data;
            lastFilterType = type;
            displayResults(data, type);
            resultsSection.classList.remove('hidden');
            resultsSection.scrollIntoView({ behavior: 'smooth' });
        } else {
            alert('❌ ' + data.error);
        }
        analyzeBtn.disabled = false;
        analyzeBtn.innerHTML = '🔍 Analyser';
    })
    .catch(error => {
        alert('❌ Erreur: ' + error.message);
        analyzeBtn.disabled = false;
        analyzeBtn.innerHTML = '🔍 Analyser';
    });
});

function displayResults(data, filterType) {
    // **TRIER LES DONNÉES PAR DATE CHRONOLOGIQUE AVANT AFFICHAGE**
    if (!data.chart_data.type || data.chart_data.type === 'simple') {
        // Pour les graphiques simples (non-comparaison), trier par date
        if (data.chart_data.labels && data.chart_data.values && data.chart_data.costs) {
            // Créer un tableau d'objets combinés pour garder la correspondance
            const combined = data.chart_data.labels.map((label, idx) => ({
                label: label,
                value: data.chart_data.values[idx],
                cost: data.chart_data.costs[idx],
                date: new Date(label)  // Convertir en date pour tri
            }));
            
            // Trier par date chronologique
            combined.sort((a, b) => a.date - b.date);
            
            // Reconstruire les tableaux triés
            data.chart_data.labels = combined.map(item => item.label);
            data.chart_data.values = combined.map(item => item.value);
            data.chart_data.costs = combined.map(item => item.cost);
        }
    }
    
    // Afficher les statistiques   
    const stats = data.stats;
    
    // Déterminer le label selon la granularité
    let xAxisLabel = 'Date';
    let seriesLabel = 'Consommation (kWh)';
    
    if (filterType === 'hours') {
        xAxisLabel = 'Heure';
        seriesLabel = 'Consommation horaire (kWh)';
    } else if (filterType === 'day') {
        xAxisLabel = 'Jour';
        seriesLabel = 'Consommation journalière (kWh)';
    } else if (filterType === 'month') {
        xAxisLabel = 'Mois';
        seriesLabel = 'Consommation mensuelle (kWh)';
    } else if (filterType === 'year') {
        xAxisLabel = 'Années';
        seriesLabel = 'Consommation annuelle (kWh)';        
    } else {
        if (data.stats.data_points <= 48) {
            xAxisLabel = 'Date/Heure';
            seriesLabel = 'Consommation horaire (kWh)';
        }
    }
    
    // Configuration de l'axe X selon la granularité
    let xAxisConfig;
    
    if (filterType === 'hour') {
        // Afficher uniquement les labels d'heure (1 à 23)
        xAxisConfig = {
            type: 'category',
            data: data.chart_data.labels.map((label, idx) => idx + 1),
            name: xAxisLabel,
            nameLocation: 'middle',
            nameGap: 40,
            axisLabel: {
                formatter: function(value) {
                    return value;
                },
                interval: 0,
                rotate: 0,
                fontSize: 11
            }
        };
    } else if (filterType === 'day') {
        // Comparaison multi-années du mois : toujours en mode comparaison
        xAxisLabel = 'Jour';
        seriesLabel = 'Comparaison Journalière';
        xAxisConfig = {
            type: 'category',
            data: data.chart_data.labels,
            name: xAxisLabel,
            nameLocation: 'middle',
            nameGap: 30,
            axisLabel: {
                interval: 0,
                fontSize: 11
            }
        };
    } else if (filterType === 'month') {
        // Afficher les 12 mois pour toutes les années
        xAxisLabel = 'Mois';
        seriesLabel = 'Comparaison mensuelle';
        const monthNames = ['Jan', 'Fév', 'Mar', 'Avr', 'Mai', 'Juin', 'Juil', 'Août', 'Sep', 'Oct', 'Nov', 'Déc'];
        xAxisConfig = {
            type: 'category',
            data: monthNames,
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
        // Totaux annuels : une barre par année
        xAxisLabel = 'Année';
        seriesLabel = 'Consommation annuelle (kWh)';
        xAxisConfig = {
            type: 'category',
            data: data.chart_data.labels,  // Les années : 2022, 2023, 2024...
            name: xAxisLabel,
            nameLocation: 'middle',
            nameGap: 30,
            axisLabel: {
                rotate: 0,
                interval: 0,
                fontSize: 12,
                fontWeight: 'bold'
            }
        };

    } else if (filterType === 'range' && data.stats.data_points > 50) {
        // Pour plages longues : affichage multi-niveaux
        // Premier axe : heures + jours + séparateurs
        // Premier axe : heures + jours centrés + séparateurs
        xAxisConfig = [
            {
                type: 'category',
                data: data.chart_data.labels,
                position: 'bottom',
                axisLabel: {
                    interval: 0,
                    formatter: function(value, idx) {
                        const date = new Date(value);
                        const hour = date.getHours();
                        const minute = date.getMinutes();
                        const day = date.getDate();
                        
                        const labels = data.chart_data.labels;
                        const isHourMark = minute === 0;
                        
                        // Affichage de l'heure (uniquement si minutes === 0)
                        let hourLabel = '';
                        if (isHourMark) {
                            if (labels.length <= 72) {
                                hourLabel = `{hour|${hour}}`;
                            } else {
                                if (hour % 6 === 0) {
                                    hourLabel = `{hour|${hour}}`;
                                }
                            }
                        }
                        
                        // Séparateur à minuit
                        let separator = '';
                        if (labels.length > 24 && hour === 0 && isHourMark) {
                            separator = `{separator|│}`;
                        }
                        
                        // Assemblage avec séparateur avant l'heure
                        if (separator && hourLabel) {
                            return `${separator}\n${hourLabel}`;
                        } else if (hourLabel) {
                            return hourLabel;
                        }
                        
                        return '';
                    },
                    rich: {
                        hour: { 
                            fontSize: 10, 
                            color: '#666', 
                            fontWeight: 'normal'
                        },
                        separator: {
                            fontSize: 12,
                            color: '#999',
                            fontWeight: 'normal'
                        }
                    },
                    rotate: 0
                },
                splitLine: {
                    show: true,
                    lineStyle: {
                        color: '#e0e0e0',
                        type: 'solid'
                    }
                }
            },
            // Deuxième axe : jours centrés
            {
                type: 'category',
                data: data.chart_data.labels,
                position: 'bottom',
                offset: 20,
                axisLine: { show: false },
                axisTick: { show: false },
                splitLine: { show: false },
                axisLabel: {
                    interval: function(idx, value) {
                        const labels = data.chart_data.labels;
                        const date = new Date(value);
                        const day = date.getDate();
                        
                        // Trouver le début et la fin du jour
                        let dayStart = idx;
                        let dayEnd = idx;
                        
                        // Chercher le début du jour
                        for (let i = idx; i >= 0; i--) {
                            const d = new Date(labels[i]);
                            if (d.getDate() === day) {
                                dayStart = i;
                            } else {
                                break;
                            }
                        }
                        
                        // Chercher la fin du jour
                        for (let i = idx; i < labels.length; i++) {
                            const d = new Date(labels[i]);
                            if (d.getDate() === day) {
                                dayEnd = i;
                            } else {
                                break;
                            }
                        }
                        
                        // Afficher uniquement au milieu du jour
                        const midPoint = Math.floor((dayStart + dayEnd) / 2);
                        return idx === midPoint && labels.length > 24;
                    },
                    formatter: function(value) {
                        const date = new Date(value);
                        const day = date.getDate();
                        
                        return `{day|${day}}`;
                    },
                    rich: {
                        day: {
                            fontSize: 11,
                            color: '#333',
                            fontWeight: 'bold',
                            align: 'center'
                        }
                    }
                }
            },
            // Troisième axe : mois + année centrés
            {
                type: 'category',
                data: data.chart_data.labels,
                position: 'bottom',
                offset: 35,
                axisLine: { show: false },
                axisTick: { show: false },
                splitLine: { show: false },
                axisLabel: {
                    interval: function(idx, value) {
                        const labels = data.chart_data.labels;
                        const date = new Date(value);
                        const month = date.getMonth();
                        const year = date.getFullYear();
                        
                        // Trouver le début et la fin du mois
                        let monthStart = idx;
                        let monthEnd = idx;
                        
                        // Chercher le début du mois
                        for (let i = idx; i >= 0; i--) {
                            const d = new Date(labels[i]);
                            if (d.getMonth() === month && d.getFullYear() === year) {
                                monthStart = i;
                            } else {
                                break;
                            }
                        }
                        
                        // Chercher la fin du mois
                        for (let i = idx; i < labels.length; i++) {
                            const d = new Date(labels[i]);
                            if (d.getMonth() === month && d.getFullYear() === year) {
                                monthEnd = i;
                            } else {
                                break;
                            }
                        }
                        
                        // Afficher uniquement au milieu du mois
                        const midPoint = Math.floor((monthStart + monthEnd) / 2);
                        return idx === midPoint;
                    },
                    formatter: function(value) {
                        const date = new Date(value);
                        const month = date.getMonth();
                        const year = date.getFullYear();
                        
                        const monthNames = ['jan', 'fév', 'mar', 'avr', 'mai', 'juin', 
                                        'juil', 'août', 'sep', 'oct', 'nov', 'déc'];
                        
                        return `{month|${monthNames[month]} ${year}}`;
                    },
                    rich: {
                        month: {
                            fontSize: 10,
                            color: '#666',
                            align: 'center'
                        }
                    }
                }
            }
        ];




    } else {
        // Pour plages courtes : conserver l'ordre chronologique avec libellés datetime
        xAxisConfig = {
            type: 'category',
            data: data.chart_data.labels,
            name: xAxisLabel,
            nameLocation: 'middle',
            nameGap: 30,
            axisLabel: {
                formatter: function(value) {
                    const date = new Date(value);
                    const hour = date.getHours();
                    const day = date.getDate();
                    const month = date.getMonth() + 1;
                    return `${hour}h\n${day}/${month}`;
                },
                interval: 0,
                fontSize: 11
            }
        };
    }
    
    // GRAPHIQUE avec Apache ECharts
    const chartsResults = document.getElementById('chartsResults');
    
    // Déterminer si c'est une comparaison multi-séries (mois entre années OU jours d'un mois entre années)
    const isComparison = (data.chart_data.type === 'year_months_comparison' || data.chart_data.type === 'month_comparison');
    
    // Déterminer si c'est un graphique de totaux annuels
    const isYearTotals = (data.chart_data.type === 'year_totals');
    
    // Mode d'affichage (consommation par défaut)
    let displayMode = 'consumption';  // Par défaut, consommation
    
    // Ajouter un switch toggle si c'est une comparaison multi-années OU un graphique annuel
    let switchHtml = `
        <div style="display: flex; align-items: center; justify-content: center; margin-bottom: 15px; gap: 10px;">
            <span style="font-weight: ${displayMode === 'consumption' ? 'bold' : 'normal'}; color: ${displayMode === 'consumption' ? '#3498db' : '#666'};">kWh</span>
            <label class="toggle-switch">
                <input type="checkbox" id="displayModeToggle" ${displayMode === 'cost' ? 'checked' : ''}>
                <span class="toggle-slider"></span>
            </label>
            <span style="font-weight: ${displayMode === 'cost' ? 'bold' : 'normal'}; color: ${displayMode === 'cost' ? '#27ae60' : '#666'};">€</span>
        </div>
        <style>
        .toggle-switch {
            position: relative;
            display: inline-block;
            width: 50px;
            height: 26px;
        }
        .toggle-switch input {
            opacity: 0;
            width: 0;
            height: 0;
        }
        .toggle-slider {
            position: absolute;
            cursor: pointer;
            top: 0;
            left: 0;
            right: 0;
            bottom: 0;
            background-color: #3498db;
            transition: .3s;
            border-radius: 26px;
        }
        .toggle-slider:before {
            position: absolute;
            content: "";
            height: 20px;
            width: 20px;
            left: 3px;
            bottom: 3px;
            background-color: white;
            transition: .3s;
            border-radius: 50%;
        }
        .toggle-switch input:checked + .toggle-slider {
            background-color: #27ae60;
        }
        .toggle-switch input:checked + .toggle-slider:before {
            transform: translateX(24px);
        }
        </style>
        `;

    chartsResults.innerHTML = `<div class="card">${switchHtml}<div id="chart" style="width:100%; height:500px;"></div></div>`;
    
    // Détruire l'ancien graphique si existant
    if (window.myChart) {
        window.myChart.dispose();
    }
    
    // Initialiser ECharts
    const chartDom = document.getElementById('chart');
    window.myChart = echarts.init(chartDom);
    window.myChart.resize();
    setTimeout(() => { window.myChart.resize(); }, 100);

    // Palette de couleurs unique pour toutes les séries (années, mois, jours)
    function getSeriesColor(index, mode) {
        const bluesPalette = [
            '#154273',
            '#20639b',
            '#2980b9',
            '#3498db',
            '#5dade2',
            '#85c1e9',
            '#aed6f1',
            '#d6eaf8'
        ];
        
        const greensPalette = [
            'rgba(0, 100, 0, 0.85)',
            'rgba(39, 174, 96, 0.85)',
            'rgba(46, 204, 113, 0.85)',
            'rgba(88, 214, 141, 0.85)',
            'rgba(130, 224, 170, 0.85)',
            'rgba(163, 228, 215, 0.85)',
            'rgba(178, 236, 226, 0.85)',
            'rgba(199, 244, 239, 0.85)'
        ];
        
        const palette = mode === 'cost' ? greensPalette : bluesPalette;
        return palette[index % palette.length];
    }
    
    // Palette de couleurs pour les abonnements (violets/mauves)
    function getSubscriptionColor(index) {
        const purplePalette = [
            'rgba(74, 35, 90, 0.85)',
            'rgba(91, 44, 111, 0.85)',
            'rgba(108, 52, 131, 0.85)',
            'rgba(125, 60, 152, 0.85)',
            'rgba(142, 68, 173, 0.85)',
            'rgba(165, 105, 189, 0.85)',
            'rgba(187, 143, 206, 0.85)',
            'rgba(210, 180, 222, 0.85)'
        ];
        return purplePalette[index % purplePalette.length];
    }

    // Déterminer si on affiche les prix au-dessus (uniquement si < 30 barres visibles et pas une comparaison)
    const showPriceLabels = !isComparison && !isYearTotals && data.chart_data.values && data.chart_data.values.length <= 30;
    
    // Fonction pour créer les séries selon le mode d'affichage
    function createSeries(mode) {
        if (isComparison) {
            // Comparaison multi-années/mois/jours
            if (mode === 'cost') {
                // En mode coût, créer des séries empilées (abonnement EN BAS + conso au-dessus)
                const series = [];
                data.chart_data.series.forEach((s, idx) => {
                    // Série abonnement EN BAS (première dans le stack)
                    series.push({
                        name: s.year + '_abo',
                        type: 'bar',
                        stack: 'stack_' + s.year,
                        data: s.subscriptions || s.costs.map(() => 0),
                        itemStyle: {
                            color: getSubscriptionColor(idx)
                        },
                        barMaxWidth: 30,
                        legendHoverLink: false
                    });
                    // Série consommation AU-DESSUS (visible dans la légende)
                    series.push({
                        name: s.year,
                        type: 'bar',
                        stack: 'stack_' + s.year,
                        data: s.costs,
                        itemStyle: {
                            color: getSeriesColor(idx, 'cost')
                        },
                        barMaxWidth: 30
                    });
                });
                return series;
            } else {
                // Mode kWh : pas d'abonnement, juste les valeurs
                return data.chart_data.series.map((s, idx) => {
                    return {
                        name: s.year,
                        type: 'bar',
                        data: s.values,
                        itemStyle: {
                            color: getSeriesColor(idx, mode)
                        },
                        barMaxWidth: 30
                    };
                });
            }
        } else if (isYearTotals) {
            // Graphique de totaux (annuel ou mensuel) : une barre par période avec palette de couleurs
            if (mode === 'cost') {
                // Barres empilées pour le mode coût (abonnement EN BAS)
                return [
                    {
                        name: 'Abonnement',
                        type: 'bar',
                        stack: 'total',
                        data: data.chart_data.subscriptions || data.chart_data.costs.map(() => 0),
                        itemStyle: {
                            color: function(params) {
                                return getSubscriptionColor(params.dataIndex);
                            }
                        },
                        label: {
                            show: false
                        },
                        barMaxWidth: 80
                    },
                    {
                        name: 'Consommation',
                        type: 'bar',
                        stack: 'total',
                        data: data.chart_data.costs,
                        itemStyle: {
                            color: function(params) {
                                return getSeriesColor(params.dataIndex, 'cost');
                            }
                        },
                        label: {
                            show: true,
                            position: 'top',
                            formatter: function(params) {
                                const cost = data.chart_data.costs[params.dataIndex] || 0;
                                const sub = data.chart_data.subscriptions ? (data.chart_data.subscriptions[params.dataIndex] || 0) : 0;
                                return (cost + sub).toFixed(0) + ' €';
                            },
                            fontSize: 12,
                            fontWeight: 'bold',
                            color: '#333'
                        },
                        barMaxWidth: 80
                    }
                ];
            } else {
                // Mode kWh : une seule série, pas d'abonnement
                return [{
                    name: 'Consommation',
                    type: 'bar',
                    data: data.chart_data.values,
                    itemStyle: {
                        color: function(params) {
                            return getSeriesColor(params.dataIndex, mode);
                        }
                    },
                    label: {
                        show: true,
                        position: 'top',
                        formatter: function(params) {
                            return params.value.toFixed(0) + ' kWh';
                        },
                        fontSize: 12,
                        fontWeight: 'bold',
                        color: '#333'
                    },
                    barMaxWidth: 80
                }];
            }
        } else {
            // Graphique simple (range)
            if (mode === 'cost') {
                return [
                    {
                        name: 'Abonnement',
                        type: 'bar',
                        stack: 'total',
                        data: data.chart_data.subscriptions || data.chart_data.costs.map(() => 0),
                        itemStyle: {
                            color: 'rgba(142, 68, 173, 0.85)'  // Violet
                        },
                        barMaxWidth: 50
                    },
                    {
                        name: 'Consommation',
                        type: 'bar',
                        stack: 'total',
                        data: data.chart_data.costs,
                        itemStyle: {
                            color: 'rgba(39, 174, 96, 0.85)'
                        },
                        label: {
                            show: showPriceLabels,
                            position: 'top',
                            formatter: function(params) {
                                const cost = data.chart_data.costs[params.dataIndex] || 0;
                                const sub = data.chart_data.subscriptions ? (data.chart_data.subscriptions[params.dataIndex] || 0) : 0;
                                return (cost + sub).toFixed(2) + '€';
                            },
                            fontSize: 10,
                            color: '#333'
                        },
                        barMaxWidth: 50
                    }
                ];
            } else {
                // Mode kWh : une seule série
                return [{
                    name: 'Consommation',
                    type: 'bar',
                    data: data.chart_data.values,
                    itemStyle: {
                        color: '#3498db'
                    },
                    label: {
                        show: showPriceLabels,
                        position: 'top',
                        formatter: function(params) {
                            return params.value.toFixed(2) + ' kWh';
                        },
                        fontSize: 10,
                        color: '#333'
                    },
                    barMaxWidth: 50
                }];
            }
        }
    }
    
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
        tooltip: isComparison ? {
            trigger: 'axis',
            formatter: function(params) {
                const label = params[0]?.axisValue;
                const labelText = (data.chart_data.type === 'month_comparison') 
                    ? `Jour ${data.chart_data.labels[params[0].dataIndex]}` 
                    : `Mois: ${label}`;
                let html = `<strong>${labelText}</strong><br/>`;

                // Filtrer les séries _abo
                params.forEach(p => {
                    if (p.data == null || p.seriesName.endsWith('_abo')) return;
                    const year = p.seriesName;
                    const serie = data.chart_data.series.find(s => s.year === year);
                    if (!serie) return;
                    
                    const idx = p.dataIndex;
                    const kwh = serie.values?.[idx];
                    const cost = serie.costs?.[idx];
                    const sub = serie.subscriptions?.[idx] || 0;
                    
                    if (displayMode === 'cost') {
                        const total = (cost || 0) + sub;
                        html += `${p.marker}<strong>${year}</strong>: ${total.toFixed(2)} €<br/>`;
                    } else {
                        html += `${p.marker}<strong>${year}</strong>: ${(kwh || 0).toFixed(1)} kWh<br/>`;
                    }
                });
                return html;
            }
        } : isYearTotals ? {
            trigger: 'axis',
            formatter: function(params) {
                // Ignorer les séries d'abonnement
                const param = params.find(p => p.seriesName === 'Consommation') || params[0];
                const idx = param.dataIndex;
                const label = data.chart_data.labels[idx];
                const consumption = data.chart_data.values[idx];
                const cost = data.chart_data.costs[idx];
                const sub = data.chart_data.subscriptions ? (data.chart_data.subscriptions[idx] || 0) : 0;
                const total = cost + sub;
                
                if (displayMode === 'cost') {
                    return `<strong>Année ${label}</strong><br/>` +
                           `Coût conso: <strong>${cost.toFixed(2)} €</strong><br/>` +
                           `Abonnement: <strong>${sub.toFixed(2)} €</strong><br/>` +
                           `<strong>Total: ${total.toFixed(2)} €</strong>`;
                } else {
                    return `<strong>Année ${label}</strong><br/>` +
                           `<strong>${consumption.toFixed(0)} kWh</strong>`;
                }
            }
        } : {
            trigger: 'axis',
            formatter: function(params) {
                const param = params.find(p => p.seriesName === 'Consommation') || params[0];
                const idx = param.dataIndex;
                const originalLabel = data.chart_data.labels[idx];
                const consumption = data.chart_data.values[idx];
                const cost = data.chart_data.costs[idx];
                const sub = data.chart_data.subscriptions ? (data.chart_data.subscriptions[idx] || 0) : 0;
                const total = cost + sub;
                
                if (displayMode === 'cost') {
                    return `<strong>${originalLabel}</strong><br/>` +
                           `Coût conso: <strong>${cost.toFixed(2)} €</strong><br/>` +
                           `Abonnement: <strong>${sub.toFixed(2)} €</strong><br/>` +
                           `<strong>Total: ${total.toFixed(2)} €</strong>`;
                } else {
                    return `<strong>${originalLabel}</strong><br/>` +
                           `<strong>${consumption.toFixed(2)} kWh</strong>`;
                }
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
            left: 10,
            right: '4%',
            bottom: '15%',
            top: showPriceLabels ? '20%' : '15%',
            containLabel: true
        },
        xAxis: xAxisConfig,
        yAxis: {
            type: 'value',
            name: isComparison ? 'kWh' : 'kWh',
            nameLocation: 'end',
            nameGap: 10,
            nameTextStyle: {
                align: 'right',
                padding: [0, 0, 10, 0]
            },
            axisLabel: {
                formatter: '{value}'
            }
        },
        legend: isComparison ? {
            top: 45,
            type: 'scroll',
            // Exclure les séries d'abonnement de la légende
            data: data.chart_data.series.map(s => s.year)
        } : undefined,
        series: createSeries(displayMode)
    };
    
    // Appliquer la configuration (notMerge pour remplacer complètement l'ancienne config)
    window.myChart.setOption(option, {notMerge: true});

    // Synchroniser les séries _abo avec la légende en mode comparaison
    if (isComparison) {
        window.myChart.off('legendselectchanged');
        window.myChart.on('legendselectchanged', function(params) {
            const yearName = params.name;
            const aboName = yearName + '_abo';
            const isSelected = params.selected[yearName];
            window.myChart.dispatchAction({
                type: isSelected ? 'legendSelect' : 'legendUnSelect',
                name: aboName
            });
        });
    }

    // Gérer le changement du toggle switch (si comparaison ou totaux annuels)
    const toggle = document.getElementById('displayModeToggle');
    if (toggle) {
        // Supprimer les anciens listeners pour éviter les duplications
        const newToggle = toggle.cloneNode(true);
        toggle.parentNode.replaceChild(newToggle, toggle);
        
        newToggle.addEventListener('change', function() {
            displayMode = this.checked ? 'cost' : 'consumption';
            
            // Mettre à jour les labels (gras pour la sélection active)
            const labels = this.parentElement.parentElement.querySelectorAll('span');
            if (displayMode === 'consumption') {
                labels[0].style.fontWeight = 'bold';
                labels[0].style.color = '#3498db';
                labels[1].style.fontWeight = 'normal';
                labels[1].style.color = '#666';
            } else {
                labels[0].style.fontWeight = 'normal';
                labels[0].style.color = '#666';
                labels[1].style.fontWeight = 'bold';
                labels[1].style.color = '#27ae60';
            }
            
            // Mettre à jour le graphique
            option.yAxis.name = displayMode === 'cost' ? '€' : 'kWh';
            option.yAxis.nameLocation = 'end';
            option.yAxis.nameGap = 10;
            option.yAxis.nameTextStyle = {
                align: 'right',
                padding: [0, 0, 10, 0]
            };
            option.series = createSeries(displayMode);
            
            // Mettre à jour la légende si comparaison (exclure les séries _abo)
            if (isComparison) {
                option.legend.data = data.chart_data.series.map(s => s.year);
            }
            
            // Mettre à jour le titre selon le type
            if (isYearTotals) {
                option.title.text = displayMode === 'cost' 
                    ? 'Consommation annuelle (€)' 
                    : 'Consommation annuelle (kWh)';
            } else if (data.chart_data.type === 'year_months_comparison') {
                option.title.text = displayMode === 'cost' 
                    ? 'Comparaison mensuelle (€)' 
                    : 'Comparaison mensuelle (kWh)';
            } else if (data.chart_data.type === 'month_comparison') {
                option.title.text = displayMode === 'cost' 
                    ? 'Comparaison journalière (€)' 
                    : 'Comparaison journalière (kWh)';
            } else {
                option.title.text = displayMode === 'cost' 
                    ? 'Consommation (€)' 
                    : 'Consommation (kWh)';
            }
            // Utiliser notMerge pour remplacer complètement les séries
            window.myChart.setOption(option, {notMerge: true});
        });
    }
    
    // Rendre le graphique responsive (avec debounce pour éviter les appels multiples)
    if (!window.chartResizeHandler) {
        window.chartResizeHandler = function() {
            if (window.myChart) {
                window.myChart.resize();
            }
        };
        window.addEventListener('resize', window.chartResizeHandler);
    }
}
