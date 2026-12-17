# Noethys-SL — consignes de travail et de reprise

**Règle transversale AGT-015 (22/11/2026) — reprise après coupure :** tout jalon qualifié doit conserver ses entrées, artefacts indispensables et preuves dans des emplacements persistants autorisés, sans dépendre exclusivement de `/tmp`, `tmpfs`, `%TEMP%` ou d'une session éphémère. Vérifier la reprise sans opération destructive et consigner `REPRISE=PASS` ou `REPRISE=BLOCKED`. Ne déplacer, copier ou publier aucune donnée privée sans autorisation. [Texte normatif PMSL-Arch](https://github.com/fr4nck/PMSL-Arch/blob/main/docs/GOUVERNANCE_AGENTS_OBJECTIFS.md#agt-015--durabilité-des-jalons-et-reprise-après-coupure).


## DIRECTIVE PERMANENTE — L'UTILISATEUR EST MAÎTRE À BORD (17/12/2026)

Directive de Franck, directeur du projet. Texte de référence : [`docs/governance/DIRECTIVE_UTILISATEUR_MAITRE_A_BORD.md`](docs/governance/DIRECTIVE_UTILISATEUR_MAITRE_A_BORD.md). Elle prévaut sur toute règle, recommandation ergonomique ou technique contraire de ce fichier, sous réserve des obligations légales et des contrôles de sécurité indispensables à l'intégrité des données. **Aucun agent ne peut la modifier, l'affaiblir ou la supprimer sans l'autorisation explicite de Franck.**

PRINCIPE FONDAMENTAL : L'UTILISATEUR EST MAÎTRE À BORD.

1. Le logiciel est au service de l'utilisateur, jamais l'inverse.
2. Un utilisateur habilité conserve la maîtrise de ses décisions et de ses opérations.
3. Les capacités, seuils et paramètres organisationnels sont des informations d'aide à la décision, pas des interdictions imposées à l'utilisateur.
4. Les opérations manuelles volontaires ne doivent pas être bloquées, soumises à des confirmations supplémentaires ou à des justifications obligatoires au seul motif qu'elles dépassent un seuil organisationnel.
5. Les automatismes continuent de respecter les règles et paramètres configurés.
6. Le logiciel peut informer clairement l'utilisateur d'une situation inhabituelle, mais ne doit pas lui imposer une décision.
7. La traçabilité normale des opérations est conservée, sans instaurer de mécanismes de surveillance ou de justification supplémentaires.
8. Ce principe s'applique à toutes les interfaces, notamment wx et Qt, ainsi qu'aux développements futurs.
9. Toute proposition susceptible de restreindre l'autonomie de l'utilisateur doit être présentée à Franck avant son implémentation.
10. Aucun développeur, agent IA ou outil automatisé n'est autorisé à modifier cette règle sans son accord explicite.

Toute modification de cette directive nécessite une autorisation explicite de Franck.

## Décision fonctionnelle permanente — réservations et capacité (17/12/2026)

Décision de Franck, modifiable uniquement avec son accord explicite. Texte complet : [`docs/governance/DECISION_RESERVATIONS_CAPACITE_2026-12-17.md`](docs/governance/DECISION_RESERVATIONS_CAPACITE_2026-12-17.md).

- Conserver le comportement historique de Noethys : quand l'activité est complète, le traitement automatique place les nouvelles réservations en attente.
- L'utilisateur reprend manuellement une réservation en attente et la confirme, même capacité atteinte ou dépassée, **sans aucune confirmation supplémentaire introduite par Noethys-SL**.
- Traçabilité historique normale seulement : ni justification obligatoire ni mention spécifique « hors capacité ».
- Après modification manuelle, les états affichés et les réponses Connecthys correspondent aux réservations réellement enregistrées.
- Ne pas modifier les paramètres historiques de Noethys ni leurs valeurs par défaut (par exemple « Blocage si complet ») sans autorisation explicite.
- Garde-fous : `tests/test_directive_utilisateur_maitre_a_bord.py`, `tests/test_rc121_hors_capacite.py`.

## Branches canoniques (décision du 09/10/2026)

**Aucune création de branche supplémentaire.** Les trois branches de développement retenues sont :
- `main` : socle commun et branche principale cible ;
- `wx` : adaptations propres à wxPython ;
- `qt` : adaptations propres à Qt (pas de migration Qt implicite).

Travailler directement sur la branche existante pertinente, en commits traçables. Ne pas ouvrir une branche temporaire, `feature/*`, `fix/*`, `integration/*` ou `release/*`. Pour les changements partagés, choisir `main` ; pour ceux dépendant exclusivement de l'interface, choisir `wx` ou `qt`, sans recopier ni perdre les changements communs.

**Transition en cours :** GitHub affiche encore `master` comme branche par défaut. `main` est la cible, mais le changement de branche par défaut ne sera fait qu'après vérification de l'intégrité du code, des références, des workflows et des travaux non intégrés. Ne pas écraser `master` et ne pas le supprimer prématurément.


## Principe prioritaire et permanent : decision humaine sur les reservations (16/11/2026)

> **Précisé par la directive du 17/12/2026 (ci-dessus), qui prévaut.** Dans ce principe, « signalement » s'entend comme une information non bloquante. Le forçage manuel hors capacité ne donne lieu à **aucune confirmation supplémentaire, justification ni trace spécifique** : seule la traçabilité normale des opérations s'applique (points 4, 6 et 7). La mention « avec signalement et historique » ci-dessous est à lire dans ce sens ; elle n'est pas réécrite ici sans l'accord de Franck.

**Le logiciel assiste, l'operateur habilite decide.** Une demande Connecthys doit pouvoir etre acceptee, refusee ou corrigee manuellement par un utilisateur autorise, y compris avec zero place libre ou capacite parametree depassee. Les controles de remplissage sont des avertissements, jamais des verrous de la decision humaine.

- Le traitement automatique peut placer des reservations en attente suivant les capacites. Le traitement manuel explicite doit permettre de les confirmer hors capacite avec signalement et historique.
- Une demande deja traitee reste corrigeable via la grille sans rejouer son action portail, sans doublonner ses consommations et sans annuler l'integrite durable de sa validation.
- Les protections independantes de la capacite (droits, inscriptions, pointage, facturation verrouillee, anti-doublons, fermeture reelle, obligations reglementaires de l'accueil) demeurent. Le forcage informatique ne constitue pas une autorisation de depasser une limite legale.
- La non-regression de ce pouvoir manuel est un critere bloquant de toute prochaine RC et doit etre couverte par des tests. **Ne plus rediscuter ce principe deja tranche par la direction.**

## Invariant obligatoire — non-régression entre `main`, `wx` et `qt` (10/10/2026)

**Aucune modification ni synchronisation de branche ne doit perdre ou réintroduire un correctif, une fonctionnalité ou une protection déjà qualifiés sur une autre branche.**

- `main` porte le moteur, les règles métier communes, les sécurités, contrats de données et tests partagés ; `wx` et `qt` reçoivent les corrections communes applicables avant toute prochaine qualification ou publication.
- `wx` et `qt` ne portent que leurs différences d'interface ; ne pas dupliquer une logique métier ou écraser la spécificité d'une interface pour « synchroniser » artificiellement.
- **Avant une intégration** : relever les SHA de `main`, `wx`, `qt` et de toute source historique concernée ; comparer ancêtres, arbres, fichiers, comportements et tests. Ne jamais se fier au nombre de commits seul.
- **Propagation** : utiliser un fast-forward non forcé uniquement si la branche source est démontrée descendante et si aucun commit propre à la cible n'est perdu ; sinon intégrer les changements communs par adaptations ciblées et testées, sans merge global ni création de branche.
- **Après intégration** : vérifier que les tests précédemment validés restent pertinents, exécuter les contrôles adaptés, classer chaque correctif **VALIDÉ / ABSENT / EN ATTENTE / NON APPLICABLE** pour chacune des trois branches, en citant un SHA et des preuves.
- Interdits : réintroduire un bug corrigé, substituer un fichier ancien à un fichier récent sans comparaison, enlever/affaiblir un test pour rendre la CI verte, annoncer une branche synchronisée sur sa seule ascendance, ou publier avec un correctif commun critique manquant.
- **Barrière de publication** : une branche en retard peut rester en développement ; elle ne peut être dite STABLE/PRÊTE À PUBLIER qu'après qualification des correctifs communs applicables, explication des écarts spécifiques et tests pertinents. Divergence non qualifiée = **STOP-GATE**.
- Les anciennes branches, `master`, PR et releases sont des **sources à qualifier**, jamais des flux à fusionner automatiquement. Conserver tout travail unique avant une éventuelle suppression.

Consigner la matrice et les preuves de synchronisation dans `docs/dev/REPRISE_CODEX.md` (et la remettre à jour lors des changements futurs).

## Vérifications avant toute modification

1. Lire les SHA réels de `main`, `wx`, `qt` et de la référence concernée ; ne pas se fier uniquement aux conversations ou aux noms des branches.
2. Comparer les **arbres et fichiers**, pas uniquement les comptages de commits : l'historique contient des divergences et des fusions squash.
3. Conserver les travaux WIP : anciens PR, anciennes branches, tags, releases, stashes et worktrees restent des références historiques tant que leurs apports n'ont pas été qualifiés.
4. Aucun force-push ni réécriture d'historique sur les trois branches canoniques. Toute mise à jour de ref vérifie le SHA attendu et doit être un fast-forward, sauf décision explicite motivée.
5. Pour les correctifs métier : test de non-régression ciblé ; pour Windows, validation du runtime réel avant de qualifier une release. Une CI verte ne remplace pas une recette métier.

## Sécurité et données

- Jamais de test sur la base de production ou sur un profil portable qui la pointe.
- Isoler les bases fictives, vérifier la garde réseau des tests et ne jamais exposer les secrets, sauvegardes ni données des familles.
- Aucune migration SQL implicite. Préserver les contrats Noethys/Connecthys et tester sauvegarde/restauration et rollback sur copie avant toute bascule.
- Les chantiers réseau, pointage et rattachements non qualifiés restent hors publication jusqu'à preuve technique.

## Notes de versions affichées dans l'application

- Le fichier d'origine est `noethys/Versions.txt`, affiché par « À propos → Notes de versions ». Il reste la source de la **version interne numérique** de compatibilité (migrations et Connecthys).
- **À chaque candidat Windows / version publique :** ajouter la nouvelle section **tout en haut** sous la forme `Version Noethys SL <version affichée> (JJ/MM/AAAA) :`, puis **une ligne débutant par `- ` pour chaque nouveauté**, sans paragraphe narratif ni puce multiline. Conserver les versions publiques en ordre antéchronologique.
- Ne décrire comme livrées que les corrections effectivement contenues dans cette version. Les travaux de développement non intégrés à l'installateur ne sont pas annoncés comme disponibles.
- Préserver **mot pour mot** les entrées historiques `Version 1.3.4.4` et antérieures. `FonctionsPerso.GetVersionLogiciel()` doit toujours en extraire la version numérique interne, même si les nouveautés Noethys SL précèdent l'historique ; ne jamais remplacer cette valeur par `Identite.PRODUCT_VERSION`.
- Les notes sont propres au candidat publié sur sa branche (`wx` ou `qt`) : ne pas attribuer à une version Qt ou à `main` une version Windows non publiée. Qualifier le test du changelog avant la prochaine construction.

## CI et publication

- Privilégier la CI rapide sans packaging ; builder Windows complet uniquement sur demande de qualification ou de release.
- Conserver les tags/releases comme preuves de provenance ; ne pas déduire d'une PR fermée que tous ses fichiers ont été intégrés.
- Avant d'arrêter une session : consigner branche, SHA, actions réellement effectuées, CI, WIP/hors Git, exclusions et prochaine étape, dans la documentation de reprise existante.

Point d'entrée : `docs/dev/REPRISE_CODEX.md` ; conventions historiques : `docs/governance/PROJECT_STRATEGY.md` (certaines références de branches y sont antérieures à la consolidation actuelle).
