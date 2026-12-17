# Noethys SL 0.1.0 RC12.1 — corrections de recette de la RC12

Candidat Windows wx, construit depuis `wx` après la RC12 (`b7fdd84f`, candidat RC12 `1d3d78b3`). La version interne Noethys reste 1.3.4.4 ; il n'y a aucune migration SQL et le protocole Connecthys est inchangé. **Candidat de recette** : aucune publication automatique, ni aucun déploiement en production, avant la recette Windows et la validation finale de la direction.

Le contenu de la RC12 est repris sans changement (voir `noethys-sl-0.1.0-rc.12.md`). La RC12.1 corrige les points relevés lors de sa recette et arbitrés par la direction.

## Contenu

### Connecthys — notifications (A1, persistance, C7)

- **Refus du serveur.** Un refus explicite du serveur de messagerie (SMTP 4xx/5xx ou Mailjet) est un **échec certain**. Une nouvelle tentative possible vise les seuls destinataires refusés ; les adresses déjà acceptées ne sont jamais renvoyées.
- **Transmission incertaine.** Une transmission vraiment incertaine (coupure, délai dépassé, arrêt du logiciel) reste « à vérifier ». Elle n'est jamais relancée automatiquement.
- **Suivi conservé.** Le suivi des notifications est conservé après la fermeture de la demande, au redémarrage et sur un autre poste.
- **Renvoi d'un message identique.** Un message identique déjà accepté n'est renvoyé qu'après une confirmation explicite, et ce renvoi volontaire est tracé. Une réponse modifiée reste un nouvel envoi.
- **Annulation du choix des adresses.** Pour les inscriptions et les autres catégories qui proposent ce choix, l'annulation n'est plus présentée comme un échec.
- **Envoi réussi silencieux (décision du 17/12/2026).** Un envoi accepté pour toutes les adresses n'affiche plus de boîte ; il reste tracé dans le journal d'évènements. Seul un envoi en échec ou à vérifier est signalé, en ne citant que les adresses concernées. La colonne « Notification » reste vide quand tout est accepté, et la fiche affiche alors « Email de réponse envoyé le … ».

### Réservations — décision humaine hors capacité (A4)

- Le forçage manuel d'une réservation au-delà de la capacité demande une **confirmation explicite**.
- Il est tracé dans l'historique (« Réservation confirmée hors capacité »).
- La réponse de la demande est recalculée d'après les réservations réellement enregistrées.
- Le traitement automatique continue de placer la réservation en attente selon la capacité.

### Adhésions et courriels (A3, A5)

- Les libellés d'adhésion sont complets pour les personnes morales, les sections associatives et les individus sans prénom.
- Les champs de fusion sont remplacés pour les destinataires choisis dans l'éditeur de courriels. Un champ sans valeur est laissé vide.

### Ergonomie (petits écrans)

Les écrans suivants tiennent dans un affichage 1366×768 à 125 % :
- la génération des factures : la page 1 défile, et Suite, Retour et Annuler restent visibles ;
- la liste « Traitement des demandes » : Commencer et Fermer restent accessibles ;
- la fiche de demande : Envoyer et Éditeur restent visibles sans défilement.

Sur un écran plus grand, ces fenêtres gardent leur taille.

Les colonnes « Adhésion à régulariser » et « Notification » sont plus visibles.

## Compatibilité avec la RC11.5 et la RC12

- Aucune modification de schéma.
- Le suivi des notifications garde le format JSON v2, lisible par la RC11.5.
- **Seule différence** : un suivi complet n'est plus effacé à la validation.
- **Limite connue** : une demande validée de nouveau sous la RC11.5 voit son suivi complet effacé, comme avant. Pour cette demande, la RC12.1 ne proposera plus la confirmation de renvoi.
- Qualifié en recette :
  - RC11.5 et RC12.1 ouvertes en même temps sur MariaDB ;
  - retour à la RC11.5 sur une copie SQLite ;
  - RC12.1 qui relit le suivi après le passage de la RC11.5.

## Limite connue reprise de la RC12

Noethys ne connaît aucune restriction de communication propre à un responsable légal (voir la note de la RC12).

## Tests et qualification

- **Suite SQLite** complète.
- **MySQL 5.7.44 et MariaDB 11.8.6** jetables (19 modules).
- **Workflow** `.github/workflows/noethys-sl-rc12-windows.yml`, déclenché par `[candidate rc12.1]` ou manuellement :
  - tests ciblés RC12 et RC12.1 ;
  - MySQL 5.7.44 jetable ;
  - build PyInstaller ;
  - Setup installé, portable, provenance et SHA256.

  Il ne contient **aucun job de publication**.
- **Recette graphique** : `docs/dev/RAPPORT_QUALIFICATION_RC12_1_2026-12-17.md`.

## Retour à la RC11.5 ou à la RC12

Il n'y a aucune opération sur la base. Arrêter Noethys sur tous les postes, puis réinstaller la version précédente, après une sauvegarde `.nod` complète.
