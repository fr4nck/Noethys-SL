# Bilan du lot L5 — révision de BUG-009 (14/12/2026)

**Statut : livré pour revue. Rien n'est commité ni poussé, la production n'est pas touchée et L4 n'est pas engagé.**

Arbre de travail : `F:\Dev\Noethys-SL-L0L1-2026-12-14` (*detached HEAD* sur `wx` @ `4eaaf4c8`, aucune branche créée). Références : [plan](PLAN_CORRECTION_ADHESIONS_2026-12-14.md), [bilan L3](BILAN_L3_ADHESIONS_2026-12-14.md), [règle BUG-009 d'origine](../diagnostics/ADHESIONS_ANNEE_BUG009.md).

## 1. Ce qui change

### 1.1 Plus d'année civile systématique : l'exercice suit les périodes de validité paramétrées

| Paramétrage du type d'adhésion par défaut | Exercice d'un lot (dernière date facturable = min(fin du lot, date de traitement)) |
|---|---|
| Unité par défaut **à dates fixes** (saison, année civile…) | Période de l'unité qui contient la dernière date facturable |
| Unité **à durée glissante** | De (dernière date facturable − durée de l'unité) à la dernière date facturable |
| Aucune unité exploitable (dernier recours, documenté) | Année civile, comme l'ancien BUG-009 |

- Une facture de **décembre préparée en janvier** reste dans l'exercice de décembre.
- Au **1er septembre** (saison 01/09–31/08) : le lot d'août facturé en septembre garde la saison 2025-2026, et le lot de septembre ouvre la saison 2026-2027.
- Fonctions : `UTILS_Adhesions_couverture.ExerciceCotisations`, et `UTILS_Facturation._ExerciceCotisationsFacturation` / `_ConditionCotisationsPeriode` / `_ConditionInclusions`.

**Date de départ du contrôle par défaut** (sans date saisie), dans l'ordre :
1. début de la période de l'unité à dates fixes qui contient le début du lot ;
2. à défaut, début du lot moins la durée de l'unité glissante ;
3. en dernier recours, le 1er janvier.

La boîte de contrôle avertit explicitement de l'absence de date saisie.

### 1.2 Mode glissant : persistance identique au mode « périodes »

- **Moteur unique.** Le mode glissant ouvre des durées successives à partir de chaque participation non couverte qui n'est pas déjà dans une durée.
  - La borne annuelle et le `break` (« participation antérieure ») sont **supprimés**.
  - Les deux tests de persistance restés en échec attendu **passent** désormais et sont devenus obligatoires.
  - Les anciens `_proposer_creation` et `_participants` sont retirés. `CreerAdhesion` sans `periode_imposee` reste disponible et inchangé pour les autres appelants (grille, suspendue).
- **Correction d'un défaut L1 révélé par les tests BUG-007.**
  - *Avant :* quand une consommation n'avait pas de payeur, les règles communes ne cherchaient ni le payeur de l'inscription ni l'unique famille de rattachement.
  - *Effet :* l'adhésion d'une structure n'était pas reconnue pour son membre, d'où une fausse anomalie et une proposition en double.
  - *Correction :* la résolution est désormais **identique** à `_resoudre_payeur`, pour une seule requête de plus (constante).
  - *Payeur indéterminable :* la participation est à vérifier et n'est jamais déclencheuse, comme avant.
- **Chevauchement.**
  - Une adhésion **déjà commencée** peut chevaucher la période proposée : c'est la transition, et c'est admis.
  - Une adhésion qui **commence après la date de traitement** et chevauche la période proposée bloque la proposition (motif historique `chevauchement`). La même règle est revérifiée sous verrou.
  - On évite ainsi tout double paiement d'une couverture future.

### 1.3 Anciennes cotisations non facturées : jamais intégrées sans choix, jamais perdues

- **Jamais intégrées automatiquement** à un lot, ni à ses reports, si elles sont antérieures à l'exercice : protection P-e conservée.
- **Listées nominativement**, quelle que soit leur ancienneté (aucune borne inférieure), pour les payeurs du lot. Elles apparaissent dans la troisième section de la boîte : « COTISATIONS ANTÉRIEURES NON FACTURÉES (jamais intégrées automatiquement) ».
  - *Une dette non facturée ne disparaît donc plus au changement d'année ou de saison, même sans date de départ saisie.*
- **Régularisation sur choix explicite** : la cotisation apparaît dans la liste de choix existante, avec la mention `[cotisation antérieure non facturée, à valider]`, **décochée par défaut**. Si elle est cochée, son `IDprestation` est intégré à ce lot seulement (paramètre `cotisations_incluses` de `GetDonnees`).
  - La trace est écrite dans l'historique après l'émission, dans la **nouvelle catégorie 43** « Cotisation antérieure non facturée intégrée sur décision explicite ». Il n'y a ni nouveau menu ni nouveau paramètre.
- **Période comptable verrouillée** : la cotisation est signalée « régularisation manuelle » et n'est **jamais proposée**.
- **Rééditions** : les lignes déjà facturées restent intouchées. Les reports dynamiques de cotisations jamais facturées sont filtrés selon l'exercice de la facture rééditée (date de fin et date d'édition enregistrées).

### 1.4 Les six protections historiques de BUG-009, sous leur forme révisée

| Protection | Forme révisée (L5) | Test(s) |
|---|---|---|
| P-a Charge (BUG-007) | Historique borné au début de contrôle ; lectures groupées ; une connexion ; nombre de requêtes indépendant du volume (94 = 94 de 40 à 8 400 participations ; MySQL : 5 → 1 connexion physique) | `test_charge_quatre_ans…`, `test_bug007_connexions…` (MySQL/MariaDB) |
| P-b Le passé ne bloque pas le présent | Plus de `break` : le mois courant est toujours proposé | `test_anomalie_anterieure_ne_masque_pas_le_mois_courant`, `test_historique_incomplet…` |
| P-c Pas de création rétroactive implicite | Périodes passées seules → `anterieure`, **décochée** ; validation humaine | L3 et `test_selection_par_proposition…` |
| P-d Décembre facturé en janvier | Exercice déterminé par min(fin, référence) | `test_decembre_facture_en_janvier…` (saison, civile, durée) |
| P-e Pas d'ajout silencieux d'anciennes cotisations | Exclusion hors exercice ; intégration seulement sur choix explicite tracé | `test_cotisation_d_une_saison_passee…`, `test_integration_sur_choix_explicite…` |
| P-f Rééditions | Lignes facturées intouchées ; reports filtrés par exercice | `test_reedition_conserve…` (L5 et vanilla) |

## 2. Tests modifiés (règle volontairement révisée, aucun affaiblissement)

Chaque test ci-dessous vérifie désormais la forme révisée de la protection, avec un commentaire « L5 » dans le code.

| Test | Ancienne attente (BUG-009) | Nouvelle attente (L5) |
|---|---|---|
| `test_historique_incomplet_ne_decale_pas_le_debut` | Septembre masqué par août | Adhésion depuis le 10/08 (vraie première participation), qui couvre septembre |
| `test_bug009_anciens_passages_ignores…` | Borne au 01/01, lecture par `GetParticipations` | Borne au début de contrôle ; aucune lecture de 2023 ; lot étendu à 2023 : passage proposé, chevauchement de transition admis |
| `test_bug009_periode_deux_ans…` | Décembre ignoré | Décembre, compris dans le lot, couvert |
| `test_charge_quatre_ans…` (SQLite) et `test_bug007…` (MySQL) | 40 « participations antérieures » à vérifier, plus de 300 ouvertures pour la référence | 2 durées par enfant, aucun masquage ; une connexion ; ouvertures bornées (≤ 10) même sans cache |
| `test_comportement_par_defaut_documente` (L2) | Défaut au 1er janvier | Défaut = durée de l'unité ; année civile en dernier recours, testée |
| `test_mode_glissant_…` (L3), `test_adhesion_future_chevauchante…` (L3), `test_une_anomalie_par_titulaire_et_par_periode…` (L1), `test_anomalies_et_tarif…` (MySQL), utilitaire `saison()` (L2) | Paramétrages implicites | Paramétrage explicite du mode testé ; chevauchement futur détecté dès la proposition |

## 3. Qualification

| Recette | Résultat |
|---|---|
| SQLite : `adhesions*` (238), `facturation*` (24), `type_cotisation*` (38), `vanilla_facture*` (6) | **OK**. Il reste 2 échecs attendus, la liste native (L6) |
| `test_noethys_sl_adhesions_l5` | **13/13 OK** |
| **MySQL 5.7.44** local jetable | **40/40 OK, 0 ignoré**, dont l'exercice et les inclusions sur un vrai serveur, les cotisations antérieures et les périodes verrouillées, BUG-007 (5 → 1 connexion), et la charge BUG-007/009 (4 867 participations) |
| **MariaDB 11.8.6** local jetable | **40/40 OK, 0 ignoré** |
| Suite complète SQLite | Voir l'addendum |

## 4. Rejeu sur la sauvegarde réelle de Pêle-Mêle (agrégats ; date de départ 01/09/2025 simulée)

| Lot | Exercice | Propositions | Courantes / antérieures | Doublons | Tarif | À vérifier |
|---|---|---|---|---|---|---|
| ALSH novembre (157) | 2026-09-01 → 2027-08-31 | 12 | 7 / 5 | 0 | 7,50 € | 0 |
| ALSH décembre facturé en janvier (hyp.) | 2026-09-01 → 2027-08-31 | 16 | 7 / 9 | 0 | 7,50 € | 0 |
| ALSH janvier 2027 (hyp.) | 2026-09-01 → 2027-08-31 | **105** | **101 / 4** | 0 | 7,50 € | 0 |
| ALSH août 2027 facturé en septembre (hyp.) | 2026-09-01 → 2027-08-31 (saison d'août) | 0 (pas encore de données) | — | — | — | — |

### Cohérence des chiffres de janvier, demandée sur le bilan L3

- **105 propositions = 101 courantes (saison 2026-2027) + 4 antérieures** (régularisations de la saison 2025-2026, décochées).
- **103 personnes distinctes = 101 personnes avec une proposition courante + 2 personnes qui n'ont qu'une proposition antérieure.**
- **Recoupement entre périodes : 2 personnes** ont à la fois une proposition courante 2026-2027 et une régularisation 2025-2026. Ce ne sont pas des doublons : ce sont deux périodes distinctes, et une seule proposition par personne et par période. Il y a 0 doublon titulaire/période.
- La boîte nominative compte également **103** personnes : une ligne par personne, périodes fusionnées.
- Les chiffres L3 (105 / 101 / 103) sont **confirmés** par le moteur unifié de L5.

### Sélection réelle des lignes de facture (`GetDonnees`)

Elle a été exécutée sur une copie jetable de la copie privée, puis supprimée. **Aucune écriture.**

| Lot | Ancienne règle (année civile) | L5 (exercice de l'unité) |
|---|---|---|
| Janvier 2027 avec prestations antérieures depuis le 01/12/2026 | 1 cotisation retenue | **2** : la cotisation non facturée de décembre 2026, de la même saison, n'est plus perdue au 1er janvier |
| Décembre 2026 | 1 | 1 |

Les 24 cotisations jamais facturées présentes dans la copie (21 de 2016 à 2019, 3 de 2026-2027) ne sont intégrées à aucun lot sans choix explicite. Elles sont listées dans les lots de leurs payeurs. Aucune ne concerne les payeurs des lots rejoués.

## 5. Points d'attention

- **Effet visible au déploiement** (mode glissant uniquement, sans objet pour Pêle-Mêle, qui est en mode « périodes ») : les associations dont le contrôle masquait des passages antérieurs verront apparaître des régularisations décochées par défaut. C'est voulu (persistance), sans création implicite.
- **Liste nominative au-delà de 25 personnes** : le reste est renvoyé à l'historique (L2). Le lot de janvier en compte 103.
- **L4 (Connecthys)** et **L6 (liste native)** restent à faire. Les 2 tests en échec attendu sont rattachés à L6. Les 6 anomalies d'intégrité ne sont pas réparées.

## Addendum — suite complète SQLite après L5

| Suite | Tests | Échecs | Erreurs | Ignorés | Échecs attendus |
|---|---|---|---|---|---|
| Base `wx` 4eaaf4c8 | 3 320 | 1 | 4 | 131 | 0 |
| Après L3 | 3 393 | 1 | 4 | 139 | 4 |
| **Après L5** | **3 407** | **1** | **4** | 140 | **2** (L6) |

- **Mêmes 5 échecs et erreurs d'environnement**, test par test : imports Excel et CSV, arrêt de processus Connecthys, sous-processus de réconciliation.
- **Aucune régression.**
- Le *segmentation fault* à la sortie (code 139), après les tests Mailjet, se reproduit à l'identique. C'est l'incident indépendant documenté, non bloquant.

## Reprise

- Patch hors dépôt : `F:\Dev\Noethys-SL-qualif-bdd\L5_worktree.patch`.
- Journaux : `qualif-*-1745*.log`, `suite-complete-sqlite-L5.log`.
- Rejeu : `F:\Dev\Noethys-SL-Audit-PRIVE-2026-12-14\recette_L5_sortie.txt`. La copie jetable a été supprimée.

REPRISE=PASS
