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
