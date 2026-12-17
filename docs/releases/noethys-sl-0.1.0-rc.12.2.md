# Noethys SL 0.1.0 RC12.2 — reprise manuelle des réservations sans confirmation

Candidat Windows wx, construit depuis `wx` après la prerelease RC12.1 (`3b7742fd`). La version interne Noethys reste 1.3.4.4 ; il n'y a aucune migration SQL et le protocole Connecthys est inchangé. **Candidat de recette** : aucune publication ni aucun déploiement en production sans l'accord de la direction.

Le contenu de la RC12.1 est repris (voir `noethys-sl-0.1.0-rc.12.1.md`), à l'exception de la confirmation « hors capacité » (A4), retirée.

## Contenu

### Réservations — décision fonctionnelle permanente du 17/12/2026

Application de la [directive « L'utilisateur est maître à bord »](../governance/DIRECTIVE_UTILISATEUR_MAITRE_A_BORD.md) et de la [décision « Réservations »](../governance/DECISION_RESERVATIONS_CAPACITE_2026-12-17.md) :

- Une réservation en attente peut être transformée manuellement en réservation confirmée, même quand la capacité est atteinte ou dépassée, **sans aucune confirmation ajoutée par Noethys-SL**.
- Seule la trace historique habituelle de Noethys est écrite ; la mention « Réservation confirmée hors capacité » est supprimée.
- La réponse de la demande Connecthys est recalculée d'après les réservations réellement enregistrées.
- Le traitement automatique continue de placer les nouvelles réservations en attente quand l'activité est complète.
- L'option historique « Blocage si complet » et sa valeur par défaut sont inchangées.

## Compatibilité

Identique à la RC12.1 : aucune modification de schéma ; retour possible à la RC12.1, la RC12 ou la RC11.5 par réinstallation, après une sauvegarde `.nod` complète.

## Tests et qualification

- Suite SQLite complète ; tests de non-régression `tests/test_directive_utilisateur_maitre_a_bord.py`.
- Workflow `.github/workflows/noethys-sl-rc12-windows.yml`, déclenché par `[candidate rc12.2]` ; aucun job de publication.
- Plan de qualification ciblée : `docs/dev/QUALIFICATION_A4_RETRAIT_2026-12-17.md`.
