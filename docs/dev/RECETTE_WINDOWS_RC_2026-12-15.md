# Recette Windows de la RC12 — facturation (adhésions L0–L7) et Connecthys (MAIL-MULTI-01)

**Préparée le 15/12/2026, à exécuter sur l'exécutable Windows du candidat `Noethys-SL-0.1.0-rc.12` (artefact de la CI `noethys-sl-rc12-windows.yml`), avant toute publication.** Vérifier d'abord que `BUILD-INFO.txt` du Setup installé porte le SHA du candidat et que les empreintes correspondent à `SHA256SUMS.txt`. Aucune base de production, aucun profil portable pointant la production, aucun envoi vers une vraie adresse.

## 0. Préparation

| Étape | Attendu |
|---|---|
| Télécharger l'artefact `Noethys-SL-0.1.0-rc.12-Windows-candidat` du run CI (Setup, portable, `SHA256SUMS.txt`, `BUILD-INFO.txt`, `QUALIFICATION-RC12.json`) | Empreintes conformes ; « À propos → Notes de versions » affiche la section « Version Noethys SL 0.1.0 RC12 » en tête ; titre de fenêtre « 0.1.0 RC12 » |
| Poste de recette **isolé** ; profil Noethys neuf (pas de `Config.json` existant) | Aucune base réelle déclarée |
| Base A : SQLite fictive. Base B : MariaDB 11.8 ou MySQL 5.7 **jetable** sur 127.0.0.1, restaurée depuis une copie anonymisée ou fictive | Jamais la sauvegarde de production en clair sur un poste non maîtrisé |
| Expéditeur de test : serveur SMTP local de capture (par exemple `python -m aiosmtpd -n -l 127.0.0.1:2525`) ; adresses de familles en `@example.test` | Les messages arrivent dans la capture, aucun ne sort du poste |
| Sauvegarde de la base de recette avant chaque scénario | Retour possible à l'état initial |

## 1. Facturation et adhésions

| # | Scénario | Attendu |
|---|---|---|
| F1 | Type d'adhésion par défaut : renseigner la date de départ du contrôle 01/09/2025 (fenêtre existante du type d'adhésion) | Valeur enregistrée, relue à la réouverture |
| F2 | Lot ALSH du mois, un enfant sans adhésion depuis octobre, factures d'octobre déjà émises | Boîte nominative « adhésion à régulariser » (personne, activité, période) ; « Oui » poursuit ; trace historique « Modification d'une cotisation » au texte « Factures émises (lot …) malgré une adhésion à régulariser » ; l'enfant reste signalé au lot suivant tant que rien n'est régularisé |
| F3 | Même lot, case « Cotisations » décochée | Contrôle toujours actif, signalement sans création |
| F4 | Unité par défaut à dates fixes (saison 01/09–31/08) | Proposition d'une adhésion de saison 2026-2027 à 7,50 €, cochée ; antérieures et anticipées décochées |
| F5 | Adhésion de type famille ou autre type exigé par l'activité | Aucune double adhésion proposée |
| F6 | Cotisation antérieure non facturée | Listée, intégrée seulement sur choix explicite ; trace « Modification d'une cotisation » au texte « Cotisation antérieure non facturée intégrée sur décision explicite » |
| F7 | Liste de sélection des factures | Colonne « Adhésion à régulariser » (rouge / orange), une ligne par personne ; menu contextuel « Ouvrir la fiche famille » et « Détail des adhésions à régulariser » ; recherche, impression et export incluent la colonne |
| F8 | Facture déjà émise rééditée | Strictement identique à l'origine |
| F9 | Décembre facturé le 05/01/2027 (date système avancée sur le poste de recette uniquement) | Exercice de décembre conservé ; cotisation non facturée de décembre retenue ; aucune adhésion glissante de 12 mois |
| F10 | Liste « Cotisations manquantes », fiche famille, champ de fusion `{COTISATIONS_MANQUANTES}` | Contrôle par individu ; anomalies d'intégrité seulement en interne ; libellés familles factuels, sans anomalie technique ni décompte présenté comme une dette |
| F11 | Lot important (≥ 100 comptes) | Contrôle sans attente perceptible ; aucune fenêtre figée |

## 2. Connecthys

| # | Scénario | Attendu |
|---|---|---|
| C1 | Demande de réservation, famille à 2 titulaires avec adresse personnelle | « Envoyer » : aucune boîte de choix, 2 messages distincts dans la capture (chacun à un seul destinataire, aucune adresse de l'autre parent visible) ; libellé « acceptée par le serveur d'envoi … (2 destinataires) ; remise non confirmée » |
| C2 | Titulaire avec adresse pro seulement, ou adresse pro choisie pour les factures | Adresse pro non utilisée ; motif dans le journal ; l'éditeur permet de l'ajouter |
| C3 | Titulaire décédé, fiche archivée, responsable non titulaire, enfant avec adresse | Jamais destinataires automatiques |
| C3 bis | Limite connue : titulaire qui ne doit pas être contacté (restriction juridique fictive) | Aucune case dédiée dans Noethys ; retirer son adresse personnelle de la fiche → plus destinataire ; consigner la procédure pour l'équipe |
| C4 | Arrêter la capture SMTP pour une seule adresse (ou adresse refusée par le serveur local) | Demande inchangée ; compte rendu « en échec : … » ; colonne « Notification partielle » ; nouveau « Envoyer » vise seulement l'adresse en échec |
| C5 | Tuer le processus Noethys (gestionnaire des tâches) pendant un envoi à 3 adresses, relancer | Aucun message renvoyé ; statut « à vérifier » pour les adresses sans compte rendu ; il reste après validation de la demande et après modification de la réponse |
| C6 | Base B, deux postes sur la même demande, « Envoyer » simultané | Un seul envoi ; l'autre poste journalise « déjà en cours d'envoi » |
| C7 | Demandes d'inscription, de location, factures et reçus | Comportement RC11.5 inchangé (boîte de choix conservée pour inscriptions et locations) |
| C8 | Traitement manuel d'une demande hors capacité (principe du 16/11/2026) | Toujours possible, signalé et historisé |
| C9 | Demande de réservation pour des dates postérieures à la fin d'une adhésion civile 2026 | « Adhésion manquante » ou « expirée » aux dates demandées, pas « en cours » |
| C10 | Ouverture de la liste de 500 demandes | Colonne « Notification » renseignée sans ralentissement |

## 3. Retour arrière

| # | Scénario | Attendu |
|---|---|---|
| R1 | Après C4 et C5, réinstaller la RC11.5 sur la base de recette | Ouverture normale ; suivi lu ; aucune adresse « à vérifier » renvoyée automatiquement |
| R2 | Après F2 et F6 (traces d'adhésion présentes), ouvrir sous RC11.5 « Chronologie » d'une famille et « Informations sur le fichier » | Ouverture **sans erreur** (catégorie connue de la RC11.5) ; traces visibles sous « Modification d'une cotisation » |
| R3 | Base B partagée : un poste en RC11.5 et un poste en RC12 ouverts simultanément ; consulter l'historique et la liste des demandes sur le poste RC11.5 | Aucune erreur ; aucune facturation lancée depuis le poste RC11.5 (consigne de déploiement) |

## 4. Critères de sortie

Tous les scénarios conformes, captures d'écran et extraits de la capture SMTP rangés hors dépôt s'ils contiennent des données ; anomalie bloquante = **NO-GO** de publication.
