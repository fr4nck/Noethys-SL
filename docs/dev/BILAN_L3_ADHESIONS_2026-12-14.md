# Bilan du lot L3 — création sur les unités à dates fixes, transition et facturation anticipée (14/12/2026)

**Statut : livré pour revue. Rien n'est commité ni poussé, la production n'est pas touchée et L5 n'est pas engagé.**

Arbre de travail : `F:\Dev\Noethys-SL-L0L1-2026-12-14` (*detached HEAD* sur `wx` @ `4eaaf4c8`, aucune branche créée). Références : [plan](PLAN_CORRECTION_ADHESIONS_2026-12-14.md), [bilan L0/L1](BILAN_L0_L1_ADHESIONS_2026-12-14.md), [bilan L2](BILAN_L2_ADHESIONS_2026-12-14.md).

## 1. Règles livrées

### 1.1 Deux modes, choisis par le paramétrage existant (aucun nouveau réglage)

- **Mode « périodes »** : il s'applique si l'unité **par défaut** du type d'adhésion par défaut est à **dates fixes**. C'est le cas de Pêle-Mêle, avec l'unité « 2026-2027 », du 01/09/2026 au 31/08/2027. Ses règles sont décrites en 1.2.
- **Mode « durée glissante »** : il s'applique si l'unité par défaut est à durée. Le moteur historique est **strictement inchangé**, y compris les protections **BUG-007** (charge bornée, cache des titulaires) et **BUG-009** (borne annuelle, motif « participation antérieure »). Leur révision est prévue en L5. Les deux tests de persistance propres à ce mode restent en échec attendu, rattachés explicitement à **L5**.

### 1.2 Mode « périodes »

- **Une proposition au plus par titulaire et par période d'unité.** La période est celle de l'unité à dates fixes qui **contient la date de la participation**. Chaque participation est vérifiée à sa propre date, même si le lot couvre plusieurs périodes.
- **En cas de transition**, si plusieurs unités contiennent la date, on retient par ordre de priorité :
  1. une unité qui suit le **même cycle** que l'unité par défaut (mêmes jour et mois de début et de fin : saison 01/09–31/08, année civile…) ;
  2. à défaut, l'unité par défaut ;
  3. à défaut, la plus récente.
- C'est donc générique : une association à l'année civile obtient des adhésions à l'année civile, sans rien de propre à Pêle-Mêle dans le code.
- **Dates et tarif** : ceux de l'unité. Aucun prorata, aucun montant inscrit dans le code. Sans tarif paramétré, la situation est classée « à vérifier » avec le motif `tarif_absent`, et rien n'est créé.
- **Pas de proposition** si la participation est déjà couverte, quelle que soit l'adhésion exigée : individuelle, familiale, de structure, d'un autre type, ou glissante encore valable.
- **Adhésions existantes préservées.** Le chevauchement avec une ancienne période est **admis** : par exemple « 2026 » calendaire et saison 2026-2027.
- **Contrôles faits de nouveau sous verrou**, à la création (`CreerAdhesion(..., periode_imposee=...)`) :
  - la participation déclenchante est-elle toujours non couverte ? Le contrôle est relu **dans la transaction** avec les règles communes ;
  - le **doublon exact** est refusé ;
  - une **adhésion future chevauchante** est laissée à vérifier ;
  - une période verrouillée bloque la création ;
  - la preuve de participation est revérifiée.
- **Catégories :**

  | Catégorie | Déclenchement | Cochée par défaut |
  |---|---|---|
  | `courante` | participation non couverte dans le lot | oui |
  | `anterieure` | uniquement des participations passées avant le lot (saison ou mois passés) : régularisation | **non**, validation humaine explicite |
  | `anticipee` | uniquement des séances **futures déjà facturables** du lot (une prestation existe) | **non**, validation humaine explicite |

- **Réservation future sans prestation : jamais de proposition.** Elle est seulement signalée.
- **Annulation ou modification après l'aperçu :** l'empreinte change, l'exécution est refusée et l'aperçu doit être relancé. Sous verrou, `participation_modifiee` est également contrôlé.
- **Date de la prestation** : la dernière date facturable du lot, comme aujourd'hui. Le filtre BUG-009 (`_ConditionCotisationsAnnee`) l'inclut donc dans le lot, ce que vérifie un test. Les factures historiques ne sont jamais touchées.

### 1.3 Affichage (boîte et liste de choix existantes)

- La boîte « Adhésions à régulariser » comporte **deux sections** :
  - **ADHÉSIONS MANQUANTES** (participations passées) ;
  - **PÉRIODES FUTURES NON COUVERTES** (facturation anticipée, « rien n'est encore dû »), avec le nombre de réservations et le nombre de celles déjà facturées à l'avance.
- **Signalement explicite** si aucune date de départ fixe n'est saisie : « ATTENTION : aucune date de départ fixe… les participations antérieures au JJ/MM/AAAA ne sont pas contrôlées… ». Il en va de même pour une date illisible ou enregistrée deux fois.
- **Liste de choix** : chaque ligne indique le nom, le tarif, l'unité et les dates. Le libellé porte `[période passée, à valider]` ou `[facturation anticipée, à valider]`. Seules les propositions courantes sont pré-cochées. La sélection se fait **par proposition** (titulaire + période), et non plus seulement par titulaire.
- **Trace** (catégorie 42, L2) : elle mentionne « proposition d'adhésion non retenue » pour chaque titulaire dont une proposition n'a pas été retenue.

## 2. Fichiers

| Fichier | Modification |
|---|---|
| `noethys/Utils/UTILS_Adhesions_couverture.py` | Participations futures (`avec_futures`), `IDinscription`, `avec_prestation`, `ModeCreation`, `UniteContenant` par cycle, libellé d'unité, groupes passé/futur |
| `noethys/Utils/UTILS_Adhesions_echeances.py` | `_proposer` aiguillé par mode ; `_proposer_periodes` (nouveau) ; `_proposer_creation` (historique) inchangé ; `Empreinte` + unité + catégorie ; `CleProposition` ; `Executer(selection_propositions=…)` ; présentation passé/futur et avertissement sur la date de départ |
| `noethys/Utils/UTILS_Adhesions.py` | `CreerAdhesion(..., periode_imposee=None)` : nouveau chemin. Le chemin historique est **identique**, seulement réindenté sous `else` (les 152 tests historiques passent) |
| `noethys/Dlg/DLG_Factures_generation.py` | Libellés, pré-sélection des seules propositions courantes, sélection par proposition, refus tracés |
| `tests/test_noethys_sl_adhesions_l3.py` (nouveau) | 17 tests obligatoires |
| `tests/test_noethys_sl_adhesions_couverture_mysql.py` | + création L3 sous verrou sur MySQL et MariaDB |
| `tests/test_noethys_sl_adhesions_persistance.py` | 3 marqueurs retirés (désormais obligatoires) ; 2 tests du mode glissant rattachés à L5 |
| `docs/diagnostics/recette_L3_copie_reelle.py` | Rejeu en lecture seule |

## 3. Qualification

| Recette | Résultat |
|---|---|
| SQLite : `adhesions*` (223), `facturation*` (24), `type_cotisation*` (38) | **OK**. Il reste 4 échecs attendus : 2 pour L5 (mode glissant) et 2 pour L6 (liste native) |
| `test_noethys_sl_adhesions_l3` | **17/17 OK** |
| **MySQL 5.7.44** local jetable | **39/39 OK, 0 ignoré**, dont la création L3 sous `GET_LOCK` / transaction InnoDB et la relance sans doublon |
| **MariaDB 11.8.6** local jetable | **39/39 OK, 0 ignoré** |
| Suite complète SQLite | Voir l'addendum |

**BUG-007.** En mode périodes, il faut **30 à 266 SELECT** par lot réel, sur **une** connexion, contre 462 à 1 070 pour le moteur historique sur les mêmes lots. Le coût dépend du nombre de propositions (résolution du titulaire mise en cache), et plus du nombre de participations.

## 4. Rejeu sur la copie réelle de Pêle-Mêle (lecture seule ; date de départ 01/09/2025 simulée)

| Lot | Propositions | Courantes | Antérieures (décochées) | Anticipées (décochées) | Périodes | Tarif | Doublons |
|---|---|---|---|---|---|---|---|
| ALSH novembre (157) | 12 | 7 | 5 | 0 | 2026-2027 ×7 ; 2025-2026 ×5 | 7,50 € | 0 |
| ALSH décembre (hyp., 14/12) | 16 | 5 | 9 | 2 | 2026-2027 ×7 ; 2025-2026 ×9 | 7,50 € | 0 |
| EMS facturé jusqu'au 31/08/2027 (hyp.) | 13 | 1 | 6 | 6 | 2026-2027 ×7 ; 2025-2026 ×6 | 7,50 € | 0 |
| Sport santé facturé à l'avance (hyp.) | 4 | 4 | 0 | 0 | 2026-2027 | 7,50 € | 0 |
| **ALSH janvier 2027 (hyp., 03/02/2027)** | **105** | **101** | 4 | 0 | **2026-2027 ×101** ; 2025-2026 ×4 | 7,50 € | **0** |

### Janvier 2027 : les « 101 propositions »

- Les 101 propositions courantes sont désormais des adhésions de **saison 2026-2027, du 01/09/2026 au 31/08/2027, à 7,50 €** (tarif de l'unité par défaut). Ce ne sont plus 101 adhésions glissantes de 12 mois à partir de janvier.
- Les 4 régularisations de la saison 2025-2026 sont proposées **décochées**.
- **Aucun doublon**, et **aucune** proposition dont la participation déclenchante serait déjà couverte.

### Rapprochement avec les 108 renouvellements de l'audit

Les 108 renouvellements correspondent aux personnes ayant au moins une participation dans la saison 2026-2027 **après la fin** de leur adhésion, toutes activités et tous mois de la saison confondus.

| | Personnes |
|---|---|
| Renouvellements de l'audit | 108 |
| Personnes proposées en janvier | 103 |
| **Communs** | **96** |
| Renouvellements **sans** participation ALSH ou Club ados en janvier 2027 (participations ultérieures ou sur d'autres activités) | 11 : proposés dans les lots où ils participent |
| Renouvellement **avec** participation en janvier mais non proposé | 1 : adhésion glissante valable jusqu'au 10/02/2027, donc janvier couvert. Proposé en février. C'est le cas « couvert ⇒ aucune proposition » |
| Proposés hors renouvellements | 7 : personnes **sans aucune adhésion** sur la saison (adhésion absente, pas expirée) |

Cela donne 108 = 96 + 11 + 1, et 103 = 96 + 7. L'écart est entièrement expliqué.

## 5. Ce qui reste à faire

- **Vigilance pour janvier 2027 :** déployer L3 avant la facturation de janvier, si la recette est validée. Sinon, la version installée (RC11.5) proposera 101 adhésions **glissantes** cochées.
- **Intégrité :** les 6 adhésions à prestation introuvable ne sont **pas réparées**. Elles restent identifiées par les règles communes, et leur affichage dans la liste native est prévu en L6.
- **L5 :** révision de BUG-009, à savoir l'exercice par unité de cotisation, les cotisations antérieures non facturées listées et incluses sur geste explicite, et le mode glissant persistant (2 tests en attente).
- **Lots entièrement futurs** (début de lot après la date du jour) : aucune proposition anticipée n'est possible, car aucune date comptable n'est à la fois dans le lot et passée. Ils sont seulement signalés, ce qui reste conforme au principe « pas de création sur une simple réservation ».

## Addendum — suite complète SQLite après L3

| Suite | Tests | Échecs | Erreurs | Ignorés | Échecs attendus |
|---|---|---|---|---|---|
| Base `wx` 4eaaf4c8 | 3 320 | 1 | 4 | 131 | 0 |
| Après L2 | 3 375 | 1 | 4 | 138 | 7 |
| **Après L3** | **3 393** | **1** | **4** | 139 | **4** |

- **Mêmes 5 échecs et erreurs d'environnement**, test par test : imports Excel et CSV, arrêt de processus Connecthys, sous-processus de réconciliation.
- **Aucune régression.**
- Le *segmentation fault* à la sortie (code 139), après les tests Mailjet, se reproduit à l'identique. C'est l'incident indépendant déjà documenté, non bloquant.

## Reprise

- Patch hors dépôt : `F:\Dev\Noethys-SL-qualif-bdd\L3_worktree.patch`.
- Journaux : `qualif-*-1710*.log`, `qualif-*-1711*.log`, `suite-complete-sqlite-L3.log`.
- Rejeu : `F:\Dev\Noethys-SL-Audit-PRIVE-2026-12-14\recette_L3_sortie.txt`, et le rapprochement nominatif par identifiants techniques `L3_rapprochement_janvier.tsv` (hors dépôt).

REPRISE=PASS
