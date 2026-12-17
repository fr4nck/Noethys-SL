# Journal de recette Windows — candidat RC12 (16/12/2026)

Ce journal consigne la recette métier **exécutée par l'opérateur** selon [RECETTE_WINDOWS_RC_2026-12-15.md](RECETTE_WINDOWS_RC_2026-12-15.md). Seul l'opérateur porte un verdict sur un scénario. Les colonnes « Résultat » et « Verdict » ne sont remplies qu'à partir de ses constats. L'assistant prépare les données et l'environnement, et retranscrit.

## 1. Candidat gelé

| Élément | Valeur |
|---|---|
| Version | `0.1.0-rc.12` (interne 1.3.4.4) |
| SHA gelé | `1d3d78b3989284334c03b4d6d7d7f5d7d4781ab0` (run [49589478313](https://github.com/fr4nck/Noethys-SL/actions/runs/49589478313)) |
| Setup SHA256 | `a4b4d7d94fe5b899c26c7f32e312c049f9fa0ff3af02d2579075e9f92a4cdab5` |
| Portable SHA256 | `114b981c82fc8f0e0f4dc1250142229846466b885675ded89963e8aa0a086908` |
| `Noethys.exe` extrait | SHA256 `bb1e64b1…81df`, identique à celui de l'archive (contrôle du 16/12/2026) |

**Règle de gel.**
- Entre `1d3d78b3` et `wx` = `b7fdd84f`, `git diff --stat 1d3d78b3 b7fdd84f -- noethys .github` est vide : aucun fichier embarqué ni aucun workflow n'a changé.
- Toute modification de `noethys/` ou du workflow RC12 invalide cette recette et impose un nouveau candidat.
- Aucun tag ni release n'est créé.

## 2. CI rapide 49598050598 (`b7fdd84f`)

[Run 49598050598](https://github.com/fr4nck/Noethys-SL/actions/runs/49598050598) : « docs(wx): résultats CI et candidat RC12 qualifié techniquement ».

| Tentative | Résultat |
|---|---|
| 1 | **Échec** : dépassement du délai de 30 s d'un sous-processus dans `test_grille_reelle_sqlite_identique_et_sans_ecriture`. Cause : la lenteur du runner. Aucun lien avec le contenu du commit, qui ne touche que la documentation et un test. |
| 2 (`gh run rerun --failed`) | **Succès** : « Syntaxe Python » réussie (17:06:38–17:07:09 UTC) et « Contrats métier et wxPython - Windows » réussie (17:21:00–17:38:01 UTC), le 15/12/2026. |

- Aucun code n'a été modifié entre les deux tentatives : c'est un échec intermittent lié au temps d'exécution.
- Ce run ne concerne pas l'installateur. Le candidat reste le build de `1d3d78b3`.

## 2 bis. F9 : validation automatisée (la recette manuelle n'a pas été exécutée)

**Décision de l'opérateur (16/12/2026).** « F9 est dispensé de recette manuelle, compte tenu des tests automatisés existants et de notre fonctionnement par saison. »
- Aucune machine virtuelle n'a été installée.
- Le poste n'a pas été redémarré.
- L'horloge du poste n'a pas été modifiée.

**Pourquoi F9 ne se teste pas depuis l'interface.**
- Le contrôle des adhésions prend comme date de référence `datetime.date.today()` (`DLG_Factures_generation.py` l. 159, 186, 213, 349, 364, 445, 485). Aucun champ de l'écran ne la remplace.
- Une date future est refusée (`UTILS_Adhesions_echeances.py:20`).
- Avec le paramétrage par saison (01/09–31/08), décembre et janvier appartiennent au même exercice. La limite métier est le 1er septembre.

**Relance ciblée sur le SHA gelé.**

| Élément | Valeur |
|---|---|
| Code testé | export `git archive 1d3d78b3 noethys tests` dans `recette-rc12\code-gele-1d3d78b3\`, sans modifier le worktree |
| Commande | `py -3.10 -m unittest tests.test_noethys_sl_adhesions_l5 tests.test_noethys_sl_periodes_saison -v` (Python 3.10.11, wxPython 4.3.1) |
| Date | 16/12/2026, 05:59:56 UTC |
| Résultat | **39 tests, 39 OK**, aucun échec, aucune erreur, aucun test ignoré (« Ran 39 tests in 2.473s – OK ») |
| Trace | `recette-rc12\sauvegardes\tests-F9-1d3d78b3.txt` (SHA256 `ea1321de…641e`) |

Les messages « Requete SQL incorrecte / no such table » de la trace viennent des bases minimales du harnais, qui ne contiennent que les tables utiles. Ce ne sont pas des échecs.

**Tests portant directement sur F9.**
- `test_decembre_facture_en_janvier_garde_l_exercice_de_decembre` : avec une référence au 05/01/2027 :
  - en saison, l'exercice retenu est 2026-2027 ;
  - en année civile, c'est 2026 ;
  - en 12 mois glissants, c'est la durée de l'unité.
- `test_changement_d_annee_ne_fait_plus_disparaitre_la_cotisation_de_la_saison` : la cotisation de décembre 2026 est reprise dans le lot de janvier 2027.
- `test_changement_de_saison_au_1er_septembre`, `test_lot_d_aout_facture_en_septembre_garde_la_saison_passee` et `test_cotisation_d_une_saison_passee_jamais_integree_automatiquement` couvrent la limite de saison.
- `test_repli_annee_civile_sans_parametrage` couvre le cas sans paramétrage, avec repli sur l'année civile.
- `test_saison_courante_bascule_en_septembre` (`test_noethys_sl_periodes_saison`).

**Limite.** Ces tests appellent le code Python gelé, avec une date simulée. Ils n'exercent pas l'exécutable `Noethys.exe` avec une vraie date de janvier, de l'aperçu jusqu'à l'émission. Cette partie est **non exécutée** : l'opérateur l'a dispensée.

## 3. Environnement de recette

- **Poste** : poste de qualification local. Le portable RC12 est extrait dans `F:\Dev\Noethys-SL-qualif-bdd\recette-rc12\portable\`, avec son profil `Portable\` isolé.
- **Fichier ouvert** : le fichier local fictif « Recette ». Aucune base réseau, aucune base de production.
- **Identifiant de l'administrateur fictif** : code `recette2026`.
- **Messagerie** :
  - l'expéditeur par défaut est `recette-noethys@example.test`, configuré sur `127.0.0.1:2525` ;
  - le serveur de capture `outils\capture_smtp.py` n'écoute que sur 127.0.0.1 et ne relaie rien ;
  - les messages sont enregistrés dans `recette-rc12\capture-smtp\`, avec un résumé dans `journal.txt` ;
  - toutes les adresses des familles sont en `@example.test`.
- **Données** : `outils\preparer_donnees_recette.py`. Les sauvegardes, avant et après préparation, sont dans `recette-rc12\sauvegardes\`.
- **Règles du serveur de capture** :
  - une adresse en `refus.` reçoit un refus 550 (C4) ;
  - une adresse en `lent.` est retenue 180 s (C5).

### Données fictives préparées

| Famille | Scénarios | Situation préparée |
|---|---|---|
| MARTIN-RECETTE (Paul, Claire ; Zoé) | F2, F3, F7, C1 | Zoé n'a aucune adhésion et est présente les mercredis d'octobre à décembre 2026 (10 € par journée). Deux titulaires ont une adresse personnelle. Demande 2001 : réservations des 16 et 23/12. |
| BERNARD-RECETTE (Marc ; Hugo, Inès) | F5, C8 | Hugo a une adhésion individuelle 2026-2027. Inès est couverte par l'adhésion famille 2026-2027. Hugo occupe l'unique place du 13/01/2027. |
| PETIT-RECETTE (Sophie ; Léo) | F4, F6, C8 | L'adhésion 2025-2026 de Léo a expiré et n'a jamais été facturée (prestation du 10/09/2025). Léo est présent en octobre, novembre et décembre. Demande 2008 : 13/01/2027, journée complète. |
| DURAND-RECETTE | C2, C3 | Julie a une adresse personnelle et une adresse pro. Marc n'a qu'une adresse pro, choisie pour les factures. Henri est décédé. Rose a sa fiche archivée. Paul est responsable non titulaire. Tom, l'enfant, a une adresse. Demande 2002. |
| LEROY-RECETTE (Anne, Eric ; Emma) | C3 bis | La fiche d'Eric porte une restriction juridique **fictive** dans son mémo. Demande 2003. |
| MOREAU-RECETTE (Luc, Eva ; Noah) | C4 | L'adresse d'Eva est refusée par le serveur de capture. Demande 2004. |
| GARNIER-RECETTE (Alain, Béa, Chantal ; Jules) | C5 | Trois titulaires. L'adresse de Béa est retenue 180 s. Demande 2005. |
| ROUX-RECETTE (Nadia ; Sam) | C7, C9 | Sam a une adhésion « Année civile 2026 ». Demande 2006 : réservations des 06 et 20/01/2027. Demande 2007 : inscription au « Stage de recette ». |

**Paramétrage.** L'adhésion individuelle par défaut est la « Saison 2026-2027 » (01/09/2026–31/08/2027, 7,50 €), avec trois autres unités : saison 2025-2026, saison 2027-2028 et année civile 2026. L'ancienne unité de 12 mois glissants n'est plus l'unité par défaut. L'activité accepte aussi l'« Adhésion famille ». Le 13/01/2027 a une capacité d'une place.

### Outillage complémentaire (16/12/2026)

- `outils\recette.ps1` est le lanceur unique. Il accepte `lancer rc12|rc115|b-poste1|b-poste2|b-rc115`, `etat`, `restaurer`, `sauvegarder <nom>` et `capture`. Il refuse tout profil qui ne pointe pas un fichier fictif.
- **Fichier de charge** : `outils\preparer_fichier_charge.py` crée « RecetteCharge » à côté de « Recette », sans modifier ce dernier.
- **Base B** : `outils\base_b_mariadb.ps1` gère MariaDB 11.8.6 jetable (127.0.0.1:3403, compte `recette`). La copie fictive y est importée par `outils\convertir_base_b.py`, avec la conversion local → réseau de Noethys au SHA gelé.
- **RC11.5** : le portable publié est extrait dans `rc115\`, séparé du portable RC12. Pour R1, on y copie le dossier `Portable\` de la RC12, Noethys fermé, comme l'indique le README du profil.

## 4. Suivi des scénarios

Statuts : **À EXÉCUTER**, **CONFORME** ou **ANOMALIE**, selon le constat de l'opérateur ; **REPORTÉ** avec motif ; **DISPENSÉ** lorsque l'opérateur décide de ne pas exécuter le scénario à la main (la validation automatisée est alors consignée à part).

| # | Domaine | Préparation | Résultat constaté par l'opérateur | Verdict opérateur |
|---|---|---|---|---|
| P0 | Démarrage, titre, notes de version | prêt ; RC12 relancée le 16/12/2026 (fenêtre « Noethys SL 0.1.0 RC12 ») | L'opérateur a transmis la première section des notes de versions affichées : « Version Noethys SL 0.1.0 RC12 (15/12/2026) : », suivie de 13 lignes, de « - Adhésions : contrôle commun à la facturation, à Connecthys et aux listes… » à « - Version interne Noethys 1.3.4.4 inchangée ; aucune migration SQL. ». À la question « Voyez-vous aussi le nom du fichier « Recette » ? », l'opérateur a répondu « oui ». | **CONFORME** (« conforme », opérateur, 16/12/2026) |
| F1 | Date de départ du contrôle | prêt | « F1 conforme ». Relevé en lecture seule après la saisie, donné pour information et sans valeur de verdict : `parametres` (noethys_sl_adhesions_controle, type_1_debut) = `2025-09-01` ; unité par défaut : « Saison 2026-2027 ». | **CONFORME** (opérateur, 16/12/2026) |
| F2 | Adhésion manquante, persistance après facture | prêt (MARTIN) ; copie de l'état avant F2 : `sauvegardes\Recette_*.apres-F1.dat` | Lots d'octobre (émis) et de novembre (non émis), voir § 4.1 | **CONFORME** (« F2 conforme », opérateur, 16/12/2026) |
| F3 | Case « Cotisations » décochée | prêt (MARTIN) | Automatisé : OK (8/8), aucune écriture — preuves `recette-rc12\preuves\` | À VALIDER SUR PIÈCES |
| F4 | Renouvellement par saison | prêt (PETIT) | Automatisé : OK (7/7) ; limite de conception constatée (seules les personnes ayant une participation dans le lot sont contrôlées) — preuves `recette-rc12\preuves\` | À VALIDER SUR PIÈCES |
| F5 | Adhésion famille ou autre type | prêt (BERNARD) | Automatisé : OK (2/2) — preuves `recette-rc12\preuves\` | À VALIDER SUR PIÈCES |
| F6 | Cotisation antérieure non facturée | prêt (PETIT) | Automatisé : OK (7/7) ; facture 000005 émise sur le fichier fictif — preuves `recette-rc12\preuves\` | À VALIDER SUR PIÈCES |
| F7 | Liste de sélection, colonne et menu | prêt | Automatisé : 19 OK, 1 ÉCART (aperçu d'impression vide, défaut préexistant en RC11.5) — preuves `recette-rc12\preuves\` | À VALIDER SUR PIÈCES |
| F8 | Réédition d'une facture émise | après F2 | Automatisé : ÉCART partiel (mention « Impayés » recalculée à chaque réédition de la 000004 ; lignes et totaux identiques) — preuves `recette-rc12\preuves\` | À VALIDER SUR PIÈCES |
| F9 | Décembre facturé en janvier | recette manuelle dispensée par l'opérateur (16/12/2026) ; validation automatisée : 39/39 OK sur `1d3d78b3` (§ 2 bis) | recette manuelle non exécutée | DISPENSÉ (décision opérateur) — validation automatisée seulement |
| F10 | Cotisations manquantes, fiche famille, champ de fusion | prêt | Automatisé : OK sauf libellé « Adhésion annuelle de  » sans prénom (commit RC12 d79546ec) ; champ de fusion non automatisé — preuves `recette-rc12\preuves\` ; Fusion e-mail : aucun champ remplacé à l'envoi, `{FAMILLE_NOM}` compris ; identique en RC11.5, donc préexistant (A5) — preuves `recette-rc12\preuves\` | À VALIDER SUR PIÈCES |
| F11 | Lot ≥ 100 comptes | prêt : fichier fictif « RecetteCharge » (150 familles CHARGE-xxx, dont un tiers sans adhésion) | Automatisé : OK (154 comptes, contrôle < 1 s, liste 0,7 s, aucune fenêtre figée) — preuves `recette-rc12\preuves\` | À VALIDER SUR PIÈCES |
| C1 | Deux titulaires, deux messages distincts | prêt (2001) | Automatisé : OK (2 messages distincts, compte rendu « … (2 destinataires) ; remise non confirmée ») — preuves `recette-rc12\preuves\` | À VALIDER SUR PIÈCES |
| C2 | Adresse pro jamais automatique | prêt (2002) | Automatisé : OK (pro jamais retenue, motif au journal) ; constat : nouvel « Envoyer » après enregistrement → renvoi aux adresses acceptées — preuves `recette-rc12\preuves\` | À VALIDER SUR PIÈCES |
| C3 | Décès, archive, non-titulaire, enfant | prêt (2002) | Automatisé : OK (décédé, archivé, non-titulaire, enfant exclus avec motif) — preuves `recette-rc12\preuves\` | À VALIDER SUR PIÈCES |
| C3 bis | Restriction juridique (limite connue) | prêt (2003) | Automatisé : OK (adresse d'Eric retirée par sa fiche, seule Anne notifiée ; procédure consignée) — preuves `recette-rc12\preuves\` | À VALIDER SUR PIÈCES |
| C4 | Échec partiel, renvoi limité aux échecs | prêt (2004) | Automatisé : ÉCARTS (refus 550 classé « incertain », pas de relance ; colonne « Notification à vérifier » ; fiche non fermable à reproduire) — preuves `recette-rc12\preuves\` | À VALIDER SUR PIÈCES |
| C5 | Interruption pendant l'envoi | prêt (2005) | Automatisé : OK (arrêt brutal, Béa et Chantal « à vérifier », aucun renvoi, maintenu après validation et modification de la réponse) — preuves `recette-rc12\preuves\` | À VALIDER SUR PIÈCES |
| C6 | Deux postes, envoi simultané | prêt : base B `recetteb`, postes `b-poste1` et `b-poste2` | Automatisé : OK (base B, poste 2 : « déjà en cours d'envoi », chaque adresse une seule fois) — preuves `recette-rc12\preuves\` | À VALIDER SUR PIÈCES |
| C7 | Inscription : comportement RC11.5 | prêt (2007) | Automatisé : NON CONCLUANT (famille à une seule adresse) — preuves `recette-rc12\preuves\` ; C7 bis (famille à 2 adresses) : OK, boîte « Choix d'adresses Emails » conservée — preuves `recette-rc12\preuves\` | À VALIDER SUR PIÈCES |
| C8 | Décision manuelle hors capacité | prêt (2008) | Automatisé : automatique OK (mise en attente) ; décision manuelle laissée à l'opérateur — preuves `recette-rc12\preuves\` ; Forçage manuel : possible et tracé, mais ÉCART (aucune confirmation explicite, réponse non mise à jour) → A4 — preuves `recette-rc12\preuves\` | À VALIDER SUR PIÈCES |
| C9 | Adhésion expirée aux dates demandées | prêt (2006) | Automatisé : OK (« adhésion expirée le 31/12/2026 … ») — preuves `recette-rc12\preuves\` | À VALIDER SUR PIÈCES |
| C10 | 500 demandes | prêt : « RecetteCharge » (400 demandes traitées et 100 en attente) | Automatisé : OK (508 demandes en 0,4 s) ; colonne vide faute de notification dans ce fichier — preuves `recette-rc12\preuves\` | À VALIDER SUR PIÈCES |
| E1 | Ergonomie, petit écran (1366×768 ou mise à l'échelle 125 %) : génération des factures et boîte « adhésion à régulariser » | prêt | Mesuré : boîtes OK ; génération des factures hors écran en 1366×768 à 125 % — preuves `recette-rc12\preuves\` | À VALIDER SUR PIÈCES |
| E2 | Ergonomie, petit écran : liste de sélection des factures (colonne visible, défilement) | prêt | Mesuré : colonne « Adhésion à régulariser » partiellement visible à la taille par défaut — preuves `recette-rc12\preuves\` | À VALIDER SUR PIÈCES |
| E3 | Ergonomie, petit écran : fiche de demande Connecthys (situation, boutons « Envoyer » et « Éditeur » accessibles, compte rendu lisible) | prêt | Mesuré : « Envoyer » et « Éditeur » sous le défilement dans toutes les configurations — preuves `recette-rc12\preuves\` | À VALIDER SUR PIÈCES |
| E4 | Ergonomie, petit écran : liste des demandes, colonne « Notification » | prêt | Mesuré : colonne « Notification » hors champ (défilement horizontal) — preuves `recette-rc12\preuves\` | À VALIDER SUR PIÈCES |
| R1 | Réinstallation de la RC11.5 après C4 et C5 | prêt : portable RC11.5 publié, empreinte conforme à `SHA256SUMS.txt` (commit `7fba96f2`) | Automatisé : OK sur copie (ouverture RC11.5, aucun renvoi) — preuves `recette-rc12\preuves\` | À VALIDER SUR PIÈCES |
| R2 | Chronologie et Infos fichier sous RC11.5 | prêt (même portable RC11.5) | Automatisé : OK (traces sous « Modification d'une cotisation », Informations sur le fichier sans erreur) ; chronologie non ouverte — preuves `recette-rc12\preuves\` | À VALIDER SUR PIÈCES |
| R3 | Cohabitation RC11.5 / RC12 sur base B | prêt : poste `b-rc115` et poste `b-poste1` sur `recetteb` | Automatisé : OK (RC11.5 et RC12 ouvertes sur la base B, aucune erreur, aucune facture) — preuves `recette-rc12\preuves\` | À VALIDER SUR PIÈCES |

### 4.1 Détail F2

**Premier passage (interrompu, aucune facture émise).** Lot du 01/10 au 31/10/2026, capture d'écran transmise par l'opérateur. Boîte « Adhésions à régulariser : 2 personne(s). Contrôle depuis le 01/09/2025 (date saisie dans le type d'adhésion). », rubrique « ADHÉSIONS MANQUANTES (participations passées) ». **MARTIN-RECETTE Zoé** : Accueil de recette, non couvert du 07/10/2026 au 21/10/2026, [Saison 2026-2027], 3 participations dont 0 déjà facturée, aucune adhésion. **PETIT-RECETTE Léo** : non couvert du 14/10/2026 au 14/10/2026, [Saison 2026-2027], 1 participation, adhésion expirée le 31/08/2026 ; cotisation non facturée du 10/09/2025 (« Adhésion - Saison 2025-2026 », 7.50 €) exclue de ce lot, intégrable sur choix explicite. Boutons « Oui » (poursuivre, décision historisée) et « Non » (retour aux paramètres). L'opérateur indique avoir déjà franchi l'étape « Choix des cotisations à créer » en suivant la consigne (décocher Zoé). Il transmet ensuite une capture de cette boîte, montrant deux lignes. La première, « MARTIN-RECETTE Zoé — 7.50 € — Saison 2026-2027, du 01/09/2026 au 31/08/2027 », est sélectionnée et proposée cochée. La seconde, « PETIT-RECETTE Léo — 7.50 € — Adhésion - Saison 2025-2026 du 10/09/2025 — [cotisation antérieure non facturée, à valider] », est décochée. Relevé en lecture seule à 11:52:10 : cotisation n° 9 créée pour Léo (Saison 2026-2027, du 01/09/2026 au 31/08/2027, prestation n° 26 du 31/10/2026, 7,50 €, non facturée) ; historique « Saisie de la cotisation ID9 … (création automatique) » ; aucune cotisation créée pour Zoé ; aucune facture émise à ce stade.

Capture de la page 2 transmise par l'opérateur : 2 factures sélectionnées. MARTIN-RECETTE Paul et Claire : total période 20,00 €, reports impayés 10,00 €, dû total 30,00 €. PETIT-RECETTE Sophie : total période 17,50 €, dû total 17,50 €. Colonne « Adh… » tronquée à droite, avec un indicateur rouge pour MARTIN et orange pour PETIT. Les données préparées comptent 3 prestations d'octobre pour Zoé (07, 14 et 21/10, 10 € chacune) : la répartition 20 € / 10 € est à rapprocher des dates saisies en page 1, ce qui a été demandé à l'opérateur.

**Reprise de F2 à la demande de l'opérateur (« on reprend cette recette »).**
- Aucune facture n'avait été émise lors du premier passage.
- Noethys a été fermé par l'opérateur. L'état précédent a été conservé dans `sauvegardes\Recette_*.avant-reprise-F2-*.dat`.
- La copie `apres-F1` a ensuite été restaurée. Contrôle après restauration : 0 facture, 8 cotisations ; la date de départ 2025-09-01 est conservée.
- Après la fermeture, le profil portable avait un `nomFichier` vide. La liste des derniers fichiers contenait toujours « Recette ». Le nom a été remis à « Recette » ; l'ancien fichier est conservé dans `sauvegardes\Config.rc12.avant-reprise-F2.json`.
- La RC12 a été relancée : fenêtre « Noethys SL 0.1.0 RC12 - [Recette] ».

**Second passage : captures transmises par l'opérateur.**

1. **Page 1.** Période du 01/10/2026 au 31/10/2026. Aucun lot. Date d'émission 16/12/2026, sans date d'échéance. Activité « Accueil de recette » cochée, « Stage de recette » non cochée. Prestations cochées : consommations, cotisations, locations et autres. Les options « Inclure cotisations uniquement si famille sur activités cochées » et « Inclure les prestations antérieures » sont décochées. Toutes les familles sont sélectionnées.
2. **Confirmations historiques de Noethys.** « Vous n'avez pas sélectionné de lot de factures à associer » et « Vous n'avez pas saisi de date d'échéance » (Oui / Non / Annuler).
3. **Boîte « Adhésions à régulariser : 3 personne(s). Contrôle depuis le 01/09/2025 ».**
   - FICTIF Arthur : non couvert du 05/10/2026 au 05/10/2026, 1 participation, aucune adhésion.
   - MARTIN-RECETTE Zoé : non couverte du 07/10/2026 au 21/10/2026, 3 participations, aucune adhésion.
   - PETIT-RECETTE Léo : non couvert le 14/10/2026, 1 participation, adhésion expirée le 31/08/2026 ; cotisation non facturée du 10/09/2025 exclue de ce lot, intégrable sur choix explicite.
4. **Boîte « Choix des cotisations à créer ».**
   - FICTIF Arthur : Saison 2026-2027, 7,50 €. La ligne est sélectionnée ; la coche est peu lisible sous la sélection.
   - MARTIN-RECETTE Zoé : Saison 2026-2027, 7,50 €, **décochée**.
   - PETIT-RECETTE Léo : Saison 2026-2027, du 01/09/2026 au 31/08/2027, 7,50 €, **cochée**.
   - PETIT-RECETTE Léo : Adhésion - Saison 2025-2026 du 10/09/2025, [cotisation antérieure non facturée, à valider], **décochée**.

   Question posée à l'opérateur : Zoé était-elle décochée à l'ouverture, ou l'a-t-il décochée avant la capture ? Réponse : « je l'ai bien decochée ».
5. **Page 2 : 4 factures sélectionnées.**

   | Famille | Total période | Rep. impayés | Dû total | Colonne « Adh… » |
   |---|---|---|---|---|
   | BERNARD-RECETTE Marc | 20,00 € | 22,50 € | 42,50 € | orange |
   | FICTIF Lea | 20,00 € | 0,00 € | 20,00 € | aucun indicateur |
   | MARTIN-RECETTE Paul et Claire | 30,00 € | 0,00 € | 30,00 € | rouge |
   | PETIT-RECETTE Sophie | 17,50 € | 0,00 € | 17,50 € | orange |

   Total : 87,50 € sur la période, 22,50 € de reports, 110,00 € dus. La colonne « Adh… » reste tronquée à droite (à noter pour E2).

   Lecture du code (`IndicateursFacturation`, `OL_Factures_generation_selection.py:155`), sans valeur de verdict :
   - le rouge signale une situation grave, ici une adhésion manquante ;
   - l'orange signale les autres catégories, par exemple une cotisation non facturée.
6. **Page 3 : 4 factures générées le 16/12/2026.**

   | N° | Famille | Total |
   |---|---|---|
   | 000001 | BERNARD-RECETTE Marc | 20,00 € |
   | 000002 | FICTIF Lea | 20,00 € |
   | 000003 | MARTIN-RECETTE Paul et Claire | 30,00 € |
   | 000004 | PETIT-RECETTE Sophie | 17,50 € |

   L'opérateur n'a signalé aucune boîte de confirmation supplémentaire.

   Relevé en lecture seule, après l'émission, sans valeur de verdict :
   - Factures 1 à 4, période du 01/10 au 31/10/2026, sans lot.
     - Facture 3 (MARTIN) : prestations 2, 3 et 4, soit les journées de Zoé des 07, 14 et 21/10.
     - Facture 4 (PETIT) : journée de Léo du 14/10, plus la cotisation n° 10 (Saison 2026-2027, 7,50 €).
     - Facture 2 (FICTIF) : journée d'Arthur du 05/10, plus la cotisation n° 9.
     - Facture 1 (BERNARD) : journées de Hugo et d'Inès du 07/10.
   - Historique, catégorie 22 « Modification d'une cotisation », 12:01:06 :
     - famille 3, Zoé : « Factures émises (lot -) malgré une adhésion à régulariser : MARTIN-RECETTE Zoé — Accueil de recette — non couvert : du 07/10/2026 au 21/10/2026 […] — aucune adhésion ; proposition d'adhésion non retenue » ;
     - famille 5, Léo : « Factures émises (lot -) malgré une adhésion à régulariser : PETIT-RECETTE Léo — cotisation non facturée du 10/09/2025 […] exclue de ce lot — intégrable sur choix explicite ».
   - Historique, catégorie 21 « Saisie d'une cotisation », 12:00:00 : cotisations n° 9 (Arthur) et n° 10 (Léo) « (création automatique) ».
   - Aucune cotisation n'a été créée pour Zoé.
7. **Fiche familiale n° 3 (MARTIN-RECETTE), onglet « Informations », capture transmise par l'opérateur.**
   - Messages : « 2 cotisations à faire ».
     - « Adhésion annuelle de Zoé (7 participation(s) non couverte(s) du 07/10/2026 au 09/12/2026) ».
     - « Adhésion famille (7 participation(s) non couverte(s) du 07/10/2026 au 09/12/2026) ».
   - État du compte : total des prestations 70,00 €, solde de -70,00 €.
   - Pour F5 et F10, les deux types sont affichés comme « à faire » alors que l'activité accepte l'un ou l'autre. C'est à l'opérateur d'apprécier ce libellé lors de F10.
8. **Historique de la fiche famille (Outils → Historique), capture transmise par l'opérateur.** Filtre famille : MARTIN-RECETTE Paul et Claire. Une ligne : 16/12/2026, 12:01:06, RECETTE Admin, MARTIN-RECETTE, catégorie « Modification d'une coti… », action « Factures émises (lot -) malgré une adhésion à régulariser : MARTIN-RECETTE Zoé — Accueil de recette — non couvert : du 07/10… ». Le texte est tronqué à l'affichage ; il figure en entier dans la base.
9. **Lot de novembre (01/11–30/11/2026), non émis : capture de la boîte « Choix des cotisations à créer », transmise par l'opérateur.** Deux lignes :
   - « MARTIN-RECETTE Zoé — 7.50 € — Saison 2026-2027, du 01/09/2026 au 31/08/2027 » : de nouveau proposée, ligne sélectionnée ;
   - « PETIT-RECETTE Léo — 7.50 € — Adhésion - Saison 2025-2026 du 10/09/2025 — [cotisation antérieure non facturée, à valider] » : décochée.

   Code : le bouton « Cancel » de cette boîte revient en arrière sans rien créer (`DLG_Factures_generation.py:296-297`).
10. **Lot de novembre : boîte « Adhésions à régulariser : 2 personne(s). Contrôle depuis le 01/09/2025 », capture transmise par l'opérateur.**
    - Rubrique « ADHÉSIONS MANQUANTES (participations passées) » : « MARTIN-RECETTE Zoé — Accueil de recette — non couvert : du 07/10/2026 au 18/11/2026 [Saison 2026-2027] (5 participation(s), dont 3 déjà facturée(s)) — aucune adhésion ».
    - Rubrique « COTISATIONS ANTÉRIEURES NON FACTURÉES (jamais intégrées automatiquement) » : « PETIT-RECETTE Léo — cotisation non facturée du 10/09/2025 (« Adhésion - Saison 2025-2026 », 7.50 €) exclue de ce lot — intégrable sur choix explicite ».
    - Arthur et Léo, dont l'adhésion 2026-2027 a été créée en octobre, ne figurent plus parmi les adhésions manquantes.

Verdict F2 : « F2 conforme » (opérateur, 16/12/2026).

### 4.2 Campagne automatisée (16/12/2026, à partir de 12:49)

- Les manipulations ont été déléguées à l'outil de pilotage, à la demande de l'opérateur. L'outil est qualifié sur F3.
- Rapport consolidé et preuves : `F:\Dev\Noethys-SL-qualif-bdd\recette-rc12\preuves\RAPPORT_CONSOLIDE_RC12.md`. Les preuves sont hors dépôt : elles contiennent les données fictives.
- Les résultats techniques ne sont pas des verdicts. Les scénarios restent « À VALIDER SUR PIÈCES » par l'opérateur.

### 4.3 Reprise après l'arrêt inattendu du poste (17/12/2026, 05:47)

- Aucun redémarrage volontaire, aucune VM ni Sandbox, horloge non modifiée, aucune reconstruction du candidat.
- Preuves RC12 : `sha256sum -c MANIFESTE_RC12_PREUVES.sha256` sans aucun écart (640 entrées ; empreinte du manifeste `18652339…dfb3f`).
- `portable\Noethys.exe` : SHA256 `bb1e64b1…81df`, identique au candidat. Profil `Portable\Config.json` : `nomFichier` = « Recette ».
- Fichiers fictifs SQLite (21 fichiers, dont `Recette_*` et `RecetteCharge_*`) : `PRAGMA integrity_check` = ok, lus en lecture seule.
- Base B MariaDB 11.8.6 redémarrée par `outils\base_b_mariadb.ps1 -Action demarrer` (127.0.0.1:3403) ; `CHECK TABLE` OK sur `portail_actions`, `parametres`, `factures`, `cotisations`.
- Capture SMTP : script `capture_smtp.py` identique (SHA256 `3d7ab875…3e82f`) relancé depuis `recette-rc12\reprise-20261217\outils\`. Il écrit dans `reprise-20261217\capture-smtp\`, pour que `capture-smtp\`, couvert par le manifeste, ne soit plus modifié.
- Portable RC12 relancé par `outils\recette.ps1 lancer rc12` (fenêtre « Noethys SL 0.1.0 RC12 », boîte d'identification du fichier « Recette » en attente de l'opérateur).
- F9 : résultats déjà consignés (§ 2 bis, 39/39) ; aucune relance.
- Premier scénario non validé : **F3** (À VALIDER SUR PIÈCES, preuves `preuves\F3\`).
- **Recette RC12 suspendue** le 17/12/2026 à la demande de l'opérateur, sans verdict sur F3. La RC12 a été fermée à la boîte d'identification, sans ouvrir le fichier ; la capture de reprise a été arrêtée (aucun message reçu). Manifeste re-vérifié après la suspension : aucun écart. Reprise prévue à F3.

## 5. Anomalies

| # | Scénario | Constat de l'opérateur | Gravité | Suite |
|---|---|---|---|---|
| A1 (candidate) | C4 | Envoi à plusieurs destinataires par SMTP : un refus explicite 550 est classé « incertain » (`DLG_Mailer.py:694-700`). Pas de relance de l'adresse refusée, colonne « Notification à vérifier ». L'envoi unique et Mailjet traitent pourtant ce refus comme un échec. | à qualifier par l'opérateur | aucun correctif sans décision |
| A2 (classée) | C4 | Reproduction instrumentée (`preuves/A2-*`). La fiche est inactive pendant les boîtes, et un clic souris réel est sans effet. L'état bloqué n'apparaît qu'après des messages BM_CLICK envoyés par l'outil à une fenêtre inactive, ce qu'aucun utilisateur ne peut faire. **Défaut du pilotage graphique, pas de l'application.** | sans objet | outil corrigé (plus aucun BM_CLICK) |
| A3 (candidate) | F10 | « Adhésion annuelle de  » sans nom pour les individus sans prénom (`UTILS_Cotisations_manquantes.py:119`, commit d79546ec). | mineure probable | à qualifier |
| A4 (candidate) | C8 | Forçage hors capacité dans « Traitement manuel des réservations » : aucune confirmation explicite (seuls une croix rouge et une infobulle « places disponibles : -1 ») ; la réponse de la demande reste « 1 réservation en attente ». | exigée par l'arbitrage C8 | à corriger (RC12.1) |
| A5 (préexistant) | F10 | Éditeur d'Emails : les champs de fusion ne sont pas remplacés dans le message transmis, alors que la vérification préalable les juge remplacés. Identique en RC11.5. | à arbitrer | — |
| O1 (constat, établi) | C2 | Étude ETUDE-RENVOI : sans fermer la fiche, un second clic ne renvoie rien, et une réponse modifiée renvoie (légitime). Après « Fermer » (enregistrement de la demande validée, `EffacerConfirmationsCompletes`), un nouvel « Envoyer » renvoie le même document à toutes les adresses. | décision métier | proposition RC12.1 |
| O2 (préexistant) | F7 | Aperçu d'impression des listes vide, identique en RC11.5. | à arbitrer | — |
| O3 (constat) | F8 | La mention « Impayés » des rééditions est recalculée à chaque réédition, comme dans Noethys d'origine. | à arbitrer | — |

### 5.1 Arbitrages de la direction (16/12/2026)

- **A1 : correction obligatoire.** Distinguer les refus SMTP explicites des véritables incertitudes de transmission. Harmoniser les comportements SMTP et Mailjet.
- **A2 : correction obligatoire** si le défaut applicatif est confirmé (reproduction instrumentée demandée).
- **A3 : correction du libellé obligatoire**, notamment pour les personnes morales et les sections associatives sans prénom.
- **F7 : défaut historique accepté** pour cette version, inscrit dans la dette technique.
- **F8 : comportement historique accepté**, à condition que les références, les lignes et les montants de la facture restent inchangés.
- **F9 : dispense maintenue.**
- **C8 : vérifier aussi le parcours de forçage manuel** sur la base fictive, avec confirmation explicite et contrôle de la capacité.
- **Aucune modification immédiate du code gelé.** En fin de campagne : un plan de correction consolidé et une proposition de RC12.1, avec des tests de non-régression ciblés.

## 6. Verdict

**Recette en cours, aucun verdict.** La publication reste NO-GO jusqu'à ce que tous les scénarios soient déclarés conformes par l'opérateur, puis validés par la direction.
