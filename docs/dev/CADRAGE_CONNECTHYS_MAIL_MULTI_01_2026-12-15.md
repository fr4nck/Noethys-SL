# Cadrage — CONNECTHYS-MAIL-MULTI-01 : courriels Connecthys aux deux adresses des familles (15/12/2026)

**Statut : préparation, lecture seule. Aucun code modifié, aucun envoi. Chantier indépendant du chantier adhésions (L0–L7), à engager sur validation, avant la qualification finale de la prochaine RC.**

Relevé sur `wx` @ `4eaaf4c8` (RC11.5).

## 1. Objectif

Envoyer les réponses aux demandes Connecthys (confirmation de réservation, d'inscription, de renseignements…) **à toutes les adresses utiles de la famille**, typiquement les deux parents titulaires, sans que l'opérateur doive les cocher une à une, sans doublon ni renvoi intempestif.

## 2. Existant

### 2.1 Réponse à une demande du portail

- `Dlg/DLG_Saisie_portail_demande.py:1624-1656` (`OnBoutonEnvoyer` → `Envoyer(visible=False)`) appelle `UTILS_Envoi_email.EnvoiEmailFamille(..., listeAdresses=[], cle_suivi=CleSuiviDemande(IDaction, "reponse"), empreinte=...)`. Le modèle dépend du type de demande (`:1167-1176`). `portail_actions.email_date` n'est renseignée qu'en cas de succès (`:1659`).
- Reçu de règlement (`:1863`) et facture (`:2018`, `:2069`, via `Edition_facture.EnvoyerEmail` `:2820`) suivent le même chemin.
- `Utils/UTILS_Envoi_email.py:56` `EnvoiEmailFamille` : liste vide → `GetAdresseFamille(IDfamille)`.
- `GetAdresseFamille` (`UTILS_Envoi_email.py:335-405`) lit `individus.mail` et `individus.travail_mail` de **tous les titulaires** (`rattachements.IDcategorie=1 AND titulaire=1`), sans doublon :
  - 1 adresse → envoi direct ;
  - plusieurs → `wx.MultiChoiceDialog` **sans présélection**, même en mode « Envoyer » sans éditeur ; Annuler = pas d'envoi.
  - **C'est le point de friction** : la seconde adresse n'est atteinte que si l'opérateur la coche.
- `DLG_Mailer` envoie un message par destinataire (`Dlg/DLG_Mailer.py:973`) ; historique une ligne par message (`:1123`, `:1178`).
- **Suivi anti-doublon, propre à `wx`** : `Utils/UTILS_Emails_acceptes.py`, utilisé dans `UTILS_Envoi_email.py:88-149` ; adresses acceptées / incertaines par clé et empreinte ; un renvoi ne vise que les adresses restantes ; une adresse incertaine bloque le renvoi automatique.

### 2.2 Autres envois (hors périmètre a priori)

- Factures et rappels par lot : `GetAdresseFamille(choixMultiple=False, muet=True)` → **une seule** adresse (`DLG_Factures_email.py:232`, `DLG_Rappels_email.py:170`), ou l'adresse configurée sur la famille (`familles.email_factures`, `email_recus`, `email_depots`, mono-adresse, `ResoudreAdresseConfiguree` `UTILS_Envoi_email.py:296`).
- Envois groupés déjà multi-adresses : `GetAdressesFamilles` (`UTILS_Envoi_email.py:409-561`, modes all / all_perso / all_pro / *_first / selection), avec interface — **modèle de règle à réutiliser** sous forme sans interface.

### 2.3 Côté Connecthys

- Compte : `familles.internet_identifiant / internet_mdp / internet_actif` ; aucune colonne courriel de compte.
- Synchronisation (`UTILS_Portail_synchro.py:847-858`, `:911-916`, `:947`) : `individus.mail` seulement (pas `travail_mail`) des titulaires actifs non décédés, au plus **3**, joints par « ; », chiffrés dans `User.email`. Les courriels émis par le serveur Connecthys (Flask-Mail) sont hors Noethys.

### 2.4 Tests existants

- `tests/test_connecthys_confirmation_partielle.py` : plusieurs adresses simulées, envoi partiel puis renvoi aux seules restantes.
- Autres : `test_rail1_portail_recu`, `test_rail1_mail_familles`, `test_mailer_unique_uncertain`, `test_noethys_sl_mailjet_acceptation`, `test_connecthys_mailjet_lot_asynchrone`, `test_connecthys_smtp_lot_asynchrone`, `test_audit_reseau_emails` (SMTP local 127.0.0.1), `test_vanilla_mailjet_email_confirmation`.
- **`tests/_garde_reseau.py` ne bloque ni SMTP ni Mailjet** : l'absence d'envoi réel repose sur les doublures de chaque test. À renforcer pour ce chantier (garde d'envoi explicite).

### 2.5 Branches

`UTILS_Emails_acceptes.py` et le test de confirmation partielle n'existent que sur `wx` ; `main` et `qt` sont identiques entre elles et sans `cle_suivi` / `empreinte`. Le chantier est donc **propre à `wx`** dans un premier temps ; un report vers `main` / `qt` serait un chantier séparé.

## 3. Proposition (à valider)

1. **Règle de destinataires, sans interface** : nouvelle fonction de résolution (sur le modèle de `GetAdressesFamilles`) retournant, pour une famille, les adresses `mail` des titulaires actifs non décédés, puis leurs `travail_mail` seulement si aucun `mail` — à arbitrer (A1).
2. **Réponse Connecthys** : en mode « Envoyer », envoi à toutes les adresses retenues, sans boîte de choix ; l'éditeur (mode visible) garde la boîte, **présélectionnée** sur ces adresses.
3. **Anti-doublon** : réutiliser `UTILS_Emails_acceptes` par adresse normalisée (casse, espaces, doublons perso/pro).
4. **Statut** : `email_date` renseignée quand au moins une adresse est acceptée, avec historique par adresse et signalement des adresses en échec — à arbitrer (A4).
5. **Aucun nouveau menu ; paramètre** seulement si la direction le souhaite (A2).

## 4. Arbitrages nécessaires

- **A1** : adresses visées — `mail` de tous les titulaires seulement (cohérent avec la synchronisation), ou aussi `travail_mail` (adresse d'employeur possible, consentement) ? Limite (2, 3 comme la synchro, aucune) ?
- **A2** : comportement fixe ou option dans les paramètres Portail existants ?
- **A3** : périmètre — réponses aux demandes seulement, ou aussi reçus et factures envoyés depuis l'écran de demande ?
- **A4** : statut en cas d'envoi partiel (une adresse acceptée, l'autre en échec ou incertaine).

## 5. Risques et points de vigilance

- Doublement du volume d'envoi (quota Mailjet / SMTP, `nbre_mails` par lot `UTILS_Envoi_email.py:848`).
- Adresse incertaine bloquant le renvoi aux autres (comportement actuel à conserver ou affiner).
- Validation : `ValidationEmail` (`:266`) non appelée sur ce chemin ; `travail_mail` limité à 50 caractères.
- Titulaires décédés ou dossiers archivés : filtrés par la synchro, pas par `GetAdresseFamille`.
- Non-régression du principe « l'opérateur décide » et de l'anti-doublon de la RC11.x.

## 6. Plan de qualification envisagé

- Tests unitaires de la règle de destinataires (0, 1, 2 titulaires ; perso/pro ; doublons ; décès ; casse).
- Extension de `test_connecthys_confirmation_partielle` : deux adresses par défaut, envoi partiel, renvoi limité, adresse incertaine.
- **Garde d'envoi explicite** dans les tests (SMTP et Mailjet interdits hors doublure).
- Recette manuelle sur base fictive avec un serveur SMTP local (127.0.0.1), jamais vers de vraies adresses.
- MySQL 5.7.44 / MariaDB 11.8.6 si une requête change.
