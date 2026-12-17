# Décision fonctionnelle permanente — Réservations et capacité (17/12/2026)

Décision de Franck, directeur du projet. Règle fonctionnelle permanente : **elle ne peut être modifiée qu'avec son accord explicite**. Elle applique la [directive « L'utilisateur est maître à bord »](DIRECTIVE_UTILISATEUR_MAITRE_A_BORD.md) aux réservations.

## Texte de la décision (reproduit sans modification)

DÉCISION FONCTIONNELLE VALIDÉE — RÉSERVATIONS

Conserver le comportement historique de Noethys.

1. Lorsqu'une activité est complète, le traitement automatique place les nouvelles réservations en attente.

2. L'utilisateur doit pouvoir reprendre manuellement une réservation en attente et la transformer en réservation confirmée, même lorsque la capacité est atteinte ou dépassée.

3. Cette modification manuelle ne doit entraîner aucune confirmation supplémentaire introduite par Noethys-SL.

4. Conserver la traçabilité historique normale, sans ajouter de justification obligatoire ni de mention spécifique « hors capacité ».

5. Après modification manuelle, les états affichés et les réponses Connecthys doivent correspondre aux réservations réellement enregistrées.

6. Ne pas modifier les paramètres historiques de Noethys ni leurs valeurs par défaut sans autorisation explicite.

Cette décision constitue une règle fonctionnelle permanente, non modifiable sans mon accord explicite.

## Mise en œuvre et garde-fous

| Point | Mise en œuvre sur `wx` | Test de non-régression |
|---|---|---|
| 1 | Traitement automatique Connecthys inchangé (mise en attente selon la capacité) | `tests/test_connecthys_priorites_435.py` (tests `test_attente_*`) ; `AutomatismesRespectentLesCapacitesTests` |
| 2, 3 | `ModifieEtat` des cases standard et multihoraires sans contrôle ni boîte de capacité : le code est identique à celui de Noethys d'avant A4 (RC12, `1d3d78b3`), aux commentaires près | `DecisionReservationsTests` (attente → réservation sur une activité complète, toute boîte interdite) ; `AucunVerrouHorsCapaciteTests` |
| 4 | Seule la ligne historique d'origine est écrite (« Modification de l'état d'une consommation ») ; la mention « Réservation confirmée hors capacité » a été retirée | `DecisionReservationsTests`, `test_aucun_message_de_confirmation_ou_de_trace_hors_capacite` |
| 5 | Réponse de la demande recalculée sur les consommations enregistrées (`ReponseReservationsEnregistrees`) | `tests/test_rc121_hors_capacite.py` (`ReponseApresCorrectionTests`) |
| 6 | L'option d'origine « Blocage si complet » et sa valeur par défaut (activée) sont **inchangées** ; elle porte sur la saisie d'une nouvelle consommation, pas sur la reprise d'une réservation en attente | `test_parametre_historique_blocage_si_complet_inchange` |
