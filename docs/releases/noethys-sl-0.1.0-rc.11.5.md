# Noethys SL 0.1.0 RC11.5 — Hotfix réservations automatiques P1

Candidat Windows wx. Supersède le candidat conservatoire RC11.4 qui imposait le passage en manuel. Base de comparaison du chantier : 6f676cb29a60f19406f11a711370a7a837207ede. Version interne 1.3.4.4, aucune migration.

Le correctif vise la cause précise : la règle Journée lisait la réservation ancienne avant de tenir compte des annulations de la même demande. La planification tient maintenant compte des retraits explicites admissibles sur la même date/inscription, sans changer l'ordre historique d'application (retraits puis ajouts). La capacité effective et l'état final sont vérifiés dans la grille ; le calcul incomplet ne doit pas être sauvegardé. Les protections préexistantes, les règles de priorité pour les ajouts ordinaires et les traitements indépendants restent en place.

Tests ajoutés : six permutations, unités partagées, priorité, origine protégée, capacité libérée, refus de suppression/ajout, reprise, indépendance entre dates/inscriptions, avec le gestionnaire réel sur grille fictive. Les tests sont à exécuter dans le workflow dédié avant livraison des artefacts. La recette de l'exécutable existante couvre les opérations séparées ; vérifier également le scénario mixte dans l'application isolée. Ne pas utiliser RC11.4. Le stockage historique de la grille n'est pas refondu ; aucune nouvelle garantie de rollback SQL n'est revendiquée.

Livrables attendus : Setup et portable RC11.5, provenance du SHA et SHA256SUMS, qualification Hotfix. Pas de publication automatique ni de connexion à la production pour les tests. Conserver les preuves dans un emplacement durable et effectuer la recette avec un profil et une base isolés avant bascule.

Recette : sur une réservation fictive Journée, demander le retrait Journée et l'ajout Après-midi le même jour. Cliquer Automatique, vérifier « 1 suppression effectuée et 1 réservation validée », statut traité et seule demi-journée restante après fermeture/réouverture. Répéter pour les autres permutations. Vérifier les prestations et la facturation sur la base de recette.
