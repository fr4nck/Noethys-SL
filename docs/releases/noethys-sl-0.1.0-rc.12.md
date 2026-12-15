# Noethys SL 0.1.0 RC12 — adhésions et notifications Connecthys multidestinataires

Candidat Windows wx, construit depuis `wx` après la RC11.5 (`4eaaf4c88e7f9084060e1ab83c236fdc55c015f7`). Version interne Noethys 1.3.4.4 inchangée, aucune migration SQL, protocole Connecthys inchangé. **Candidat de recette** : aucune publication automatique, aucun déploiement en production avant la recette Windows et la validation finale de la direction.

## Contenu

### Adhésions et facturation (lots L0 à L7)

- Un seul contrôle des adhésions, partagé par la facturation, la situation Connecthys, la liste « Cotisations manquantes », la fiche famille et les champs de fusion. Chaque participation est contrôlée à sa propre date.
- Le contrôle de la facturation reste toujours actif, même si la case « Cotisations » est décochée. Il est nominatif (personne, activité, période). Le signalement est maintenu tant que l'adhésion n'est pas régularisée. La décision de continuer est tracée dans l'historique. Aucune facturation n'est bloquée.
- Les adhésions proposées couvrent la saison ou l'année paramétrée dans l'unité par défaut, et non plus 12 mois glissants. Les adhésions de type famille et les autres types exigés par l'activité sont reconnus, sans double proposition.
- Le type d'adhésion existant accueille une date de départ du contrôle. Il n'y a aucune régularisation rétroactive automatique.
- Les cotisations non facturées sont conservées au changement d'année. Une cotisation antérieure n'est intégrée que sur choix explicite.
- La sélection des factures affiche une colonne « Adhésion à régulariser », avec accès à la fiche famille et au détail. Les deux entrées du menu contextuel sont conservées.
- Les factures déjà émises ne changent pas.

### Connecthys — notifications de réservation (MAIL-MULTI-01)

- **Destinataires** : toutes les adresses personnelles valides des titulaires de la famille, dédoublonnées, sans boîte de choix. Chaque destinataire reçoit un message séparé.
- **Jamais destinataires automatiques** :
  - les adresses professionnelles, même désignées pour les factures ;
  - les responsables non titulaires, les enfants et les contacts ;
  - les personnes décédées et les fiches archivées.

  L'éditeur permet toujours d'ajouter une adresse à la main.
- **Statut de notification distinct de la demande.** Un échec partiel n'annule pas la demande. Une nouvelle tentative ne vise que les destinataires en échec. Un envoi interrompu dont l'acceptation est incertaine reste « à vérifier », sans renvoi automatique. Depuis deux postes, un seul envoi part (verrou MySQL/MariaDB).
- « Acceptée par le serveur d'envoi » ne signifie pas « remise confirmée ».
- **Périmètre** : les notifications de réservation seulement. Les inscriptions, locations, factures et reçus gardent le comportement de la RC11.5.

### Compatibilité avec la RC11.5

- **Historique** : les traces de facturation liées aux adhésions sont enregistrées dans la catégorie existante « Modification d'une cotisation » ; le texte de l'action les distingue. Un poste encore en RC11.5, ou un retour à la RC11.5, ouvre donc « Chronologie » et « Informations sur le fichier » sans erreur. Les écrans de la RC12 tolèrent en outre une catégorie inconnue.
- **Suivi des notifications** : il est écrit au format JSON v2 de la RC11.5, avec des champs supplémentaires que celle-ci ignore. Une adresse incertaine reste incertaine pour la RC11.5, qui ne la renvoie donc jamais.
- **Paramètres ajoutés** : la RC11.5 les ignore.
- **Adhésions de saison créées** : ce sont des cotisations et prestations standard.
- **Cohabitation de versions** : ne pas facturer depuis un poste RC11.5 pendant le déploiement. Il proposerait de nouveau des adhésions glissantes, à décocher.

## Limite connue — restrictions de communication propres aux responsables légaux

Noethys ne connaît **aucune restriction de communication par responsable légal** : par exemple, un parent qui ne doit pas recevoir d'informations sur décision de justice. Les liens entre individus ne portent que trois autorisations : responsable légal, contact d'urgence et raccompagnement. Aucune ne concerne la communication.

Garanties actuelles :
- seuls les **titulaires** de la famille sont destinataires automatiques ;
- les non-titulaires, enfants, contacts, personnes décédées et fiches archivées sont exclus ;
- les adresses professionnelles ne sont jamais utilisées automatiquement.

Conséquence pratique : si un titulaire ne doit pas recevoir de notification, il faut **retirer son adresse de messagerie personnelle** de sa fiche, ou ne plus le déclarer titulaire, selon la situation. Il n'existe pas de case « ne pas contacter ». La RC11.5 avait la même limite, mais un opérateur pouvait décocher l'adresse dans la boîte de choix. Cette boîte n'existe plus pour les réservations.

À vérifier avant déploiement : les familles concernées par une restriction juridique, dont la liste est tenue hors Noethys par la direction.

Une vraie restriction demanderait un nouveau champ, donc une évolution du schéma ou du paramétrage. C'est **hors de cette RC** et soumis à une décision explicite de la direction.

## Tests et qualification

- **Suite complète SQLite** : 3 560 tests, sans échec lié au produit.
- **MySQL 5.7.44 et MariaDB 11.8.6** : 19 modules, 216 tests, **tous réussis** sur les deux moteurs. Les clients `mysqldump`/`mysql` réels sont exercés.
- **Rejeux sur une copie des volumes réels**, en lecture seule : lots de facturation à requêtes constantes, en 0,1 à 0,45 s ; destinataires de 541 familles en 0,008 s.
- **Workflow** `.github/workflows/noethys-sl-rc12-windows.yml`, déclenché par `[candidate rc12]` ou manuellement : tests ciblés, MySQL 5.7.44 jetable, build PyInstaller, Setup installé (PDF et clics Connecthys), portable, provenance et SHA256. Il ne contient **aucun job de publication**.

## Recette Windows

Voir `docs/dev/RECETTE_WINDOWS_RC_2026-12-15.md` (scénarios F1 à F11, C1 à C10, R1 et R2). Elle se fait avec un profil neuf, une base fictive ou anonymisée et un serveur SMTP local de capture. Aucune adresse réelle.

## Retour à la RC11.5

1. Avant le déploiement, faire une sauvegarde `.nod` complète.
2. Pour revenir en arrière, arrêter Noethys sur tous les postes, puis réinstaller la RC11.5. Aucune opération sur la base n'est nécessaire.
3. Après le retour, décocher en janvier les adhésions glissantes que la RC11.5 propose.

Détail : `docs/dev/BILAN_FINAL_RC_2026-12-15.md` § 10.
