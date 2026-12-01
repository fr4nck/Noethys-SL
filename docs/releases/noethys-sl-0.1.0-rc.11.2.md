# Noethys SL 0.1.0 RC11.2 — candidat correctif Windows wx

Statut : candidat à qualifier, non autorisé automatiquement en production. Base : wx 68127085057a4f197801fe3b474c95e478e3af1b, descendant de la construction RC11.1 réussie du 16/11/2026 (1f95d8a7ce841c92f552dfbee73c145a083c782e, run 43951042067). L'identité exacte de l'exécutable du poste reste à confirmer dans BUILD-INFO.txt.

## Deux corrections uniquement

- BUG-007 : préparation collective des cotisations, connexion de lecture dédiée et cache de résolution limité à une tentative. Une reprise complète au plus pour une rupture reconnue. Historique intégral, payeurs, titulaires, dates, contrôles et transactions inchangés.
- BUG-005 : retour au PDF historique de commande de repas, sans le tableau récapitulatif supplémentaire. Contrôles et données de fusion conservés. Le parcours Océane Excel existant sur wx est conservé sans modification ; l'adaptation aux matrices de vacances et le chantier sans porc restent hors de cette RC.

## Qualification

Le test MySQL du correctif sur la branche de travail (run 46669944217, SHA 5ac7b3c2f23a2b83a1dbbf94fa8441d3ee6dbf04) a réussi 8 tests, avec 322 -> 1 connexions physiques pour 157 participations et une seule connexion pour 4 867 participations. Ces preuves doivent être reproduites sur le SHA de la RC11.2. La recette exhaustive antérieure de RC11.1 a échoué avec un code de sortie Windows -1073741819 ; ce candidat ne constitue pas une qualification exhaustive de toutes les fonctions.

Le workflow candidat reprend toutes les barrières de construction RC11.1, y compris les bases fictives, MySQL réel local, tests de repas et facturation, démarrages, PDF installé, Connecthys installé, contrôle SHA256 et provenance. Pas de publication automatique. Aucun test ni écriture sur la base de production.

## Mise à jour / retour arrière

Version interne 1.3.4.4 inchangée ; aucune migration SQL. Conserver l'installateur, le portable et BUILD-INFO de la version précédente, vérifier une sauvegarde restaurable et tester le candidat sur une copie isolée. Ne pas mélanger clients anciens et nouveaux pour les opérations financières ou Connecthys. En cas d'échec, fermer les postes et réinstaller les binaires précédents ; ne pas annuler des écritures financières par une restauration automatique.

Voir aussi docs/diagnostics/FACTURATION_TCP_BUG007.md.
