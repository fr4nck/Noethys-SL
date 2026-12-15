# Bilan du lot L6 — listes natives alignées sur le moteur commun (14/12/2026)

**Statut : livré pour revue. Rien n'est commité ni poussé, la production n'est pas touchée et L7 n'est pas engagé.**

Arbre de travail : `F:\Dev\Noethys-SL-L0L1-2026-12-14` (*detached HEAD* sur `wx` @ `4eaaf4c8`, aucune branche créée). Les fichiers natifs modifiés existent aussi sur `main` et `qt` : leur report sera à qualifier séparément, en même temps que le moteur commun.

## 0. Correction de libellé Connecthys (suite de la validation de L4)

L'ancien statut unique « Aucune adhésion requise pour cette demande » est remplacé par deux statuts distincts. L'absence de contrôle n'est plus confondue avec une dispense d'adhésion.

| Situation | Statut | Titre de l'encadré | Couleur |
|---|---|---|---|
| Demande composée uniquement de suppressions | `aucun_controle` | « Aucun contrôle nécessaire pour cette demande » | gris (neutre) |
| Ajouts portant seulement sur des activités sans adhésion exigée | `non_requise` | « Adhésion non requise pour les activités demandées » | vert |
| Ajouts dont les lignes sont illisibles (inscription ou date introuvable) | `a_verifier` | « Adhésion à vérifier pour des dates demandées » | orange (ce n'est jamais une dispense) |

Ces cas sont couverts par trois tests (`test_noethys_sl_adhesions_l4`, désormais 15 tests).

## 1. Ce qui change dans les listes natives

**Périmètre.** Deux moteurs natifs sont concernés :
- **`UTILS_Cotisations_manquantes.GetListeCotisationsManquantes`**, utilisé par :
  - la fenêtre « Cotisations manquantes » ;
  - la liste des consommations imprimée (mode « présents ») ;
  - le champ de fusion `COTISATIONS_MANQUANTES` ;
  - la synchronisation Connecthys des cotisations manquantes.
- **`CTRL_Informations.GetCotisations`**, l'encadré « Informations » des fiches famille et individu.

**Moteur.** Ces deux moteurs utilisent désormais exclusivement le moteur commun, via la nouvelle fonction `UTILS_Adhesions_couverture.SituationAdhesionsInscrits`. Celle-ci classe chaque cas avec `ClasserParticipation`, la règle déjà utilisée par la facturation et Connecthys.

**Signatures et formats inchangés :**
- même tuple à 8 champs ;
- mêmes valeurs `ok` / `attention` / `pasok` ;
- mêmes clés `titulaires`, `cotisations`, `nbre` et `liste`, auxquelles s'ajoute la clé `integrite`.

| Exigence | Comportement L6 |
|---|---|
| Défaut historique : l'adhésion individuelle d'un enfant couvrait toute sa famille | Contrôle **par individu et par activité**. L'adhésion de Jean ne couvre plus Tom. |
| Adhésions familiales et de structure | Une adhésion de type famille couvre tous les enfants de la famille. Celle d'une personne morale titulaire couvre ses inscrits. |
| Adhésion qui expire bientôt | Elle reste « attention » (« expire le … ») et **n'est jamais comptée comme manquante**. Si le renouvellement est déjà saisi, aucune alerte. |
| Adhésions acquises dans d'autres activités | Tout type exigé par l'activité convient, d'où qu'il ait été acquis. |
| Périodes civiles, saisonnières et glissantes | Les dates de validité sont prises telles qu'enregistrées. Le libellé précise « expirée le 31/12/2026 » ou « commence le … ». |
| Mode « présents » (listing des consommations) | Contrôle **à la date de chaque participation**, et non plus à la date du jour. Exemple : une réservation de janvier avec une adhésion valable jusqu'au 31/12 est signalée dès décembre. |
| Anomalies historiques | Les participations passées non couvertes depuis le **début du contrôle configuré** (même `DebutControle` que la facturation) restent signalées jusqu'à régularisation : « N participation(s) non couverte(s) du … au … ». |
| Anomalies d'intégrité | Elles sont identifiées **à part**, même sans fréquentation : « Adhésion n°X de Tom : prestation n°Y introuvable ». Elles ne sont jamais comptées comme manquantes et ne sont **jamais réparées**. |
| Doublons | Une entrée par (famille, type, individu) ; un type familial n'apparaît qu'une fois. |
| Activité sans date de fin | Elle est désormais contrôlée : l'ancienne requête l'excluait par `date_fin >= …`. Aucune activité de ce type n'existe sur la copie réelle. |

**Affichage, sans nouveau menu ni paramètre :**
- **Fenêtre « Cotisations manquantes »** : même colonne. Les anomalies d'intégrité y sont ajoutées après « À vérifier (intégrité) : … ».
- **Fiches famille et individu** :
  - même arbre et mêmes icônes ;
  - libellé précis : expirée le…, expire le…, participations non couvertes ;
  - anomalie d'intégrité affichée avec l'icône « attention ».
- **Liste des consommations et champ de fusion** : format inchangé, seules les adhésions manquantes sont comptées.
- **Synchronisation Connecthys** :
  - seules les adhésions réellement manquantes sont envoyées ;
  - un défaut historique est corrigé : la liste détaillée ne contenait que la dernière entrée de la famille, parfois une adhésion valable ;
  - les anomalies d'intégrité ne sont jamais publiées aux familles.

**Garanties.**
- **Jamais bloquant, jamais silencieux.** Comme l'ancienne liste, une lecture impossible ne lève pas d'exception : la facturation, les PDF, les champs de fusion et la synchronisation ne sont jamais bloqués. La panne est toutefois signalée : message d'erreur dans la fenêtre « Cotisations manquantes », ligne « Vérification des adhésions indisponible » dans les fiches, trace dans le journal. Ce point a été révélé par la première exécution de la suite complète (voir l'addendum) et corrigé avant ce bilan.
- **Lecture seule**, vérifiée par une empreinte des tables. Aucune réparation, aucune création.
- **Nombre de SELECT constant** : 12 sur la copie réelle, que la liste porte sur une ou trente familles.
- Les fiches lisent par la connexion déjà ouverte.

## 2. Fichiers

| Fichier | Modification |
|---|---|
| `noethys/Utils/UTILS_Adhesions_couverture.py` | `SituationAdhesionsInscrits` (nouveau) ; `_lire_integrite(..., tous=False)` renvoie aussi le type |
| `noethys/Utils/UTILS_Cotisations_manquantes.py` | Réécrit sur le moteur commun ; signature conservée ; `Entrees` et `LibellesIntegrite` partagés avec la fiche |
| `noethys/Ctrl/CTRL_Informations.py` | `GetCotisations` sur le moteur commun ; `Branches_cotisations` affiche le libellé commun |
| `noethys/Ol/OL_Cotisations_manquantes.py` | Ajout de la mention « À vérifier (intégrité) » dans la colonne existante ; message d'erreur si la vérification est impossible |
| `noethys/Utils/UTILS_Portail_situation.py`, `noethys/Dlg/DLG_Saisie_portail_demande.py` | Correction de libellé du §0 |
| `tests/test_noethys_sl_adhesions_l6.py` (nouveau) | 19 tests, dont la cohérence des trois moteurs et le comportement en cas de panne |
| `tests/test_noethys_sl_adhesions_persistance.py` | Les **2 marqueurs `expectedFailure` (L6) sont retirés** : les tests passent |
| `tests/test_noethys_sl_adhesions_l4.py` | `sans_objet` remplacé par `non_requise`, plus 2 tests |
| `tests/test_noethys_sl_adhesions_couverture_mysql.py` | + parité des listes natives MySQL/MariaDB/SQLite |
| `docs/diagnostics/recette_L6_copie_reelle.py` | Rejeu en lecture seule |

## 3. Cohérence des trois moteurs

Le test `CoherenceTroisMoteursTests` porte sur deux enfants, avec une adhésion civile qui expire le 31/12/2026, aux dates du 16/12/2026 et du 06/01/2027. La liste native (mode présents), le contrôle de facturation (`ControleLot`) et la synthèse Connecthys (`AdhesionsDemande`) produisent **exactement** les mêmes individus non couverts à chaque date. Sur la copie réelle, la même comparaison donne 108 enfants des deux côtés pour janvier 2027 (§5 D).

## 4. Qualification

| Recette | Résultat |
|---|---|
| `test_noethys_sl_adhesions_l6` | **19/19 OK** |
| `test_noethys_sl_adhesions_persistance` | **16/16 OK**, **0 échec attendu restant** |
| SQLite `adhesions*` (272), `facturation*` (24) | **OK** |
| Ensemble `test_connecthys*` (282) | OK, sauf l'échec d'environnement **préexistant** `test_connecthys_ui3c1_reconciliation`, identique sur la base |
| **MySQL 5.7.44** local jetable (7 modules) | **55/55 OK, 0 ignoré** (`ONLY_FULL_GROUP_BY` actif), journal `qualif-mysql57-20261214-224941.log` |
| **MariaDB 11.8.6** local jetable | **55/55 OK, 0 ignoré**, journal `qualif-mariadb118-20261214-225025.log` |
| Suite complète SQLite | Voir l'addendum |

## 5. Rejeu sur la copie réelle de Pêle-Mêle (lecture seule, agrégats)

Sortie complète hors dépôt : `F:\Dev\Noethys-SL-Audit-PRIVE-2026-12-14\recette_L6_sortie.txt`.

### A. Liste « Cotisations manquantes » au 14/12/2026

| | Ancienne liste | Nouvelle liste |
|---|---|---|
| Familles avec une adhésion manquante | 374 | **422** |
| Libellés manquants | 512 | 565 |

- **Recoupement :** 374 familles sont communes aux deux listes. Aucune famille ne sort de la liste ; **48 familles apparaissent**. Dans chacune, un membre couvert masquait un enfant non couvert : c'est le défaut historique corrigé.
- **Statut des 1 363 lignes (famille, individu, activité) :**

  | Statut | Lignes |
  |---|---|
  | Couverte | 700 |
  | Expirée | 575 |
  | Absente | 63 |
  | Expirée, avec historique non couvert | 12 |
  | Absente, avec historique non couvert | 12 |
  | À vérifier | 1 |

- **Doublons d'entrées :** 0.
- **Expirations proches :** au 14/12, aucune adhésion valable n'expire dans les 15 jours. Celles qui finissent le 31/12 sont à 17 jours.
- **Population :** la liste native porte, comme avant, sur les **inscriptions actives**, fréquentées ou non. Le volume des adhésions « expirées » (575) reflète des inscriptions jamais clôturées. C'est un sujet de paramétrage et de suivi, hors L6.

### B. Anomalies d'intégrité

- **6 adhésions** sont liées à une prestation inexistante : c'est le même nombre et le même critère (validité depuis le début du contrôle) qu'en L2.
- En L2, aucune de ces personnes n'avait de participation depuis le 01/09/2026, si bien qu'elles n'apparaissaient dans aucun lot. Elles sont désormais **toutes visibles** dans la liste native : 4 ont encore une inscription active, **2** n'ont ni fréquentation ni inscription.
- Les 6 familles concernées voient la mention « À vérifier (intégrité) ».
- **Aucune réparation.**

### C. Périmètre historique

- **Sans date de départ** (cas de la copie réelle) : début du contrôle au 01/09/2026, soit le début de la période de l'unité par défaut, le comportement par défaut documenté en L2.
- **Avec la date de départ du 01/09/2025** (injectée par une vue TEMP, sans écriture) : **447 familles** sont signalées (+25). 63 lignes portent un historique non couvert, et les 6 anomalies d'intégrité sont inchangées.

### D. Cohérence des trois moteurs, janvier 2027

Individus ayant au moins une participation non couverte en janvier 2027 :

| Moteur | Individus |
|---|---|
| Liste native (mode présents) | **108** |
| Contrôle de facturation du lot de janvier | **108** |
| Synthèse Connecthys (demandes virtuelles) | **108** |

Les trois ensembles sont **identiques**, sans aucun écart. Ce nombre recoupe les 108 renouvellements relevés en L3 et L5.

### E. Performance

Liste globale : **0,12 s**, **12 SELECT** pour 1 363 lignes et 1 106 entrées. La copie privée porte des index locaux ; en production MySQL, le volume lu est celui du contrôle de facturation, déjà qualifié.

## 6. Points d'attention

- **Davantage de familles signalées (+48, voire +73 avec la date de départ).** C'est l'effet attendu de la correction : ce sont de vrais manquants, jusque-là masqués.
- **Inscriptions jamais clôturées.** La liste native ne regarde pas la fréquentation. Un enfant inscrit mais absent depuis longtemps reste « manquant ». Le mode « présents » et la facturation, eux, ne regardent que les participations.
- **Précision dans les libellés** (« (expirée le …) », « (N participation(s) non couverte(s) …) »). Elle apparaît aussi dans le champ de fusion `COTISATIONS_MANQUANTES` et sur Connecthys. Le contenu est plus informatif, mais le texte des courriers change.
- **Fiche individu.** Le libellé inclut désormais le prénom (« Adhésion de Jean »), comme dans la fiche famille.
- **Anomalies d'intégrité.** Elles restent à traiter manuellement : il faut décider, pour chacune, si la prestation doit être ressaisie ou l'adhésion corrigée.
- **L7** (marqueur « adhésion à vérifier » dans la sélection de facturation) reste à faire.

## Addendum — suite complète SQLite après L6

| Suite | Tests | Échecs | Erreurs | Ignorés | Échecs attendus |
|---|---|---|---|---|---|
| Base `wx` 4eaaf4c8 | 3 320 | 1 | 4 | 131 | 0 |
| Après L4 | 3 421 | 1 | 4 | 141 | 2 |
| L6, 1re exécution | 3 442 | 1 | **24** | 142 | 0 |
| **L6 après correctif** | **3 443** | **1** | **4** | 142 | **0** |

- **1re exécution : 20 erreurs nouvelles.** Elles touchaient `test_vanilla_facture_prestation_sans_activite` (5 tests, doublés par l'erreur de nettoyage), `test_ui432k_pdf_processus` (6) et `test_ui432k_pdf_lot` (1).
- **Cause :** dans ces bases de test, les tables d'adhésion n'existent pas. L'ancienne liste ignorait l'erreur SQL, alors que le moteur commun levait une exception. Cette exception remontait par `UTILS_Infos_individus`, puis `UTILS_Facturation.Facturation()`, jusqu'à la génération des factures et des PDF. C'était un risque bloquant en production.
- **Correctif :** comportement non bloquant mais signalé (§1, Garanties), couvert par le test `test_panne_de_lecture_jamais_bloquante_mais_signalee`.
- **Après le correctif :**
  - **mêmes 5 échecs et erreurs d'environnement** qu'au départ, test par test ;
  - **aucune régression** ;
  - **plus aucun échec attendu** : les 2 marqueurs L6 sont levés ;
  - le *segmentation fault* à la sortie (code 139) après les tests Mailjet se reproduit à l'identique (incident indépendant documenté).
- **Qualification MySQL 5.7.44 et MariaDB 11.8.6** rejouée après le correctif : 55/55 chacune.

REPRISE=PASS

## Reprise

- Patch hors dépôt : `F:\Dev\Noethys-SL-qualif-bdd\L6_worktree.patch`.
- Journaux : `qualif-*-2249*.log`, `qualif-*-2250*.log`, `suite-complete-sqlite-L6.log`.
- Rejeu : `F:\Dev\Noethys-SL-Audit-PRIVE-2026-12-14\recette_L6_sortie.txt`.
