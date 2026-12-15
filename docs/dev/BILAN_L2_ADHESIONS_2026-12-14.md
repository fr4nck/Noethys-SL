# Bilan du lot L2 — contrôle persistant et nominatif des adhésions en facturation (14/12/2026)

**Statut : livré pour revue. Rien n'est commité ni poussé, la production n'est pas touchée et L3 n'est pas engagé.**

- Arbre de travail : `F:\Dev\Noethys-SL-L0L1-2026-12-14`, en *detached HEAD* sur `wx` @ `4eaaf4c8`. Aucune branche n'a été créée (AGENTS.md).
- Références : [plan](PLAN_CORRECTION_ADHESIONS_2026-12-14.md), [bilan L0/L1](BILAN_L0_L1_ADHESIONS_2026-12-14.md), arbitrages du 14/12/2026 (D1 option B).

## 1. Ce qui change pour l'utilisateur

1. **Facturation collective et individuelle.** Le contrôle passe toujours par le même assistant, au passage à l'aperçu.
   - Le contrôle **s'exécute toujours**, même si la case « Cotisations » est décochée. Dans ce cas, aucune adhésion n'est créée ni facturée, et la boîte le dit.
   - Il couvre les personnes facturées sur **toutes** leurs activités soumises à adhésion, et pas seulement sur les activités cochées.
   - L'ancienne boîte anonyme « N situation(s)… » est remplacée par la **boîte existante**, devenue nominative. Elle s'intitule « Adhésions à régulariser » et comporte **une ligne par personne** :
     - le nom, et le cas échéant « pour » les membres d'une structure titulaire ;
     - les activités, fusionnées : pas de doublon pour une personne inscrite à plusieurs activités ;
     - la ou les périodes non couvertes, avec l'unité de cotisation concernée, par exemple `[2026-2027]` ;
     - le nombre de participations, dont celles déjà facturées ;
     - le motif : aucune adhésion, adhésion expirée le JJ/MM/AAAA, adhésion commençant le JJ/MM/AAAA, aucune unité ne couvre la période, titulaire ambigu, payeur indéterminable ;
     - les anomalies d'**intégrité** (adhésion liée à une prestation introuvable), sur une ligne distincte, sans aucune réparation.
   - L'en-tête rappelle la date de départ du contrôle et son origine : date saisie, ou comportement par défaut.
   - Au-delà de 25 personnes, le texte renvoie à l'historique, qui conserve la liste complète si l'on poursuit.
   - **Oui** poursuit la facturation, **Non** revient aux paramètres. Rien n'est bloqué (principe du 16/11/2026).
2. **Trace de la décision.** Après une émission **réussie**, une ligne d'historique est écrite par personne concernée dont le compte a été facturé dans ce lot.
   - Nouvelle catégorie **42** « Facturation émise malgré une adhésion à régulariser ».
   - Elle porte l'individu, la famille et l'`IDlot`, le texte de l'anomalie, et la mention « proposition d'adhésion non retenue » si l'opérateur a décoché la proposition.
   - Un échec d'écriture de la trace est signalé, mais **n'annule jamais** des factures déjà émises.
3. **Fenêtre existante du type de cotisation** (aucun nouveau menu). Un champ facultatif apparaît : « Contrôler les adhésions depuis le : ».
   - Il est enregistré dans la **même transaction** que le type, ses unités et son mode d'association, et il est inclus dans la détection d'une modification faite ailleurs.
   - Il est actif pour les types individuels.
   - Pour Pêle-Mêle, la valeur à saisir est le **01/09/2025**. Aucune date propre à l'association n'est inscrite dans le code.
   - Cette date **n'avance jamais automatiquement**.

### Comportement par défaut, sans date saisie (documenté dans l'infobulle et ici)

- Le contrôle commence au **début de la période de l'unité de cotisation à dates fixes** qui contient le début du lot facturé (par exemple le 01/09/2026 pour un lot de novembre 2026 avec une unité « 2026-2027 »).
- À défaut d'une telle unité (associations en durée glissante seule), il commence au **1er janvier** de l'année du début du lot, ce qui correspond à la borne historique de BUG-009.
- Ce comportement par défaut **glisse** naturellement avec la période. Seule une date saisie garantit la persistance au-delà d'un changement de saison : c'est pourquoi elle est recommandée.
- Si plusieurs dates sont enregistrées ou si la date est illisible, rien n'est deviné : le défaut s'applique et l'erreur est remontée.

## 2. Ce qui ne change pas (garanties)

- **Les adhésions existantes et leurs dates ne sont jamais modifiées.** L2 n'écrit qu'en historique, et seulement après une émission réussie.
- **Règles de création inchangées** jusqu'à L3 (unité glissante actuelle, choix nominatif, revalidation, verrous). Un seul ajout, restrictif : une proposition dont la participation est **déjà couverte** par une adhésion exigée (autre type, adhésion familiale, structure) est retirée. Il n'y a donc jamais de double adhésion. Ce correctif de CR-5 a été avancé de L3 à L2, car il ne fait que réduire les créations.
- **Factures :** ni la sélection des prestations, ni l'émission, ni les reports ne changent. BUG-009 est inchangé, son traitement étant prévu en L5.
- **Pas de migration** : la date de départ utilise la table `parametres` existante (catégorie `noethys_sl_adhesions_controle`, nom `type_<ID>_debut`), sur le même modèle que le mode d'association.

## 3. Fichiers

| Fichier | Nature |
|---|---|
| `noethys/Utils/UTILS_Adhesions_couverture.py` | L1 complété : `ControleLot`, `DebutControle`, `LireDebutControle`, intégrité limitée à la période contrôlée, `TypeCreation`, regroupement avec familles, dernière fin et prochain début |
| `noethys/Utils/UTILS_Adhesions_echeances.py` | `_proposer` = création inchangée (`_proposer_creation`) + contrôle L2 sur la **même connexion** ; `SyntheseAnomalies` et `TexteAnomalies`, fonctions pures et testables |
| `noethys/Dlg/DLG_Factures_generation.py` | Contrôle toujours actif, boîte nominative, mode détection sans « Cotisations », `TracerDecisionsAdhesions` |
| `noethys/Dlg/DLG_Factures_generation_selection.py` | Appel de la trace **après** `EnregistrerLot` réussi, sans effet sur l'émission |
| `noethys/Dlg/DLG_Saisie_type_cotisation.py` | Champ de date, lecture, écriture transactionnelle, signature |
| `noethys/Utils/UTILS_Historique.py` | Catégorie 42 |
| `tests/test_noethys_sl_adhesions_l2.py` (nouveau) | 16 tests L2 obligatoires |
| `tests/test_noethys_sl_adhesions_couverture_mysql.py` | + test `ControleLot`, avec parité stricte SQLite/MySQL |
| `tests/test_noethys_sl_adhesions_persistance.py` | 4 marqueurs `expectedFailure` retirés (tests désormais obligatoires) |
| 3 tests existants adaptés | Voir § 4 |
| `docs/diagnostics/recette_L2_copie_reelle.py` | Rejeu en lecture seule sur la copie |

## 4. Tests existants modifiés (changement de règle validé, aucun affaiblissement)

- **`test_noethys_sl_facturation_cotisations_erreur`.** `test_cotisations_non_selectionnees_ne_lancent_pas_de_controle` exigeait l'**ancienne** règle (aucun contrôle sans « Cotisations »). La décision du 14/12/2026 l'inverse. Il est remplacé par deux tests plus exigeants :
  - contrôle exécuté sans aucune boîte quand il n'y a pas d'anomalie ;
  - panne du contrôle signalée et refus par défaut.
- **`test_noethys_sl_adhesions_facturation_wx`.** `test_prestations_hors_cotisation_ne_declenchent_rien` devient `…_controle_sans_creation`. Il vérifie que `Proposer` est appelé une fois, et que `Executer` et la liste de choix ne le sont **jamais**.
- **`test_noethys_sl_facturation_selection_humaine` et `test_..._cotisations_erreur`.** Leurs faux modules reçoivent la **vraie** fonction de présentation `TexteAnomalies`, qui est pure. Leurs assertions sont inchangées.

## 5. Résultats de qualification

| Recette | Résultat |
|---|---|
| SQLite, suites `adhesions*` (206), `facturation*` (24), `type_cotisation*` (38) | **OK**. 7 échecs attendus restants, rattachés à L3, L5 et L6 ; aucun succès inattendu |
| SQLite, `test_noethys_sl_adhesions_l2` | **16/16 OK** |
| **MySQL 5.7.44** local jetable | **38/38 OK, 0 ignoré** : couverture, contrôle de lot L2 (parité), échéances, facturation, concurrence entre postes, inscriptions, type de cotisation |
| **MariaDB 11.8.6** local jetable (version de production) | **38/38 OK, 0 ignoré** |
| Suite complète SQLite | Voir § 7 |

**Performance (BUG-007).** Le contrôle L2 coûte **13 SELECT constants** sur la connexion unique déjà ouverte par `Proposer()`. Le test le vérifie de 40 à 8 400 participations, avec **une connexion `pooling=False`**.

## 6. Rejeu sur la copie réelle de Pêle-Mêle (lecture seule, `mode=ro`, agrégats)

Lots réellement émis, plus deux lots hypothétiques. La date de départ au 01/09/2025 est simulée par une vue temporaire de la connexion, sans aucune écriture.

| Lot | Personnes signalées (défaut / 01/09/2025) | dont déjà facturées | Coût L2 |
|---|---|---|---|
| ALSH septembre (152) | 10 / 12 | 8 / 12 | 13 SELECT, < 0,2 s |
| EMS (153) | 6 / 7 | 1 / 7 | 13 SELECT |
| Sport santé (154) | 7 / 7 | 7 / 7 | 13 SELECT |
| ALSH octobre (156) | 18 / 25 | 13 / 25 | 13 SELECT, < 0,5 s |
| ALSH novembre (157) | 9 / 11 | 7 / 11 | 13 SELECT |
| Hyp. ALSH décembre (14/12) | 7 / 11 | 5 / 11 | 13 SELECT |
| Hyp. ALSH janvier 2027 | 101 / 103 | 10 / 14 | 13 SELECT |

- Avec l'ancien code, le lot **ALSH novembre** affichait « 24 situation(s) », sans nom et sans proposition. Désormais, **11 personnes** sont nommées, avec activité, période et motif. Toutes ont des consommations déjà facturées, et aucune ne disparaît après l'émission.
- Le parcours complet, création comprise, utilise de 462 à 1 070 SELECT par lot, sur une seule connexion. Ce coût appartient au moteur de propositions **existant**, dont le cache par titulaire est inchangé ; L2 n'en ajoute que 13.
- **Intégrité :** les 6 adhésions à prestation introuvable appartiennent à des personnes **sans participation** depuis le 01/09/2026. Elles n'apparaissent donc dans aucun lot, conformément au périmètre « personnes facturées ». Elles restent identifiables par `EtatFinancierAdhesions` (L1). Leur affichage dans la liste native existante est prévu en L6.
- **Alerte pour janvier 2027, indépendante de L2.** Le lot de janvier fera apparaître **101 propositions** d'adhésion en **durée glissante**, cochées par défaut, aussi bien avec le code actuellement installé (RC11.5) qu'avec L2. Ce sont surtout les enfants dont l'adhésion « 2026 » expire le 31/12. L3, création sur l'unité de saison 2026-2027 avec chevauchement admis, est nécessaire **avant** la facturation de janvier. À défaut, il faudra décocher ces propositions et régulariser manuellement.

## 7. Non-régression globale et incident Mailjet

- **Suite complète SQLite après L2 :** voir l'addendum en fin de document, à comparer avec la base `wx` 4eaaf4c8, qui présente 1 échec et 4 erreurs d'environnement préexistants.
- **Incident indépendant, non bloquant :** *segmentation fault* à la fermeture de l'interpréteur, après `test_vanilla_mailjet_progress_lifecycle` (fils d'exécution de l'envoi Mailjet). Il est documenté et à instruire séparément. Sa non-imputabilité à L2 est vérifiée par l'identité des listes d'échecs.

## 8. Points ouverts pour L3 (non traités en L2)

- Création sur l'unité de saison (`UniteContenant`), chevauchement admis, propositions de saisons passées **décochées par défaut**. Tests attendus : `test_lot_du_mois_suivant_propose_encore`, `…ne_masque_pas_le_mois_courant`, `…creation_aux_dates_de_l_unite_de_saison…`, `…transition_calendaire_vers_saison…`.
- Les motifs « participation antérieure non couverte » issus du moteur de création n'apparaissent qu'en l'absence de date saisie. Ils disparaîtront avec L3.
- **Lots facturés à l'avance** (EMS et sport santé jusqu'au 31/08/2027) : le contrôle s'arrête à la date du jour, comme la création. Les séances futures ne sont pas signalées tant qu'elles ne sont pas passées. À arbitrer si l'on souhaite un signalement anticipé.

## Addendum — suite complète SQLite après L2

| Suite | Tests | Échecs | Erreurs | Ignorés | Échecs attendus |
|---|---|---|---|---|---|
| Base `wx` 4eaaf4c8 | 3 320 | 1 | 4 | 131 | 0 |
| Après L0 et L1 | 3 357 | 1 | 4 | 137 | 11 |
| **Après L2** | **3 375** | **1** | **4** | 138 | **7** |

- **Mêmes 5 échecs et erreurs d'environnement, test par test :** imports Excel et CSV, arrêt de processus Connecthys, sous-processus de réconciliation.
- **Aucune régression.**
- Le *segmentation fault* à la sortie (code 139), après les tests Mailjet, est également présent. C'est l'incident indépendant déjà documenté.

## Reprise

- Patch de travail sauvegardé : `F:\Dev\Noethys-SL-qualif-bdd\L2_worktree.patch` (fichiers suivis), plus les fichiers nouveaux dans l'arbre de travail.
- Journaux : `F:\Dev\Noethys-SL-qualif-bdd\qualif-*-1638*.log`, `suite-complete-sqlite-L2.log`.
- Sorties nominatives : uniquement dans `F:\Dev\Noethys-SL-Audit-PRIVE-2026-12-14\`.

REPRISE=PASS
