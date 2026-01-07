// Exemple de configuration JSON pour vos 4 contrats
// Copiez-collez ce format pour créer vos contrats dans l'interface

const exampleContracts = [
    // Contrat 1 : Tarif Bleu Base (EDF)
    {
        "provider": "EDF Tarif Bleu",
        "start_date": "2021-05-01",
        "end_date": "2023-06-15",
        "has_hphc": false,
        "price_normal": 0.2062,
        "price_hp": 0.2228,
        "price_hc": 0.1615,
        "subscription_price": 12.44,
        "hc_periods": []
    },
    
    // Contrat 2 : EDF HP/HC
    {
        "provider": "EDF HP/HC",
        "start_date": "2023-06-16",
        "end_date": "2023-12-15",
        "has_hphc": true,
        "price_normal": 0.2062,
        "price_hp": 0.2228,
        "price_hc": 0.1615,
        "subscription_price": 12.44,
        "hc_periods": [
            {
                "start": "22:00",
                "end": "06:00"
            }
        ]
    },
    
    // Contrat 3 : GazDeeChiste
    {
        "provider": "GazDeeChiste",
        "start_date": "2023-12-16",
        "end_date": "2024-06-01",
        "has_hphc": true,
        "price_normal": 0.2062,  // À ajuster
        "price_hp": 0.2400,      // À ajuster selon votre contrat
        "price_hc": 0.1700,      // À ajuster selon votre contrat
        "subscription_price": 13.50,  // À ajuster
        "hc_periods": [
            {
                "start": "14:30",
                "end": "16:30"
            },
            {
                "start": "22:00",
                "end": "04:00"
            }
        ]
    },
    
    // Contrat 4 : Tempura (actuel)
    {
        "provider": "Tempura",
        "start_date": "2024-06-02",
        "end_date": "2026-12-31",
        "has_hphc": true,
        "price_normal": 0.2062,  // À ajuster
        "price_hp": 0.2500,      // À ajuster selon votre contrat
        "price_hc": 0.1800,      // À ajuster selon votre contrat
        "subscription_price": 14.00,  // À ajuster
        "hc_periods": [
            {
                "start": "14:32",
                "end": "16:35"
            },
            {
                "start": "23:35",
                "end": "05:30"
            }
        ]
    }
];

// Instructions :
// 1. Dans l'interface, cliquez 4 fois sur "Ajouter une période de contrat"
// 2. Remplissez chaque contrat avec les valeurs ci-dessus
// 3. N'oubliez pas d'ajuster les prix selon vos factures réelles !
// 4. Pour les périodes HC multiples, cliquez sur "Ajouter une période HC"
