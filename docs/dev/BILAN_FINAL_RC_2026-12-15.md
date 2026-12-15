# Bilan final consolidé — prochaine RC wx (adhésions L0–L7 et Connecthys MAIL-MULTI-01) — 15/12/2026

## Verdict

**Mise à jour du 15/12/2026, soir.** Le candidat Windows `0.1.0-rc.12`, construit depuis le SHA `1d3d78b3989284334c03b4d6d7d7f5d7d4781ab0`, est **techniquement qualifié** : CI verte, Setup et portable construits, installés et vérifiés par le workflow (§ 1 bis).

**Publication : NO-GO tant que deux étapes manquent.**
- La **recette Windows métier** ([RECETTE_WINDOWS_RC_2026-12-15.md](RECETTE_WINDOWS_RC_2026-12-15.md)) doit être exécutée par un opérateur sur poste isolé (exigence d'AGENTS.md).
- La **validation finale** de la direction doit être donnée.

La CI et le packaging sur le SHA, la section `Versions.txt` et la compatibilité RC11.5 sont **acquis**.

*Verdict initial (avant push) : NO-GO publication, GO candidat et recette.*

**Échéance : le premier lot de facturation de janvier 2027** (§ 7). Sans cette RC, la RC11.5 installée proposera 101 adhésions glissantes cochées.

## 0. Suite donnée au GO du 15/12/2026 — candidat RC12

La direction a donné son GO pour poursuivre la qualification et construire le candidat Windows, avec push sur `wx` autorisé sans publication automatique. `main` et `qt` ne sont pas modifiés.

| Point demandé | Réalisé | Preuve |
|---|---|---|
| Compatibilité descendante RC11.5 | Les traces d'adhésion utilisent la catégorie existante 22 « Modification d'une cotisation », au lieu des catégories 42/43 inconnues de la RC11.5. Les écrans RC12 tolèrent toute catégorie inconnue. Le suivi des notifications était déjà lisible (JSON v2). | `tests/test_noethys_sl_historique_compat_rc115.py` (catégories figées à 1–41, aucune écriture littérale hors de cet ensemble, lecture tolérante) ; L2/L5 mis à jour |
| Anomalies de l'environnement de qualification | `psutil` 7.2.2 et `xlrd` 2.0.2 installés dans le Python 3.10 du poste. Le script `qualifier.ps1` fournit les clients `mysqldump`/`mysql` du moteur jetable (`NOETHYS_TEST_MYSQL_BIN`, application fictive `app-<moteur>\mysql-client`). Le test Mailjet MySQL ne recrée plus une table existante. Plantage de sortie : voir § 5. | `qualif-mysql57-20261215-170321.log` et `qualif-mariadb118-20261215-170321.log` : **216 tests, OK** sur chaque moteur (1 test volontaire ignoré : gros BLOB, couvert par la CI) |
| Commits séparés | Correctifs techniques, documentation et construction du candidat dans trois commits distincts | § 1 bis |
| `Versions.txt`, `REPRISE_CODEX.md` | Section « Version Noethys SL 0.1.0 RC12 (15/12/2026) » en tête, une ligne par nouveauté, historique 1.3.4.4 intact. Nouvelle entrée de reprise. | `test_noethys_sl_changelog`, `test_vanilla_identite_noethys_sl` |
| Limite « restrictions de communication » | Documentée dans la note de version, avec un scénario de recette C3 bis | `docs/releases/noethys-sl-0.1.0-rc.12.md` |
| Push `wx`, CI, installateur | Workflow dédié `noethys-sl-rc12-windows.yml`, sans job de publication, permission `contents: read` | § 1 bis |

## 1 bis. Push `wx`, CI et candidat RC12 (15/12/2026)

**Push.** Fast-forward non forcé de `wx`, en deux temps : `4eaaf4c8..5bf1a8a0`, puis `5bf1a8a0..1d3d78b3`. La valeur d'`origin/wx` attendue a été vérifiée avant chaque push. `main` (`8e60674f`) et `qt` (`ea441d12`) n'ont pas bougé. Aucune branche n'a été créée.

| SHA | Commit |
|---|---|
| `d79546ec08c981c4e012a1d33ab9c0ee5215d322` | adhésions L0–L7 |
| `c3e8184da4dd16ed7e76b1de3ebba462d217a4a4` | MAIL-MULTI-01 |
| `4e5dfe51e384529522d6c5a4ddeffd517e7506ac` | correctif technique : compatibilité RC11.5 de l'historique, test Mailjet MySQL |
| `b09bdec67b4889342aad2de21806a0ef98c64c87` | documentation |
| `5bf1a8a0d172517ec739a477075484443d27fce6` | `build(wx)` : version RC12, `Versions.txt`, workflow `[candidate rc12]` |
| `1d3d78b3989284334c03b4d6d7d7f5d7d4781ab0` | test : recette graphique Connecthys alignée sur L4 `[candidate rc12]` |

**Premier passage (`5bf1a8a0`)**
- Réussis : CI rapide 49585351984, UI-432K 49585351881, UI-432K MySQL 49585351913, FACT-COT MySQL 49585351927, repas 49585352214.
- Échoués : qualification Connecthys 49585351944 et candidat 49585352262.
- Cause commune : `test_connecthys_gui_recette_wx`, exécuté seulement sur le runner. Il attendait `LireSituation(IDfamille, IDindividu)` alors que L4 transmet aussi `IDaction` pour contrôler l'adhésion aux dates demandées. C'était une attente de test périmée : le produit était conforme. L'assertion a été corrigée, aucune n'a été retirée, et la vérification locale en mode runner donne 27 tests OK.

**Second passage (`1d3d78b3`), tout réussi**

| Run | Résultat |
|---|---|
| [Candidat RC12 Windows 49589478313](https://github.com/fr4nck/Noethys-SL/actions/runs/49589478313) | **succès** : toutes les étapes réussies (tests ciblés RC12, MySQL 5.7.44 jetable avec clients livrés, BLOB 437, build PyInstaller, démarrage, Setup installé avec PDF isolé et clics Connecthys sous pare-feu, portable avec deux démarrages, provenance) |
| Qualification Connecthys isolée 49589477974 | succès |
| CI rapide 49589478765 | succès |

**Artefact.** `Noethys-SL-0.1.0-rc.12-Windows-candidat` (id 16906341288, expire le 14/01/2027), téléchargé et vérifié dans `F:\Dev\Noethys-SL-qualif-bdd\candidat-rc12-1d3d78b3\` :

| Fichier | SHA256 |
|---|---|
| `Noethys-SL-0.1.0-rc.12-Setup.exe` | `a4b4d7d94fe5b899c26c7f32e312c049f9fa0ff3af02d2579075e9f92a4cdab5` |
| `Noethys-SL-0.1.0-rc.12-Windows-portable.zip` | `114b981c82fc8f0e0f4dc1250142229846466b885675ded89963e8aa0a086908` |

- Le contrôle local `SHA256SUMS` est conforme.
- `BUILD-INFO.txt` indique le commit `1d3d78b3`, la branche `wx`, le run 49589478313 et la version interne 1.3.4.4.
- `QUALIFICATION-RC12.json` porte `production_authorized: false`.
- **Aucune release ni tag** n'a été créé : la dernière préversion reste `noethys-sl-0.1.0-rc.11.5`.

**Démarrage réel sur le poste de qualification.** Le portable a été extrait dans `F:\Dev\Noethys-SL-qualif-bdd\recette-rc12\portable\`, avec un profil `Portable/` neuf et une base fictive « Recette ».
- `Noethys.exe` atteint `ETAPE oninit_fin` ; le titre de la fenêtre est « Noethys SL 0.1.0 RC12 ».
- L'automate de clics de la CI refuse, par sécurité, de s'exécuter hors d'un runner GitHub éphémère. Cette garde a été respectée : les clics ont été qualifiés par la CI sur le Setup installé.

**Suite complète SQLite sur le code poussé** (`suite-complete-sqlite-RC12.log`) : **3 563 tests, OK**, 190 ignorés, **0 échec, 0 erreur**. Les 4 erreurs d'environnement précédentes ont disparu. Le code de sortie reste 139 ; voir § 5.

**Après le candidat.** Un dernier commit technique (correctif de test, § 5) et un commit de documentation ont été poussés. Ils ne modifient aucun fichier embarqué dans l'installateur : le candidat `1d3d78b3` reste celui à recetter.

## 1. Commits locaux (aucun push, aucune branche créée)

| # | SHA | Titre | Fichiers |
|---|---|---|---|
| 1 | `d79546ec08c981c4e012a1d33ab9c0ee5215d322` | Noethys-SL — Harmonisation et fiabilisation des adhésions (L0 à L7) | 56 |
| 2 | `c3e8184da4dd16ed7e76b1de3ebba462d217a4a4` | Connecthys — Notifications automatiques multidestinataires (MAIL-MULTI-01) | 30 |

- **Emplacement** : arbre de travail `F:\Dev\Noethys-SL-L0L1-2026-12-14` en *detached HEAD*. Les commits ne sont rattachés à aucune branche (AGENTS.md : aucune branche supplémentaire).
- **Rattachement vérifié** :
  - parent du commit 1 = `wx` = `origin/wx` = `4eaaf4c8` (RC11.5), inchangés ;
  - `wx` est ancêtre de HEAD : un fast-forward non forcé de `wx` est possible au moment de l'intégration, après validation.
- **Commit 2 corrigé avant toute intégration** : le premier SHA `dffcec69` a été remplacé (*amend* local, aucune référence ni publication) pour corriger l'attente d'un test de parité MySQL rendue caduque par la précision du jour sur les adresses professionnelles.
- **Commit 1 vérifié seul** sur une extraction propre :
  - tests adhésions : 296 ;
  - facturation : 24 ;
  - situation Connecthys : 22 ;
  - reprises : 16 ;
  - confirmation partielle : 15.
- **Sauvegarde AGT-015** : `F:\Dev\Noethys-SL-qualif-bdd\RC_commits_d79546ec_c3e8184d.bundle` (vérifié, contient les deux commits définitifs).
- **Hors commits, à verser après validation** : ce bilan, `RECETTE_WINDOWS_RC_2026-12-15.md`, l'entrée de `REPRISE_CODEX.md`.

### Contrôle de confidentialité des commits

- Adresses : aucune adresse réelle. Seuls figurent des domaines réservés (`example.test`, `.invalid`) et des exemples préexistants du code.
- Noms : croisement automatique avec les noms et adresses de la copie réelle. Seules coïncidences : des mots courants (janvier, couvert, racine…) et des personnages fictifs absents de la base réelle.
- Résultats d'audit versionnés : agrégats uniquement. Le nominatif reste dans `F:\Dev\Noethys-SL-Audit-PRIVE-2026-12-14\`.
- Aucune sauvegarde `.nod`, aucune base SQLite, aucun TSV, aucun identifiant de connexion. Les chemins locaux des dossiers privés sont cités sans leur contenu.

## 2. Vérifications préalables à la consolidation (MAIL-MULTI-01)

Détail : [BILAN_CONNECTHYS_MAIL_MULTI_01_2026-12-15.md § 2 bis](BILAN_CONNECTHYS_MAIL_MULTI_01_2026-12-15.md).

- **Restrictions propres aux responsables légaux** : Noethys n'a aucun champ dédié. Les autorisations des liens concernent seulement responsable légal, urgence et raccompagnement. Les restrictions existantes sont appliquées : titularité, décès, archivage. Les enfants, contacts et non-titulaires ne sont jamais destinataires automatiques. Une vraie restriction de communication (parent privé d'informations) demanderait un nouveau champ : **décision à prendre hors de cette RC**.
- **Adresse professionnelle destinée aux factures** : n'est plus jamais reprise automatiquement.
- **Deux postes** : verrou MySQL/MariaDB testé ; une adresse « en cours » sur un autre poste n'est jamais renvoyée.
- **« À vérifier »** : maintenu après redémarrage, validation de la demande et modification de la réponse.
- **Périmètre** : réservations seulement.

## 3. Qualification finale

| Contrôle | Résultat | Journal |
|---|---|---|
| Suite complète SQLite, sur les commits | 3 560 tests : **0 échec**, 4 erreurs d'environnement, 190 ignorés | `suite-complete-sqlite-RCFINALE.log` |
| MySQL 5.7.44, les 19 modules capables de MySQL | 216 tests ; 3 échecs préexistants (§ 4) ; le module MAIL-MULTI corrigé repasse à 47/47 | `qualif-mysql57-20261215-112730.log`, `…-113221.log` |
| MariaDB 11.8.6, mêmes modules | idem | `qualif-mariadb118-20261215-112936.log`, `…-113249.log` |
| Les mêmes 3 échecs MySQL sur `4eaaf4c8` | reproduits à l'identique | `qualif-mysql57-20261215-113101.log` |
| Rejeux réels L1 à L7 et MAIL-MULTI, lecture seule | tous terminés ; empreinte de la copie identique avant et après | dossier privé `RCFINALE\` |

Les journaux sont dans `F:\Dev\Noethys-SL-qualif-bdd\`. Aucun envoi réel : la garde `_garde_envois` est active dans toute la suite.

## 4. Les six échecs d'environnement, examinés un par un

| Test | Cause | Preuve | Effet sur le produit |
|---|---|---|---|
| `test_audit_reseau_connecthys…test_arret_local_tue_tout_processus_python_run_py` | `psutil` absent du Python 3.10 du poste (il figure dans `requirements.txt`) | passe dans `venv310` avec `psutil` | aucun (paquet embarqué au build) |
| `test_master_imports…test_classeur_individus_invalide_sans_exception` | `xlrd` absent (dans `requirements.txt`) | passe avec `xlrd` | aucun |
| `test_master_imports…test_import_excel_choix_de_feuille_annule_sans_erreur` | idem | idem | aucun |
| `test_vanilla_recette_menus…sans_unicodecsv` (`DLG_Importation_individus`) | idem | idem | aucun |
| `test_connecthys_ui3c1_reconciliation…processus_neuf` | le sous-processus héritait d'un `PYTHONPATH` au format MSYS (`/f/…`) : `_garde_reseau` introuvable | passe avec un `PYTHONPATH` Windows (suite finale et `venv310`) | aucun (artefact du lanceur de tests) |
| `test_noethys_sl_accueil_compact…connecthys_fits_the_body` | géométrie dépendant de la taille d'écran et de la mise à l'échelle | passe dans les deux dernières suites ; échoue aussi sur la base selon l'écran | à revoir lors de la recette Windows (petits écrans) |

Les trois échecs propres aux modules MySQL sont **préexistants** et identiques sur la base :

- `test_noethys_sl_mysql_client_embarque…recette_reelle_effectivement_executee` et `test_noethys_sl_rc73_mysql…assiduite…` exigent le paquet client `mysqldump`/`mysql`, non déclaré sur ce poste ;
- `test_noethys_sl_suivi_mailjet…JournalMySQLTests…schema_natif…` recrée la table `parametres` que la fixture commune crée déjà. C'est un défaut du test (correction triviale proposée : création conditionnelle), hors des deux commits.

**Résolu le 15/12/2026 (§ 0)** :
- `psutil` et `xlrd` sont installés dans le Python 3.10 du poste ;
- les clients `mysqldump`/`mysql` sont fournis par `qualifier.ps1` ;
- le test Mailjet MySQL crée la table seulement si elle manque.

Les deux moteurs passent à 216/216.

## 5. Plantage Python après les tests Mailjet (code 139)

- **Constat** : « Windows fatal exception: access violation — Garbage-collecting — <no Python frame> ». Il survient **après** l'affichage du résumé `Ran … tests`, pendant la finalisation de l'interpréteur.
- **Indépendant du chantier** : il est présent depuis la base `4eaaf4c8` et dans tous les journaux L0 à L7.
- **Expériences** :
  - le module `test_vanilla_mailjet_progress_lifecycle` exécuté seul, trois fois : **aucun plantage** ;
  - la suite complète avec un lanceur instrumenté : à la fin restent 39 fenêtres wx (Dialog, Frame, MainFrame, `_DialogAttenteEnvoi`). Les détruire, vider la file d'événements puis forcer deux `gc.collect()` réussit, mais le plantage se produit **ensuite**, pendant le nettoyage des modules à la sortie.
- **Conclusion** : il ne s'agit ni d'un test Mailjet en particulier, ni des fenêtres restantes. Un objet d'extension C (wx, ou une autre bibliothèque chargée par la suite) est libéré après son contexte natif. Seul l'ordre d'exécution le fait apparaître juste après les tests Mailjet.
- **Effet** : aucun sur les verdicts, qui sont écrits avant. Le code de sortie 139 masque en revanche le résultat pour une CI qui ne lit que le code retour.
- **Proposition initiale** : un lanceur de tests qui termine par `os._exit` après le compte rendu, puis une recherche par dichotomie.

**Cause établie le 15/12/2026 par bissection automatique** (`bissection_sortie.py`, journal `bissection-sortie.log`, hors dépôt) :
- **Préfixe minimal** : le plantage apparaît au 251ᵉ module, `test_quotients_validite_dialog`.
- **Combinaison minimale reproductible**, en 4 s : `test_piece_quotient_dialog`, `test_pieces_jointes_accumulation` et `test_quotients_validite_dialog`.
- **Mécanisme** : `test_pieces_jointes_accumulation` créait un **nouveau `wx.App` à chaque test**, alors qu'une application existait déjà. Les applications remplacées restaient référencées par les modules de test. Elles sont détruites pendant la finalisation de Python, après leur contexte natif, d'où la violation d'accès.
- **Correctif** : réutiliser l'application vivante, `wx.GetApp() or wx.App(False)`. Le trio passe de 139 à 0, alors que l'état antérieur reproduit 139.
- **Plantage résiduel** : la suite complète sort encore en 139. **50 autres modules** créent eux aussi un `wx.App` sans réutiliser l'existant.
- **Correctif systématique proposé, hors RC** :
  - appliquer la même réutilisation dans ces modules, ou une fixture partagée « une seule application wx par processus » ;
  - qualifier les tests réservés au runner, dont certains attendent une application neuve.

  C'est mécanique mais touche une cinquantaine de fichiers.
- **Sans effet sur l'exécutable** : il ne crée qu'une seule application, et la fermeture normale sans processus résiduel est qualifiée par la CI.
- **Sans effet sur les verdicts** : les listes ciblées de la CI sortent à 0.

## 6. Performances sur les volumes réels de Pêle-Mêle (copie du 14/12/2026, lecture seule)

| Traitement | Volume | Mesure |
|---|---|---|
| Couverture et anomalies, depuis le 01/09/2025 | 41 579 participations | 7 SELECT ; 0,50 s + 0,57 s |
| Diagnostic étendu depuis 2016 | 229 442 participations | 7 SELECT ; 2,95 s + 4,14 s |
| Contrôle d'un lot de facturation (lots réels 152 à 157 et janvier 2027) | jusqu'à 103 personnes | **16 SELECT constants** ; 0,10 à 0,45 s |
| Indicateur « Adhésion à régulariser » | par lot | 0 SELECT ; ≤ 0,001 s |
| Création des propositions (L3/L5) | janvier 2027, 105 propositions | 0,36 s |
| Liste native « Cotisations manquantes » | 1 363 lignes | 12 SELECT ; 0,21 s |
| Destinataires des notifications | 541 familles | 4 requêtes ; 0,008 s |
| Statut des notifications dans la liste des demandes | toute la liste | 1 requête |

Durée totale de chaque rejeu complet : de 0,6 s (MAIL-MULTI) à 16 s (L5).

## 7. Passage au 1er janvier 2027

- **Adhésions civiles 2026** : 96 expirent le 31/12/2026.
  - Facturation de janvier, avec cette RC : 101 propositions de **saison 2026-2027 à 7,50 €** et 4 régularisations antérieures décochées ; 103 personnes ; 0 doublon.
  - Avec la RC11.5 installée : 101 adhésions **glissantes** de 12 mois, cochées.
- **Décembre facturé en janvier** : l'exercice de décembre est conservé. Une cotisation non facturée de décembre n'est plus perdue au 1er janvier (2 retenues au lieu de 1 sur la copie).
- **Connecthys** : les réservations de janvier d'enfants à adhésion civile 2026 apparaissent « manquante » ou « expirée » aux dates demandées (98 enfants), et non « en cours ».
- **Notifications** : pas d'effet de date ; le suivi ne dépend pas de l'année.
- **Prérequis de production** :
  1. déployer avant le premier lot de janvier ;
  2. saisir la date de départ du contrôle (01/09/2025) dans le type d'adhésion par défaut ;
  3. informer l'équipe : liste familles plus sobre, aucune adresse pro automatique, deux messages pour 92 familles.

## 8. Évolutions de schéma et compatibilité avec la version installée

- **Aucune migration SQL**, aucune table ni colonne ajoutée. Version interne Noethys **1.3.4.4 inchangée** (protocole Connecthys inchangé).
- **Nouvelles données, dans des structures existantes** :

| Donnée | Où | RC11.5 après retour arrière |
|---|---|---|
| `parametres` catégorie `noethys_sl_adhesions_controle`, `type_<ID>_debut` | paramètre L2 | ignoré |
| `parametres` catégorie `noethys_sl_emails_acceptes` : JSON v2 de la RC11.5 + champs `echecs`, `en_cours`, `visees` | suivi des notifications | **lu correctement** (testé avec le décodeur réel de `4eaaf4c8`) ; les adresses « en cours » y sont incertaines, donc jamais renvoyées |
| `historique.IDcategorie` 22 (« Modification d'une cotisation »), texte propre aux adhésions | traces L2 / L5 | **compatible** depuis la correction du 15/12/2026. Les catégories 42/43 initialement prévues faisaient échouer « Chronologie » et « Informations sur le fichier » sous RC11.5. Elles ne sont plus écrites, et aucune base de production n'en contient puisque la RC12 n'y a jamais été installée. |
| Adhésions de saison créées par L3/L5 | `cotisations`, `prestations` standard | lues normalement |

- **Moteurs** : SQLite, MySQL 5.7.44 et MariaDB 11.8.6 qualifiés ; mêmes requêtes, sans fonction de date propre à un moteur.

## 9. Notes de version (à placer en tête de `noethys/Versions.txt` à la construction du candidat)

Proposition au format AGENTS.md ; numéro et date à fixer au lancement :

```
Version Noethys SL 0.1.0 RC<n> (JJ/MM/AAAA) :

- Adhésions : contrôle commun à la facturation, à Connecthys et aux listes, participation par participation, à sa date.
- Facturation : contrôle des adhésions toujours actif et nominatif, signalement maintenu jusqu'à régularisation, décision tracée dans l'historique ; aucune facturation bloquée.
- Facturation : adhésions proposées sur la saison ou l'année paramétrée au lieu de 12 mois glissants ; adhésions famille et autres types exigés reconnus.
- Facturation : cotisations non facturées conservées au changement d'année ; anciennes cotisations intégrables sur choix explicite.
- Facturation : colonne « Adhésion à régulariser » dans la sélection des factures, avec accès à la fiche famille.
- Connecthys : adhésion contrôlée aux dates des réservations demandées.
- Listes et courriers : cotisations manquantes calculées par enfant ; informations destinées aux familles limitées aux adhésions dues.
- Connecthys : notification des réservations à toutes les adresses personnelles des titulaires, sans choix manuel, un message par destinataire.
- Connecthys : statut des notifications distinct de la demande, nouvelle tentative limitée aux destinataires en échec, aucun double envoi après interruption.
- Version interne Noethys 1.3.4.4 inchangée ; aucune migration SQL.
```

## 10. Procédure de retour à la version précédente (RC11.5)

1. **Avant le déploiement** : sauvegarde Noethys complète (`.nod`), copie conservée hors du poste ; relever la version installée et le SHA de l'installateur RC11.5 (`noethys-sl-0.1.0-rc.11.5`, SHA256 dans `REPRISE_CODEX.md`).
2. **Décision de retour** : arrêter Noethys sur tous les postes, puis réinstaller la RC11.5 depuis sa préversion publiée. Aucune opération sur la base n'est nécessaire pour les adhésions ni pour Connecthys.
3. **Après le retour** :
   - les adhésions de saison créées restent valides ;
   - le suivi des notifications est relu sans double envoi ;
   - les paramètres ajoutés sont ignorés ;
   - la boîte de choix des adresses revient ;
   - en facturation, RC11.5 recommence à proposer des adhésions glissantes : **décocher en janvier**.
4. **Historique** : aucune action. Les traces d'adhésion de la RC12 utilisent une catégorie connue de la RC11.5 (scénario de recette R2). Seule une base de recette ayant reçu un candidat antérieur au correctif pourrait contenir des catégories 42/43 ; dans ce cas, la remettre à zéro, sans toucher à la production.
5. **Contrôle** : ouvrir la liste des demandes Connecthys, une fiche famille et la génération des factures en aperçu, sur la base remise en service.

## 11. Stratégie de convergence vers `main` et `qt` (sans modification de ces branches)

**État relevé le 15/12/2026** :
- `origin/main` = `8e60674f`, `origin/qt` = `ea441d12` ;
- aucune n'est ancêtre de `wx` = `4eaaf4c8` ;
- divergence `wx`/`main` : 1 132 commits / 464 ; `wx`/`qt` : 1 132 / 376.

Une **fusion globale est exclue** (AGENTS.md).

| Fichier | `main` | `qt` | Stratégie |
|---|---|---|---|
| `UTILS_Adhesions_couverture.py` (nouveau) | ABSENT | ABSENT | apport direct sur `main` (moteur commun, sans interface), puis report vers `qt` |
| `UTILS_Adhesions_echeances.py`, `UTILS_Cotisations_manquantes.py`, `UTILS_Infos_individus.py`, `CTRL_Informations.py`, `OL_Cotisations_manquantes.py`, `DLG_Factures_generation.py` | identiques à la base wx | identiques | report par application du diff, puis tests du chantier |
| `UTILS_Historique.py` | identique | différent | adaptation ciblée sur `qt` |
| `UTILS_Adhesions.py`, `UTILS_Facturation.py`, `DLG_Saisie_type_cotisation.py`, `OL_Factures_generation_selection.py`, `DLG_Factures_generation_selection.py` (`qt` seulement), `UTILS_Portail_synchro.py` | différents | différents | adaptations ciblées, hunk par hunk, avec les tests L0–L7 comme contrat |
| `UTILS_Portail_situation.py` (L4) | ABSENT | ABSENT | dépend de la synthèse Connecthys propre à `wx` : **NON APPLICABLE** tant que cette synthèse n'est pas portée |
| MAIL-MULTI-01 : `UTILS_Emails_acceptes.py` | ABSENT | ABSENT | **NON APPLICABLE** en l'état ; à reprendre avec le suivi anti-doublon RC11.x dans un chantier dédié |
| `UTILS_Envoi_email.py`, `DLG_Mailer.py`, `DLG_Saisie_portail_demande.py`, `OL_Portail_demandes.py` | différents | différents | idem |
| `tests/_garde_envois.py` | — | — | portable immédiatement : recommandé sur `main` en premier, garde de sécurité des tests |

Ordre proposé, après publication sur `wx` :
1. `main` : moteur commun et garde d'envoi ;
2. `qt` : mêmes adaptations ;
3. pour chaque correctif, matrice **VALIDÉ / ABSENT / EN ATTENTE / NON APPLICABLE** dans `REPRISE_CODEX.md`, avec SHA et preuves.

Aucune de ces branches n'est modifiée à ce stade.

## 12. Actions restantes avant publication

1. ~~Push `wx`, CI, build Windows du candidat~~ : **fait** (§ 1 bis).
2. ~~Section `Versions.txt`~~ : **fait** ; affichée par le candidat.
3. **Recette Windows métier** par un opérateur, sur le Setup ou le portable `1d3d78b3`, en poste isolé ([RECETTE_WINDOWS_RC_2026-12-15.md](RECETTE_WINDOWS_RC_2026-12-15.md)), y compris :
   - le scénario C3 bis (limite des restrictions de communication) ;
   - R2 et R3 (cohabitation et retour RC11.5).
4. Vérification par la direction des familles soumises à une restriction juridique de communication, avant le déploiement (note de version, « Limite connue »).
5. Validation finale, puis publication en préversion par un workflow dédié à créer sur décision explicite. Aucun workflow de publication RC12 n'existe. Pas de déploiement en production avant validation, et **avant le premier lot de facturation de janvier 2027**.

## Reprise

- Commits : voir § 1 et § 1 bis, tous poussés sur `wx`. Le bundle d'avant push est hors dépôt.
- Journaux : `F:\Dev\Noethys-SL-qualif-bdd\`, à savoir :
  - `suite-complete-sqlite-RCFINALE.log` et `suite-complete-sqlite-RC12.log` ;
  - `qualif-*-20261215-11*.log` et `qualif-*-20261215-170321.log` ;
  - `bissection-sortie.log`, `diag-sortie-suite.log`.
- Candidat : `candidat-rc12-1d3d78b3\` (artefact CI vérifié) ; kit de recette portable : `recette-rc12\` (base fictive seulement).
- Rejeux réels : `F:\Dev\Noethys-SL-Audit-PRIVE-2026-12-14\RCFINALE\` (hors Git).

REPRISE=PASS
