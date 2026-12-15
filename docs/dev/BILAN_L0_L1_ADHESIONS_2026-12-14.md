# Bilan des lots L0 et L1 — contrôle des adhésions (14/12/2026)

**Statut : livré pour revue. Rien n'est commité ni poussé, et aucun comportement fonctionnel n'est modifié. L2 n'est pas engagé.**

- Plan : [PLAN_CORRECTION_ADHESIONS_2026-12-14.md](PLAN_CORRECTION_ADHESIONS_2026-12-14.md). Arbitrages D1 à D5 du 14/12/2026.
- Audit : [AUDIT_ADHESIONS_FACTURATION_2026-12-14.md](../diagnostics/AUDIT_ADHESIONS_FACTURATION_2026-12-14.md).

## 1. Cadre de travail

- **Arbre de travail isolé :** `F:\Dev\Noethys-SL-L0L1-2026-12-14`, en *detached HEAD* sur `wx` @ `4eaaf4c8` (`git worktree add --detach`).
  - **Aucune branche n'a été créée.** AGENTS.md interdit toute branche supplémentaire, et l'isolement demandé est obtenu par l'arbre de travail lui-même.
  - Les branches `wx`, `main` et `qt` ne sont pas modifiées.
- **Fichiers ajoutés** (tous nouveaux, aucun fichier existant modifié) :
  - `noethys/Utils/UTILS_Adhesions_couverture.py` (L1) ;
  - `tests/test_noethys_sl_adhesions_couverture.py` (L1, SQLite) ;
  - `tests/test_noethys_sl_adhesions_couverture_mysql.py` (L1, MySQL et MariaDB) ;
  - `tests/test_noethys_sl_adhesions_persistance.py` (L0) ;
  - `docs/diagnostics/recette_L1_copie_reelle.py` (recette sur la copie, lecture seule) ;
  - le présent bilan.
- **Portabilité vers main et qt :** le module L1 est un fichier **nouveau**. Il n'utilise que des utilitaires présents à l'identique sur les trois branches : `_en_date`, `_liste_sql`, `_lire_sur_connexion`, `GestionDB.DB(pooling=False)`. Il sera repris sans conflit.

## 2. L0 — recette de référence (`test_noethys_sl_adhesions_persistance.py`)

Résultat : **16 tests**, soit 5 gardes vertes et **11 échecs attendus**. Pour chaque échec attendu, on a vérifié qu'il échoue sur une **assertion métier** et non sur une erreur de harnais.

| Test | Cause (audit) | Lot qui doit le rendre vert | Message d'échec actuel |
|---|---|---|---|
| `test_lot_du_mois_suivant_propose_encore` | CR-1 | L2 (+L3) | `100 not found in set()` |
| `test_anomalie_anterieure_ne_masque_pas_le_mois_courant` | CR-1 | L2 | motif `premiere_participation_anterieure` présent |
| `test_changement_d_annee_conserve_l_anomalie_de_la_saison` | CR-8, D2 | L2 + L5 | début proposé 06/01/2027 au lieu de la saison |
| `test_le_signalement_nomme_les_enfants` | CR-2 | L2 | boîte « 1 situation(s)… » sans nom |
| `test_controle_actif_meme_si_cotisations_decochees` | CR-4 | L2 | aucun message |
| `test_creation_aux_dates_de_l_unite_de_saison_et_a_son_tarif` | CR-6, D4 | L3 | unité glissante, montant de l'unité 11 |
| `test_transition_calendaire_vers_saison_chevauchement_admis` | D5 | L3 | dates glissantes au lieu de la saison |
| `test_adhesion_d_un_autre_type_exige_empeche_une_double_adhesion` | CR-5 | L2/L3 | proposition émise |
| `test_adhesion_familiale_exigee_empeche_une_double_adhesion` | CR-5 | L2/L3 | proposition émise |
| `test_adhesion_individuelle_ne_couvre_pas_le_frere` | D3 | L6 | famille absente de la liste |
| `test_adhesion_qui_expire_bientot_n_est_pas_manquante` | D3 | L6 | adhésion « attention » listée manquante |

Gardes qui doivent rester vertes à chaque lot :
- l'émission d'une facture ne change pas le contrôle ;
- le contrôle n'écrit rien ;
- une réservation future n'est jamais financée ;
- une participation couverte ne donne aucune proposition ;
- avant expiration, rien n'est proposé (transition).

Règle de gestion des tests : chaque lot retire le marqueur `expectedFailure` des tests qu'il corrige. Un « succès inattendu » fait échouer la suite, ce qui empêche une correction silencieuse ou partielle.

## 3. L1 — règles communes, en lecture seule (`UTILS_Adhesions_couverture.py`)

API (aucun appelant existant n'est encore branché) :

- `CouvertureParticipations(depuis, jusqu_a, activites, IDcompte_payeur, individus)`
  - Chaque participation est contrôlée **à sa propre date** (D2).
  - Statuts : `couverte`, `expiree`, `a_venir`, `absente`, `indeterminee`, `non_soumise`.
  - Une participation est couverte par une cotisation d'un **type exigé pour l'activité** (`cotisations_activites`), portée par l'individu, par la famille du payeur (type famille) ou par la personne morale titulaire.
  - **Une adhésion individuelle ne couvre jamais un autre membre de la famille** (D3).
  - Les bornes de dates sont **obligatoires**. Le module ne contient ni date ni montant inscrits en dur.
- `AnomaliesAdhesion(...)`
  - Une anomalie par titulaire et par **période due**. La période due est l'unité à dates fixes qui contient la date de la participation : l'unité par défaut, sinon la plus récente.
  - Le **montant vient du paramétrage** de l'unité (D4).
  - Une participation déjà facturée **reste** une anomalie.
  - Motifs possibles : `unite_periode_absente`, `titulaire_ambigu`, `dates_cotisation_illisibles`.
- `EtatFinancierAdhesions(ids)` : `sans_prestation`, `non_facturee`, `facturee_non_reglee`, `reglee`, `gratuite`, `prestation_introuvable`. Cet état est **séparé** de la couverture (I4).
- `UniteContenant(parametrage, type, date)` : prépare L3. Les périodes viennent des unités existantes, sans nouveau paramètre.

**Performance (BUG-007) :** une connexion `pooling=False` par appel et **7 SELECT constants**, quel que soit le volume. Le test vérifie l'égalité du nombre de requêtes entre 40 et 8 400 participations.

### Résultats

| Recette | Résultat |
|---|---|
| SQLite, `test_noethys_sl_adhesions_couverture` | **17/17 OK** |
| MySQL 5.7.44 local jetable (`qualifier.ps1`) | **26/26 OK, 0 ignoré** : 4 tests L1 (dont parité stricte avec SQLite, `ONLY_FULL_GROUP_BY` actif) et 22 tests MySQL existants (échéances, facturation, concurrence entre postes, inscriptions) |
| MariaDB 11.8.6 local jetable (version de la production) | **26/26 OK, 0 ignoré** |
| Copie réelle isolée, `mode=ro` (`recette_L1_copie_reelle.py`) | Voir ci-dessous |

Sur la copie réelle, en lecture seule, sur le périmètre D1 (depuis le 01/09/2025) :
- **41 579 participations**, 7 SELECT, couverture calculée en 0,36 s, anomalies en 0,41 s.
- **Saison 2026-2027 :** 12 titulaires `absente` et 10 `expiree`, tous avec des consommations déjà facturées. C'est **identique** aux chiffres de l'audit (12 certains, 10 probables).
- **Saison « Sports / 2025-2026 » :** 42 anomalies, dont 11 absentes, 17 expirées et 14 `a_venir` (adhésion qui commence après la participation). Ce sont les 41 cas de l'audit, à une définition près : les couvertures partielles y sont désormais qualifiées précisément.
- **Diagnostic étendu** depuis 2016 : 229 442 participations, toujours 7 SELECT, 3,3 s. Le diagnostic historique peut donc être élargi sans peser sur la facturation quotidienne.
- **État financier** des 553 adhésions valides après le 01/09/2026 : 536 réglées, 8 facturées non réglées, 2 gratuites, 1 non facturée, et **6 dont la prestation est introuvable**. Ce dernier point est un **nouveau constat** : l'adhésion pointe vers une prestation supprimée, ce qui relève de l'anomalie de rattachement prévue dans la mission. Les 6 cas sont à examiner par un humain ; rien n'a été corrigé.

### Non-régression

- Suites ciblées (`adhesions*`, `facturation*`, `audit_cotisations*`, `vanilla_facture*`, `master_sql_strict*`) : **OK**.
- `test_connecthys*` : 1 échec, **identique sur la base 4eaaf4c8 non modifiée**. Il tient à l'environnement : un sous-processus ne trouve pas `_garde_reseau`.
- Suite complète SQLite : voir la section 5.

## 4. Point à arbitrer avant L2 : traduction de D1 sans réglage caché

Le périmètre initial est le 01/09/2025 et L1 l'accepte en paramètre. Reste à savoir **d'où L2 tire cette date**, sans réglage technique caché et sans date en dur.

Options, en réutilisant l'existant :

- **(a) Recommandée :** début de la plus ancienne unité à dates fixes du type d'adhésion **dont la période contient une participation non couverte non régularisée**, avec un plancher. Le plancher est la date de début de la première **unité de saison** reconnue, aujourd'hui « Sports / 2025-2026 », qui commence le 01/09/2025.
  - Inconvénient : le plancher reste une interprétation du paramétrage. Une unité ancienne recréée par erreur élargirait le périmètre.
- **(b)** Une mention visible dans la fenêtre **existante** du type de cotisation, à côté du choix « activités associées » déjà propre à Noethys-SL : « Contrôler les adhésions à partir du … ». C'est explicite et modifiable par un humain, mais c'est un réglage visible de plus.
- **(c)** Le début de la période de l'unité **précédant** l'unité par défaut, soit aujourd'hui 2025-2026. À rejeter : le périmètre glisserait chaque saison et les anomalies 2025-2026 disparaîtraient en septembre 2027, ce qui contredit le principe de persistance.

## 5. Suite complète et environnement

- **Suite complète SQLite sur l'arbre L0/L1 :** 3 357 tests, 1 échec et 4 erreurs, 137 ignorés, 11 échecs attendus. Puis *segmentation fault* à la fermeture de l'interpréteur, après le module `test_vanilla_mailjet_progress_lifecycle`.
- **Échecs et erreurs :**
  - `test_audit_reseau_connecthys` (arrêt local) ;
  - deux tests `test_master_imports` (Excel) ;
  - `test_vanilla_recette_menus` (import CSV) ;
  - `test_connecthys_ui3c1_reconciliation`.
- **Comparaison avec la base non modifiée :** voir l'addendum en fin de document.
- **Serveurs de qualification**, hors dépôt, dans `F:\Dev\Noethys-SL-qualif-bdd\` :
  - binaires officiels à empreinte vérifiée : MySQL 5.7.44 `aed661fe…` (identique à la CI) et MariaDB 11.8.6 `98cb8429…` (liste officielle `sha256sums.txt`) ;
  - environnement Python 3.10 dédié `venv310` avec `mysqlclient` 2.3.2 ;
  - script `qualifier.ps1` : 127.0.0.1 seulement, base aléatoire détruite après usage, répertoire de données supprimé ;
  - journaux `qualif-*.log`.
- **Données privées :** `F:\Dev\Noethys-SL-Audit-PRIVE-2026-12-14\` (copie SQLite, sorties nominatives). Rien de nominatif dans le dépôt.

## 6. Prochaine étape proposée (sur validation)

L2, avec une boîte nominative dans la fenêtre existante. Le contrôle s'appuiera sur L1 et restera actif même sans « Cotisations ». La trace sera inscrite dans l'historique en catégorie 42, sans aucun blocage. On retirera les marqueurs des 5 tests L2.

Préalable : l'arbitrage du § 4.

## Addendum — comparaison de la suite complète avec la base

| Suite SQLite complète | Tests | Échecs | Erreurs | Ignorés | Échecs attendus |
|---|---|---|---|---|---|
| Base `wx` 4eaaf4c8 non modifiée | 3 320 | 1 | 4 | 131 | 0 |
| Arbre L0/L1 | 3 357 (+37 : 17 L1 + 4 L1 MySQL + 16 L0) | 1 | 4 | 137 (+6) | 11 (L0) |

- **Les 5 échecs et erreurs sont identiques**, test par test, dans les deux exécutions. Ils sont préexistants et liés à l'environnement local : imports Excel et CSV, arrêt de processus, sous-processus sans `tests` dans le chemin.
- **Écart d'ignorés (+6) :** il correspond aux 4 tests L1 MySQL et aux tests L0 non exécutables hors serveur. Les tests MySQL ont été exécutés à part (§ 3).
- **Aucune régression introduite par L0/L1.**
- Le *segmentation fault* survient à la fermeture de l'interpréteur, après les tests Mailjet, qui laissent des fils d'exécution actifs. Il n'est pas imputable aux fichiers ajoutés, puisque la liste des résultats est identique. **À instruire séparément.**

REPRISE=PASS : arbre de travail, journaux et bilan sur disque persistant `F:`. Aucun commit ni push. Reprise possible par `git -C F:\Dev\Noethys-SL-L0L1-2026-12-14 status`.
