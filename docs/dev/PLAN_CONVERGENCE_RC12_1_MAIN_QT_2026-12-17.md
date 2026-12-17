# Plan de convergence RC12.1 vers `main` et `qt` (17/12/2026)

Statut : **plan à valider par la direction**. `main` et `qt` n'ont pas été modifiés. Ce plan applique l'invariant de non-régression d'`AGENTS.md` : pas de fusion globale ni de force-push ; report par adaptations ciblées et testées ; matrice VALIDÉ / ABSENT / EN ATTENTE / NON APPLICABLE par branche, avec SHA et preuves.

## 1. État relevé (lecture seule)

| Branche | SHA | Dernier commit |
|---|---|---|
| `wx` | `9ad1b3c0` (source de la prerelease : `3b7742fd`, tag `noethys-sl-0.1.0-rc.12.1`) | 17/12/2026 |
| `main` | `8e60674f` — `fix(core): BUG-009 …` | 01/12/2026 |
| `qt` | `ea441d12` — `fix(qt): BUG-009 …` | 01/12/2026 |

- **Ancêtre commun des trois branches** : `44fd8096` (10/10/2026).
- **Divergence** :
  - `wx` a 1147 commits absents de `main` et de `qt` ;
  - `main` a 464 commits absents de `wx` ;
  - `qt` a 376 commits absents de `wx`.
- **Aucun fast-forward n'est possible**, dans aucun sens.
- Écart de `wx` par rapport à `main`, dans `noethys/` et `tests/` : 402 fichiers. Par rapport à `qt` : 405 fichiers.

**Conséquence principale.** La RC12.1 n'est pas un correctif isolé : c'est le dernier maillon d'une chaîne développée sur `wx` depuis octobre (RC10 à RC12). Ses modules de base sont **absents** de `main` et de `qt` :

| Module | `main` | `qt` |
|---|---|---|
| `Utils/UTILS_Emails_acceptes.py` (suivi des notifications) | absent | absent |
| `Utils/UTILS_Portail_reconciliation.py` | absent | absent |
| `Utils/UTILS_Portail_situation.py` | absent | absent |
| `Utils/UTILS_Adhesions.py`, `UTILS_Adhesions_echeances.py` | différents (antérieurs aux lots L0–L7) | différents |
| `Utils/UTILS_Envoi_email.py`, `Dlg/DLG_Saisie_portail_demande.py`, `Ol/OL_Portail_demandes.py` | différents | différents |

Seuls les correctifs BUG-007 et BUG-009 ont déjà été reportés (`dcdeee06`, `8e60674f` sur `main` ; `84310502`, `ea441d12` sur `qt`).

**Apports propres à `main` et `qt`, absents de `wx`, à qualifier et non à écraser :**
- sur `main` :
  - Partenaires D1, D2, D3-4 (`UTILS_Partenaires_D*.py`), avec **6 scripts de migration SQL** (`Data/Migrations/partenaires_d*_{sqlite,mysql57}.sql`) ;
  - OCR local (`UTILS_OCR_*`) ;
  - compteurs d'état des consommations (`UTILS_Consumption_StateCounts.py`) ;
  - environ 16 tests associés ;
- sur `qt` : l'interface `noethys_qt/` (58 fichiers) et `UTILS_Consumption_StateCounts.py`.

## 2. Classement des changements RC12.1 (de `1d3d78b3` à `3b7742fd`)

| Lot | Fichiers | Nature | `main` | `qt` |
|---|---|---|---|---|
| A1, persistance, C7 : refus SMTP/Mailjet, suivi conservé, renvoi confirmé, annulation | `UTILS_Emails_acceptes`, `UTILS_Envoi_email`, `DLG_Mailer` | moteur commun, plus dialogue wx | EN ATTENTE (dépend des lots 0 et 1) | EN ATTENTE pour le moteur ; dialogue à adapter si l'écran Qt existe |
| Succès silencieux (17/12) | `UTILS_Emails_acceptes` (`LibelleColonneNotification`, `TexteNotification`), `UTILS_Envoi_email` (compte rendu), `DLG_Saisie_portail_demande`, `OL_Portail_demandes` | règle d'affichage commune, plus écrans wx | EN ATTENTE | EN ATTENTE pour la règle ; écran Qt à vérifier |
| A4 : forçage hors capacité confirmé et tracé | `CTRL_Grille`, `CTRL_Grille_cases`, `DLG_Saisie_portail_demande` | **principe permanent de décision humaine** (critère bloquant) ; logique aujourd'hui portée par des contrôles wx | EN ATTENTE ; extraire la règle en moteur commun avant report | EN ATTENTE ; **bloquant** si Qt traite les réservations |
| A3 : libellés d'adhésion ; A5 : fusion des courriels | `UTILS_Infos_individus`, `UTILS_Cotisations_manquantes`, `OL_Destinataires_emails` | commun | EN ATTENTE (dépend du lot 2) | EN ATTENTE |
| Ergonomie petits écrans | `UTILS_Dialogs`, `DLG_Factures_generation*`, `DLG_Portail_demandes`, `OL_Factures_generation_selection` | interface wx | NON APPLICABLE (sauf si `main` garde l'interface wx de référence) | NON APPLICABLE |
| Identité et notes de version | `Identite.py`, `Versions.txt` | propre au candidat `wx` | NON APPLICABLE | NON APPLICABLE |
| Test de réconciliation (environnement d'import) | `tests/test_connecthys_ui3c1_reconciliation.py` | outillage de test | avec le lot 0 | avec le lot 0 |

## 3. Ordre de report proposé (lots dépendants, sans fusion globale)

Chaque lot suit le même cycle, sans aucun commit sur `main` ou `qt` avant l'accord de la direction pour ce lot :
1. Relever les SHA des trois branches.
2. Comparer, fichier par fichier, les blobs `wx` ↔ cible et l'historique des fichiers concernés.
3. Adapter les changements commit par commit sur la cible, en conservant tout apport propre à la cible.
4. Reporter les tests correspondants sans les affaiblir.
5. Lancer la CI rapide, puis SQLite, MySQL 5.7.44 et MariaDB 11.8.6 avec l'outil `qualifier.ps1`.
6. Mettre à jour la matrice dans `REPRISE_CODEX.md`.

| Ordre | Lot | Contenu | Prérequis |
|---|---|---|---|
| 0 | Socle de test | fixtures, gardes réseau et envois, `RedirectionGestionDB`, corrections d'import | aucun |
| 1 | Socle Connecthys | `UTILS_Portail_situation`, `UTILS_Portail_reconciliation`, `UTILS_Emails_acceptes` (format JSON v2 lisible par la RC11.5), garde anti-perte P1 des remplacements | lot 0 |
| 2 | Adhésions L0–L7 | contrôle commun, saison paramétrable, signalement persistant, BUG-009 déjà présent à réconcilier | lot 0 ; comparaison avec `dcdeee06` et `8e60674f` |
| 3 | Notifications multidestinataires et RC12.1 | MAIL-MULTI-01, A1, persistance, C7, succès silencieux, A3, A5 | lots 1 et 2 |
| 4 | Décision humaine hors capacité (A4) | extraction de la règle hors des contrôles wx vers un module commun, puis branchement wx, et Qt si applicable | lot 3 ; **tests de non-régression obligatoires** |
| 5 | Interfaces | `wx` déjà à jour ; `qt` : écrans équivalents dans `noethys_qt/` seulement s'ils existent | lots 1 à 4 |

**Sens inverse, de `main` et `qt` vers `wx`.** Partenaires D1–D34 (avec migrations SQL), OCR et compteurs d'état sont absents de `wx`. Ils ne sont pas tirés implicitement : chaque lot demande une décision explicite. Les migrations exigent un test de sauvegarde, restauration et retour arrière sur copie (règle « aucune migration SQL implicite »).

## 4. Barrières de qualification

- **STOP-GATE** : aucune branche n'est déclarée synchronisée sur la seule base de son ascendance ou du nombre de commits.
- La non-régression du pouvoir manuel sur les réservations (A4) est **bloquante** pour toute prochaine RC sur `main` ou `qt`.
- Rien n'est déployé en production, et aucune migration n'est exécutée sur la base réelle.

## 5. Décisions attendues de la direction

1. **Périmètre** : reporter seulement la chaîne nécessaire à la RC12.1 (lots 0 à 4), ou converger tout l'écart `wx` ↔ `main` (1147 commits) ?
2. **Rôle de `main` pour l'interface wx** : `main` porte aujourd'hui aussi `noethys/Dlg`, `Ol` et `Ctrl`. Ces fichiers doivent-ils y être alignés sur `wx`, ou `main` se limite-t-il au moteur (`Utils`, `Data`, tests) ?
3. **Écrans Qt** : `noethys_qt/` traite-t-il déjà les demandes Connecthys et les réservations ? Cela détermine si A4 et les notifications sont bloquants pour `qt`.
4. **Sens inverse** : faut-il qualifier Partenaires, OCR et compteurs d'état pour `wx`, et selon quel calendrier ?
5. **Branche par défaut** : la bascule `master` → `main` reste à faire après cette convergence, conformément à `AGENTS.md`.

## 6. Matrice RC12.1 au 17/12/2026

| Correctif | `wx` | `main` | `qt` |
|---|---|---|---|
| A1, persistance, C7 | VALIDÉ `3b7742fd` (CI 50012680284 et recette) | ABSENT (socle manquant) | ABSENT (socle manquant) |
| Succès silencieux des notifications | VALIDÉ `3b7742fd` | ABSENT | ABSENT |
| A4 hors capacité | VALIDÉ `3b7742fd` | ABSENT | ABSENT ; applicabilité à confirmer |
| A3, A5 | VALIDÉ `3b7742fd` | ABSENT | ABSENT |
| Ergonomie petits écrans | VALIDÉ `3b7742fd` | NON APPLICABLE (à confirmer, décision 2) | NON APPLICABLE |
| BUG-007, BUG-009 | VALIDÉ | VALIDÉ `8e60674f` | VALIDÉ `ea441d12` |
