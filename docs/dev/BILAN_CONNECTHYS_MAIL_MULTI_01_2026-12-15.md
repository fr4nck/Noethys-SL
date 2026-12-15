# Bilan — CONNECTHYS-MAIL-MULTI-01 : notifications de réservation à toutes les adresses de la famille (15/12/2026)

**Statut : validé fonctionnellement le 15/12/2026, précisé le même jour (§ 2 bis), commité localement (voir le bilan final de la RC). Aucun push, aucun envoi réel, aucune donnée de production modifiée.**

- Cadrage : [CADRAGE_CONNECTHYS_MAIL_MULTI_01_2026-12-15.md](CADRAGE_CONNECTHYS_MAIL_MULTI_01_2026-12-15.md) ; règles fonctionnelles fixées par la direction le 15/12/2026 (elles remplacent les arbitrages A1 à A4 du cadrage).
- Arbre de travail : `F:\Dev\Noethys-SL-L0L1-2026-12-14`, *detached HEAD* sur `wx` @ `4eaaf4c8` (RC11.5), à la suite des lots adhésions L0–L7 (validés). Aucune branche créée.
- Chantier propre à `wx` : il s'appuie sur le suivi anti-doublon `UTILS_Emails_acceptes`, absent de `main` et `qt` (voir § 8).

## 1. Ce qui change pour l'opérateur

| Avant (RC11.5) | Après |
|---|---|
| Bouton « Envoyer » d'une demande de réservation : dès 2 adresses de titulaires (perso et pro confondues), boîte de choix **sans aucune présélection** ; Annuler = aucun envoi | Aucune boîte : toutes les adresses retenues reçoivent la notification, chacune par un message individuel |
| Adresse pro proposée comme une adresse perso | Adresse pro jamais utilisée automatiquement (l'opérateur peut l'ajouter dans l'éditeur) |
| « Email de réponse envoyé le … » | « Notification acceptée par le serveur d'envoi le … (2 destinataires) ; remise non confirmée » |
| Échec partiel : demande « en attente » de confirmation, sans détail visible | Compte rendu par destinataire : acceptées, en échec (nouvelle tentative possible), à vérifier ; statut visible dans l'écran et dans la nouvelle colonne « Notification » de la liste des demandes |
| Une adresse incertaine bloquait tout nouvel envoi automatique | Elle n'est jamais renvoyée automatiquement, sans bloquer les autres adresses |
| Arrêt du logiciel pendant un envoi : adresses déjà acceptées non mémorisées → renvoi possible au redémarrage | Écriture préalable « en cours » et acceptation enregistrée message par message : aucun double envoi |

L'éditeur d'emails (« Éditeur d'Emails ») s'ouvre prérempli avec toutes les adresses retenues ; l'opérateur peut en retirer ou en ajouter (principe « le logiciel assiste, l'opérateur décide »). Aucun nouveau menu, aucun nouveau paramètre : la seule addition visible est une colonne de la liste des demandes, configurable comme les autres.

## 2. Règles fonctionnelles et leur mise en œuvre

| Règle (15/12/2026) | Mise en œuvre | Preuves |
|---|---|---|
| Toutes les adresses personnelles valides des responsables autorisés | `UTILS_Envoi_email.AdressesNotificationFamilles` : `individus.mail` de tous les **titulaires** du dossier (`rattachements.IDcategorie=1 AND titulaire=1`), comme la synchronisation Connecthys ; un champ peut contenir plusieurs adresses séparées par « ; » ou « , » | `RegleDestinatairesTests` (0, 1, 2, 6 adresses ; champ multiple) |
| Adresses pro seulement si désignées comme adresses de contact | Noethys n'a aucune désignation propre aux notifications ; une adresse choisie pour les factures, reçus ou avis de dépôt (`familles.email_*`) **ne vaut pas** autorisation (précision du 15/12/2026) : l'adresse pro n'est donc jamais utilisée automatiquement ; un responsable non titulaire non plus | `test_adresse_pro_jamais_automatique`, `test_adresse_pro_choisie_pour_les_factures_non_autorisee_pour_les_reservations`, `test_responsable_non_titulaire_jamais_automatique` |
| Aucune limite arbitraire | Aucune troncature (la synchronisation Connecthys garde ses 3 adresses, inchangée) | `test_aucune_limite_du_nombre_d_adresses` |
| Déduplication | Sans casse ni espaces, dans la règle et à nouveau au moment de l'envoi | `test_adresses_identiques_…`, `test_doublons_de_la_liste_jamais_envoyes_deux_fois` |
| Restrictions de communication existantes | Dossier famille archivé/effacé, responsable décédé, fiche archivée (mêmes critères que la synchronisation) ; enfants et contacts jamais destinataires ; adresses invalides écartées (contrôle syntaxique local, domaines longs acceptés, espace = invalide, jamais tronquée) | `test_restrictions_existantes_respectees`, `test_enfants_et_contacts_…`, `test_adresses_invalides_ecartees`, `test_domaines_longs_acceptes` |
| Envoi individuel, sans divulguer les autres adresses | `DLG_Mailer` construit un `Message(destinataires=[adresse])` par destinataire (inchangé, vérifié) | `test_envoi_individuel_a_chaque_destinataire` |
| Suppression de la boîte de sélection systématique | Notifications de réservation : liste passée explicitement à `EnvoiEmailFamille` ; `GetAdresseFamille` n'est plus appelée sur ce chemin | `EcranDemandeTests` (une boîte de choix lève une erreur de test) |
| Aucun nouveau paramètre ni menu | Aucun | revue du diff |
| Périmètre : confirmations, refus, modifications, suppressions de réservations | Catégorie de demande `reservations` (la réponse couvre ajouts, refus, modifications et suppressions) ; `CATEGORIES_NOTIFICATION_MULTI = ("reservations",)` | `test_factures_recus_et_autres_demandes_hors_perimetre` |
| Factures et reçus hors périmètre | `Traitement_recus`, `Traitement_factures` et `Edition_facture.EnvoyerEmail` inchangés | idem (contrôle du source) |

Les adresses écartées sont consignées dans le journal de la demande avec leur motif (« b@… (Zoé) : adresse professionnelle, jamais utilisée automatiquement »). Si aucune adresse n'est utilisable, rien n'est envoyé, un message l'explique et l'état de la demande n'est pas modifié.

## 2 bis. Vérifications demandées à la validation (15/12/2026)

| Point | Constat et traitement | Preuves |
|---|---|---|
| Restrictions de communication propres aux responsables légaux | Noethys ne comporte **aucun champ** de restriction de communication pour un responsable légal : les autorisations des liens (`DATA_Liens.DICT_AUTORISATIONS`) ne couvrent que responsable légal, contact d'urgence, raccompagnement autorisé ou interdit (copie réelle : 337 / 3 / 2 / 2 liens) ; aucun refus de courriel, aucune liste d'opposition. Restrictions appliquées : titularité du dossier, décès, fiche ou dossier archivés ; enfants, contacts et responsables non titulaires jamais destinataires. Une restriction propre (par exemple un parent privé d'informations) exigerait un nouveau champ : hors des règles de ce chantier, à décider séparément | `RegleDestinatairesTests` |
| Adresse pro destinée aux factures non autorisée d'office | Les désignations `familles.email_*` ne sont plus lues | test dédié ci-dessus |
| Envois simultanés depuis deux postes | MySQL/MariaDB : verrou nommé `GET_LOCK` par demande (session distincte = autre poste) ; le second poste est refusé sans rien envoyer, puis l'envoi reprend normalement une fois le verrou libéré. Tout moteur : un poste qui trouve des adresses « en cours » d'un autre poste ne les renvoie jamais | `DeuxPostesMySQLTests` (MySQL 5.7.44 et MariaDB 11.8.6), `test_envoi_en_cours_sur_un_autre_poste_jamais_double` |
| « À vérifier » maintenu sans renvoi automatique | Maintenu après redémarrage, après validation de la demande (un suivi incomplet n'est jamais effacé) et **même si la réponse est modifiée** : l'adresse incertaine est reportée sur le nouveau document au lieu d'être resservie | `test_a_verifier_maintenu_meme_si_le_document_change`, `test_a_verifier_conserve_apres_validation_de_la_demande`, `test_arret_brutal_…` |
| Inscriptions et locations exclues pour cette RC | `CATEGORIES_NOTIFICATION_MULTI = ("reservations",)` | `test_factures_recus_et_autres_demandes_hors_perimetre` |
| Retour arrière vers la RC11.5 | Le suivi reste au format v2 lu par la RC11.5 ; les adresses « en cours » y figurent parmi les incertaines : après un retour arrière, aucune n'est renvoyée (vérifié avec le décodeur réel de `4eaaf4c8`) | `test_retour_arriere_rc115_lit_le_suivi_sans_double_envoi` |

## 3. Échec partiel, nouvelle tentative, interruption

Le suivi existant (`UTILS_Emails_acceptes`, catégorie privée de `parametres`, jamais synchronisée) est étendu sans migration (format JSON v2 de la RC11.5 complété de champs facultatifs, lisible par la RC11.5) :

- **Statut de la demande ≠ statut des notifications** : `portail_actions.etat` n'est jamais modifié par un envoi ; `email_date` reste renseignée uniquement quand toutes les adresses ont été acceptées (comportement RC11.x) ; le statut des notifications (`aucune`, `complete`, `partielle`, `echec`, `a_verifier`, `illisible`) est calculé à partir du suivi.
- **Destinataires en échec identifiés** : adresses non transmises (refus certain, erreur de connexion, lot arrêté) mémorisées dans `echecs` ; compte rendu par adresse après l'envoi et dans l'écran.
- **Nouvelle tentative uniquement vers les échecs** : un nouveau clic sur « Envoyer » ne vise que les adresses non encore acceptées et non incertaines. Une adresse corrigée entre-temps dans le dossier (jamais servie) est incluse ; une adresse déjà acceptée ne l'est jamais.
- **Aucun double envoi, même après interruption** :
  1. avant la transmission, les adresses visées sont écrites « en cours » ; si cette écriture échoue, **rien n'est envoyé** ;
  2. chaque acceptation est enregistrée dès qu'elle survient, avant le message suivant (`DLG_Mailer._SignalerAcceptation`, routes SMTP et Mailjet cachées) ;
  3. au redémarrage, une adresse restée « en cours » devient incertaine : jamais renvoyée automatiquement ;
  4. le verrou existant (`Reserver` : processus et `GET_LOCK` MySQL) empêche deux envois simultanés de la même notification.
- **Acceptation ≠ livraison** : les libellés disent « acceptée par le serveur d'envoi » et « remise non confirmée ». Seul le suivi Mailjet existant (`DLG_Suivi_mailjet`) peut établir une remise ; SMTP ne le permet jamais. Aucun libellé ne présente une acceptation comme une livraison (test dédié).
- Un document modifié (autre réponse, autre modèle) reste un nouvel envoi légitime aux adresses déjà servies, mais jamais aux adresses « à vérifier ».

## 4. Garde technique contre les envois réels pendant les tests

Constat du cadrage : `tests/_garde_reseau.py` ne bloquait ni SMTP ni Mailjet. Nouveau module `tests/_garde_envois.py` :

- `smtplib.SMTP.connect` (donc SMTP, SMTP_SSL, LMTP) refuse tout hôte hors boucle locale (127.0.0.1, localhost, ::1) et hors domaine réservé `.invalid` (jamais résolu ; utilisé par un test d'erreur DNS) **avant** toute résolution ou socket ;
- `requests.adapters.HTTPAdapter.send` (mailjet_rest, suivi Mailjet) refuse tout hôte non local ;
- installée par `_garde_reseau` et importée directement par les 16 modules de test d'envoi qui n'utilisaient pas `_garde_reseau` ; un test vérifie qu'**aucun** module de test touchant à l'envoi n'en est dépourvu.

## 5. Qualification

| Contrôle | Résultat |
|---|---|
| Nouveaux tests SQLite `test_connecthys_mail_multi` | 47/47 |
| Tests d'envoi et Connecthys existants (22 modules : confirmation partielle, reprises, lots SMTP/Mailjet asynchrones, suivi Mailjet, rails mail, reçus, repas…) | tous OK |
| MySQL 5.7.44 et MariaDB 11.8.6 (8 modules, dont le nouveau `test_connecthys_mail_multi_mysql`) | voir le bilan final de la RC |
| Suite complète SQLite | 3 540 tests ; aucune régression (addendum) |

Deux tests existants ont été adaptés au nouveau contrat, sans en retirer la vérification d'origine :

- `test_connecthys_confirmation_partielle.test_aucun_succes_rien_memorise` : vérifie toujours qu'aucune acceptation n'est mémorisée ; les destinataires en échec sont désormais identifiés (exigence « identifier les destinataires en échec ») et la nouvelle tentative les vise tous.
- `test_connecthys_reprises.test_echec_d_ecriture_du_suivi_diagnostic_sans_faux_succes` : la panne est injectée **après** la transmission (l'écriture préalable doit réussir pour qu'il y ait envoi) ; même diagnostic attendu, plus la vérification qu'aucune adresse n'est ensuite renvoyée. Nouveau test : écriture préalable impossible = aucun envoi.

Performances (traitement collectif) : la règle lit **2 requêtes par tranche de 500 familles**, quel que soit le nombre de familles (300 familles : 2 requêtes ; 1 200 : 6) ; la liste des demandes lit le statut des notifications en **une** requête ; aucune requête par demande à l'ouverture de la liste.

## 6. Rejeu sur la copie réelle de Pêle-Mêle (lecture seule, sans envoi)

Script `docs/diagnostics/recette_MAIL_MULTI_copie_reelle.py` ; sortie et détail nominatif hors dépôt (`F:\Dev\Noethys-SL-Audit-PRIVE-2026-12-14\recette_MAIL_MULTI_sortie.txt`, `MAIL_MULTI_adresses_a_verifier.tsv`). Empreinte de la copie identique avant et après.

| | Familles avec demandes de réservation (541) | dont actives depuis le 01/09/2026 (156) |
|---|---|---|
| Boîte de choix sans présélection dans l'existant | 97 | 47 |
| Après : boîte de choix | 0 | 0 |
| Notifiées à 2 adresses sans manipulation | 92 | 46 |
| Une seule adresse | 433 | 110 |
| Aucune adresse utilisable | 16 | 0 |

- Adresses écartées : 33 doublons (même adresse sur deux titulaires ou en perso et pro), 21 responsables non titulaires, 9 adresses professionnelles, 3 adresses de dossiers archivés. Aucune adresse invalide, aucun champ à adresses multiples.
- Adresses que l'existant proposait et qui ne sont plus retenues : 4 adresses professionnelles (4 familles, **dont 1 active**) et 3 adresses de dossiers archivés ; l'éditeur d'emails permet d'ajouter ponctuellement une adresse professionnelle.
- Les 16 familles sans adresse utilisable n'ont aucune demande depuis le 01/09/2026 (14 l'étaient déjà dans l'existant, 2 sont des dossiers archivés).
- Performance : 541 familles en un appel, 4 requêtes, 0,008 s.
- Aucun suivi de confirmation présent dans la copie du 14/12/2026.

## 7. Limites et points de vigilance

- **Volume** : 92 familles (46 actives) reçoivent désormais deux messages au lieu d'un (souvent un seul coché) ; surveiller le quota Mailjet / SMTP (`nbre_mails`).
- **Éditeur d'emails** : un envoi depuis l'éditeur n'est pas suivi (comportement RC11.x conservé) ; c'est une décision explicite de l'opérateur.
- **Adresse incertaine ou « en cours » après un arrêt** : à vérifier manuellement (historique des emails, suivi Mailjet) avant tout renvoi par l'éditeur.
- **SQLite partagé par deux postes** (configuration non réseau) : pas de verrou entre processus ; seule l'écriture préalable « en cours » protège, avec une fenêtre de quelques millisecondes entre lecture et écriture. Le mode multiposte de Noethys est MySQL/MariaDB.
- **Autres demandes** (inscriptions, locations, renseignements, pièces) : comportement d'origine, boîte de choix conservée ; pas d'extension pour cette RC (décision du 15/12/2026).
- **Responsables autorisés** = titulaires du dossier ; aucune adresse professionnelle automatique faute de désignation propre aux notifications.

## 8. Préparation de la qualification finale de la prochaine RC

1. **Validation** de ce chantier, puis décision de commit : deux commits distincts sur `wx` recommandés — (a) adhésions L0–L7, (b) CONNECTHYS-MAIL-MULTI-01. Le patch isolé du chantier (`F:\Dev\Noethys-SL-qualif-bdd\MAILMULTI_seul.patch`, 30 fichiers) s'applique aussi bien sur `4eaaf4c8` seul que par-dessus les lots adhésions (vérifié par `git apply --check`) : les deux chantiers sont indépendants et peuvent être commités dans n'importe quel ordre.
2. **Recette manuelle Windows** sur base fictive, serveur SMTP local de capture (127.0.0.1) : famille à 2 titulaires, puis 1 adresse refusée par le serveur local (nouvelle tentative), puis arrêt forcé du processus pendant l'envoi (redémarrage : aucun renvoi, statut « à vérifier ») ; jamais vers de vraies adresses.
3. **Qualification automatique** : suite SQLite ; MySQL 5.7.44 et MariaDB 11.8.6 avec les 8 modules (`qualifier.ps1 -Tests "… test_connecthys_mail_multi_mysql"`) ; non-régression du pouvoir manuel de décision (tests UI-3C, reprises).
4. **Notes de version** (`noethys/Versions.txt`, en tête, au moment du candidat uniquement) — proposition :
   - `- Connecthys : notification des réservations à toutes les adresses des titulaires, sans choix manuel, un message par destinataire`
   - `- Connecthys : statut des notifications distinct de la demande, nouvelle tentative limitée aux destinataires en échec, aucun double envoi après interruption`
   - plus les lignes du chantier adhésions (bilan consolidé L0–L7).
5. **Matrice de branches** (`docs/dev/REPRISE_CODEX.md`, après commit) : MAIL-MULTI-01 **VALIDÉ** sur `wx` (après validation), **NON APPLICABLE** en l'état sur `main` et `qt` (absence de `UTILS_Emails_acceptes`, de `cle_suivi` et du test de confirmation partielle) ; la règle `AdressesNotificationFamilles` et `_garde_envois` sont portables et pourront être reportées avec le suivi anti-doublon dans un chantier séparé (**EN ATTENTE**).

## Reprise

- Arbre de travail : voir en-tête ; patchs hors dépôt : `F:\Dev\Noethys-SL-qualif-bdd\MAILMULTI_worktree.patch` (état complet par rapport à `4eaaf4c8`) et `MAILMULTI_seul.patch` (ce chantier seul, par rapport à l'état L7).
- Journaux : `F:\Dev\Noethys-SL-qualif-bdd\qualif-mysql57-20261215-105329.log`, `qualif-mariadb118-20261215-105427.log`, `suite-complete-sqlite-MAILMULTI.log`.
- Rejeu : dossier privé (hors Git).

## Addendum — qualification et reprise

Qualification complète (SQLite, MySQL 5.7.44, MariaDB 11.8.6) rejouée sur les commits : voir [BILAN_FINAL_RC_2026-12-15.md](BILAN_FINAL_RC_2026-12-15.md).

REPRISE=PASS
