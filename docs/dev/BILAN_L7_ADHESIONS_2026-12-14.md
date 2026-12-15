# Bilan du lot L7 — ergonomie de la liste de facturation (15/12/2026)

**Statut : livré pour revue. Rien n'est commité ni poussé, la production n'est pas touchée.**

Arbre de travail : `F:\Dev\Noethys-SL-L0L1-2026-12-14` (*detached HEAD* sur `wx` @ `4eaaf4c8`, aucune branche créée). Plan : [PLAN_CORRECTION_ADHESIONS_2026-12-14.md](PLAN_CORRECTION_ADHESIONS_2026-12-14.md). Bilan consolidé des lots L0 à L7 : [BILAN_CONSOLIDE_ADHESIONS_L0_L7_2026-12-15.md](BILAN_CONSOLIDE_ADHESIONS_L0_L7_2026-12-15.md).

## 1. Indicateur « Adhésion à régulariser » dans la liste de facturation existante

Écran : génération des factures, page de sélection (`OL_Factures_generation_selection`). Aucun nouvel écran, menu ni paramètre.

- **Nouvelle colonne « Adhésion à régulariser »**, à droite de « Dû total ». Une ligne de facture = un compte payeur ; la colonne nomme **chaque personne concernée une seule fois**, avec ses catégories fusionnées :
  - exemple : « DUPUIS Jean : expirée, non facturée ; DUPUIS Tom : manquante ».
- **Pastille** : rouge si la couverture fait défaut ou doit être vérifiée ; orange si la couverture existe et seul le suivi (facturation, règlement, anticipation) reste à faire.
- **Catégories distinctes** :

  | Catégorie | Signification | Source (moteur commun) |
  |---|---|---|
  | manquante | aucune adhésion valable aux dates des participations (ou adhésion commençant après) | `ControleLot` : statut `absente` / `a_venir` |
  | expirée | adhésion échue aux dates des participations | statut `expiree` |
  | à vérifier | titulaire ambigu, payeur indéterminable, dates illisibles, unité absente… | statut `indeterminee` et `a_verifier` |
  | anomalie d'intégrité | adhésion liée à une prestation introuvable (rien n'est réparé) | `_lire_integrite` |
  | non facturée | adhésion couvrante dont la prestation n'est pas facturée et **n'est pas dans ce lot** ; ancienne cotisation non facturée (L5) non intégrée | `EtatFinancierAdhesions`, `cotisations_anterieures` |
  | non réglée | adhésion couvrante facturée, non soldée | `EtatFinancierAdhesions` |
  | période facturée à l'avance non couverte | réservations futures facturées à l'avance, rien n'est encore dû | groupes `futures` (L3) |

- **Une alerte par personne** et par compte, quelles que soient le nombre d'activités, de périodes ou de catégories. Une adhésion créée dans ce lot, ou une ancienne cotisation intégrée sur choix explicite, n'est plus signalée.
- **Accès au dossier** (menu contextuel existant de la liste, deux entrées ajoutées) :
  - « Ouvrir la fiche famille » (droit `familles_fiche/consulter` vérifié) ;
  - « Détail des adhésions à régulariser » : une ligne par personne, puis proposition d'ouvrir la fiche famille.
  - La barre de recherche existante filtre aussi sur cette colonne (ex. : taper « expirée »). Impression et exports Texte/Excel l'incluent.
- **Contrôle indisponible** (panne au moment de l'aperçu, poursuite décidée par l'opérateur) : chaque ligne porte « Contrôle des adhésions indisponible », jamais une colonne vide.
- **Performances** : l'indicateur est calculé **uniquement** à partir du contrôle déjà effectué avant l'aperçu (`DLG_Factures_generation._controle_cotisations`). Aucune requête, aucune connexion supplémentaire (test avec `GestionDB.DB` interdit). Le contrôle de lot gagne au plus **2 SELECT constants** (état financier des adhésions couvrantes), sur la même connexion.
- **Correctif associé (trace L2)** : après création d'adhésions dans le lot, la synthèse conservée est celle de la relecture. Une personne régularisée dans ce lot n'est plus tracée « Factures émises malgré une adhésion à régulariser » (catégorie 42).

## 2. Compléments issus de L6 (listes natives et informations vues par les familles)

### 2.1 Inscriptions actives sans fréquentation

- La lecture des participations de la liste native (une seule, déjà existante) est étendue aux réservations à venir. Chaque ligne (famille, individu, activité) porte `frequentation` : vrai si l'inscrit a fréquenté **ou réservé** l'activité depuis le début du contrôle.
- Une ligne en anomalie **sans participation non couverte et sans aucune fréquentation** est une situation administrative (inscription probablement non clôturée), désormais libellée : « … (expirée le 31/08/2026, inscription active sans fréquentation depuis le 01/09/2026) ».
- Elle reste visible dans la liste interne « Cotisations manquantes » et les fiches, pour suivi. **Aucune inscription n'est modifiée ni clôturée automatiquement.**

### 2.2 Ce que voient les familles

`GetListeCotisationsManquantes(..., destinataire="familles")` (paramètre optionnel ajouté en fin, défaut `"interne"` : appels existants inchangés) est utilisé par :
- `UTILS_Infos_individus` : champ de fusion `{COTISATIONS_MANQUANTES}` des courriers, courriels et factures ;
- `UTILS_Portail_synchro` : liste publiée sur Connecthys.

N'y figurent que les adhésions **actuellement** absentes, expirées ou pas encore commencées, pour un inscrit qui fréquente ou a réservé. Jamais :
- les anomalies d'intégrité (techniques, internes) ;
- les situations « à vérifier » ;
- les inscriptions sans fréquentation ;
- les anomalies seulement passées (couverture régularisée depuis, à traiter en interne) ;
- les décomptes « N participation(s) non couverte(s) », qui ressembleraient à une dette certaine.

Libellés factuels : « Adhésion annuelle de Jean (expirée le 31/08/2026) », « … (commence le 01/01/2027) ».

**Aucun envoi réel de courrier pendant les tests** : les tests L7 et le rejeu appellent uniquement `GetListeCotisationsManquantes` et le moteur commun ; aucun ne passe par `UTILS_Envoi_email`, `DLG_Mailer`, SMTP ou Mailjet. Les deux branchements « familles » (`UTILS_Infos_individus`, `UTILS_Portail_synchro`) sont vérifiés par lecture de source, sans exécuter d'envoi ni de synchronisation. Précision : `tests/_garde_reseau.py` protège la base de données (profil redirigé, MySQL interdit) mais **ne bloque pas** SMTP ni Mailjet ; l'absence d'envoi repose ici sur le fait qu'aucune fonction d'envoi n'est appelée.

## 3. Fichiers

| Fichier | Modification |
|---|---|
| `noethys/Utils/UTILS_Adhesions_couverture.py` | `ControleLot` : `financier`, `comptes_individus` ; `SituationAdhesionsInscrits` : `frequentation` ; `SansFrequentation`, `VisibleFamilles` |
| `noethys/Utils/UTILS_Adhesions_echeances.py` | `SyntheseAnomalies` : statuts, motifs à vérifier, rattachement aux comptes ; `IndicateursFacturation`, `CATEGORIES_INDICATEUR` |
| `noethys/Dlg/DLG_Factures_generation.py` | contrôle conservé avec état financier et noms ; synthèse relue après création |
| `noethys/Dlg/DLG_Factures_generation_selection.py` | transmet le contrôle existant à la liste |
| `noethys/Ol/OL_Factures_generation_selection.py` | colonne, pastille, deux entrées du menu contextuel |
| `noethys/Utils/UTILS_Cotisations_manquantes.py` | `destinataire`, marqueur « sans fréquentation » |
| `noethys/Utils/UTILS_Infos_individus.py`, `UTILS_Portail_synchro.py` | `destinataire="familles"` |
| `tests/test_noethys_sl_adhesions_l7.py` (nouveau) | 21 tests |
| `tests/test_noethys_sl_adhesions_l6.py` | 3 scénarios complétés par une réservation (inscrits qui fréquentent) ; contrat de signature : 4 paramètres historiques inchangés + `destinataire` optionnel |
| `tests/test_noethys_sl_adhesions_couverture_mysql.py` | + parité MySQL/MariaDB/SQLite de L7 |
| `docs/diagnostics/recette_L7_copie_reelle.py` (nouveau) | rejeu lecture seule |

Tests L6 complétés, **sans affaiblissement** : leurs assertions sont inchangées ; les scénarios « inscrit sans aucune réservation » relèvent désormais de la nouvelle règle, testée à part (`FrequentationTests`, `VisibleFamillesTests`).

## 4. Qualification

| Contrôle | Résultat |
|---|---|
| Tests L7 (nouveaux) | 21/21 |
| Tests adhésions (`test_noethys_sl_adhesions*`, 295) | OK (18 ignorés : MySQL) |
| Tests facturation (`test_noethys_sl_facturation*`) | 24/24 (9 ignorés : MySQL) |
| Tests Connecthys / portail | identiques à la base (1 échec d'environnement préexistant `test_connecthys_ui3c1_reconciliation`, sous-processus sans `_garde_reseau`) |
| MySQL 5.7.44 (7 modules) | **56/56** — `qualif-mysql57-20261215-052545.log` |
| MariaDB 11.8.6 (7 modules) | **56/56** — `qualif-mariadb118-20261215-052627.log` |
| Suite complète SQLite | 3 465 tests, aucune régression imputable (addendum) |

## 5. Rejeu sur la copie réelle de Pêle-Mêle (lecture seule, agrégats)

Copie isolée `pelemele_audit.sqlite` ouverte en `mode=ro` ; empreinte SHA-256 identique avant et après. Sortie : `F:\Dev\Noethys-SL-Audit-PRIVE-2026-12-14\recette_L7_sortie.txt`. Date de départ 01/09/2025 simulée par vue temporaire (comme L5).

### A. Indicateur de la liste de facturation

| Lot | Comptes du lot | Comptes signalés (rouges) | Personnes | Catégories | Doublons |
|---|---|---|---|---|---|
| ALSH octobre (déjà émis), au 14/12 | 136 | 25 (23) | 28 | manquante 20, expirée 5, non réglée 3, non facturée 1 | 0 |
| ALSH novembre (lot 157), au 01/12 | 97 | 13 (11) | 13 | manquante 11, non réglée 3 | 0 |
| Toutes activités, novembre | 274 | 30 (26) | 30 | manquante 14, expirée 12, non réglée 5 | 0 |
| ALSH décembre facturé en janvier (hyp.) | 102 | 14 (13) | 15 | manquante 13, expirée 1, non réglée 2 | 0 |
| ALSH janvier 2027 (hyp., au 03/02) | 91 | 78 (78) | 104 | expirée 96, manquante 10, non réglée 1 | 0 |

- Au plus 2 personnes par compte ; jamais deux fois la même personne.
- Contrôle de lot : 0,21 à 0,29 s, **16 SELECT quel que soit le lot** ; indicateur : ≤ 1 ms, 0 SELECT.
- Janvier 2027 : les 96 « expirées » sont les adhésions civiles 2026 échues au 31/12/2026 (constat de L3/L4).

### B. Les 575 lignes « expirées » de L6 : inscriptions non clôturées

| Statut actuel | Nature | Lignes |
|---|---|---|
| expirée | **inscription active sans fréquentation** | **574** |
| expirée | participations non couvertes | 12 |
| expirée | fréquente ou a réservé | 1 |
| absente | inscription active sans fréquentation | 62 |
| absente | participations non couvertes | 12 |
| absente | fréquente ou a réservé | 1 |
| indéterminée | inscription active sans fréquentation | 1 |

- Sur les 575 lignes expirées sans participation non couverte, **574 n'ont aucune fréquentation** depuis le 01/09/2026 : ce sont des inscriptions non clôturées, pas des anomalies liées à des participations.
- Au total **637 lignes** sans fréquentation (529 individus, 403 familles). Dernière participation connue : 2016 à 2023 : 246 ; 2024 : 145 ; 2025 : 120 ; 2026 : 20 ; jamais : 106.
- Par activité : Accueil de loisirs 477, Club ados 74, Mini-camps 9-11 ans 36, École multisports 24, Mini-camps 6-8 ans 15, Couture 9, autres 2.
- Le détail nominatif est **hors dépôt** : `F:\Dev\Noethys-SL-Audit-PRIVE-2026-12-14\L7_inscriptions_sans_frequentation.tsv`. Rien n'est clôturé automatiquement : la clôture des inscriptions reste une décision administrative.

### C. Informations vues par les familles

- Liste interne : 422 familles (dont 5 avec une seule anomalie d'intégrité), 565 libellés — inchangé depuis L6.
- Liste « familles » (courriers, Connecthys) : **23 familles, 24 libellés** (13 adhésions absentes, 11 expirées).
- Libellés publics contenant « intégrité », « introuvable », « à vérifier », « participation » ou « sans fréquentation » : **0** ; intégrité exposée : **0**.

### D. Cohérence (janvier 2027, ALSH)

Liste native en mode présents : 101 individus non couverts ; indicateur de facturation : 103. Les **2 écarts** sont des personnes couvertes en janvier mais qui gardent des participations non couvertes depuis septembre : l'indicateur, comme la boîte L2, conserve l'historique jusqu'à régularisation ; le mode présents ne regarde que janvier. Aucun écart dans l'autre sens.

## 6. Points d'attention

- **Courriers et Connecthys beaucoup plus sobres** : 23 familles au lieu de 374 avant L6 (422 en interne). Les familles dont l'enfant ne fréquente plus ne reçoivent plus « cotisation manquante ». C'est l'objectif, mais c'est un changement visible.
- **Inscriptions non clôturées** : 637 lignes, 403 familles. Une campagne de clôture (manuelle) assainirait la liste interne et les statistiques d'inscrits ; elle n'est pas faite par ce lot.
- **« Non réglée »** : l'indicateur signale une adhésion facturée non soldée, même si la facture est récente. C'est un suivi (pastille orange), pas une anomalie de couverture.
- **Report vers `main` et `qt`** : `OL_Factures_generation_selection.py`, `DLG_Factures_generation*.py`, `UTILS_Cotisations_manquantes.py`, `UTILS_Infos_individus.py` et `UTILS_Portail_synchro.py` existent aussi sur ces branches ; le report sera à qualifier séparément (invariant de non-régression AGENTS.md).

## Addendum — suite complète SQLite après L7

| Suite | Tests | Échecs | Erreurs | Ignorés | Échecs attendus |
|---|---|---|---|---|---|
| Base `wx` 4eaaf4c8 (14/12) | 3 320 | 1 | 4 | 131 | 0 |
| Après L6 | 3 443 | 1 | 4 | 142 | 0 |
| **Après L7** | **3 465** | **2** | **4** | 143 | **0** |

- Les 4 erreurs et l'échec `test_connecthys_ui3c1_reconciliation` sont les mêmes qu'à la base, test par test.
- **Nouvel échec `test_noethys_sl_accueil_compact…test_four_headings_align_and_connecthys_fits_the_body`** (« 997 not less than or equal to 768 ») : **reproduit à l'identique sur la base `4eaaf4c8` non modifiée** (arbre principal `F:\Dev\Noethys-SL-Audit-20261214-113547`) le 15/12/2026. Il dépend de la géométrie d'affichage du poste ; aucun fichier de l'accueil n'est touché par le chantier. Non imputable à L7.
- *Segmentation fault* à la sortie (code 139) après les tests Mailjet : inchangé.
- **Aucune régression imputable à L7.**

REPRISE=PASS

## Reprise

- Patch hors dépôt : `F:\Dev\Noethys-SL-qualif-bdd\L7_worktree.patch` (et liste des fichiers nouveaux `L7_fichiers_nouveaux.txt`).
- Journaux : `qualif-mysql57-20261215-052545.log`, `qualif-mariadb118-20261215-052627.log`, `suite-complete-sqlite-L7.log`.
- Rejeu : `F:\Dev\Noethys-SL-Audit-PRIVE-2026-12-14\recette_L7_sortie.txt`.
