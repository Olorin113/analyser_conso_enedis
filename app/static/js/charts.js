// Gestion de l'upload de fichier
const uploadZone = document.getElementById('uploadZone');
const fileInput = document.getElementById('fileInput');
const fileInfo = document.getElementById('fileInfo');
const analyzeBtn = document.getElementById('analyzeBtn');
const addContractBtn = document.getElementById('addContractBtn');
const saveConfigBtn = document.getElementById('saveConfig');
const contractsList = document.getElementById('contractsList');

let uploadedFilename = null;
let contracts = [];
let contractCounter = 0;

// Fonction pour afficher un message d'erreur
function showError(message) {
    // Supprimer l'ancien message si présent
    const existingError = document.querySelector('.error-message');
    if (existingError) existingError.remove();
    
    // Créer le nouveau message
    const errorDiv = document.createElement('div');
    errorDiv.className = 'error-message';
    errorDiv.innerHTML = `<span style="font-size: 24px;">⚠️</span><div>${message}</div>`;
    
    // Insérer au début de contractsList
    contractsList.parentElement.insertBefore(errorDiv, contractsList);
    
    // Faire défiler vers le message
    errorDiv.scrollIntoView({ behavior: 'smooth', block: 'center' });
}

// Click sur la zone d'upload
uploadZone.addEventListener('click', () => {
    fileInput.click();
});

// Drag and drop
uploadZone.addEventListener('dragover', (e) => {
    e.preventDefault();
    uploadZone.classList.add('dragover');
});

uploadZone.addEventListener('dragleave', () => {
    uploadZone.classList.remove('dragover');
});

uploadZone.addEventListener('drop', (e) => {
    e.preventDefault();
    uploadZone.classList.remove('dragover');
    
    const files = e.dataTransfer.files;
    if (files.length > 0) {
        handleFile(files[0]);
    }
});

// Sélection de fichier
fileInput.addEventListener('change', (e) => {
    if (e.target.files.length > 0) {
        handleFile(e.target.files[0]);
    }
});

// Gestion du fichier
function handleFile(file) {
    if (!file.name.endsWith('.csv')) {
        alert('Veuillez sélectionner un fichier CSV');
        return;
    }
    
    const formData = new FormData();
    formData.append('file', file);
    
    fileInfo.innerHTML = '<div class="spinner"></div><p>Upload en cours...</p>';
    fileInfo.classList.remove('hidden');
    
    fetch('/upload', {
        method: 'POST',
        body: formData
    })
    .then(response => response.json())
    .then(data => {
        if (data.success) {
            uploadedFilename = data.filename;
            fileInfo.innerHTML = `
                <strong>✅ Fichier uploadé avec succès!</strong><br>
                Nom: ${data.filename}<br>
                Lignes: ${data.rows}
            `;
            analyzeBtn.disabled = false;
        } else {
            fileInfo.innerHTML = `<strong>❌ Erreur:</strong> ${data.error}`;
            fileInfo.style.background = '#f8d7da';
            fileInfo.style.borderColor = '#f5c6cb';
            fileInfo.style.color = '#721c24';
        }
    })
    .catch(error => {
        fileInfo.innerHTML = `<strong>❌ Erreur:</strong> ${error.message}`;
        fileInfo.style.background = '#f8d7da';
    });
}

// Créer un nouveau contrat
function createContractElement(id, data = null) {
    const contractDiv = document.createElement('div');
    contractDiv.className = 'contract-item';
    contractDiv.dataset.contractId = id;
    
    const defaultData = data || {
        provider: 'EDF',
        start_date: '2024-01-01',
        end_date: '2024-12-31',
        has_hphc: false,
        price_normal: 0.2062,
        price_hp: 0.2228,
        price_hc: 0.1615,
        subscription_price: 12.44,
        hc_periods: []
    };
    
    contractDiv.innerHTML = `
        <button class="remove-contract-btn" onclick="removeContract(${id})">×</button>
        <h3>📋 Contrat ${id + 1}</h3>
        
        <div class="form-row">
            <div class="form-group">
                <label>Fournisseur</label>
                <input type="text" class="contract-provider" value="${defaultData.provider}">
            </div>
            <div class="form-group">
                <label>Abonnement mensuel (€)</label>
                <input type="number" class="contract-subscription" step="0.01" value="${defaultData.subscription_price}">
            </div>
        </div>
        
        <div class="form-row">
            <div class="form-group">
                <label>Date de début</label>
                <input type="date" class="contract-start" value="${defaultData.start_date}">
            </div>
            <div class="form-group">
                <label>Date de fin</label>
                <input type="date" class="contract-end" value="${defaultData.end_date}">
            </div>
        </div>
        
        <div class="form-group">
            <label>
                <input type="checkbox" class="contract-hphc" ${defaultData.has_hphc ? 'checked' : ''}>
                Contrat HP/HC (Heures Pleines / Heures Creuses)
            </label>
        </div>
        
        <div class="contract-pricing">
            <div class="normal-pricing ${defaultData.has_hphc ? 'hidden' : ''}">
                <div class="form-group">
                    <label>Prix du kWh (€)</label>
                    <input type="number" class="contract-price-normal" step="0.0001" value="${defaultData.price_normal}">
                </div>
            </div>
            
            <div class="hphc-pricing ${!defaultData.has_hphc ? 'hidden' : ''}">
                <div class="form-row">
                    <div class="form-group">
                        <label>Prix HP (€/kWh)</label>
                        <input type="number" class="contract-price-hp" step="0.0001" value="${defaultData.price_hp}">
                    </div>
                    <div class="form-group">
                        <label>Prix HC (€/kWh)</label>
                        <input type="number" class="contract-price-hc" step="0.0001" value="${defaultData.price_hc}">
                    </div>
                </div>
                
                <div class="hc-periods">
                    <h4>Périodes Heures Creuses</h4>
                    <div class="hc-periods-list"></div>
                    <button class="add-period-btn" onclick="addHCPeriod(${id})">➕ Ajouter une période HC</button>
                </div>
            </div>
        </div>
    `;
    
    // Ajouter les périodes HC existantes
    const hcPeriodsList = contractDiv.querySelector('.hc-periods-list');
    if (defaultData.hc_periods && defaultData.hc_periods.length > 0) {
        defaultData.hc_periods.forEach((period, idx) => {
            addHCPeriodElement(hcPeriodsList, period.start, period.end);
        });
    }
    
    // Event listener pour le toggle HP/HC
    const hphcCheckbox = contractDiv.querySelector('.contract-hphc');
    hphcCheckbox.addEventListener('change', (e) => {
        const normalPricing = contractDiv.querySelector('.normal-pricing');
        const hphcPricing = contractDiv.querySelector('.hphc-pricing');
        
        if (e.target.checked) {
            normalPricing.classList.add('hidden');
            hphcPricing.classList.remove('hidden');
        } else {
            normalPricing.classList.remove('hidden');
            hphcPricing.classList.add('hidden');
        }
    });
    
    return contractDiv;
}

// Ajouter une période HC
function addHCPeriod(contractId) {
    const contract = document.querySelector(`[data-contract-id="${contractId}"]`);
    const periodsList = contract.querySelector('.hc-periods-list');
    addHCPeriodElement(periodsList, '22:00', '06:00');
}

function addHCPeriodElement(container, startTime = '22:00', endTime = '06:00') {
    const periodDiv = document.createElement('div');
    periodDiv.className = 'hc-period-item';
    periodDiv.innerHTML = `
        <input type="time" class="hc-start" value="${startTime}">
        <span>→</span>
        <input type="time" class="hc-end" value="${endTime}">
        <button class="remove-period-btn" onclick="this.parentElement.remove()">🗑️</button>
    `;
    container.appendChild(periodDiv);
}

// Supprimer un contrat
function removeContract(id) {
    const contract = document.querySelector(`[data-contract-id="${id}"]`);
    if (contract && confirm('Supprimer ce contrat ?')) {
        contract.remove();
    }
}

// Ajouter un nouveau contrat
addContractBtn.addEventListener('click', () => {
    const contractElement = createContractElement(contractCounter);
    contractsList.appendChild(contractElement);
    contractCounter++;
});

// Sauvegarder la configuration
saveConfigBtn.addEventListener('click', () => {
    // Effacer les erreurs précédentes
    document.querySelectorAll('.contract-item').forEach(el => el.classList.remove('error'));
    const existingError = document.querySelector('.error-message');
    if (existingError) existingError.remove();
    
    const contractElements = document.querySelectorAll('.contract-item');
    contracts = [];
    
    contractElements.forEach(contractEl => {
        const hasHPHC = contractEl.querySelector('.contract-hphc').checked;
        
        const contract = {
            provider: contractEl.querySelector('.contract-provider').value,
            start_date: contractEl.querySelector('.contract-start').value,
            end_date: contractEl.querySelector('.contract-end').value,
            has_hphc: hasHPHC,
            price_normal: parseFloat(contractEl.querySelector('.contract-price-normal').value),
            price_hp: parseFloat(contractEl.querySelector('.contract-price-hp').value),
            price_hc: parseFloat(contractEl.querySelector('.contract-price-hc').value),
            subscription_price: parseFloat(contractEl.querySelector('.contract-subscription').value),
            hc_periods: [],
            element: contractEl  // Garder la référence à l'élément DOM
        };
        
        if (hasHPHC) {
            const hcPeriodElements = contractEl.querySelectorAll('.hc-period-item');
            hcPeriodElements.forEach(periodEl => {
                contract.hc_periods.push({
                    start: periodEl.querySelector('.hc-start').value,
                    end: periodEl.querySelector('.hc-end').value
                });
            });
        }
        
        contracts.push(contract);
    });
    
    if (contracts.length === 0) {
        showError('⚠️ Veuillez ajouter au moins un contrat');
        return;
    }
    
    // Validation des dates
    for (let i = 0; i < contracts.length; i++) {
        const contract = contracts[i];
        
        // Vérifier que start_date < end_date
        if (contract.start_date >= contract.end_date) {
            contract.element.classList.add('error');
            showError(`❌ Contrat ${i + 1}: La date de début (${contract.start_date}) doit être avant la date de fin (${contract.end_date})`);
            contract.element.scrollIntoView({ behavior: 'smooth', block: 'center' });
            return;
        }
        
        // Vérifier les chevauchements avec les autres contrats
        for (let j = i + 1; j < contracts.length; j++) {
            const other = contracts[j];
            
            // Deux contrats se chevauchent si:
            // (start1 <= end2) ET (start2 <= end1)
            if (contract.start_date <= other.end_date && other.start_date <= contract.end_date) {
                contract.element.classList.add('error');
                other.element.classList.add('error');
                showError(
                    `❌ Conflit de dates entre les contrats ${i + 1} et ${j + 1}:<br>` +
                    `<strong>Contrat ${i + 1}</strong>: ${contract.start_date} → ${contract.end_date}<br>` +
                    `<strong>Contrat ${j + 1}</strong>: ${other.start_date} → ${other.end_date}<br>` +
                    `<small>Les périodes ne doivent pas se chevaucher.</small>`
                );
                contract.element.scrollIntoView({ behavior: 'smooth', block: 'center' });
                return;
            }
        }
    }
    
    // Nettoyer les références aux éléments DOM avant l'envoi
    contracts.forEach(c => delete c.element);
    
    fetch('/configure', {
        method: 'POST',
        headers: {
            'Content-Type': 'application/json'
        },
        body: JSON.stringify({ contracts: contracts })
    })
    .then(response => response.json())
    .then(data => {
        if (data.success) {
            alert('✅ Configuration enregistrée!');
            
            // Si recalcul nécessaire, afficher la progression
            if (data.recalculate) {
                showRecalculateProgress();
            }
        } else {
            alert('❌ Erreur: ' + data.error);
        }
    })
    .catch(error => {
        alert('❌ Erreur: ' + error.message);
    });
});

// Fonction pour afficher la progression du recalcul
function showRecalculateProgress() {
    const progressDiv = document.createElement('div');
    progressDiv.id = 'recalculateProgressModal';
    progressDiv.style.cssText = `
        position: fixed;
        top: 50%;
        left: 50%;
        transform: translate(-50%, -50%);
        background: white;
        padding: 30px;
        border-radius: 12px;
        box-shadow: 0 4px 20px rgba(0,0,0,0.3);
        z-index: 9999;
        min-width: 400px;
    `;
    progressDiv.innerHTML = `
        <h3 style="margin-top: 0;">⚙️ Recalcul des tarifs</h3>
        <p id="recalcProgressText">Initialisation...</p>
        <div class="progress-bar" style="height: 30px; background: #e0e0e0; border-radius: 15px; overflow: hidden; margin: 15px 0;">
            <div id="recalcProgressBar" style="height: 100%; background: linear-gradient(90deg, #4CAF50, #2196F3); transition: width 0.3s; width: 0%;"></div>
        </div>
        <small style="color: #666;">Cette opération peut prendre quelques secondes...</small>
    `;
    document.body.appendChild(progressDiv);
    
    // Connexion EventSource pour recevoir la progression
    const eventSource = new EventSource('/api/recalculate_tarifs');
    
    eventSource.onmessage = function(event) {
        const data = JSON.parse(event.data);
        
        if (data.done) {
            document.getElementById('recalcProgressText').textContent = '✅ Terminé !';
            document.getElementById('recalcProgressBar').style.width = '100%';
            eventSource.close();
            
            setTimeout(() => {
                document.body.removeChild(progressDiv);
            }, 1500);
        } else {
            const percent = Math.round((data.progress / data.total) * 100);
            document.getElementById('recalcProgressText').textContent = 
                `Traitement: ${data.progress} / ${data.total} mesures (${percent}%)`;
            document.getElementById('recalcProgressBar').style.width = percent + '%';
        }
    };
    
    eventSource.onerror = function() {
        document.getElementById('recalcProgressText').textContent = '❌ Erreur lors du recalcul';
        eventSource.close();
        
        setTimeout(() => {
            document.body.removeChild(progressDiv);
        }, 2000);
    };
}


// Analyse des données
analyzeBtn.addEventListener('click', () => {
    if (!uploadedFilename) {
        alert('Veuillez d\'abord uploader un fichier CSV');
        return;
    }
    
    if (contracts.length === 0) {
        alert('⚠️ Veuillez configurer et enregistrer au moins un contrat avant d\'analyser');
        return;
    }
    
    analyzeBtn.disabled = true;
    analyzeBtn.innerHTML = '<div class="spinner" style="width: 20px; height: 20px; display: inline-block; margin-right: 10px;"></div>Analyse en cours...';
    
    fetch('/analyze', {
        method: 'POST',
        headers: {
            'Content-Type': 'application/json'
        },
        body: JSON.stringify({ filename: uploadedFilename })
    })
    .then(response => response.json())
    .then(data => {
        if (data.success) {
            // Stocker les données dans sessionStorage
            sessionStorage.setItem('charts', JSON.stringify(data.charts));
            sessionStorage.setItem('stats', JSON.stringify(data.stats));
            
            // Rediriger vers le dashboard
            window.location.href = '/dashboard';
        } else {
            alert('❌ Erreur: ' + data.error);
            analyzeBtn.disabled = false;
            analyzeBtn.innerHTML = '🚀 Lancer l\'analyse';
        }
    })
    .catch(error => {
        alert('❌ Erreur: ' + error.message);
        analyzeBtn.disabled = false;
        analyzeBtn.innerHTML = '🚀 Lancer l\'analyse';
    });
});

// Charger les contrats au démarrage
window.addEventListener('DOMContentLoaded', async () => {
    // Charger les contrats existants
    try {
        const response = await fetch('/api/contracts');
        const data = await response.json();
        
        if (data.success && data.contracts && data.contracts.length > 0) {
            // Afficher les contrats dans la section collapsible
            const existingSection = document.getElementById('existingContractsSection');
            const existingList = document.getElementById('existingContractsList');
            const existingCount = document.getElementById('existingContractsCount');
            
            existingSection.classList.remove('hidden');
            existingCount.textContent = `(${data.contracts.length})`;
            
            // Construire l'affichage des contrats existants
            let html = '';
            data.contracts.forEach((contract, index) => {
                const hcInfo = contract.has_hphc ? 
                    `<br><small>HP/HC: ${contract.price_hp}€/kWh (HP) | ${contract.price_hc}€/kWh (HC)</small>` :
                    `<br><small>Prix: ${contract.price_normal}€/kWh</small>`;
                
                html += `
                    <div style="padding: 10px; margin: 5px 0; background: white; border-left: 4px solid #3498db; border-radius: 4px;">
                        <strong>${index + 1}. ${contract.provider}</strong> 
                        <span style="color: #7f8c8d;">${contract.start_date} → ${contract.end_date}</span>
                        ${hcInfo}
                        <br><small>Abonnement: ${contract.subscription_price}€/mois</small>
                    </div>
                `;
            });
            existingList.innerHTML = html;
            
            // Gestionnaire pour le collapse/expand
            const header = document.getElementById('existingContractsHeader');
            const content = document.getElementById('existingContractsContent');
            const arrow = header.querySelector('.collapse-arrow');
            
            header.addEventListener('click', () => {
                const isOpen = content.style.maxHeight && content.style.maxHeight !== '0px';
                if (isOpen) {
                    content.style.maxHeight = '0';
                    arrow.style.transform = 'rotate(0deg)';
                } else {
                    content.style.maxHeight = content.scrollHeight + 'px';
                    arrow.style.transform = 'rotate(90deg)';
                }
            });
            
            // Charger les contrats dans les champs éditables
            data.contracts.forEach((contract, index) => {
                const contractElement = createContractElement(contractCounter, contract);
                contractsList.appendChild(contractElement);
                contractCounter++;
            });
        } else {
            // Aucun contrat en base, ajouter un contrat vide par défaut
            addContractBtn.click();
        }
    } catch (error) {
        console.error('Erreur chargement contrats:', error);
        // En cas d'erreur, ajouter un contrat vide
        addContractBtn.click();
    }
    
    // Vérifier le statut Linky au chargement
    checkLinkyStatus();
});


// ============== GESTION LINKY API ==============

const linkyStatusText = document.getElementById('linkyStatusText');
const linkyForm = document.getElementById('linkyForm');
const linkyFetchSection = document.getElementById('linkyFetchSection');
const linkyProgress = document.getElementById('linkyProgress');
const linkyProgressBar = document.getElementById('linkyProgressBar');
const linkyProgressText = document.getElementById('linkyProgressText');

// Vérifier le statut des tokens Linky
async function checkLinkyStatus() {
    try {
        const response = await fetch('/api/linky/status');
        const data = await response.json();
        
        if (data.configured) {
            linkyStatusText.textContent = `✅ Configuré (PRM: ${data.prm})`;
            linkyStatusText.style.color = '#2ecc71';
            linkyFetchSection.style.display = 'block';
            // Masquer le formulaire mais garder les instructions visibles
            document.querySelectorAll('#linkyForm .form-group').forEach(el => {
                if (el.querySelector('input')) el.style.display = 'none';
            });
            document.querySelector('#saveLinkyTokens').style.display = 'none';
        } else {
            linkyStatusText.textContent = '❌ Non configuré';
            linkyStatusText.style.color = '#e74c3c';
            linkyFetchSection.style.display = 'none';
            document.querySelectorAll('#linkyForm .form-group').forEach(el => el.style.display = 'block');
            document.querySelector('#saveLinkyTokens').style.display = 'inline-block';
        }
    } catch (error) {
        console.error('Erreur status Linky:', error);
    }
}

// Sauvegarder le token
document.getElementById('saveLinkyTokens')?.addEventListener('click', async () => {
    const prm = document.getElementById('linkyPRM').value.trim();
    const token = document.getElementById('linkyToken').value.trim();
    
    if (!prm || !token) {
        alert('⚠️ Veuillez remplir tous les champs (PRM et Token)');
        return;
    }
    
    if (prm.length !== 14 || !/^\d+$/.test(prm)) {
        alert('⚠️ Le PRM doit contenir exactement 14 chiffres');
        return;
    }
    
    try {
        const btn = document.getElementById('saveLinkyTokens');
        btn.disabled = true;
        btn.textContent = '⏳ Sauvegarde...';
        
        const response = await fetch('/api/linky/save-tokens', {
            method: 'POST',
            headers: {'Content-Type': 'application/json'},
            body: JSON.stringify({
                prm: prm,
                token: token
            })
        });
        
        const data = await response.json();
        
        if (!data.success) {
            throw new Error(data.error);
        }
        
        // Effacer le champ sensible
        document.getElementById('linkyToken').value = '';
        
        alert('✅ Token sauvegardé avec succès!');
        checkLinkyStatus();
        
    } catch (error) {
        console.error('Erreur sauvegarde token:', error);
        alert(`❌ Erreur: ${error.message}`);
    } finally {
        const btn = document.getElementById('saveLinkyTokens');
        btn.disabled = false;
        btn.textContent = '💾 Sauvegarder le token';
    }
});

// Supprimer le token
document.getElementById('clearLinkyTokens')?.addEventListener('click', async () => {
    if (!confirm('Voulez-vous vraiment supprimer le token ? Vous devrez en récupérer un nouveau sur conso.boris.sh')) {
        return;
    }
    
    try {
        await fetch('/api/linky/clear-tokens', {method: 'POST'});
        alert('✅ Token supprimé');
        checkLinkyStatus();
    } catch (error) {
        console.error('Erreur suppression token:', error);
    }
});

// Récupérer les données
document.getElementById('fetchLinkyBtn')?.addEventListener('click', async () => {
    if (!confirm('Cette opération va scanner 3 ans de données et récupérer ce qui manque. Cela peut prendre plusieurs minutes (rate limit 5s entre chaque appel). Continuer ?')) {
        return;
    }
    
    const btn = document.getElementById('fetchLinkyBtn');
    btn.disabled = true;
    btn.textContent = '⏳ Récupération...';
    
    linkyProgress.classList.remove('hidden');
    linkyProgressBar.style.width = '0%';
    linkyProgressBar.style.background = 'var(--primary-color)';
    linkyProgressText.textContent = 'Lancement de la récupération...';
    
    try {
        // Lancer la récupération en arrière-plan
        const response = await fetch('/api/linky/fetch-now', {
            method: 'POST',
            headers: {'Content-Type': 'application/json'}
        });
        
        const data = await response.json();
        
        if (!data.success) {
            throw new Error(data.error);
        }
        
        // Polling de la progression toutes les 2 secondes
        const progressInterval = setInterval(async () => {
            try {
                const progResponse = await fetch('/api/linky/progress');
                const prog = await progResponse.json();
                
                if (prog.total_weeks > 0) {
                    const percent = Math.round((prog.current_week / prog.total_weeks) * 100);
                    linkyProgressBar.style.width = `${percent}%`;
                    linkyProgressText.innerHTML = `
                        <strong>${prog.message}</strong><br>
                        <small>📊 ${prog.total_inserted} insérées | ⏭️ ${prog.total_skipped} déjà présentes | 🔍 ${prog.weeks_with_missing} semaines avec données manquantes</small>
                    `;
                }
                
                // Vérifier si terminé
                if (!prog.running && prog.status !== 'idle') {
                    clearInterval(progressInterval);
                    
                    if (prog.status === 'completed') {
                        linkyProgressBar.style.width = '100%';
                        linkyProgressBar.style.background = 'var(--success-color)';
                        linkyProgressText.innerHTML = `✅ <strong>Terminé!</strong><br><small>${prog.total_inserted} mesures insérées, ${prog.total_skipped} déjà présentes</small>`;
                        btn.disabled = false;
                        btn.textContent = '📥 Récupérer les données';
                        
                        // Recharger après 3 secondes
                        setTimeout(() => window.location.reload(), 3000);
                    } else if (prog.status === 'error') {
                        throw new Error(prog.message);
                    }
                }
            } catch (e) {
                console.error('Erreur polling progression:', e);
            }
        }, 2000);
        
    } catch (error) {
        console.error('Erreur fetch Linky:', error);
        linkyProgressBar.style.width = '100%';
        linkyProgressBar.style.background = 'var(--danger-color)';
        linkyProgressText.textContent = `❌ Erreur: ${error.message}`;
        alert(`❌ Erreur: ${error.message}\n\nSi votre token est expiré, récupérez-en un nouveau sur conso.boris.sh`);
        btn.disabled = false;
        btn.textContent = '📥 Récupérer les données';
    }
});
