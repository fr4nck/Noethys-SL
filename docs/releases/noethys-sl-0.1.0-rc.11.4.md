# Noethys SL 0.1.0 RC11.4 — Hotfix réservations P1

Candidat Windows wx pour recette isolée. Base de comparaison du correctif : `6f676cb29a60f19406f11a711370a7a837207ede` ; garde intégrée : `cc8c46fdc997ba68f692ce7ef638e179baf93c8e`. Le paquet ne constitue pas une autorisation de production.

## Périmètre

- Incident Connecthys du 10/12/2026 (#435) : l'ajout d'une demi-journée pouvait être écarté avant la suppression d'une journée réservée, laissant l'enfant sans réservation.
- Mesure conservatoire : les remplacements de périodes ou recouvrements d'unités physiques sur une même inscription/date sont interrompus avant toute lecture de la grille par le planificateur et avant toute sauvegarde. Message explicite ; opérateur invité à utiliser le traitement Manuel et à éditer directement la grille sans bouton Traiter.
- Le traitement indépendant reste inchangé. Pas de nouvelle logique de conversion ni de garantie transactionnelle revendiquée.
- Version de compatibilité interne 1.3.4.4 inchangée, pas de migration ni de rejeu historique.

## Qualification

Le profil dédié contrôle le delta exact depuis la base de comparaison, les tests de priorité/réconciliation, les régressions existantes, le MySQL 5.7 fictif, le démarrage, le Setup installé, les contrôles PDF/Connecthys, le portable et sa provenance SHA-256. Aucune preuve du nouveau binaire n'est acquise avant la fin réussie du workflow. La recette installée existante couvre les opérations séparées ; le remplacement mixte doit être vérifié explicitement par l'opérateur sur une base fictive ou copie isolée sans accès au portail réel ni à l'envoi de mails.

Artefacts attendus : Setup, ZIP portable, BUILD-INFO.txt, SHA256SUMS.txt et QUALIFICATION-Hotfix.json. Conserver les preuves dans un emplacement persistant autorisé avant expiration. Aucun tag ou release automatique ; aucune connexion au serveur PMSL, ni déploiement.

## Recette opérateur ciblée

1. Vérifier la version RC11.4, le SHA de source et les empreintes des fichiers. Utiliser une base de recette isolée et jamais le profil Portable de production.
2. Préparer une réservation fictive Journée ; présenter une demande mixte suppression Journée / ajout Après-midi à la même date. Cliquer Automatique : message explicite, demande en attente, journée initiale et prestations conservées ; aucune confirmation automatique.
3. Fermer et rouvrir ; confirmer le même état durable et l'absence de doublon. Recommencer pour les autres permutations. Vérifier que le bouton Traiter du mode Manuel n'applique pas le remplacement interdit, puis vérifier l'édition directe manuelle.
4. Vérifier les inscriptions/annulations indépendantes, repas/garderie, et absence de modification du paramétrage. Documenter les anomalies ; ne pas passer en production si une barrière échoue.
