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
            if (monthModeWrapper) monthModeWrapper.classList.add('hidden');
            if (monthSeriesTypeWrapper) monthSeriesTypeWrapper.classList.add('hidden');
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
            
            if (yearSelect || monthYear) {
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
                }
                
                // Sélectionner l'année courante par défaut
                const currentYear = new Date().getFullYear();
                if (currentYear >= minYear && currentYear <= maxYear) {
                    if (yearSelect) yearSelect.value = currentYear;
                    if (monthYear) monthYear.value = currentYear;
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
            setTimeout(() => analyzeBtn.click(), 100);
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
            break;
        case 'year':
            // Plus de sélection d'année, toutes les années seront comparées
            break;
        case 'month':
            // Plus de sélection d'année, seulement le mois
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
            lastAnalysisData = data;
            lastFilterType = type;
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
                    
                    // Afficher l'heure uniquement sur la 1ère barre de l'heure (xx:00)
                    if (minutes === 0) {
                        return `{hour|${hour}h}\n{date|${day}/${month}}`;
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
    } else if (filterType === 'day') {
        // Comparaison multi-années du mois : toujours en mode comparaison
        if (data.chart_data.type === 'days_comparison') {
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
        } else {
            // Cas simple (ne devrait plus arriver)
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
        }
    } else if (filterType === 'month') {
        // Comparaison multi-années : toutes les années
        if (data.chart_data.type === 'month_comparison') {
            xAxisLabel = 'Jour';
            seriesLabel = 'Comparaison journalière';
            const monthNames = ['Jan', 'Fév', 'Mar', 'Avr', 'Mai', 'Juin', 'Juil', 'Août', 'Sep', 'Oct', 'Nov', 'Déc'];
            xAxisConfig = {
                type: 'category',
                data: data.chart_data.labels,  // Jours 1-31
                name: xAxisLabel,
                nameLocation: 'middle',
                nameGap: 30,
                axisLabel: {
                    interval: 0,
                    fontSize: 11
                }
            };
        } else {
            // Cas simple (ne devrait plus arriver)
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
        }
    } else if (filterType === 'year') {
        // Deux types possibles :
        // 1. year_months_comparison : 12 mois comparés entre années
        // 2. year_totals : totaux annuels
        if (data.chart_data.type === 'year_months_comparison') {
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
        } else {
            // Totaux annuels : une barre par année
            xAxisLabel = 'Année';
            seriesLabel = 'Consommation annuelle totale (kWh)';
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
        }
        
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
    
    // Déterminer si c'est une comparaison multi-séries (mois seulement maintenant)
    const isComparison = (data.chart_data.type === 'month_comparison' || data.chart_data.type === 'year_months_comparison');
    
    // Déterminer si c'est un graphique annuel (totaux par année)
    const isYearTotals = (data.chart_data.type === 'year_totals');
    
    // Mode d'affichage (consommation par défaut)
    let displayMode = 'consumption';  // Par défaut, consommation
    
    // Ajouter un switch toggle si c'est une comparaison multi-années OU un graphique annuel
    let switchHtml = '';
    if (isComparison || isYearTotals) {
        switchHtml = `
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
    }
    
    chartsResults.innerHTML = `<div class="card">${switchHtml}<div id="chart" style="width:100%; height:500px;"></div></div>`;
    
    // Détruire l'ancien graphique si existant
    if (window.myChart) {
        window.myChart.dispose();
    }
    
    // Initialiser ECharts
    const chartDom = document.getElementById('chart');
    window.myChart = echarts.init(chartDom);

    function hexToRgb(hex) {
        const clean = hex.replace('#', '');
        const full = clean.length === 3 ? clean.split('').map(c => c + c).join('') : clean;
        const num = parseInt(full, 16);
        return {
            r: (num >> 16) & 255,
            g: (num >> 8) & 255,
            b: num & 255
        };
    }

    function rgbToHex(r, g, b) {
        const toHex = (v) => Math.max(0, Math.min(255, Math.round(v))).toString(16).padStart(2, '0');
        return `#${toHex(r)}${toHex(g)}${toHex(b)}`;
    }

    function lerp(a, b, t) {
        return a + (b - a) * t;
    }

    function interpolateColor(fromHex, toHex, t) {
        const a = hexToRgb(fromHex);
        const b = hexToRgb(toHex);
        return rgbToHex(lerp(a.r, b.r, t), lerp(a.g, b.g, t), lerp(a.b, b.b, t));
    }


    function getYearColor(yearStr, selectedYear, mode) {
        // Palettes étendues
        const palettes = {
            blues: [
                '#154273', // plus foncé
                '#20639b',
                '#2980b9',
                '#3498db',
                '#5dade2', // plus clair
            ],
            greens: [
                'rgba(0, 100, 0, 0.85)',
                'rgba(39, 174, 96, 0.85)',
                'rgba(46, 204, 113, 0.85)',
                'rgba(88, 214, 141, 0.85)',
                'rgba(163, 228, 215, 0.85)'
            ],
            oranges: [
                'rgba(230, 126, 34, 0.85)',
                'rgba(243, 156, 18, 0.85)',
                'rgba(241, 196, 15, 0.85)'
            ],
            greys: ['#bdc3c7', '#d5dbdb', '#ecf0f1']
        };

        const year = parseInt(yearStr);
        const age = selectedYear - year;
        if (!Number.isFinite(age) || age < 0) {
            return mode === 'cost' ? palettes.greens[0] : palettes.blues[0];
        }

        if (mode === 'cost') {
            // 5 verts pour le mode coût
            if (age <= 4) return palettes.greens[age];
            // puis gris
            const greyIndex = Math.min(age - 5, palettes.greys.length - 1);
            return palettes.greys[greyIndex];
        } else {
            // 5 bleus pour le mode kWh
            if (age <= 4) return palettes.blues[age];
            // puis oranges, puis gris
            if (age <= 7) return palettes.oranges[age - 5];
            const greyIndex = Math.min(age - 8, palettes.greys.length - 1);
            return palettes.greys[greyIndex];
        }
    }

    // Déterminer si on affiche les prix au-dessus (uniquement si < 30 barres visibles et pas une comparaison)
    const showPriceLabels = !isComparison && !isYearTotals && data.chart_data.values && data.chart_data.values.length <= 30;
    
    // Fonction pour créer les séries selon le mode d'affichage
    function createSeries(mode) {
        if (isComparison) {
            // Comparaison multi-années (mensuelle)
            return data.chart_data.series.map(s => {
                const selectedYear = parseInt(data.chart_data.selected_year);
                return {
                    name: s.year,
                    type: 'bar',
                    data: mode === 'cost' ? s.costs : s.values,
                    itemStyle: {
                        color: getYearColor(s.year, selectedYear, mode)
                    },
                    barMaxWidth: 30
                };
            });
        } else if (isYearTotals) {
            // Graphique annuel : une barre par année avec dégradé de couleurs
            const currentYear = new Date().getFullYear();
            return [{
                type: 'bar',
                data: mode === 'cost' ? data.chart_data.costs : data.chart_data.values,
                itemStyle: {
                    color: function(params) {
                        const year = parseInt(data.chart_data.labels[params.dataIndex]);
                        return getYearColor(year, currentYear, mode);
                    }
                },
                label: {
                    show: true,
                    position: 'top',
                    formatter: function(params) {
                        if (mode === 'cost') {
                            return params.value.toFixed(0) + ' €';
                        } else {
                            return params.value.toFixed(0) + ' kWh';
                        }
                    },
                    fontSize: 12,
                    fontWeight: 'bold',
                    color: '#333'
                },
                barMaxWidth: 80
            }];
        } else {
            // Graphique simple
            return [{
                type: 'bar',
                data: mode === 'cost' ? data.chart_data.costs : data.chart_data.values,
                itemStyle: {
                    color: mode === 'cost' ? 'rgba(39, 174, 96, 0.85)' : '#3498db'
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
            }];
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

                params.forEach(p => {
                    if (p.data == null) return;
                    const serie = data.chart_data.series.find(s => s.year === p.seriesName);
                    const cost = serie?.costs?.[p.dataIndex];
                    const kwh = serie?.values?.[p.dataIndex];
                    if (displayMode === 'cost') {
                        const costVal = (p.data != null) ? Number(p.data).toFixed(2) : (cost != null ? Number(cost).toFixed(2) : null);
                        const kwhText = (kwh != null) ? ` • ${Number(kwh).toFixed(2)} kWh` : '';
                        html += `${p.marker}<strong>${p.seriesName}</strong>: ${costVal} €${kwhText}<br/>`;
                    } else {
                        const kwhVal = (p.data != null) ? Number(p.data).toFixed(2) : (kwh != null ? Number(kwh).toFixed(2) : null);
                        const costText = (cost != null) ? ` • ${Number(cost).toFixed(2)} €` : '';
                        html += `${p.marker}<strong>${p.seriesName}</strong>: ${kwhVal} kWh${costText}<br/>`;
                    }
                });
                return html;
            }
        } : isYearTotals ? {
            trigger: 'axis',
            formatter: function(params) {
                const param = params[0];
                const year = data.chart_data.labels[param.dataIndex];
                const consumption = data.chart_data.values[param.dataIndex];
                const cost = data.chart_data.costs[param.dataIndex];
                return `<strong>Année ${year}</strong><br/>` +
                       `Consommation totale: <strong>${consumption.toFixed(0)} kWh</strong><br/>` +
                       `Coût total: <strong>${cost.toFixed(2)} €</strong>`;
            }
        } : {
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
            type: 'scroll'
        } : undefined,
        series: createSeries(displayMode)
    };
    
    // Appliquer la configuration
    window.myChart.setOption(option);
    
    // Gérer le changement du toggle switch (si comparaison ou totaux annuels)
    if (isComparison || isYearTotals) {
        const toggle = document.getElementById('displayModeToggle');
        if (toggle) {
            toggle.addEventListener('change', function() {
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
                
                // Mettre à jour le titre selon le type
                if (isYearTotals) {
                    option.title.text = displayMode === 'cost' 
                        ? 'Consommation annuelle totale (€)' 
                        : 'Consommation annuelle totale (kWh)';
                } else if (data.chart_data.type === 'year_months_comparison') {
                    option.title.text = displayMode === 'cost' 
                        ? 'Comparaison mensuelle (€)' 
                        : 'Comparaison mensuelle (kWh)';
                } else {
                    option.title.text = displayMode === 'cost' 
                        ? (filterType === 'month' ? 'Comparaison journalière (€)' : 'Comparaison (€)')
                        : (filterType === 'month' ? 'Comparaison journalière (kWh)' : 'Comparaison (kWh)');
                }
                window.myChart.setOption(option);
            });
        }
    }
    
    // Rendre le graphique responsive
    window.addEventListener('resize', function() {
        if (window.myChart) {
            window.myChart.resize();
        }
    });
    
    // Générer l'analyse textuelle pour la comparaison mensuelle
    if (isComparison && filterType === 'month') {
        generateMonthAnalysis(data);
    }
}

function generateMonthAnalysis(data) {
    const series = data.chart_data.series;
    if (!series || series.length === 0) return;
    
    // Créer le conteneur d'analyse
    let analysisContainer = document.getElementById('analysisContainer');
    if (!analysisContainer) {
        analysisContainer = document.createElement('div');
        analysisContainer.id = 'analysisContainer';
        analysisContainer.className = 'card';
        analysisContainer.style.marginTop = '20px';
        document.getElementById('chartsResults').appendChild(analysisContainer);
    }
    
    let html = '<h3>📝 Analyse du mois</h3><div style="line-height: 1.8;">';
    
    // Calculer les totaux par année
    const yearData = series.map(s => ({
        year: s.year,
        totalKwh: s.values.reduce((acc, val) => acc + (val || 0), 0),
        totalCost: s.costs.reduce((acc, val) => acc + (val || 0), 0),
        avgKwh: s.values.reduce((acc, val) => acc + (val || 0), 0) / s.values.filter(v => v != null).length
    })).sort((a, b) => parseInt(a.year) - parseInt(b.year));
    
    const monthNames = ['Janvier', 'Février', 'Mars', 'Avril', 'Mai', 'Juin', 
                        'Juillet', 'Août', 'Septembre', 'Octobre', 'Novembre', 'Décembre'];
    const monthNum = parseInt(data.chart_data.month);
    const monthName = monthNames[monthNum - 1];
    
    html += `<p><strong>📅 Mois analysé :</strong> ${monthName}</p>`;
    html += '<p><strong>📊 Totaux par année :</strong></p><ul>';
    
    yearData.forEach(yt => {
        html += `<li><strong>${yt.year}</strong> : ${yt.totalKwh.toFixed(0)} kWh • ${yt.totalCost.toFixed(2)} € (moy. ${yt.avgKwh.toFixed(1)} kWh/jour)</li>`;
    });
    html += '</ul>';
    
    // Évolution
    if (yearData.length >= 2) {
        const latest = yearData[yearData.length - 1];
        const previous = yearData[yearData.length - 2];
        const diffKwh = latest.totalKwh - previous.totalKwh;
        const diffPercent = ((diffKwh / previous.totalKwh) * 100).toFixed(1);
        const diffCost = latest.totalCost - previous.totalCost;
        
        html += '<p><strong>📈 Évolution :</strong></p>';
        if (diffKwh > 0) {
            html += `<p style="color: #e74c3c;">⚠️ En ${latest.year}, +${Math.abs(diffKwh).toFixed(0)} kWh vs ${previous.year} (+${diffPercent}%), soit +${Math.abs(diffCost).toFixed(2)} €</p>`;
        } else if (diffKwh < 0) {
            html += `<p style="color: #27ae60;">✅ En ${latest.year}, -${Math.abs(diffKwh).toFixed(0)} kWh vs ${previous.year} (${diffPercent}%), économie de ${Math.abs(diffCost).toFixed(2)} €</p>`;
        } else {
            html += `<p>➡️ Consommation stable entre ${previous.year} et ${latest.year}</p>`;
        }
    }
    
    // Meilleure et pire année
    const best = yearData.reduce((min, yt) => yt.totalKwh < min.totalKwh ? yt : min);
    const worst = yearData.reduce((max, yt) => yt.totalKwh > max.totalKwh ? yt : max);
    
    if (best.year !== worst.year) {
        html += `<p><strong>🏆 Meilleure :</strong> ${best.year} (${best.totalKwh.toFixed(0)} kWh)</p>`;
        html += `<p><strong>📉 Pire :</strong> ${worst.year} (${worst.totalKwh.toFixed(0)} kWh)</p>`;
        const savings = worst.totalKwh - best.totalKwh;
        html += `<p style="color: #f39c12;">💡 Potentiel : ${savings.toFixed(0)} kWh (${(worst.totalCost - best.totalCost).toFixed(2)} €)</p>`;
    }
    
    html += '</div>';
    analysisContainer.innerHTML = html;
}
