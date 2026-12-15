# Plan de correction progressif — contrôle des adhésions (Noethys-SL)

Date : 14/12/2026. Statut : **plan à valider**. Aucun code n'est modifié, aucun commit ni push n'est fait, aucune base de production n'est touchée.
Base d'analyse : `wx` @ `4eaaf4c8`, `main` @ `8e60674f`, `qt` @ `ea441d12`.
Sources : [rapport d'audit validé](../diagnostics/AUDIT_ADHESIONS_FACTURATION_2026-12-14.md) (§ 3 causes racines, § 12 décision métier) et orientations de la direction du 14/12/2026.

---

## 1. Objectif et invariants

**Objectif.** Une règle de couverture unique, générique (année civile, saison ou durée glissante), utilisée par Connecthys, la facturation et les listes natives. Les anomalies sont signalées **nominativement** dans les écrans existants, **jusqu'à leur régularisation**. Les décisions de poursuivre une facturation sont tracées.

**Invariants (critères bloquants de chaque lot) :**

| # | Invariant | Origine |
|---|---|---|
| I1 | Aucune modification des dates d'adhésions existantes ni des factures émises ; aucune régularisation automatique | Direction |
| I2 | L'opérateur habilité décide : signalement et trace, jamais de verrou de facturation | Principe du 16/11/2026, AGENTS.md |
| I3 | Aucune nouvelle adhésion si la participation concernée est couverte ; chevauchements de périodes admis | Direction |
| I4 | Distinction stricte : absente / expirée / à venir / non facturée / facturée non réglée / réglée | Direction |
| I5 | Une connexion de lecture par contrôle, requêtes bornées et ensemblistes, aucune connexion par individu | BUG-007 |
| I6 | Aucune migration SQL ; seuls l'existant et la table `parametres` sont utilisés | AGENTS.md |
| I7 | Les protections BUG-009 restent actives tant que leur remplacement n'est pas qualifié (§ 3) | Direction |
| I8 | Comportement Noethys historique conservé pour les associations qui n'utilisent pas l'adhésion automatique | AGENTS.md |
| I9 | Qualification SQLite + MySQL 5.7 + **MariaDB 11.x** (moteur de production constaté) avant tout déploiement | Direction |

---

## 2. Rappel des causes à corriger (rapport § 3)

- **CR-1/CR-8** : la fenêtre `[max(début, 1er janvier), min(fin, aujourd'hui)]` et le `break` sur une participation antérieure provoquent la disparition de l'anomalie.
- **CR-2** : la boîte « N situation(s) » est anonyme et ne laisse aucune trace.
- **CR-3** : alertes massives, propositions masquées (versions ≤ RC10.55).
- **CR-4** : contournements, en particulier la case « Cotisations » décochée, l'activité non cochée et le décochage sans trace.
- **CR-5** : seul le type individuel par défaut est reconnu ; type famille et autres types ignorés, d'où un risque de double adhésion.
- **CR-6** : l'unité glissante imposée par `ResoudreConfiguration` ne correspond pas à la saison à dates fixes.
- **CR-7** : Connecthys juge à la date du jour et alerte pour des activités non soumises ; le natif laisse un membre couvrir toute la famille et compte « attention » comme manquant.

---

## 3. Réexamen de BUG-009 (sans suppression aveugle)

### 3.1 Problèmes que BUG-009 devait résoudre (sources : `docs/diagnostics/ADHESIONS_ANNEE_BUG009.md`, `FACTURATION_TCP_BUG007.md`, commits `ff8a1d7b` et `b1a24c9b`, REPRISE_CODEX du 01/12/2026)

| Problème d'origine | Mécanisme BUG-009 | Protection à conserver |
|---|---|---|
| P-a. Charge : historique relu depuis le 01/01/1900, à mettre en regard de BUG-007 (16 319 sockets TIME_WAIT, erreur MySQL 2002) | Lecture SQL bornée au 1er janvier de l'année facturable | Charge bornée, une seule connexion (I5) |
| P-b. Bruit : un passage non couvert ancien (plusieurs années) bloquait **toute** la préparation courante (« les passages plus anciens ne bloquent plus ») | Passages antérieurs à l'année ignorés | Un passé ancien ne doit pas empêcher de traiter le présent |
| P-c. Pas de régularisation automatique des années antérieures | Aucune proposition hors de l'année | Aucune création rétroactive sans validation humaine (I1) |
| P-d. Une facture de décembre préparée en janvier doit rester rattachée à décembre | `min(fin, référence).year` | Le rattachement de la période facturée ne dépend pas de la date de lancement |
| P-e. D'anciennes cotisations jamais facturées réapparaissaient dans les nouvelles factures et dans les reports | `_ConditionCotisationsAnnee` sur les lignes nouvelles, les ventilations et les reports | Pas d'ajout silencieux de dettes anciennes sur une nouvelle facture |
| P-f. Les rééditions ne doivent pas perdre de lignes déjà facturées | `IDfacture IS NOT NULL OR condition` | Lignes déjà facturées toujours conservées |

### 3.2 Effets indésirables de BUG-009 face à la décision du 14/12/2026

- P-b est réglé par **l'oubli** de l'anomalie et non par un signalement non bloquant. Cela contredit le principe « signalées jusqu'à régularisation ».
- La notion d'« année civile » est **codée en dur**. Elle ne correspond ni à la saison du 01/09 au 31/08 ni à une durée glissante.
- P-e exclut en silence : une cotisation de 2026 saisie en décembre, puis non facturée, disparaît du lot de janvier sans alerte (scénario H2).

### 3.3 Traitement proposé

| Protection | Ce qui est conservé | Ce qui change |
|---|---|---|
| P-a | Une connexion ; **requêtes ensemblistes** (NOT EXISTS) au lieu de boucles par individu | La borne annuelle est remplacée par une **date de début de contrôle** (D1) plus requête ensembliste. La charge est mesurée (test de charge, § 6) |
| P-b | Le passé n'empêche jamais de facturer | Le passé non couvert est **listé** (anomalie historique), sans `break` qui masquerait le présent |
| P-c | Aucune création hors période courante sans geste explicite | Les propositions pour une saison passée sont **décochées par défaut** et validées individuellement |
| P-d | Inchangé : l'« exercice » est celui de la dernière date facturable | L'exercice est celui de **l'unité de cotisation** qui contient cette date (saison, année ou durée), avec repli sur l'année civile |
| P-e | Pas d'ajout silencieux | Les cotisations antérieures non facturées sont **listées nominativement** dans le lot. L'opérateur peut les inclure (geste explicite tracé) ; sinon l'exclusion actuelle s'applique |
| P-f | Inchangé | — |

---

## 4. Architecture cible [PROPOSITION]

### 4.1 Un service de règles unique, sans interface : `noethys/Utils/UTILS_Adhesions.py`

Il est étendu (pas de nouveau module, sauf si la taille l'impose) avec des fonctions **pures en lecture**, réutilisant `_Lecteur`, `_lire_sur_connexion` et `ResoudreTitulaire`.

1. **`TypesAdhesionPourActivite(IDactivite)`** : la sémantique native `cotisations_activites` est conservée. Une participation est couverte par toute cotisation valide d'un type exigé pour cette activité.
   - Chez PMSL, un seul type est lié à toutes les activités, donc « une adhésion couvre toutes les activités » (décision 3).
   - Le comportement reste générique pour les autres associations.
2. **`CouvertureParticipations(perimetre, depuis, jusqu_a, lire)`** : une requête ensembliste par source (consommations `reservation`/`present`, prestations `consommation` sans consommation). Elle renvoie pour chaque participation :
   - le statut `couverte` / `expiree` / `a_venir` / `absente` / `indeterminee(motif)` ;
   - la couverture par : l'individu (type individu), la famille du payeur (type famille) ou la personne morale titulaire (`IDcivilite` 6-9, règle actuelle).
3. **`AnomaliesAdhesion(...)`** : regroupe par **titulaire** et par **période due** (une adhésion due par titulaire et par unité/période). Elle produit :
   - la première et la dernière date non couverte ;
   - le nombre de participations, dont celles déjà facturées ;
   - l'activité ou les activités ;
   - le statut.
4. **`EtatFinancierAdhesion(IDcotisation)`** : `sans_prestation` / `non_facturee` / `facturee_non_reglee` / `reglee`, à partir de `prestations.IDfacture` et de `SUM(ventilation)`. Ce statut est **séparé** de la couverture (I4).
5. **`UniteDeCreation(type, date_participation)`**, générique, à la place de l'exigence actuelle d'une unité glissante :
   - **dates fixes** (cas PMSL) : on prend l'unité du type d'adhésion dont `[date_debut, date_fin]` contient la date de la participation. S'il y en a plusieurs, on prend l'unité par défaut. Les dates de la nouvelle adhésion sont **celles de l'unité**, par exemple « 2026-2027 » du 01/09/2026 au 31/08/2027. Ainsi l'année civile, la saison ou toute autre période relève **uniquement du paramétrage existant** (fenêtre des unités de cotisation), sans nouveau paramètre ;
   - **durée** (`unites_cotisations.duree`) : comportement actuel conservé (début à la participation, puis `CalculerDateFin`) ;
   - **aucune unité ne contient la date** : anomalie `unite_periode_absente`, signalée nominativement, sans création. L'opérateur crée l'unité de la nouvelle saison dans l'écran existant : c'est l'action annuelle acceptée.
   - Le montant est celui de l'unité (hypothèse de travail : 7,50 € plein tarif, sans prorata).

### 4.2 Règles de création (révision de `CreerAdhesion` / `_proposer`)

- **Créer seulement si la participation qui déclenche est non couverte** (I3). Ce test est déjà fait à la date de la participation ; on l'étend à tous les types exigés.
- **Remplacer le refus « chevauchement »** par un refus de **doublon** : même titulaire, même type, même unité et mêmes dates, ou adhésion déjà valide à la date qui déclenche. Le chevauchement avec une ancienne période (par exemple « 2026 » calendaire contre la saison 2026-2027) est admis.
- Conserver tel quel : verrou transactionnel, période de gestion verrouillée, « au plus une adhésion à venir » (à revoir : avec des unités de saison, l'adhésion de la saison suivante peut être légitime), revalidation du cliché, `[adhesion-auto]`, historique catégorie 21.
- **Date de la prestation** = dernière date facturable du lot, comme aujourd'hui. Une régularisation, même d'une saison passée, est donc facturée dans le lot courant sans toucher aux factures historiques (démontré, cas H).

### 4.3 Signalement et trace dans les écrans existants

- **Facturation**, `DLG_Factures_generation.PreparerCotisationsPourApercu` :
  - la boîte anonyme « N situation(s) » est remplacée par **une seule fenêtre existante**, la `MultiChoiceDialog` actuelle. Elle reçoit deux groupes :
    1. les créations proposées (saison courante : cochées ; saison passée : **décochées**) ;
    2. les anomalies **non créables**, listées par nom, date et motif (titulaire ambigu, unité absente, payeur indéterminable), en lecture seule.
  - Variante, si la `MultiChoiceDialog` ne suffit pas : un texte multiligne dans la même boîte.
- **Le contrôle s'exécute même si « Cotisations » est décoché** : la détection reste en lecture, sans création possible, et l'avertissement est nominatif. Ce contournement (CR-4.1) est ainsi refermé sans rien bloquer.
- **Périmètre de détection** : les titulaires présents dans le lot, sur **toutes** les activités soumises et pas seulement les activités cochées. On ferme ainsi CR-4.4.
- **Trace** (I2) : en cas de poursuite avec des anomalies ou des propositions décochées, une ligne `historique` par titulaire non traité, dans une **nouvelle catégorie 42** « Facturation émise malgré une anomalie d'adhésion ». C'est une entrée de dictionnaire, dans la lignée des catégories SL 40 et 41 ; pas de schéma. Elle contient l'utilisateur, la date, l'`IDlot` et le motif.
- **Liste de sélection** `OL_Factures_generation_selection` : une colonne ou un repère « Adhésion à vérifier » sur les comptes concernés.
- **Connecthys**, `UTILS_Portail_situation._adhesion` et `DLG_Saisie_portail_demande` :
  - évaluation **aux dates demandées** (au minimum la dernière date de la demande) et pour les activités soumises seulement ;
  - affichage du statut de couverture **et** de l'état financier séparément ;
  - exemple de libellé : « expire le 31/12/2026, avant la date demandée ».
- **Natif**, `UTILS_Cotisations_manquantes` (menu « Cotisations manquantes », impression des consommations, champ de fusion, synchronisation portail) et `CTRL_Informations` (fiche famille) : ils s'appuient sur `CouvertureParticipations` ou `TypesAdhesionPourActivite`. Les signatures et structures de retour existantes sont conservées. Les écarts de comportement (D3) passent derrière une décision explicite.
- **Diagnostic rétrospectif** : la liste native « Cotisations manquantes » existante sert de vue historique (option de période), plutôt qu'un nouvel outil. La requête `docs/diagnostics/audit_adhesions_2026-12-14/diagnostic_prestations_sans_adhesion.sql` reste la référence de recette.

---

## 5. Lots de correction progressifs

Chaque lot est livrable seul, testé, sans régression, et réversible par simple retour au binaire précédent puisqu'il n'y a pas de migration.

Répartition entre branches selon AGENTS.md :
- règles métier dans `Utils/*` : `main` d'abord, puis report ciblé vers `wx` et `qt` ;
- `DLG_*` : wx (puis qt pour son interface).

Points d'attention :
- `UTILS_Portail_situation.py` **n'existe que sur wx**. Le lot L4 est donc wx seulement, et la propagation vers main/qt est à qualifier séparément.
- `UTILS_Facturation.py` diverge fortement entre wx et main (413+/541−). BUG-009 est sur wx : comparer les deux arbres avant tout report.

| Lot | Contenu | Fichiers principaux | Résultat attendu |
|---|---|---|---|
| **L0 — Recette de référence** (aucun changement fonctionnel) | Transformer les scénarios d'audit en tests **rouges documentés**, marqués `expectedFailure`, sur la base fictive. Ajouter une tâche CI **MariaDB 11.x** à côté de MySQL 5.7. Instantané « factures / adhésions inchangées » réutilisable | `tests/test_noethys_sl_adhesions_persistance.py` (nouveau), `.github/workflows/noethys-sl-fact-cot-mysql57.yml` (matrice) | Preuve exécutable des causes CR-1 à CR-8 |
| **L1 — Règles centrales, lecture seule** | `TypesAdhesionPourActivite`, `CouvertureParticipations`, `AnomaliesAdhesion`, `EtatFinancierAdhesion` ; **aucun appelant modifié** | `Utils/UTILS_Adhesions.py` | Fonctions qualifiées SQLite, MySQL et MariaDB ; charge bornée |
| **L2 — Facturation : détection persistante et nominative** | `_proposer` s'appuie sur L1. Plus de `break` masquant le présent. Anomalies historiques listées (borne D1). Boîte nominative. Détection active même si « Cotisations » est décoché. Trace catégorie 42. **Pas encore de changement d'unité de création** | `Utils/UTILS_Adhesions_echeances.py`, `Dlg/DLG_Factures_generation.py`, `Utils/UTILS_Historique.py` | CR-1, CR-2, CR-3, CR-4 corrigées |
| **L3 — Création sur unité à dates fixes, chevauchement admis** | `UniteDeCreation` ; `ResoudreConfiguration` accepte une unité à dates fixes ; règle « doublon » au lieu de « chevauchement » ; saison passée décochée par défaut | `Utils/UTILS_Adhesions.py` (`ResoudreConfiguration`, `CreerAdhesion`), `UTILS_Adhesions_echeances.py` | CR-6 corrigée ; transition des 108 cas (rapport § 12.3) |
| **L4 — Connecthys** | Couverture aux dates demandées ; activités soumises seulement ; couverture et état financier distincts | `Utils/UTILS_Portail_situation.py`, `Dlg/DLG_Saisie_portail_demande.py` (wx) | CR-7 (volet Connecthys) corrigée |
| **L5 — BUG-009 révisé** | Exercice = unité contenant la dernière date facturable (repli : année civile). Cotisations antérieures non facturées **listées** dans le lot et incluses seulement sur geste explicite tracé. P-d et P-f inchangés | `Utils/UTILS_Facturation.py` (`_AnneeCotisationsFacturation`, `_ConditionCotisationsAnnee`, reports l.344/372), `DLG_Factures_generation*.py` | Effets indésirables du § 3.2 corrigés, protections conservées |
| **L6 — Listes natives** | `UTILS_Cotisations_manquantes` et `CTRL_Informations` s'appuient sur L1, avec signatures conservées et décision D3 sur les écarts | `Utils/UTILS_Cotisations_manquantes.py`, `Ctrl/CTRL_Informations.py`, `Utils/UTILS_Portail_synchro.py` (appel) | CR-7 (volet natif) corrigée ; mêmes réponses dans les trois écrans |
| **L7 — Ergonomie de la liste de facturation** | Repère « adhésion à vérifier » dans `OL_Factures_generation_selection` | `Ol/OL_Factures_generation_selection.py` | Visibilité avant émission |

Ordre recommandé : L0 → L1 → L2, qui apporte déjà l'essentiel du bénéfice (l'anomalie ne disparaît plus et elle est nominative), puis L3 → L5 → L4 → L6 → L7.

---

## 6. Tests de non-régression

Tous les tests utilisent une base fictive (`tests/_fixtures_noethys_db`, `_garde_reseau`). Les variantes `_mysql` tournent sur un serveur jetable de CI. Aucune base réelle n'est utilisée.

### 6.1 Persistance et nominativité (L0 rouges puis L2 verts)

1. Enfant sans adhésion depuis octobre : signalé **nominativement** aux lots d'octobre, de novembre et de décembre, en janvier 2027 et en septembre 2027, jusqu'à la saisie d'une adhésion qui couvre.
2. Indépendance vis-à-vis de l'émission : même résultat avant et après la facture d'octobre (cas A.a/A.c).
3. Une participation antérieure non couverte ne masque plus la proposition du mois courant (fin du `break`).
4. « Cotisations » décoché : détection et avertissement nominatif ; aucune création ; facture émise si l'opérateur confirme ; ligne d'historique en catégorie 42.
5. Lot ne cochant qu'une activité : anomalie détectée sur une autre activité soumise du même titulaire.
6. Propositions décochées : trace par titulaire, et la proposition réapparaît au lot suivant.
7. Rien n'est bloqué : l'émission reste toujours possible après confirmation (principe du 16/11/2026).

### 6.2 Couverture générique (L1, L3)

8. Unités à dates fixes de saison, d'année civile, et unité à durée : la création prend les dates de l'unité qui contient la participation (fixe) ou participation + durée (glissante).
9. Aucune unité ne contient la date : anomalie `unite_periode_absente`, aucune création.
10. Adhésion calendaire 2026 valide jusqu'au 31/12 et réservation le 06/01/2027 : aucune proposition avant le 01/01 ; ensuite, proposition « saison 2026-2027 » ; chevauchement accepté ; aucun doublon si on relance.
11. Une adhésion valide d'un type exigé (individuel, famille, personne morale) bloque toute proposition, pour toutes les activités qui l'exigent.
12. Deux postes concurrents : une seule création (reprendre `_aide_concurrence_adhesions*`).
13. Période de gestion verrouillée : anomalie, aucune écriture.
14. États : `present`/`reservation` déclenchent ; `absentj`/`absenti`/`attente`/`refus` ne déclenchent pas ; règle documentée ; réservation future non financée ; prestation de consommation sans conso déclenche.

### 6.3 BUG-009 révisé (L5) — conserver les huit recettes existantes et ajouter

15. Décembre facturé en janvier : exercice = celui de décembre (P-d).
16. Cotisation de 2026 non facturée, lot de janvier 2027 : **listée** ; exclue sans geste ; incluse et facturée avec geste explicite tracé ; factures historiques identiques (instantané).
17. Réédition : les lignes déjà facturées sont conservées (P-f).
18. Charge : 40 enfants, 8 400 participations, historique de 10 ans → une connexion physique, nombre de SELECT constant (reprise de la recette BUG-007), durée mesurée sur MySQL et MariaDB.

### 6.4 Distinction des statuts et cohérence entre écrans (L1, L4, L6)

19. Pour un même jeu : absente / expirée / à venir / couverte et non facturée / facturée non réglée / réglée donnent le **même statut de couverture** dans la facturation, Connecthys et le natif, avec l'état financier affiché séparément.
20. Connecthys : une demande en janvier alors que l'adhésion expire le 31/12 → « expire avant la date demandée » ; activité non soumise → pas d'alerte.
21. Natif : la cotisation d'un frère ou d'une sœur ne couvre pas un autre enfant pour un type individuel (si D3 est validé) ; les structures et signatures de retour sont inchangées.

### 6.5 Garde-fous globaux

22. Instantané `factures`, lignes `prestations` facturées et `cotisations` existantes : strictement identiques avant et après chaque scénario, hors créations explicitement confirmées.
23. Suites existantes vertes : `test_noethys_sl_adhesions*` (152), `test_noethys_sl_facturation*` (23), `test_connecthys_situation` (22), `test_noethys_sl_audit_cotisations*` (31), `test_vanilla_facture_*`, `test_master_sql_strict`. Aucun test affaibli.
24. Rejeu en lecture seule sur la copie réelle isolée (`simuler_lots_reels.py`, adapté au nouveau moteur) : pour les lots 152 à 157, chaque anomalie de l'audit (12 certains, 10 probables) est listée par le nouveau moteur. Aucune écriture (`mode=ro`).

---

## 7. Qualification avant déploiement

1. CI rapide SQLite sur `main`, `wx` et `qt` (lots communs) ; tous les tests listés au § 6.
2. CI MySQL 5.7 (workflow existant `noethys-sl-fact-cot-mysql57`) **et MariaDB 11.x** (à ajouter ; la production tourne en 11.8.6). Points à vérifier : comparaisons de dates en `VARCHAR(10)`, `NOT EXISTS` corrélés, `GROUP BY` stricts (`ONLY_FULL_GROUP_BY`), `GET_LOCK`, InnoDB.
3. Restauration de la sauvegarde `.nod` sur un serveur MariaDB **jetable et isolé** ; rejeu des lots en aperçu, sans émission ; comparaison avec les agrégats de l'audit.
4. Recette Windows sur un candidat (`BUILD-INFO.txt`, SHA256SUMS), sur une copie isolée, par le comptable et le directeur : parcours de facturation et traitement Connecthys.
5. Matrice VALIDÉ / ABSENT / EN ATTENTE / NON APPLICABLE par branche dans `docs/dev/REPRISE_CODEX.md` ; notes de version selon AGENTS.md.

---

## 8. Décisions restant à prendre (non bloquantes pour L0/L1)

- **D1 — Date de début du contrôle des anomalies historiques.** Sans borne, des participations de 2016 à 2024 réapparaîtraient (rapport § 6.3, saison 2025-2026 : 41 cas).
  - Proposition : début de la saison 2025-2026 (01/09/2025), stocké une seule fois dans `parametres` (catégorie technique, non exposée dans un menu).
  - Alternative sans paramètre : bornée par la plus ancienne unité à dates fixes encore « active ».
- **D2 — Exercice de BUG-009 révisé** : unité contenant la dernière date facturable (proposé), ou année civile conservée.
- **D3 — Écarts du natif.** Corriger « un membre couvre toute la famille » pour les types individuels, et « attention » compté comme manquant ? Ces corrections changent le comportement historique de Noethys.
- **D4 — Tarif définitif** de l'adhésion de saison (hypothèse : 7,50 €, sans prorata).
- **D5 — « Au plus une adhésion à venir »** : à conserver ou à adapter aux unités de saison.

## 9. Hors périmètre

- Régularisation des 22 cas réels identifiés : traitement humain, après le lot L2 ou directement par saisie manuelle des adhésions dans l'écran existant (prestation datée du jour). Ce n'est **pas** une opération en masse.
- Modification de factures historiques, migration de schéma, réactivation de la création automatique à la sauvegarde de la grille (`AUTO_CREATION_SUSPENDUE` reste `True`).

REPRISE=PASS (plan enregistré sur disque persistant, non commité ; prochaine étape : validation du plan et des décisions D1 à D5, puis L0).
