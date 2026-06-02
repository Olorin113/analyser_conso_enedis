// Gestion de l'upload de fichier
const uploadZone = document.getElementById('uploadZone');
const fileInput = document.getElementById('fileInput');
const fileInfo = document.getElementById('fileInfo');
const analyzeBtn = document.getElementById('analyzeBtn');
const addContractBtn = document.getElementById('addContractBtn');
const saveConfigBtn = document.getElementById('saveConfig');
const contractsList = document.getElementById('contractsList');

let uploadedFilename = null;
let contracts = []; // Format: [{provider: 'EDF', tariffs: [{start_date, end_date, has_hphc, prices, hc_periods, subscription_annual}]}]
let contractCounter = 0;

// Fonction pour afficher un message d'erreur
function showError(message) {
    const existingError = document.querySelector('.error-message');
    if (existingError) existingError.remove();
    
    const errorDiv = document.createElement('div');
    errorDiv.className = 'error-message';
    errorDiv.innerHTML = `<span style="font-size: 24px;">⚠️</span><div>${message}</div>`;
    
    contractsList.parentElement.insertBefore(errorDiv, contractsList);
    errorDiv.scrollIntoView({ behavior: 'smooth', block: 'center' });
}

// Click sur la zone d'upload
if (uploadZone) {
    uploadZone.addEventListener('click', () => fileInput.click());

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
}

// Sélection de fichier
if (fileInput) {
    fileInput.addEventListener('change', (e) => {
        if (e.target.files.length > 0) {
            handleFile(e.target.files[0]);
        }
    });
}

// Variable pour le polling d'upload
let uploadPollingInterval = null;

// Fonction pour afficher le popup de notification
function showUploadNotification(message, type = 'success') {
    // Supprimer l'ancien popup si existant
    const oldPopup = document.getElementById('uploadNotification');
    if (oldPopup) oldPopup.remove();
    
    const popup = document.createElement('div');
    popup.id = 'uploadNotification';
    popup.style.cssText = `
        position: fixed;
        top: 20px;
        right: 20px;
        padding: 20px 30px;
        border-radius: 12px;
        background: ${type === 'success' ? '#27ae60' : type === 'error' ? '#e74c3c' : '#3498db'};
        color: white;
        font-size: 16px;
        box-shadow: 0 4px 20px rgba(0,0,0,0.3);
        z-index: 10000;
        animation: slideIn 0.3s ease-out;
        max-width: 400px;
    `;
    popup.innerHTML = `
        <div style="display: flex; align-items: center; gap: 15px;">
            <span style="font-size: 28px;">${type === 'success' ? '✅' : type === 'error' ? '❌' : '⏳'}</span>
            <div>${message}</div>
        </div>
        <button onclick="this.parentElement.remove()" style="
            position: absolute;
            top: 5px;
            right: 10px;
            background: none;
            border: none;
            color: white;
            font-size: 20px;
            cursor: pointer;
        ">×</button>
    `;
    
    // Ajouter le style d'animation
    if (!document.getElementById('popupAnimationStyle')) {
        const style = document.createElement('style');
        style.id = 'popupAnimationStyle';
        style.textContent = `
            @keyframes slideIn {
                from { transform: translateX(100%); opacity: 0; }
                to { transform: translateX(0); opacity: 1; }
            }
        `;
        document.head.appendChild(style);
    }
    
    document.body.appendChild(popup);
    
    // Auto-fermeture après 8 secondes pour success/error
    if (type !== 'info') {
        setTimeout(() => {
            if (popup.parentElement) popup.remove();
        }, 8000);
    }
    
    return popup;
}

// Polling du statut d'upload
function pollUploadStatus() {
    fetch('/api/upload_status')
        .then(response => response.json())
        .then(status => {
            if (status.status === 'processing') {
                fileInfo.innerHTML = `
                    <div class="spinner"></div>
                    <p><strong>⏳ Traitement en cours...</strong></p>
                    <p>${status.message}</p>
                    <small>Vous pouvez naviguer ailleurs, vous serez notifié</small>
                `;
            } else if (status.status === 'done') {
                clearInterval(uploadPollingInterval);
                uploadPollingInterval = null;
                
                fileInfo.innerHTML = `
                    <strong>✅ Import terminé!</strong><br>
                    Fichier: ${status.filename}<br>
                    <strong>${status.inserted}</strong> lignes insérées<br>
                    ${status.skipped > 0 ? `<small>${status.skipped} doublons ignorés</small>` : ''}
                `;
                fileInfo.style.background = '#d4edda';
                fileInfo.style.borderColor = '#c3e6cb';
                fileInfo.style.color = '#155724';
                
                showUploadNotification(`
                    <strong>Import terminé !</strong><br>
                    📁 ${status.filename}<br>
                    ✅ ${status.inserted} lignes insérées
                    ${status.skipped > 0 ? `<br>⏭️ ${status.skipped} doublons ignorés` : ''}
                `, 'success');
                
            } else if (status.status === 'error') {
                clearInterval(uploadPollingInterval);
                uploadPollingInterval = null;
                
                fileInfo.innerHTML = `<strong>❌ Erreur:</strong> ${status.message}`;
                fileInfo.style.background = '#f8d7da';
                fileInfo.style.borderColor = '#f5c6cb';
                fileInfo.style.color = '#721c24';
                
                showUploadNotification(`Erreur: ${status.message}`, 'error');
            }
        })
        .catch(err => {
            console.error('Erreur polling:', err);
        });
}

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
            
            if (data.async) {
                // Mode asynchrone : lancer le polling
                fileInfo.innerHTML = `
                    <div class="spinner"></div>
                    <p><strong>⏳ Traitement lancé en arrière-plan...</strong></p>
                    <p>Fichier: ${data.filename}</p>
                    <small>Vous pouvez naviguer ailleurs, vous serez notifié</small>
                `;
                
                // Démarrer le polling toutes les 2 secondes
                if (uploadPollingInterval) clearInterval(uploadPollingInterval);
                uploadPollingInterval = setInterval(pollUploadStatus, 2000);
                
            } else {
                // Mode synchrone (ancien comportement)
                fileInfo.innerHTML = `
                    <strong>✅ Fichier uploadé avec succès!</strong><br>
                    Nom: ${data.filename}<br>
                    Lignes: ${data.rows}<br>
                    Insérées: ${data.inserted}
                `;
            }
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

// Créer un sélecteur de plage de dates (style SNCF)
function createDateRangePicker(startDate = '', endDate = '') {
    const div = document.createElement('div');
    div.className = 'date-range-picker';
    div.innerHTML = `
        <div class="date-range-container">
            <div class="date-range-inputs">
                <div class="date-input-group">
                    <label>📅 Période tarifaire</label>
                    <input type="date" class="tariff-start-date" value="${startDate}" placeholder="Date de début">
                    <span class="date-separator">→</span>
                    <input type="date" class="tariff-end-date" value="${endDate}" placeholder="Date de fin">
                </div>
            </div>
        </div>
    `;
    return div;
}

// Créer une période tarifaire (tariff)
function createTariffElement(contractId, tariffId, data = null) {
    const tariffDiv = document.createElement('div');
    tariffDiv.className = 'tariff-item';
    tariffDiv.dataset.contractId = contractId;
    tariffDiv.dataset.tariffId = tariffId;
    
    const defaultData = data || {
        start_date: new Date().toISOString().split('T')[0],
        end_date: new Date(Date.now() + 365*24*60*60*1000).toISOString().split('T')[0],
        has_hphc: false,
        price_normal: 0.2062,
        price_hp: 0.2228,
        price_hc: 0.1615,
        subscription_annual: 149.28, // 12.44 * 12
        subscription_ref: 0,
        hc_periods: []
    };
    const subRefAnnual = ((defaultData.subscription_ref || 0) * 12).toFixed(2);
    
    // Sous-titre : Tarif - date_début/date_fin
    const subtitle = `Tarif - ${defaultData.start_date} / ${defaultData.end_date}`;
    
    const hasHPHC = defaultData.has_hphc;
    tariffDiv.innerHTML = `
        <div class="tariff-header">
            <strong class="tariff-subtitle">${subtitle}</strong>
            <button class="remove-tariff-btn" onclick="removeTariff(${contractId}, ${tariffId})">🗑️ Supprimer ce tarif</button>
        </div>

        ${createDateRangePicker(defaultData.start_date, defaultData.end_date).outerHTML}

        <div class="form-row">
            <div class="form-group">
                <label>
                    <input type="checkbox" class="tariff-hphc" ${hasHPHC ? 'checked' : ''}>
                    Contrat effectif : HP/HC (Heures Pleines / Heures Creuses)
                </label>
            </div>
        </div>

        <div class="tariff-pricing" style="display: flex; gap: 16px; flex-wrap: wrap; margin-top: 8px;">
            <!-- Section Tarif Base -->
            <div class="pricing-section" style="flex: 1; min-width: 220px; border: 1px solid #ddd; border-radius: 6px; padding: 10px;">
                <h5 class="normal-pricing-label" style="margin: 0 0 8px 0; color: ${hasHPHC ? '#888' : '#2c3e50'};">
                    ${hasHPHC ? '📊 Tarif Base <em style="font-weight:normal;font-size:0.8em;">(comparaison)</em>' : '📊 Tarif Base <em style="font-weight:normal;font-size:0.8em;">(effectif)</em>'}
                </h5>
                <div class="form-group">
                    <label>Prix du kWh (€)</label>
                    <input type="number" class="tariff-price-normal" step="0.0001" value="${defaultData.price_normal}">
                </div>
                <div class="form-group base-subscription-group" style="${hasHPHC ? '' : 'display:none;'}">
                    <label>Abonnement annuel (€) <small style="color:#888;">— référence comparaison</small></label>
                    <input type="number" class="tariff-subscription-ref" step="0.01" value="${subRefAnnual}">
                </div>
                <div class="form-group base-actual-subscription-group" style="${hasHPHC ? 'display:none;' : ''}">
                    <label>Abonnement annuel (€)</label>
                    <input type="number" class="tariff-subscription" step="0.01" value="${defaultData.subscription_annual}">
                </div>
            </div>

            <!-- Section Tarif HC/HP -->
            <div class="pricing-section" style="flex: 2; min-width: 300px; border: 1px solid #ddd; border-radius: 6px; padding: 10px;">
                <h5 class="hphc-pricing-label" style="margin: 0 0 8px 0; color: ${hasHPHC ? '#2c3e50' : '#888'};">
                    ${hasHPHC ? '⚡ Tarif HC/HP <em style="font-weight:normal;font-size:0.8em;">(effectif)</em>' : '⚡ Tarif HC/HP <em style="font-weight:normal;font-size:0.8em;">(comparaison)</em>'}
                </h5>
                <div class="form-row">
                    <div class="form-group">
                        <label>Prix HP (€/kWh)</label>
                        <input type="number" class="tariff-price-hp" step="0.0001" value="${defaultData.price_hp}">
                    </div>
                    <div class="form-group">
                        <label>Prix HC (€/kWh)</label>
                        <input type="number" class="tariff-price-hc" step="0.0001" value="${defaultData.price_hc}">
                    </div>
                </div>
                <div class="hc-periods">
                    <h4>Périodes Heures Creuses</h4>
                    <div class="hc-periods-list"></div>
                    <button class="add-period-btn" onclick="addHCPeriod(${contractId}, ${tariffId})">➕ Ajouter une période HC</button>
                </div>
                <div class="form-group hphc-subscription-group" style="${hasHPHC ? 'display:none;' : ''}">
                    <label>Abonnement annuel (€) <small style="color:#888;">— référence comparaison</small></label>
                    <input type="number" class="tariff-subscription-ref" step="0.01" value="${subRefAnnual}">
                </div>
                <div class="form-group hphc-actual-subscription-group" style="${hasHPHC ? '' : 'display:none;'}">
                    <label>Abonnement annuel (€)</label>
                    <input type="number" class="tariff-subscription" step="0.01" value="${defaultData.subscription_annual}">
                </div>
            </div>
        </div>
    `;
    
    // Ajouter les périodes HC existantes
    const hcPeriodsList = tariffDiv.querySelector('.hc-periods-list');
    if (defaultData.hc_periods && defaultData.hc_periods.length > 0) {
        defaultData.hc_periods.forEach((period) => {
            addHCPeriodElement(hcPeriodsList, period.start, period.end);
        });
    }
    
    // Event listeners
    const hphcCheckbox = tariffDiv.querySelector('.tariff-hphc');
    hphcCheckbox.addEventListener('change', (e) => {
        const isHPHC = e.target.checked;
        const normalLabel = tariffDiv.querySelector('.normal-pricing-label');
        const hphcLabel = tariffDiv.querySelector('.hphc-pricing-label');

        // Mettre à jour les labels
        normalLabel.innerHTML = isHPHC
            ? '📊 Tarif Base <em style="font-weight:normal;font-size:0.8em;">(comparaison)</em>'
            : '📊 Tarif Base <em style="font-weight:normal;font-size:0.8em;">(effectif)</em>';
        normalLabel.style.color = isHPHC ? '#888' : '#2c3e50';
        hphcLabel.innerHTML = isHPHC
            ? '⚡ Tarif HC/HP <em style="font-weight:normal;font-size:0.8em;">(effectif)</em>'
            : '⚡ Tarif HC/HP <em style="font-weight:normal;font-size:0.8em;">(comparaison)</em>';
        hphcLabel.style.color = isHPHC ? '#2c3e50' : '#888';

        // Déplacer le champ abonnement effectif et le champ référence
        tariffDiv.querySelector('.base-subscription-group').style.display = isHPHC ? '' : 'none';
        tariffDiv.querySelector('.base-actual-subscription-group').style.display = isHPHC ? 'none' : '';
        tariffDiv.querySelector('.hphc-subscription-group').style.display = isHPHC ? 'none' : '';
        tariffDiv.querySelector('.hphc-actual-subscription-group').style.display = isHPHC ? '' : 'none';
    });
    
    // Mettre à jour le sous-titre quand les dates changent
    const startInput = tariffDiv.querySelector('.tariff-start-date');
    const endInput = tariffDiv.querySelector('.tariff-end-date');
    const updateSubtitle = () => {
        const subtitle = tariffDiv.querySelector('.tariff-subtitle');
        subtitle.textContent = `Tarif - ${startInput.value} / ${endInput.value}`;
    };
    startInput.addEventListener('change', updateSubtitle);
    endInput.addEventListener('change', updateSubtitle);
    
    return tariffDiv;
}

// Ajouter une période HC
function addHCPeriod(contractId, tariffId) {
    const tariff = document.querySelector(`[data-contract-id="${contractId}"][data-tariff-id="${tariffId}"]`);
    const periodsList = tariff.querySelector('.hc-periods-list');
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

// Supprimer un tarif
function removeTariff(contractId, tariffId) {
    const tariff = document.querySelector(`[data-contract-id="${contractId}"][data-tariff-id="${tariffId}"]`);
    if (tariff && confirm('Supprimer ce tarif ?')) {
        tariff.remove();
    }
}

// Créer un contrat avec système d'accordion
function createContractElement(id, data = null) {
    const contractDiv = document.createElement('div');
    contractDiv.className = 'contract-accordion';
    contractDiv.dataset.contractId = id;
    
    const providerName = data?.provider || 'Nouveau fournisseur';
    const tariffsData = data?.tariffs || [];
    
    contractDiv.innerHTML = `
        <div class="contract-header" onclick="toggleContract(${id})">
            <span class="collapse-arrow">▶</span>
            <strong class="contract-title">Contrat ${id + 1} - <span class="contract-provider-name">${providerName}</span></strong>
            <button class="remove-contract-btn" onclick="event.stopPropagation(); removeContract(${id})">🗑️ Supprimer le contrat</button>
        </div>
        <div class="contract-content" style="display: none;">
            <div class="form-group">
                <label>Nom du fournisseur</label>
                <input type="text" class="contract-provider-input" value="${providerName}" onchange="updateContractTitle(${id})">
            </div>
            
            <div class="tariffs-section">
                <h4>📋 Périodes tarifaires</h4>
                <div class="tariffs-list"></div>
                <button class="btn btn-secondary" onclick="addTariff(${id})">➕ Ajouter une période tarifaire</button>
            </div>
        </div>
    `;
    
    // Ajouter les tarifs existants ou un tarif par défaut
    const tariffsList = contractDiv.querySelector('.tariffs-list');
    if (tariffsData.length > 0) {
        tariffsData.forEach((tariffData, idx) => {
            const tariffEl = createTariffElement(id, idx, tariffData);
            tariffsList.appendChild(tariffEl);
        });
    } else {
        // Ajouter un tarif par défaut
        const tariffEl = createTariffElement(id, 0);
        tariffsList.appendChild(tariffEl);
    }
    
    return contractDiv;
}

// Toggle accordion
function toggleContract(id) {
    const contract = document.querySelector(`[data-contract-id="${id}"].contract-accordion`);
    const content = contract.querySelector('.contract-content');
    const arrow = contract.querySelector('.collapse-arrow');
    
    if (content.style.display === 'none') {
        content.style.display = 'block';
        arrow.style.transform = 'rotate(90deg)';
    } else {
        content.style.display = 'none';
        arrow.style.transform = 'rotate(0deg)';
    }
}

// Mettre à jour le titre du contrat
function updateContractTitle(id) {
    const contract = document.querySelector(`[data-contract-id="${id}"].contract-accordion`);
    const providerInput = contract.querySelector('.contract-provider-input');
    const providerName = contract.querySelector('.contract-provider-name');
    providerName.textContent = providerInput.value;
}

// Ajouter un tarif à un contrat
function addTariff(contractId) {
    const contract = document.querySelector(`[data-contract-id="${contractId}"].contract-accordion`);
    const tariffsList = contract.querySelector('.tariffs-list');
    const existingTariffs = tariffsList.querySelectorAll('.tariff-item');
    const newTariffId = existingTariffs.length;
    
    const tariffEl = createTariffElement(contractId, newTariffId);
    tariffsList.appendChild(tariffEl);
}

// Supprimer un contrat
function removeContract(id) {
    const contract = document.querySelector(`[data-contract-id="${id}"].contract-accordion`);
    if (contract && confirm('Supprimer ce contrat et tous ses tarifs ?')) {
        contract.remove();
    }
}

// Ajouter un nouveau contrat
if (addContractBtn) {
    addContractBtn.addEventListener('click', () => {
        const contractElement = createContractElement(contractCounter);
        contractsList.appendChild(contractElement);
        // Ouvrir automatiquement le nouveau contrat
        toggleContract(contractCounter);
        contractCounter++;
    });
}

// Sauvegarder la configuration - CONVERSION VERS L'ANCIEN FORMAT
if (saveConfigBtn) {
    saveConfigBtn.addEventListener('click', () => {
        // Effacer les erreurs précédentes
        document.querySelectorAll('.contract-accordion, .tariff-item').forEach(el => el.classList.remove('error'));
        const existingError = document.querySelector('.error-message');
        if (existingError) existingError.remove();
        
        const contractElements = document.querySelectorAll('.contract-accordion');
        const flattenedContracts = []; // Format backend: liste de périodes avec provider
        let hasError = false;
        
        contractElements.forEach((contractEl, contractIdx) => {
            if (hasError) return;
            
            const provider = contractEl.querySelector('.contract-provider-input').value.trim();
            if (!provider) {
                contractEl.classList.add('error');
                showError(`❌ Contrat ${contractIdx + 1}: Le nom du fournisseur est obligatoire`);
                hasError = true;
                return;
            }
            
            const tariffElements = contractEl.querySelectorAll('.tariff-item');
            
            if (tariffElements.length === 0) {
                contractEl.classList.add('error');
                showError(`❌ Contrat ${contractIdx + 1} (${provider}): Aucune période tarifaire définie`);
                hasError = true;
                return;
            }
            
            tariffElements.forEach((tariffEl, tariffIdx) => {
                const hasHPHC = tariffEl.querySelector('.tariff-hphc').checked;
                
                const subInput = tariffEl.querySelector('.tariff-subscription');
                const subRefInput = tariffEl.querySelector('.tariff-subscription-ref');
                const tariff = {
                    provider: provider,
                    start_date: tariffEl.querySelector('.tariff-start-date').value,
                    end_date: tariffEl.querySelector('.tariff-end-date').value,
                    has_hphc: hasHPHC,
                    price_normal: parseFloat(tariffEl.querySelector('.tariff-price-normal').value) || 0,
                    price_hp: parseFloat(tariffEl.querySelector('.tariff-price-hp').value) || 0,
                    price_hc: parseFloat(tariffEl.querySelector('.tariff-price-hc').value) || 0,
                    subscription_price: subInput ? parseFloat(subInput.value) / 12 : 0,
                    subscription_ref: subRefInput ? parseFloat(subRefInput.value) / 12 : 0,
                    hc_periods: [],
                    element: tariffEl
                };

                // Toujours collecter les périodes HC (utilisées comme référence pour BASE)
                const hcPeriodElements = tariffEl.querySelectorAll('.hc-period-item');
                hcPeriodElements.forEach(periodEl => {
                    tariff.hc_periods.push({
                        start: periodEl.querySelector('.hc-start').value,
                        end: periodEl.querySelector('.hc-end').value
                    });
                });
                
                flattenedContracts.push(tariff);
            });
        });
        
        if (hasError) return;
        
        if (flattenedContracts.length === 0) {
            showError('⚠️ Veuillez ajouter au moins une période tarifaire');
            return;
        }
        
        // Validation des dates
        for (let i = 0; i < flattenedContracts.length; i++) {
            const contract = flattenedContracts[i];
            
            if (!contract.start_date || !contract.end_date) {
                contract.element.classList.add('error');
                showError(`❌ ${contract.provider} - Tarif ${i + 1}: Les dates sont obligatoires`);
                contract.element.scrollIntoView({ behavior: 'smooth', block: 'center' });
                return;
            }
            
            if (contract.start_date >= contract.end_date) {
                contract.element.classList.add('error');
                showError(`❌ ${contract.provider} - Tarif ${i + 1}: La date de début (${contract.start_date}) doit être avant la date de fin (${contract.end_date})`);
                contract.element.scrollIntoView({ behavior: 'smooth', block: 'center' });
                return;
            }
            
            // Vérifier les chevauchements
            for (let j = i + 1; j < flattenedContracts.length; j++) {
                const other = flattenedContracts[j];
                
                if (contract.start_date <= other.end_date && other.start_date <= contract.end_date) {
                    contract.element.classList.add('error');
                    other.element.classList.add('error');
                    showError(
                        `❌ Conflit de dates entre:<br>` +
                        `<strong>${contract.provider}</strong>: ${contract.start_date} → ${contract.end_date}<br>` +
                        `<strong>${other.provider}</strong>: ${other.start_date} → ${other.end_date}<br>` +
                        `<small>Les périodes ne doivent pas se chevaucher.</small>`
                    );
                    contract.element.scrollIntoView({ behavior: 'smooth', block: 'center' });
                    return;
                }
            }
        }
        
        // Nettoyer les références aux éléments DOM
        flattenedContracts.forEach(c => delete c.element);
        
        console.log('Envoi de la configuration avec', flattenedContracts.length, 'contrats');
        
        fetch('/configure', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ contracts: flattenedContracts })
        })
        .then(response => response.json())
        .then(data => {
            console.log('Réponse reçue:', data);
            if (data.success) {
                alert('✅ Configuration enregistrée!');
                console.log('recalculate?', data.recalculate);
                if (data.recalculate) {
                    console.log('Lancement du recalcul...');
                    showRecalculateProgress();
                }
            } else {
                alert('❌ Erreur: ' + data.error);
            }
        })
        .catch(error => {
            console.error('Erreur:', error);
            alert('❌ Erreur: ' + error.message);
        });
    });
}

// Fonction pour afficher la progression du recalcul (async avec polling)
function showRecalculateProgress() {
    console.log('showRecalculateProgress() appelée');
    const progressDiv = document.createElement('div');
    progressDiv.id = 'recalculateProgressModal';
    progressDiv.style.cssText = `
        position: fixed; top: 50%; left: 50%; transform: translate(-50%, -50%);
        background: white; padding: 30px; border-radius: 12px;
        box-shadow: 0 4px 20px rgba(0,0,0,0.3); z-index: 9999; min-width: 400px;
    `;
    progressDiv.innerHTML = `
        <h3 style="margin-top: 0;">⚙️ Recalcul des tarifs</h3>
        <p id="recalcProgressText">Initialisation...</p>
        <div class="progress-bar" style="height: 30px; background: #e0e0e0; border-radius: 15px; overflow: hidden; margin: 15px 0;">
            <div id="recalcProgressBar" style="height: 100%; background: linear-gradient(90deg, #4CAF50, #2196F3); transition: width 0.3s; width: 0%;"></div>
        </div>
        <small style="color: #666;">Cette opération peut prendre quelques minutes...<br>Vous pouvez rafraîchir la page, le recalcul continuera en arrière-plan.</small>
    `;
    document.body.appendChild(progressDiv);
    console.log('Popup de progression créée');
    
    // Lancer le recalcul
    fetch('/api/recalculate_tarifs', { method: 'POST' })
        .then(response => response.json())
        .then(data => {
            console.log('Recalcul lancé:', data);
            // Commencer le polling du statut
            pollRecalculateStatus();
        })
        .catch(error => {
            console.error('Erreur lancement recalcul:', error);
            document.getElementById('recalcProgressText').textContent = '❌ Erreur lors du lancement';
            setTimeout(() => {
                if (document.getElementById('recalculateProgressModal')) {
                    document.body.removeChild(progressDiv);
                }
            }, 2000);
        });
}

// Polling du statut de recalcul
function pollRecalculateStatus() {
    const progressDiv = document.getElementById('recalculateProgressModal');
    
    fetch('/api/recalculate_tarifs/status')
        .then(response => response.json())
        .then(data => {
            console.log('Statut recalcul:', data);
            
            const progressText = document.getElementById('recalcProgressText');
            const progressBar = document.getElementById('recalcProgressBar');
            
            if (!progressText || !progressBar) return; // Modal fermée
            
            if (data.status === 'done') {
                progressText.textContent = '✅ Terminé !';
                progressBar.style.width = '100%';
                setTimeout(() => {
                    if (progressDiv && progressDiv.parentNode) {
                        document.body.removeChild(progressDiv);
                    }
                }, 1500);
            } else if (data.status === 'error') {
                progressText.textContent = '❌ ' + data.message;
                progressBar.style.background = '#f44336';
                setTimeout(() => {
                    if (progressDiv && progressDiv.parentNode) {
                        document.body.removeChild(progressDiv);
                    }
                }, 3000);
            } else if (data.status === 'processing') {
                const percent = data.total > 0 ? Math.round((data.progress / data.total) * 100) : 0;
                progressText.textContent = `Traitement: ${data.progress} / ${data.total} mesures (${percent}%)`;
                progressBar.style.width = percent + '%';
                // Continuer le polling
                setTimeout(pollRecalculateStatus, 500);
            } else {
                // idle ou autre - continuer le polling
                setTimeout(pollRecalculateStatus, 500);
            }
        })
        .catch(error => {
            console.error('Erreur polling statut:', error);
            // Réessayer
            setTimeout(pollRecalculateStatus, 1000);
        });
}

// Analyse des données
if (analyzeBtn) {
    analyzeBtn.addEventListener('click', () => {
        if (!uploadedFilename) {
            alert('Veuillez d\'abord uploader un fichier CSV');
            return;
        }
        
        const contractElements = document.querySelectorAll('.contract-accordion');
        if (contractElements.length === 0) {
            alert('⚠️ Veuillez configurer et enregistrer au moins un contrat avant d\'analyser');
            return;
        }
        
        analyzeBtn.disabled = true;
        analyzeBtn.innerHTML = '<div class="spinner" style="width: 20px; height: 20px; display: inline-block; margin-right: 10px;"></div>Analyse en cours...';
        
        fetch('/analyze', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ filename: uploadedFilename })
        })
        .then(response => response.json())
        .then(data => {
            if (data.success) {
                sessionStorage.setItem('charts', JSON.stringify(data.charts));
                sessionStorage.setItem('stats', JSON.stringify(data.stats));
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
}

// Charger les contrats au démarrage
window.addEventListener('DOMContentLoaded', async () => {
    try {
        const response = await fetch('/api/contracts');
        const data = await response.json();
        
        if (data.success && data.contracts && data.contracts.length > 0) {
            // Afficher les contrats enregistrés dans une section spoiler
            displaySavedContracts(data.contracts);
            
            // Regrouper les contrats par fournisseur pour la zone éditable
            const groupedByProvider = {};
            data.contracts.forEach(contract => {
                if (!groupedByProvider[contract.provider]) {
                    groupedByProvider[contract.provider] = [];
                }
                // Convertir subscription_price (mensuel) en annuel pour affichage
                const tariff = {
                    ...contract,
                    subscription_annual: contract.subscription_price * 12
                };
                groupedByProvider[contract.provider].push(tariff);
            });
            
            // Créer un contrat par fournisseur dans la zone éditable
            Object.entries(groupedByProvider).forEach(([provider, tariffs]) => {
                const contractData = {
                    provider: provider,
                    tariffs: tariffs
                };
                const contractElement = createContractElement(contractCounter, contractData);
                contractsList.appendChild(contractElement);
                contractCounter++;
            });
        } else {
            // Aucun contrat, ajouter un contrat vide par défaut
            addContractBtn.click();
        }
    } catch (error) {
        console.error('Erreur chargement contrats:', error);
        addContractBtn.click();
    }
    
    checkLinkyStatus();
});

// Afficher les contrats enregistrés dans une section spoiler
function displaySavedContracts(contracts) {
    const existingSection = document.getElementById('existingContractsSection');
    const existingList = document.getElementById('existingContractsList');
    const existingCount = document.getElementById('existingContractsCount');
    
    if (!existingSection || !existingList) return;
    
    existingSection.classList.remove('hidden');
    
    // Regrouper par fournisseur
    const groupedByProvider = {};
    contracts.forEach(contract => {
        if (!groupedByProvider[contract.provider]) {
            groupedByProvider[contract.provider] = [];
        }
        groupedByProvider[contract.provider].push(contract);
    });
    
    existingCount.textContent = `(${Object.keys(groupedByProvider).length} contrat(s), ${contracts.length} tarif(s))`;
    
    // Construire l'affichage en accordion
    let html = '';
    let accordionId = 0;
    
    Object.entries(groupedByProvider).forEach(([provider, tariffs]) => {
        html += `
            <div class="saved-contract-accordion" style="margin-bottom: 15px; background: white; border-radius: 8px; overflow: hidden; box-shadow: 0 2px 5px rgba(0,0,0,0.1);">
                <div class="saved-contract-header" onclick="toggleSavedContract(${accordionId})" style="background: linear-gradient(135deg, #3498db 0%, #2980b9 100%); color: white; padding: 15px; cursor: pointer; display: flex; align-items: center; gap: 10px;">
                    <span class="saved-collapse-arrow" id="savedArrow${accordionId}" style="transition: transform 0.3s;">▶</span>
                    <strong style="flex: 1;">${provider}</strong>
                    <small style="opacity: 0.9;">${tariffs.length} période(s) tarifaire(s)</small>
                </div>
                <div class="saved-contract-content" id="savedContent${accordionId}" style="display: none; padding: 15px; background: #f8f9fa;">
        `;
        
        // Trier les tarifs par date
        tariffs.sort((a, b) => new Date(a.start_date) - new Date(b.start_date));
        
        tariffs.forEach((tariff, idx) => {
            const hcInfo = tariff.has_hphc ? 
                `<strong>HP/HC:</strong> ${tariff.price_hp}€/kWh (HP) • ${tariff.price_hc}€/kWh (HC)` :
                `<strong>Prix:</strong> ${tariff.price_normal}€/kWh`;
            
            const hcPeriods = tariff.has_hphc && tariff.hc_periods && tariff.hc_periods.length > 0 ?
                `<br><small>Périodes HC: ${tariff.hc_periods.map(p => `${p.start}-${p.end}`).join(', ')}</small>` : '';
            
            html += `
                <div style="background: white; padding: 12px; margin-bottom: 10px; border-left: 4px solid #3498db; border-radius: 4px;">
                    <div style="font-weight: 600; color: #2c3e50; margin-bottom: 8px;">
                        📅 Tarif - ${tariff.start_date} / ${tariff.end_date}
                    </div>
                    <div style="font-size: 14px; color: #555;">
                        ${hcInfo}<br>
                        <strong>Abonnement:</strong> ${(tariff.subscription_price * 12).toFixed(2)}€/an (${tariff.subscription_price.toFixed(2)}€/mois)
                        ${hcPeriods}
                    </div>
                </div>
            `;
        });
        
        html += `
                </div>
            </div>
        `;
        accordionId++;
    });
    
    existingList.innerHTML = html;
    
    // Gestionnaire pour le collapse/expand principal
    const header = document.getElementById('existingContractsHeader');
    const content = document.getElementById('existingContractsContent');
    const arrow = header?.querySelector('.collapse-arrow');
    
    if (header && content && arrow) {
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
    }
}

// Toggle accordion des contrats enregistrés
function toggleSavedContract(id) {
    const content = document.getElementById(`savedContent${id}`);
    const arrow = document.getElementById(`savedArrow${id}`);
    
    if (content.style.display === 'none') {
        content.style.display = 'block';
        arrow.style.transform = 'rotate(90deg)';
    } else {
        content.style.display = 'none';
        arrow.style.transform = 'rotate(0deg)';
    }
}

// ============== GESTION LINKY API ==============
const linkyStatusText = document.getElementById('linkyStatusText');
const linkyFetchSection = document.getElementById('linkyFetchSection');
const linkyProgress = document.getElementById('linkyProgress');
const linkyProgressBar = document.getElementById('linkyProgressBar');
const linkyProgressText = document.getElementById('linkyProgressText');

async function checkLinkyStatus() {
    try {
        const response = await fetch('/api/linky/status');
        const data = await response.json();
        
        if (data.configured) {
            linkyStatusText.textContent = `✅ Configuré (PRM: ${data.prm})`;
            linkyStatusText.style.color = '#2ecc71';
            linkyFetchSection.style.display = 'block';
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
            body: JSON.stringify({ prm: prm, token: token })
        });
        
        const data = await response.json();
        if (!data.success) throw new Error(data.error);
        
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

document.getElementById('clearLinkyTokens')?.addEventListener('click', async () => {
    if (!confirm('Voulez-vous vraiment supprimer le token ?')) return;
    
    try {
        await fetch('/api/linky/clear-tokens', {method: 'POST'});
        alert('✅ Token supprimé');
        checkLinkyStatus();
    } catch (error) {
        console.error('Erreur suppression token:', error);
    }
});

document.getElementById('fetchLinkyBtn')?.addEventListener('click', async () => {
    if (!confirm('Cette opération peut prendre plusieurs minutes. Continuer ?')) return;
    
    const btn = document.getElementById('fetchLinkyBtn');
    btn.disabled = true;
    btn.textContent = '⏳ Récupération...';
    
    linkyProgress.classList.remove('hidden');
    linkyProgressBar.style.width = '0%';
    linkyProgressText.textContent = 'Lancement de la récupération...';
    
    try {
        const response = await fetch('/api/linky/fetch-now', {method: 'POST', headers: {'Content-Type': 'application/json'}});
        const data = await response.json();
        if (!data.success) throw new Error(data.error);
        
        const progressInterval = setInterval(async () => {
            try {
                const progResponse = await fetch('/api/linky/progress');
                const prog = await progResponse.json();
                
                if (prog.total_weeks > 0) {
                    const percent = Math.round((prog.current_week / prog.total_weeks) * 100);
                    linkyProgressBar.style.width = `${percent}%`;
                    linkyProgressText.innerHTML = `
                        <strong>${prog.message}</strong><br>
                        <small>📊 ${prog.total_inserted} insérées | ⏭️ ${prog.total_skipped} déjà présentes</small>
                    `;
                }
                
                if (!prog.running && prog.status !== 'idle') {
                    clearInterval(progressInterval);
                    
                    if (prog.status === 'completed') {
                        linkyProgressBar.style.width = '100%';
                        linkyProgressText.innerHTML = `✅ <strong>Terminé!</strong><br><small>${prog.total_inserted} mesures insérées</small>`;
                        btn.disabled = false;
                        btn.textContent = '📥 Récupérer les données';
                        setTimeout(() => window.location.reload(), 3000);
                    } else if (prog.status === 'error') {
                        linkyProgressBar.style.width = '100%';
                        linkyProgressBar.style.background = '#e74c3c';
                        const errorMsg = prog.error || prog.message || 'Erreur inconnue';
                        linkyProgressText.innerHTML = `
                            <strong style="color: #e74c3c;">❌ Erreur critique</strong><br>
                            <small>${errorMsg}</small><br>
                            <small style="color: #666; margin-top: 5px; display: block;">
                                💡 Si l'IP est bloquée, utilisez l'import CSV manuel ou déployez sur un serveur avec IP résidentielle.
                            </small>
                        `;
                        btn.disabled = false;
                        btn.textContent = '📥 Récupérer les données';
                    }
                }
            } catch (e) {
                console.error('Erreur polling:', e);
            }
        }, 2000);
    } catch (error) {
        console.error('Erreur fetch Linky:', error);
        linkyProgressBar.style.width = '100%';
        linkyProgressBar.style.background = 'var(--danger-color)';
        linkyProgressText.textContent = `❌ Erreur: ${error.message}`;
        alert(`❌ Erreur: ${error.message}`);
        btn.disabled = false;
        btn.textContent = '📥 Récupérer les données';
    }
});
