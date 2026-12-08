# Veille Bourse — nettoyage structurel candidat V10.1

Code dans `src/`, configurations dans `config/`, historiques et données dans `data/`, tests dans `tests/`.

Interface publique : `data/reports/status.json`, `market.json`, `tactical.json`, `patrimonial.json`, `backtest.json`. Les fichiers intermédiaires restent nécessaires aux moteurs existants.

Installation : Python 3.11, `pip install -r requirements.txt`. Sous PowerShell : `$env:PYTHONPATH="src"`; puis `python -m unittest discover -s tests`, `python src/pipeline.py`, `python src/export_reports.py`. Backtests : `python src/run_backtests.py --mode all`.

La version interne du pipeline reste 10.0.0 jusqu’à validation de non-régression. Ne pas publier de positions personnelles dans un dépôt public.

## Documentation V10 de référence (historique, anciens chemins)

# V10.0 pilote — migration parallèle

Copier le dossier V10 et le fichier .github/workflows/veille_v10.yml à la racine du dépôt, sans remplacer collecte.yml ni les fichiers existants. Utiliser une branche de test si souhaité. Le workflow manuel doit être présent sur la branche par défaut pour apparaître dans Actions; sélectionner ensuite la branche de test contenant V10. Autoriser les écritures GitHub Actions si nécessaire. Ne pas modifier les veilles ChatGPT avant recette.

Premier run: Actions > Veille Bourse V10 pilote > Run workflow; laisser les trois options décochées. Le cache et les comptes de départ proviennent de l'archive V9.2 du 2 décembre. Les rapports livrés sont des relectures hors ligne, pas des signaux nouveaux. Vérifier V10/data/status.json, rapport_tactique.json, rapport_patrimonial.json et signals/. Deuxième run après clôture, puis un run avec refresh_financials et annual_accounts, puis backtests. En cas d'échec aucun commit du workflow; consulter les logs. Ne pas lancer simultanément les deux workflows sur la même branche (risque de conflit git push, sans écrasement forcé).

Local: depuis V10, pip install -r requirements.txt; python -m unittest discover -s tests; python pipeline.py --offline (relecture de la séance du 1 décembre sur cache fourni; ne pas utiliser après mise à jour du cache). En ligne: python pipeline.py [--refresh] [--annual].

## Architecture et limites
Modules renommés par fonction; cache et calendrier intégrés, injection de la source au lieu de monkey patch, historique unique, orchestration dans un seul processus. Les étapes de scoring, plans et backtests historiques restent distinctes pour préserver les méthodes. Les configurations et schémas intermédiaires historiques sont conservés pour cette recette; consolidation complète reportée. Univers statique hérité (120 actions, 2 ETF), pas une composition CAC All-Tradable certifiée. Les comptes sont actualisés sur demande; pas de recalcul nouveau des multiples. Les fichiers hérités de backtest ne sont pas des résultats V10 certifiés.

Archivage: V10/data/signals/AAAA-MM/<SHA256>.json. Le contenu (classements global et stratégies, plans, blocages, séance et version) détermine l'identifiant; un contenu identique ne réécrit pas le premier horodatage. Un changement de plan crée un nouvel enregistrement. Aucun signal prospectif créé par --offline. Les catégories CHATGPT_CONFIRMED et REAL_EXECUTION sont réservées à un enregistrement explicite avec justificatif via la fonction signals.archive; aucun lien automatique avec ChatGPT ou courtier. Ne jamais déposer de transactions personnelles dans un dépôt public. Aucun achat automatique. Les plans incomplets restent incomplets. La simulation prospective est hors périmètre.

## Tests et recette
Voir TESTS.md. Dépendances locales différentes de GitHub, réseau Yahoo non testé. La V9.2 reste la référence opérationnelle.


## Tests historiques (avant nettoyage)

# Rapport de tests locaux
Source: Veille-Bourse-9.2(1).zip, commit 85ef30e8f6ba3d11dc722b604701a79127ca4562.
- 31 tests unittest réussis (29 tests hérités dont adaptation des scénarios cache à la politique séance clôturée, 2 tests d'archivage).
- Compilation Python réussie.
- Pipeline hors ligne complet sur cache du 1 décembre: 120/120 actions, 122 réutilisations, GPEA absent, statut DEGRADED.
- Comparaison exacte des dictionnaires d'indicateurs des 120 actions, du top 5 V8.6 et des cinq dossiers de risque V8.8 avec les fichiers de référence: égalité.
- Top 5: LI 85.9, BVI 80.57, PUB 80.24, GTT 79.27, HO 78.58. Aucun achat.
- Backtest historique de base exécuté: 109 titres, 13 erreurs; autres moteurs conservés mais non validés en exécution complète. Pas de validation de non-régression des backtests.
- Pas de test réseau Yahoo, collecte financière réelle, ni exécution GitHub. Pas de certification de performance temporelle.
- Limites: tests V83 historiques hors suite non migrés; univers CAC All-Tradable complet non vérifié; consolidation des configurations et moteurs de backtest inachevée. Version pilote, non stable.

## V12.0 pilote
Voir [V12_INSTALLATION.md](V12_INSTALLATION.md).
