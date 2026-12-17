# Plan de correction consolidé et proposition de RC12.1 (16/12/2026)

- **Base** : recette Windows du candidat RC12 (`Noethys.exe` du SHA gelé `1d3d78b3`), manuelle puis automatisée.
- **Sources** :
  - [JOURNAL_RECETTE_RC12_2026-12-16.md](JOURNAL_RECETTE_RC12_2026-12-16.md) ;
  - rapport consolidé et preuves dans `F:\Dev\Noethys-SL-qualif-bdd\recette-rc12\preuves\`.

**Statut : proposition.** Aucun code n'a été modifié. Le code gelé `1d3d78b3` reste la référence de la RC12. La RC12.1 ne sera construite qu'après validation de ce plan.

## 1. Corrections obligatoires (arbitrages de la direction)

| # | Défaut constaté (preuve) | Correction proposée | Fichiers concernés (SHA gelé) | Tests de non-régression ciblés |
|---|---|---|---|---|
| **A1** | En envoi SMTP à plusieurs destinataires, un refus explicite 550 est classé « incertain ». L'adresse refusée n'est jamais relancée et la colonne affiche « Notification à vérifier » au lieu de « partielle » (`preuves/C4`). | Classer en **échec certain**, avec nouvelle tentative limitée à cette adresse, les refus explicites du serveur : `SMTPRecipientsRefused`, `SMTPSenderRefused`, `SMTPDataError` avec code 5xx. Les codes 4xx temporaires doivent être classés en échec certain eux aussi, avec nouvelle tentative possible. Ne laisser « incertaines » que les vraies incertitudes de transmission : coupure, délai dépassé ou exception après DATA sans réponse du serveur, arrêt du logiciel. Aligner le multi-destinataires SMTP sur la voie Mailjet (`refus_explicite`) et sur l'envoi unique (`refus_explicit`), avec une seule fonction de classement commune. | `Dlg/DLG_Mailer.py` (multi SMTP l. 694-700 ; unique l. 557-573 ; Mailjet l. 826) ; `Utils/UTILS_Emails_acceptes.py` (statuts) | 1) SMTP multi : refus 550 au RCPT puis au DATA → `echecs`, statut « partielle », nouvelle tentative vers cette seule adresse. 2) Erreur 421/4xx → échec, nouvelle tentative possible. 3) Délai dépassé ou coupure après DATA → incertaine, jamais renvoyée (non-régression C5). 4) Même table de cas pour Mailjet et l'envoi unique. 5) Colonne et compte rendu : libellés « Notification partielle » et « en échec : … ». |
| **A3** | « Adhésion annuelle de  » sans nom pour les individus sans prénom (personne morale, sections). Les mentions identiques de deux sections se confondent (`preuves/F10`). | Libellé construit avec le **prénom s'il existe, sinon le nom** de l'individu. Exemples : « Adhésion annuelle de CLUB FICTIF - SECTION A », « … de Zoé ». Une mention par individu, sans fusion de libellés identiques. | `Utils/UTILS_Cotisations_manquantes.py:115-120` | Individu sans prénom, individu avec prénom, deux sections homonymes ou sans prénom : deux mentions distinctes et nommées. Même vérification pour la liste, la fiche famille et le champ de fusion. |
| **A4** (arbitrage C8) | Le forçage hors capacité dans « Traitement manuel des réservations » est possible et tracé, mais **sans confirmation explicite**. Le signalement se limite à une croix et une infobulle « places disponibles : -1 ». La réponse de la demande reste « 1 réservation en attente » (`preuves/C8-forcage`). | Au passage en « Réservation » d'une case sans place, en mode manuel : boîte de **confirmation explicite**, rappelant les places maximales et prises et la date (« Confirmer la réservation hors capacité ? »). « Non » laisse la case inchangée. « Oui » trace « Réservation confirmée hors capacité (2/1 places) » dans l'historique et le journal de la demande. La réponse de la demande est recalculée, ou proposée à la mise à jour, avant la notification. Le principe du 16/11/2026 n'est pas remis en cause : la décision humaine reste toujours possible. | Changement d'état de la case dans la grille (`Ctrl/CTRL_Grille.py` : menu Réservation/Attente/Refus, contrôle `HasPlaceDisponible`) ; mode manuel (`Dlg/DLG_Saisie_portail_demande.py` : `Traitement(mode="manuel")`, correction de la grille d'une demande traitée) | 1) Hors capacité, réponse « Non » : aucune écriture. 2) « Oui » : réservation, historique, journal, réponse mise à jour. 3) Avec de la place : aucune boîte (pas de friction inutile). 4) Traitement automatique : mise en attente inchangée (non-régression C8). |

## 2. Défaut sans correction applicative

| # | Constat | Décision |
|---|---|---|
| **A2** | Reproduction instrumentée (`preuves/A2-propre`, `preuves/A2-fermer-pendant-boite`, `instrumentation.tsv`) : la fiche est inactive pendant les boîtes d'envoi, et un clic souris réel est sans effet. Le blocage n'apparaît qu'après des messages programmatiques `BM_CLICK` envoyés à une fenêtre inactive. | **Défaut du pilotage graphique.** Correction faite dans l'outil, sans correctif applicatif (condition de l'arbitrage non remplie). Durcissement facultatif : ignorer « Envoyer » et « Fermer » réentrants pendant un envoi. |

## 3. Points soumis à décision (non arbitrés)

| # | Constat établi | Options |
|---|---|---|
| **O1** | `preuves/ETUDE-RENVOI` : dans la même fiche, un second « Envoyer » ne renvoie rien et un document modifié renvoie, ce qui est légitime. Mais **après « Fermer »**, l'enregistrement de la demande validée efface le suivi complet (`EnregistrerDemande` → `EffacerConfirmationsCompletes`). Tout nouvel « Envoyer » renvoie alors le même document à toutes les adresses : Julie a reçu 3 messages identiques. | a) Conserver le suivi complet (ou l'empreinte et la date d'envoi) après l'enregistrement, et demander une confirmation explicite « déjà envoyé le … à … : renvoyer ? ». b) Garder le comportement actuel et le documenter. **Recommandation : a)**, intégrable à la RC12.1 avec A1, car le code est voisin. |
| **A5** | Éditeur d'Emails : aucun champ de fusion n'est remplacé dans le message transmis (`{FAMILLE_NOM}`, `{PIECES_MANQUANTES}`, `{COTISATIONS_MANQUANTES}`), alors que `VerifieFusion` les juge remplacés. Comportement **identique en RC11.5** : défaut préexistant (`preuves/F10-fusion*`). | Qualifier d'abord le chemin réel d'envoi de l'éditeur, sans doute le lot asynchrone (MAIL-MULTI-01, `c3e8184d`), qui reconstruirait les messages à partir du texte non fusionné. Test « destinataires familles → message transmis fusionné ». À arbitrer : correction RC12.1 ou dette technique. |
| **E1–E4** | Mesures sur 5 configurations d'écran (`preuves/E1-E4/mesures.json`) : génération des factures hors écran en 1366×768 à 125 % ; « Envoyer » et « Éditeur » sous le défilement dans la fiche de demande ; colonnes « Adhésion à régulariser » et « Notification » hors champ à la taille par défaut. | À juger par l'opérateur sur les captures. Si correction : tailles minimales et ordre des colonnes, avec la colonne de notification avant les colonnes secondaires, et bloc « Email » au-dessus de la ligne de flottaison. Pas de nouveau menu ni paramètre. |
| **F4 (limite)** | Seules les personnes ayant une participation dans le lot sont contrôlées. Un enfant qui ne fréquente plus n'est plus signalé dans les lots suivants (il reste visible dans la liste des cotisations manquantes et sur la fiche famille). | Décision métier : accepter, ou étendre le signalement aux familles facturées du lot. |

## 4. Acceptés en l'état (dette technique)

- **F7** : aperçu d'impression des listes vide, défaut historique identique en RC11.5. À inscrire dans la dette technique.
- **F8** : la mention « Impayés » des rééditions est recalculée à chaque réédition, comportement historique accepté. Garde-fou testé : références, lignes et montants inchangés (`test_reedition_conserve_les_lignes…`).
- **F9** : dispense maintenue.
- C7, cas à une seule adresse : envoi direct sans boîte, conforme au comportement d'origine.

## 5. Proposition de RC12.1

- **Périmètre** : A1, A3, A4 (obligatoires) ; O1 option a) et A5 si la direction les retient. Rien d'autre.
- **Branche** : `wx`, en commits traçables. Les règles communes (A1, A3, O1) sont propagées vers `main`, puis qualifiées sur `qt` selon l'invariant de non-régression. Aucune nouvelle branche, aucun force-push.
- **Versions.txt** : section « Version Noethys SL 0.1.0 RC12.1 (JJ/MM/AAAA) » en tête, une ligne par correction effectivement livrée.
- **Qualification** :
  1. tests ciblés du § 1 et suites existantes `test_connecthys_mail_multi*`, `test_connecthys_reprises*`, `test_noethys_sl_adhesions_*`, `test_connecthys_confirmation_partielle` ;
  2. CI rapide ;
  3. build Windows du candidat ;
  4. **rejeu automatisé de la campagne** avec l'outil de qualification graphique, sur une base fictive restaurée à l'identique : F2–F11, C1–C10, C3 bis, C7 bis, C8-forçage, A2-propre, ETUDE-RENVOI, R1–R3, E1–E4 ;
  5. validation sur pièces par l'opérateur.
- **Critère de sortie** : A1, A3 et A4 conformes, aucune régression sur les scénarios conformes de la RC12, décision consignée sur O1, A5 et E1–E4.
