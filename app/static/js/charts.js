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
            hc_periods: []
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
        alert('⚠️ Veuillez ajouter au moins un contrat');
        return;
    }
    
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
        } else {
            alert('❌ Erreur: ' + data.error);
        }
    })
    .catch(error => {
        alert('❌ Erreur: ' + error.message);
    });
});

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

// Ajouter un contrat par défaut au chargement
window.addEventListener('DOMContentLoaded', () => {
    addContractBtn.click();
});

// ============== GESTION ENEDIS API ==============

const fetchEnedisBtn = document.getElementById('fetchEnedisBtn');
const connectEnedisBtn = document.getElementById('connectEnedisBtn');
const disconnectEnedisBtn = document.getElementById('disconnectEnedisBtn');
const enedisProgress = document.getElementById('enedisProgress');
const enedisProgressBar = document.getElementById('enedisProgressBar');
const enedisProgressText = document.getElementById('enedisProgressText');
const enedisPRM = document.getElementById('enedisPRM');
const enedisOAuthForm = document.getElementById('enedisOAuthForm');
const enedisFetchForm = document.getElementById('enedisFetchForm');
const statusText = document.getElementById('statusText');

// Vérifier le statut de connexion au chargement
async function checkEnedisStatus() {
    try {
        const response = await fetch('/api/enedis/oauth/status');
        const data = await response.json();
        
        if (data.connected) {
            statusText.textContent = '✅ Connecté à Enedis';
            statusText.style.color = '#2ecc71';
            enedisOAuthForm.style.display = 'none';
            enedisFetchForm.style.display = 'block';
            disconnectEnedisBtn.style.display = 'inline-block';
        } else {
            statusText.textContent = '❌ Non connecté';
            statusText.style.color = '#e74c3c';
            enedisOAuthForm.style.display = 'block';
            enedisFetchForm.style.display = 'none';
            disconnectEnedisBtn.style.display = 'none';
        }
    } catch (error) {
        console.error('Erreur status:', error);
    }
}

// Connexion OAuth Enedis
connectEnedisBtn.addEventListener('click', async () => {
    const clientId = document.getElementById('enedisClientId').value.trim();
    const clientSecret = document.getElementById('enedisClientSecret').value.trim();
    const redirectUri = document.getElementById('enedisRedirectUri').value.trim();
    
    if (!clientId || !clientSecret || !redirectUri) {
        alert('⚠️ Veuillez renseigner tous les champs OAuth');
        return;
    }
    
    try {
        connectEnedisBtn.disabled = true;
        connectEnedisBtn.textContent = '⏳ Connexion...';
        
        // Obtenir l'URL d'autorisation
        const response = await fetch('/api/enedis/oauth/authorize', {
            method: 'POST',
            headers: {'Content-Type': 'application/json'},
            body: JSON.stringify({
                client_id: clientId,
                client_secret: clientSecret,
                redirect_uri: redirectUri
            })
        });
        
        const data = await response.json();
        
        if (!data.success) {
            throw new Error(data.error);
        }
        
        // Ouvrir la fenêtre d'autorisation
        const authWindow = window.open(
            data.authorization_url,
            'Enedis Authorization',
            'width=600,height=700'
        );
        
        // Écouter le message de succès
        window.addEventListener('message', function handler(event) {
            if (event.data.type === 'enedis_auth_success') {
                window.removeEventListener('message', handler);
                
                // Effacer les champs (ne pas les garder)
                document.getElementById('enedisClientId').value = '';
                document.getElementById('enedisClientSecret').value = '';
                
                // Recharger le statut
                checkEnedisStatus();
                
                alert('✅ Connexion à Enedis réussie!');
            }
        });
        
    } catch (error) {
        console.error('Erreur OAuth:', error);
        alert(`❌ Erreur de connexion:\n${error.message}`);
    } finally {
        connectEnedisBtn.disabled = false;
        connectEnedisBtn.textContent = '🔑 Se connecter à Enedis';
    }
});

// Déconnexion
disconnectEnedisBtn.addEventListener('click', async () => {
    if (!confirm('Voulez-vous vraiment vous déconnecter d\'Enedis ?')) {
        return;
    }
    
    try {
        await fetch('/api/enedis/oauth/disconnect', {method: 'POST'});
        checkEnedisStatus();
        alert('✅ Déconnecté de Enedis');
    } catch (error) {
        console.error('Erreur déconnexion:', error);
    }
});

// Récupérer les données depuis Enedis
fetchEnedisBtn.addEventListener('click', async () => {
    const prm = enedisPRM.value.trim();
    
    if (!prm) {
        alert('⚠️ Veuillez renseigner le numéro PRM');
        return;
    }
    
    if (prm.length !== 14 || !/^\d+$/.test(prm)) {
        alert('⚠️ Le numéro PRM doit contenir exactement 14 chiffres');
        return;
    }
    
    // Confirmer l'action
    if (!confirm('Cette opération va récupérer vos données de consommation des 3 dernières années depuis Enedis. Cela peut prendre plusieurs minutes. Continuer ?')) {
        return;
    }
    
    // Désactiver le bouton et afficher la progression
    fetchEnedisBtn.disabled = true;
    fetchEnedisBtn.textContent = '⏳ Récupération en cours...';
    enedisProgress.classList.remove('hidden');
    enedisProgressBar.style.width = '0%';
    enedisProgressText.textContent = 'Analyse des données manquantes...';
    
    try {
        // Étape 1 : Vérifier les données manquantes
        enedisProgressBar.style.width = '10%';
        const checkResponse = await fetch('/api/enedis/check-missing');
        const checkData = await checkResponse.json();
        
        if (!checkData.success) {
            throw new Error(checkData.error);
        }
        
        if (!checkData.has_missing_data) {
            enedisProgressText.textContent = '✅ Aucune donnée manquante, la base est complète!';
            enedisProgressBar.style.width = '100%';
            alert('✅ Aucune donnée manquante. Votre base de données est complète.');
            return;
        }
        
        enedisProgressText.textContent = `${checkData.total_missing_hours} heures manquantes détectées. Récupération...`;
        enedisProgressBar.style.width = '20%';
        
        // Étape 2 : Récupérer les données
        const fetchResponse = await fetch('/api/enedis/fetch', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify({
                prm: prm
            })
        });
        
        const fetchData = await fetchResponse.json();
        
        if (!fetchData.success) {
            throw new Error(fetchData.error || 'Erreur lors de la récupération des données');
        }
        
        // Succès
        enedisProgressBar.style.width = '100%';
        enedisProgressText.textContent = `✅ ${fetchData.inserted} nouvelles mesures récupérées avec succès!`;
        
        alert(`✅ Récupération terminée!\n\n${fetchData.inserted} nouvelles mesures ajoutées.\n${fetchData.skipped} mesures déjà présentes.\n\nVotre base de données a été mise à jour.`);
        
        // Recharger la page après 2 secondes pour afficher les nouvelles stats
        setTimeout(() => {
            window.location.reload();
        }, 2000);
        
    } catch (error) {
        console.error('Erreur Enedis:', error);
        enedisProgressText.textContent = `❌ Erreur: ${error.message}`;
        enedisProgressBar.style.width = '100%';
        enedisProgressBar.style.background = 'var(--danger-color)';
        alert(`❌ Erreur lors de la récupération:\n${error.message}\n\nVérifiez votre connexion et votre numéro PRM.`);
    } finally {
        fetchEnedisBtn.disabled = false;
        fetchEnedisBtn.textContent = '📥 Récupérer les données Enedis';
    }
});

// Vérifier le statut au chargement
checkEnedisStatus();
