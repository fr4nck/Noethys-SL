# Directive « L'utilisateur est maître à bord » — inventaire des écarts et corrections préparées (17/12/2026)

Référence : [`docs/governance/DIRECTIVE_UTILISATEUR_MAITRE_A_BORD.md`](../governance/DIRECTIVE_UTILISATEUR_MAITRE_A_BORD.md).

**Statut : aucun code modifié.** Les versions publiées ne sont pas touchées : la prerelease `noethys-sl-0.1.0-rc.12.1` (`3b7742fd`), ses notes de version et son `Versions.txt` restent en l'état. Les corrections ci-dessous attendent le GO de Franck.

Relevé sur `wx` @ `ab3a278c`, avec une lecture de `main` @ `8e60674f` et `qt` @ `ea441d12`.

> **Mise à jour du 17/12/2026 — décision fonctionnelle « Réservations » de Franck** ([texte](../governance/DECISION_RESERVATIONS_CAPACITE_2026-12-17.md)) :
> - **E1 appliqué sur `wx`** : la grille revient au code d'avant A4 ; 3 tests fonctionnels sont ajoutés.
> - **E2 tranché** : l'option historique « Blocage si complet » et sa valeur par défaut sont conservées (point 6).
> - E3 à E6 restent en attente de décision.

## 1. Écarts constatés

| # | Endroit | Comportement actuel | Points de la directive | Origine | Proposition |
|---|---|---|---|---|---|
| E1 | **A4** — `Ctrl/CTRL_Grille_cases.py` (`ConfirmerHorsCapacite`, appelé par les deux `ModifieEtat`) et `Ctrl/CTRL_Grille.py` (`decisions_hors_capacite`) | Le passage manuel d'une consommation en réservation ou présence sans place libre ouvre une boîte « Dépassement de capacité — Confirmez-vous la réservation HORS CAPACITÉ ? » (**Non par défaut**), puis écrit dans l'historique « Réservation confirmée hors capacité ». | 4 (confirmation supplémentaire), 7 (trace spécifique) | RC12.1 (publiée) | **Correction préparée (§ 2)** : retrait de la confirmation et de la trace spécifique. La traçabilité normale de la grille et le recalcul de la réponse de la demande sont conservés. |
| E2 | Option d'origine Noethys « Blocage si complet » — `CTRL_Grille_cases.py` (`OnClick`, `SaisieBarre`, `Ajouter_evenement`) ; paramètre `blocage_si_complet`, **activé par défaut** (`CTRL_Grille.py`), modifiable dans le menu des grilles | Une saisie manuelle sur une unité complète ouvre « Complet ! Souhaitez-vous quand même saisir une consommation ? » (**Non par défaut**). En mode silencieux (badgeage, automatismes), la saisie est refusée. | 4 (confirmation au motif d'un seuil), 3 | Noethys d'origine ; présent aussi sur `main` | **Décision de Franck requise.** (a) Désactiver l'option par défaut et la laisser au choix de l'utilisateur. (b) Remplacer la question par une information non bloquante. Dans les deux cas, le refus en mode silencieux est conservé pour les automatismes (point 5). |
| E3 | Facturation RC12 — `Dlg/DLG_Factures_generation.py` (boîte « Adhésions à régulariser » et `TracerDecisionsAdhesions`) | Liste nominative, puis question Oui/Non (**Non par défaut**) : « Oui : poursuivre ; cette décision sera enregistrée dans l'historique des personnes concernées ». Une ligne d'historique est écrite par personne. | 4 (confirmation au motif d'une règle d'adhésion paramétrée), 7 (trace de la décision) | RC12 (décision de la direction du 14/12 : signalement persistant, décision tracée) | **Décision de Franck requise** (elle modifie l'arbitrage du 14/12) : information nominative avec « Continuer » par défaut, sans trace spécifique de la décision. La colonne « Adhésion à régulariser » reste comme information persistante. |
| E4 | Facturation — contrôle des cotisations **indisponible** (panne) : boîtes « Cotisations automatiques non vérifiées » et « Émission sans contrôle complet… en assumant explicitement cette exception » | Question Oui/Non, **Non par défaut**. | Exception « contrôles indispensables à l'intégrité » probable ; formulation proche d'une justification (4) | RC11/RC12 | À arbitrer : garder la question (incident technique, pas un seuil), mais avec une formulation neutre, sans « en assumant explicitement ». |
| E5 | Connecthys — renvoi d'un message identique déjà accepté (`DLG_Saisie_portail_demande.Envoyer`) | « Souhaitez-vous vraiment le renvoyer ? » (**Non par défaut**) et ligne de journal « Renvoi volontaire confirmé ». | Anti-doublon (protection admise par le principe du 16/11) ; trace dans le journal de la fiche | RC12.1 | Probablement conforme (anti-doublon). À confirmer par Franck. |
| E6 | Connecthys — adresses « à vérifier » exclues du bouton « Envoyer » ; renvoi possible seulement par l'éditeur d'emails | Restriction d'une opération manuelle, au nom de la protection contre les doublons. | 2, 4 (à apprécier) | RC12/RC12.1 | À arbitrer : la conserver (anti-doublon) ou proposer un renvoi explicite depuis la fiche. |
| E7 | `AGENTS.md`, principe du 16/11/2026 : « confirmer hors capacité avec signalement et historique » | Texte qui a servi de base à A4. | 4, 7 | Gouvernance | **Fait** : note de précision ajoutée en tête du principe (la directive prévaut ; « signalement » = information). Le texte du 16/11 n'est pas réécrit sans l'accord de Franck. |

Non relevé comme écart :
- verrous d'intégrité (consommation déjà facturée, droits d'accès, inscriptions, anti-doublons de consommations) ;
- confirmations d'origine sans lien avec un seuil (lot de factures, date d'échéance…) ;
- automatismes Connecthys qui placent en attente selon la capacité (point 5).

`qt` (`noethys_qt/`) : aucune confirmation de capacité trouvée par recherche textuelle. Un audit des écrans Qt est à faire dans le cadre de la convergence.

## 2. Correction préparée pour E1 (A4), non appliquée

- **Patch** : [`directive_utilisateur/A4_retrait_confirmation_et_tests.patch`](directive_utilisateur/A4_retrait_confirmation_et_tests.patch) (SHA-256 `d92b06a2d940bd1c8b448658252435285fa53ea1eb09457cc2837a347cdcaa69`). `git apply --check` passe sur `ab3a278c`.
- **Code** :
  - suppression de `ConfirmerHorsCapacite` et de ses deux appels (`CTRL_Grille_cases.py`) ;
  - suppression de la trace « Réservation confirmée hors capacité » (`CTRL_Grille.py`) ;
  - aucun autre changement de comportement : l'option « Blocage si complet » (E2) reste en attente de décision.
- **Tests** :
  - nouveau fichier `tests/test_directive_utilisateur_maitre_a_bord.py`, avec 6 tests :
    - présence de la directive dans `AGENTS.md` et dans la gouvernance ;
    - aucun message de confirmation ou de trace « hors capacité », dans `noethys/` comme dans `noethys_qt/` ;
    - grille sans confirmation ni trace spécifique ;
    - `ModifieEtat` sans contrôle de capacité ;
    - forçage réservé au traitement manuel explicite, avec maintien des tests d'attente automatique (point 5) ;
  - `tests/test_rc121_hors_capacite.py` : retrait des tests qui **exigeaient** la confirmation A4 (spécification remplacée par la directive) ; conservation des tests de recalcul de la réponse.
- **Preuves, sur une copie jetable** :
  - sur le code publié, les nouveaux tests échouent (2 échecs : trace et confirmation A4 présentes) ;
  - avec la correction, 6/6 passent ;
  - suite Connecthys, RC12.1, grille et directive : 446 tests OK (69 ignorés, faute de MySQL ou de wx pour certains).
- **Après le GO** :
  - appliquer le patch sur `wx`, compléter `Versions.txt` pour la prochaine version (sans toucher la section RC12.1 publiée) ;
  - lancer la CI et la qualification SQLite, MySQL 5.7.44 et MariaDB 11.8.6 ;
  - recette graphique : forçage manuel sans boîte, traitement automatique toujours en attente ;
  - report vers `main` et `qt` selon le plan de convergence.

## 3. Décisions attendues de Franck

1. GO pour appliquer la correction E1 (A4) sur `wx`, et choix de la version cible.
2. E2 « Blocage si complet » : option (a) désactivée par défaut, ou (b) information non bloquante ?
3. E3 adhésions en facturation : faut-il remplacer l'arbitrage du 14/12 (décision tracée, Non par défaut) par une information sans trace spécifique ?
4. E4 à E6 : conserver en l'état, ou ajuster les formulations ?
5. Report de la directive (texte d'`AGENTS.md` et documentation) sur `main` et `qt` : ces branches ne sont pas modifiées à ce jour, conformément à la consigne précédente.
