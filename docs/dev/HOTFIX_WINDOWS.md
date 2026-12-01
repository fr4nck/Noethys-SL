# Circuit Hotfix Windows — Noethys SL wx

## Objectif et périmètre

Fabriquer un installateur et un portable de dépannage à partir de la branche canonique wx, avec recette ciblée et contrôles critiques. Le profil initial couvre BUG-007 (facturation collective et cotisations) et BUG-005 (suppression du tableau supplémentaire du PDF des repas). Il ne modifie ni les données, ni le schéma, ni les règles sans porc, ni la version interne 1.3.4.4. La chaîne complète RC11.2 demeure inchangée et indépendante.

## Déclenchement

Un push sur wx avec le marqueur explicite `[hotfix]` dans le message du commit lance le workflow. Aucun build Hotfix sur main ou qt, aucun déclenchement implicite à chaque correction. Réutiliser la branche wx, sans force-push ni branche temporaire. Référence de comparaison initiale : `1f95d8a7ce841c92f552dfbee73c145a083c782e` (construction RC11.1 réussie le 16/11/2026). Un lancement manuel sur wx, lorsqu'il est disponible dans Actions, accepte un SHA de référence complet. Pour un nouveau cycle, qualifier la référence de départ et mettre à jour le profil de fichiers et de tests si nécessaire ; ne pas élargir le périmètre pour contourner un échec.

## Barrières

- Diff exact contre une référence ancêtre ; tout changement applicatif, réseau, schéma, dépendance ou packaging hors liste autorisée bloque ce profil.
- Tests ciblés sur les adhésions, les factures, les transactions, le PDF repas, les régimes, les exports Océane et les contrôles de non-régression associés.
- Gardes réseau, version interne/publique, sauvegarde, restauration, sécurité et pouvoir de décision manuel Connecthys ; MySQL réel exclusivement jetable en boucle locale.
- Binaire PyInstaller, installation Inno Setup, tests du démarrage, PDF et Connecthys dans le Setup installé, démarrages du ZIP portable, contrôle des clients MySQL embarqués, provenance et empreintes SHA-256.
- La suite exhaustive, les statistiques et les autres modules hors périmètre, ainsi que l'essai étendu de restauration gros BLOB ne sont pas rejoués dans cette chaîne. La restauration standard et les contrôles transactionnels restent obligatoires. Tout échec de contrôle bloque les artefacts du candidat.

## Livrables

Un seul artefact candidat après succès de toutes les étapes : Setup et ZIP portable distincts du circuit RC ordinaire par la mention Hotfix, SHA256SUMS.txt, BUILD-INFO.txt et QUALIFICATION-Hotfix.json (SHA des sources et de référence, identifiant du run, périmètre et contrôles, production_authorized=false, qualification_exhaustive=false). La version publique est lue depuis Identite.py ; elle doit correspondre au changelog et aux notes de version. Les diagnostics peuvent être conservés séparément même en cas d'échec. Pas de publication automatique sur Releases, ni de tag.

## Déploiement et retour arrière

Recette opérateur sur une copie isolée et sauvegarde restaurable requises avant déploiement. Comparer les propositions de facturation et le PDF des repas ; ne pas émettre de vraies factures pendant la recette. Conserver les binaires et la provenance de la version précédente. Ne pas mélanger les postes anciens et nouveaux pour les opérations financières ou Connecthys. Si retour arrière, restaurer uniquement les binaires/paramètres, jamais annuler des écritures réelles par une restauration automatique. Les autres branches canoniques restent à synchroniser et qualifier avant publication stable.

## Premier essai

RC11.2, BUG-007 et BUG-005, référence RC11.1 ci-dessus. La nouvelle chaîne est une recette de dépannage, dont la première exécution doit être vérifiée ; aucun résultat n'est présumé.
