# Noethys SL 0.1.0 RC11.3 — candidat Windows wx

Statut : candidat technique à qualifier, non autorisé automatiquement en production. Base wx `f380347a44600c4210f4877cf1a2a957911246a9`. Ce candidat conserve l'ensemble des corrections présentes dans RC11.2 ; pas de retour à une version ancienne, pas de fusion globale.

## Périmètre validé par la direction

- Connecthys 003 : nom complet de l'enfant, activité et groupe issus de l'inscription, liste complète des réservations, contexte par ligne en cas de demandes multiples ; situation explicitement non confirmée si l'inscription manque.
- Connecthys 004 : situation familiale intégrée à Demande > Informations sans titre redondant ni cadre bleu. Soldes, annulations, détail des factures impayées, état de l'adhésion, montants de la période et ventilation conservés. Le pouvoir manuel de validation/correction hors capacité informatique, avec protections indépendantes, reste inchangé.
- BUG-009 : au plus l'année civile de la dernière date facturable. Aucune régularisation automatique des années précédentes. Les adhésions commencées avant le 1er janvier mais encore valides et les chevauchements futurs restent contrôlés. Les anciennes cotisations jamais facturées sont exclues des nouvelles factures et des reports ; les dettes déjà facturées, les autres prestations, les écritures et le solde global ne sont pas supprimés ni modifiés. Les lignes historiques déjà facturées restent intactes.
- BUG-005 et BUG-007 : conservation du correctif PDF repas et de la connexion de lecture MySQL unique de RC11.2.
- BUG-008 : renforcement de la recette de fermeture normale après PDF et Connecthys ; cause initiale non établie, aucun correctif applicatif revendiqué.

## Preuves avant fabrication

- RC11.2 : run 46673714727 PASS ; Hotfix run 46674492871 PASS.
- Connecthys, PDF et fermeture normale : run 46681427948 PASS (source `ede2dd27098615664402fcbbdfac267997624ebf`). Cinq tests graphiques wx, traitement du véritable Setup installé, zéro processus résiduel. Les libellés des sites PMSL restent à vérifier sur copie isolée.
- Contrôle annuel : MySQL fictif wx 46686012904, main 46686231739 et qt 46686246995 PASS.
- Extension BUG-009 et tests de description Connecthys : CI wx 46687275156 PASS, 2 538 tests dont 58 ignorés ; huit tests BUG-009 PASS, cinq tests de description PASS. CI main 46687133582 PASS. Qt : qualification finale de l'extension non confirmée ; pas de publication Qt.
- Les preuves ci-dessus portent sur des SHA antérieurs au candidat. Le workflow RC11.3 reprend les barrières RC11.2, ajoute les tests graphiques Connecthys et l'inventaire des modules concernés, exige les recettes PDF/Connecthys du Setup installé avec fermeture normale, ainsi que les tests MySQL locaux, restauration, transactions, deux démarrages portables et provenance. Les résultats du nouveau SHA restent à obtenir. Pas de validation exhaustive revendiquée.

## Hors périmètre

001 listes de diffusion et archives ; 002 éditeur e-mails ; 006 décompte sans porc ; adaptation de la matrice Océane des vacances. Aucun changement de schéma, réseau ou données de production. Version interne 1.3.4.4 inchangée.

## Artefacts et retour arrière

Setup et ZIP portable distincts, BUILD-INFO, SHA256SUMS et QUALIFICATION-RC11.3.json uniquement après succès des barrières. Diagnostics fictifs séparés ; rétention GitHub Actions de 30 jours. Conserver les binaires et preuves dans un emplacement persistant autorisé avant expiration. Conserver la RC11.2 pour retour arrière. Tester sur copie isolée et disposer d'une sauvegarde restaurable ; ne pas mélanger clients anciens et nouveaux pour les opérations financières ou Connecthys. Pas de tag, publication officielle, autorisation automatique de production ni restauration automatique des écritures financières.
