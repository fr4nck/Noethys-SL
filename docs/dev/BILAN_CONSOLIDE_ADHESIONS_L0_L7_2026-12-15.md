# Bilan consolidé — chantier adhésions et facturation, lots L0 à L7 (15/12/2026)

**Statut : L0 à L7 et ce bilan validés fonctionnellement (15/12/2026) ; commités localement (voir [BILAN_FINAL_RC_2026-12-15.md](BILAN_FINAL_RC_2026-12-15.md)). Rien n'est poussé, aucune donnée de production n'a été modifiée.**

- Audit d'origine : [AUDIT_ADHESIONS_FACTURATION_2026-12-14.md](../diagnostics/AUDIT_ADHESIONS_FACTURATION_2026-12-14.md).
- Plan : [PLAN_CORRECTION_ADHESIONS_2026-12-14.md](PLAN_CORRECTION_ADHESIONS_2026-12-14.md) (arbitrages D1 à D5 du 14/12/2026).
- Bilans par lot : [L0-L1](BILAN_L0_L1_ADHESIONS_2026-12-14.md), [L2](BILAN_L2_ADHESIONS_2026-12-14.md), [L3](BILAN_L3_ADHESIONS_2026-12-14.md), [L5](BILAN_L5_ADHESIONS_2026-12-14.md), [L4](BILAN_L4_ADHESIONS_2026-12-14.md), [L6](BILAN_L6_ADHESIONS_2026-12-14.md), [L7](BILAN_L7_ADHESIONS_2026-12-14.md).
- Arbre de travail : `F:\Dev\Noethys-SL-L0L1-2026-12-14`, *detached HEAD* sur `wx` @ `4eaaf4c8` (RC11.5). Aucune branche créée (AGENTS.md).

## 1. Le problème de départ et ce qui le règle

| Constat de l'audit | Cause | Lot | État |
|---|---|---|---|
| Le comptable factures des enfants sans adhésion valable, sans alerte durable | l'anomalie disparaissait après la 1re facturation (borne annuelle, `break`) ; boîte anonyme « N situation(s) » | L2, L5 | Contrôle persistant jusqu'à régularisation, nominatif, une ligne par personne, tracé (cat. 42) |
| Contrôle contournable sans trace | case « Cotisations » décochée = aucun contrôle | L2 | Contrôle toujours actif ; sans la case, signalement sans création |
| Le directeur voit « adhésion en cours » alors qu'elle expire avant les dates demandées | Connecthys contrôlait à la date du jour, avec ses propres règles | L4 | Contrôle aux dates demandées, règles communes ; libellés distincts « aucun contrôle nécessaire » / « adhésion non requise » |
| Trois moteurs aux règles divergentes | natif, facturation, Connecthys indépendants | L1, L4, L6 | Un moteur commun (`UTILS_Adhesions_couverture`) ; 108 = 108 = 108 en janvier 2027 |
| Adhésion d'un enfant couvrant toute la fratrie ; « expire bientôt » compté manquant | liste native | L6 | Contrôle par individu ; expiration proche jamais manquante |
| Adhésions familiales, de structure, d'autres types ignorées → double adhésion proposée | facturation | L1–L3 | Tout type exigé par l'activité reconnu ; aucune proposition si déjà couvert |
| Création en durée glissante de 12 mois au lieu de la saison | moteur historique | L3, L5 | Création sur l'unité à dates fixes (saison, année civile) ou durée, selon le paramétrage |
| Cotisations non facturées perdues au changement d'année (BUG-009) | filtre année civile | L5 | Exercice par unité ; anciennes cotisations listées sans borne, intégrables sur choix explicite tracé (cat. 43) |
| Adhésions liées à une prestation supprimée | intégrité | L1, L2, L6, L7 | Identifiées à part partout ; jamais réparées automatiquement |
| Aucun repère dans la liste de facturation | ergonomie | L7 | Colonne « Adhésion à régulariser », une alerte par personne, accès au dossier |

## 2. Ce que chaque lot a livré

- **L0 — recette de référence** : 16 tests de persistance (11 en échec attendu au départ, rattachés chacun à un lot). **Aujourd'hui : 16/16, 0 échec attendu.**
- **L1 — règles communes, lecture seule** : chaque participation contrôlée à sa date ; statuts `couverte / expiree / a_venir / absente / indeterminee / non_soumise` ; état financier séparé de la couverture ; 7 SELECT constants.
- **L2 — contrôle persistant et nominatif en facturation** : contrôle toujours actif, sur toutes les activités soumises des personnes facturées ; boîte existante devenue nominative ; trace historique cat. 42 ; date de départ du contrôle dans la fenêtre du type d'adhésion (Pêle-Mêle : 01/09/2025, jamais glissante).
- **L3 — création sur les unités à dates fixes** : une proposition par titulaire et par période d'unité ; catégories courante / antérieure / anticipée (seules les courantes cochées) ; chevauchement de transition admis ; revérifications sous verrou.
- **L5 — révision de BUG-009** : exercice par unité, moteur unique périodes + durée, fin du `break` ; anciennes cotisations non facturées listées et intégrables sur choix explicite ; protections historiques conservées sous forme révisée.
- **L4 — Connecthys** : couverture aux dates des réservations demandées (ajouts seulement), règles communes, état financier affiché ; lecture seule ; libellés corrigés à la validation.
- **L6 — listes natives** : « Cotisations manquantes », fiches famille et individu, impression des consommations, champ de fusion et Connecthys sur le moteur commun ; intégrité à part ; panne non bloquante mais signalée.
- **L7 — liste de facturation et informations familles** : indicateur par compte, catégories distinctes (manquante, expirée, à vérifier, intégrité, non facturée, non réglée, période facturée à l'avance), sans requête supplémentaire ; inscriptions actives sans fréquentation distinguées ; ce qui est vu par les familles limité aux adhésions actuellement dues pour des inscrits qui fréquentent.

## 3. Garanties maintenues sur l'ensemble des lots

- **Le logiciel assiste, l'opérateur décide** (principe du 16/11/2026) : aucune facturation n'est bloquée ; « Oui » poursuit toujours ; la décision est tracée.
- **Aucune régularisation automatique** : aucune adhésion, prestation ou inscription n'est créée, modifiée ou clôturée sans choix explicite ; propositions antérieures et anticipées décochées par défaut.
- **Factures émises intouchées** ; rééditions inchangées.
- **Aucun nouveau menu, aucun nouveau paramètre caché** : seul ajout visible, la date de départ du contrôle dans la fenêtre existante du type d'adhésion (L2, choix D1 option B validé) ; deux entrées dans le menu contextuel existant de la liste de facturation (L7).
- **Aucune migration SQL** : table `parametres` existante, catégories d'historique 42 et 43.
- **Performances (BUG-007)** : une connexion par contrôle, nombre de SELECT indépendant du volume (contrôle de lot : 16 SELECT sur la copie réelle, quel que soit le lot ; liste native globale : 12 SELECT, 0,17 s) ; l'indicateur L7 n'en ajoute aucun.
- **Confidentialité** : rapports du dépôt en agrégats ; détails nominatifs uniquement dans `F:\Dev\Noethys-SL-Audit-PRIVE-2026-12-14\` (hors Git) ; copie réelle ouverte en lecture seule, empreinte vérifiée.

## 4. Qualification cumulée

| Contrôle | Résultat après L7 |
|---|---|
| Tests du chantier (`test_noethys_sl_adhesions*`) | 295 tests OK (18 ignorés : variantes MySQL) |
| Facturation (`test_noethys_sl_facturation*`) | 24 OK (9 ignorés : MySQL) |
| MySQL 5.7.44 et MariaDB 11.8.6 (7 modules, serveurs jetables locaux) | **56/56** sur chacun (26 après L1 → 56 après L7) |
| Persistance L0 | 16/16, 0 échec attendu |
| Suite complète SQLite | 3 465 tests, aucune régression imputable (addendum) |
| Rejeux sur la copie réelle (L1 à L7) | lecture seule ; sorties `recette_L*_sortie.txt` (dossier privé) |

## 5. Chiffres clés sur la copie réelle de Pêle-Mêle

- **Lot ALSH novembre (157)** : avant, « 24 situation(s) » anonymes ; après, 11 personnes nommées (13 avec le suivi financier L7).
- **Janvier 2027** : 101 propositions de **saison 2026-2027 à 7,50 €** au lieu de 101 adhésions glissantes ; 0 doublon ; 103 personnes, écart avec les 108 renouvellements entièrement expliqué (L3, L5).
- **Connecthys** : 39 demandes réelles passent de « en cours » à « adhésion manquante » (faux négatifs corrigés) ; 98 enfants à adhésion civile 2026 avec réservations de janvier désormais signalés (L4).
- **Liste native** : 422 familles signalées en interne au lieu de 374 (48 enfants auparavant masqués par un frère couvert) ; 6 anomalies d'intégrité identifiées.
- **Inscriptions non clôturées** : 637 lignes, 403 familles, dont 574 des 575 « expirées » de L6 ; aucune fréquentation depuis le 01/09/2026 ; nominatif hors dépôt (L7).
- **Vu par les familles** : 23 familles, 24 libellés factuels ; 0 libellé d'intégrité, de « à vérifier » ou de décompte de participations (L7).

## 6. Décisions et actions humaines restant à mener

1. ~~Valider L7~~ (validé le 15/12/2026, commit local) ; publication soumise au bilan final de la RC.
2. **Saisir la date de départ du contrôle** (01/09/2025) dans le type d'adhésion par défaut, en production, après déploiement.
3. **Avant la facturation de janvier 2027** : déployer une version contenant L3/L5 ; sinon RC11.5 proposera 101 adhésions glissantes cochées.
4. **Six anomalies d'intégrité** : décider au cas par cas (ressaisir la prestation ou corriger l'adhésion).
5. **Inscriptions non clôturées** (637 lignes) : campagne de clôture manuelle, à partir du fichier privé `L7_inscriptions_sans_frequentation.tsv`.
6. **Courriers et Connecthys** : informer l'équipe que le champ `{COTISATIONS_MANQUANTES}` et la liste Connecthys sont désormais plus sobres (23 familles) et datés.
7. **Report vers `main` et `qt`** : `UTILS_Adhesions_couverture.py` est nouveau et portable ; `UTILS_Portail_situation.py` n'existe que sur `wx` ; les autres fichiers existent sur les trois branches et doivent être reportés par adaptations ciblées et testées, avec la matrice VALIDÉ / ABSENT / EN ATTENTE / NON APPLICABLE dans `docs/dev/REPRISE_CODEX.md` (invariant AGENTS.md du 10/10/2026).
8. **Chantier indépendant suivant** : CONNECTHYS-MAIL-MULTI-01 (envoi des courriels Connecthys aux deux adresses des familles), à préparer avant la qualification finale de la prochaine RC.

## 7. Incidents connus, indépendants du chantier

- 1 échec et 4 erreurs d'environnement préexistants dans la suite complète (identiques sur la base `4eaaf4c8`), dont `test_connecthys_ui3c1_reconciliation` (sous-processus sans `_garde_reseau`).
- *Segmentation fault* à la sortie de l'interpréteur après `test_vanilla_mailjet_progress_lifecycle`, reproduit à l'identique depuis la base.

## Addendum — suite complète SQLite après L7

3 465 tests ; 2 échecs, 4 erreurs, 143 ignorés, 0 échec attendu. Les 4 erreurs et l'échec Connecthys sont identiques à la base ; le second échec (`test_noethys_sl_accueil_compact`, géométrie d'affichage) se reproduit à l'identique sur la base `4eaaf4c8` non modifiée le 15/12/2026. Aucune régression imputable au chantier (détail : bilan L7).

REPRISE=PASS

## Reprise

- Patchs cumulés hors dépôt : `F:\Dev\Noethys-SL-qualif-bdd\L2_worktree.patch` … `L7_worktree.patch` (le dernier contient l'état complet de l'arbre de travail par rapport à `4eaaf4c8`).
- Journaux de qualification : `F:\Dev\Noethys-SL-qualif-bdd\qualif-*.log`, `suite-complete-sqlite-*.log`.
- Rejeux et détails nominatifs : `F:\Dev\Noethys-SL-Audit-PRIVE-2026-12-14\` (hors Git).
