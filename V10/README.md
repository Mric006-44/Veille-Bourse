# V10.0 pilote — migration parallèle

Copier le dossier V10 et le fichier .github/workflows/veille_v10.yml à la racine du dépôt, sans remplacer collecte.yml ni les fichiers existants. Utiliser une branche de test si souhaité. Le workflow manuel doit être présent sur la branche par défaut pour apparaître dans Actions; sélectionner ensuite la branche de test contenant V10. Autoriser les écritures GitHub Actions si nécessaire. Ne pas modifier les veilles ChatGPT avant recette.

Premier run: Actions > Veille Bourse V10 pilote > Run workflow; laisser les trois options décochées. Le cache et les comptes de départ proviennent de l'archive V9.2 du 2 décembre. Les rapports livrés sont des relectures hors ligne, pas des signaux nouveaux. Vérifier V10/data/status.json, rapport_tactique.json, rapport_patrimonial.json et signals/. Deuxième run après clôture, puis un run avec refresh_financials et annual_accounts, puis backtests. En cas d'échec aucun commit du workflow; consulter les logs. Ne pas lancer simultanément les deux workflows sur la même branche (risque de conflit git push, sans écrasement forcé).

Local: depuis V10, pip install -r requirements.txt; python -m unittest discover -s tests; python pipeline.py --offline (relecture de la séance du 1 décembre sur cache fourni; ne pas utiliser après mise à jour du cache). En ligne: python pipeline.py [--refresh] [--annual].

## Architecture et limites
Modules renommés par fonction; cache et calendrier intégrés, injection de la source au lieu de monkey patch, historique unique, orchestration dans un seul processus. Les étapes de scoring, plans et backtests historiques restent distinctes pour préserver les méthodes. Les configurations et schémas intermédiaires historiques sont conservés pour cette recette; consolidation complète reportée. Univers statique hérité (120 actions, 2 ETF), pas une composition CAC All-Tradable certifiée. Les comptes sont actualisés sur demande; pas de recalcul nouveau des multiples. Les fichiers hérités de backtest ne sont pas des résultats V10 certifiés.

Archivage: V10/data/signals/AAAA-MM/<SHA256>.json. Le contenu (classements global et stratégies, plans, blocages, séance et version) détermine l'identifiant; un contenu identique ne réécrit pas le premier horodatage. Un changement de plan crée un nouvel enregistrement. Aucun signal prospectif créé par --offline. Les catégories CHATGPT_CONFIRMED et REAL_EXECUTION sont réservées à un enregistrement explicite avec justificatif via la fonction signals.archive; aucun lien automatique avec ChatGPT ou courtier. Ne jamais déposer de transactions personnelles dans un dépôt public. Aucun achat automatique. Les plans incomplets restent incomplets. La simulation prospective est hors périmètre.

## Tests et recette
Voir TESTS.md. Dépendances locales différentes de GitHub, réseau Yahoo non testé. La V9.2 reste la référence opérationnelle.
