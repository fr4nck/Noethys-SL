# BUG-007 — Saturation des ports TCP en facturation collective

## Incident et périmètre

Signalement sur Noethys SL RC11.1, Windows 11, base MySQL distante : erreur MySQL 2002 / Winsock 10048 lors de la vérification des cotisations, puis absence de factures proposées. Mesures opérateur : 19 connexions TIME_WAIT avant, 16 319 après échec, plage dynamique de 16 384 ports. Ces chiffres sont des observations de production, pas une mesure de la recette automatisée.

Le code de main (d1020dbae9771eefadd561ecdd2277a7e034c97d) et de la branche fix/afas-n1-diagnostic-rc11-20261116 contient les mêmes quatre fichiers concernés. La RC11 publiée cible 91e7e4adc389b00935526fc195622a3c0f6cc1d8. L'identité exacte de la compilation RC11.1 doit être établie à partir de BUILD-INFO.txt, du paquet d'origine et de son SHA-256 ; une date de modification ou Identite.py (RC4 sur main) ne constitue pas cette preuve.

## Cause et correction

Proposer() parcourait toutes les participations historiques, puis ouvrait une connexion GestionDB.DB pour chacune des lectures de résolution du payeur et du titulaire. Le chemin MySQLdb de GestionDB.GetConnexionReseau ne réutilise pas de pool. L'épuisement des ports dynamiques est cohérent avec le grand nombre de sockets fermés en TIME_WAIT.

- Une connexion de lecture dédiée (pooling=False) pour chaque tentative de Proposer(), fermée dans finally.
- Toutes les lectures de configuration, activités, participants, participations et adhésions passent par cette connexion.
- Cache de lectures strictement limité à la résolution de titulaire dans cette tentative. Clé : texte SQL complet, incluant selon le cas l'inscription, le compte payeur, l'individu ou la famille ; une lecture vide valide est mémorisable, jamais une erreur.
- Pas de cache entre deux aperçus, entre aperçu et exécution, ni entre deux tentatives. Une rupture reconnue (codes SQL préexistants) impose au plus une reprise de l'intégralité du contrôle ; les erreurs persistantes remontent.
- Historique à partir du 01/01/1900 inchangé. Pas de modification des requêtes métier, de la détermination du titulaire, des dates, des règles de verrouillage, de CreerAdhesion(), de GestionDB, du réseau ou du schéma.
- Les ouvertures nécessaires aux transactions de création et à l'émission des factures restent distinctes. La borne d'une connexion concerne une tentative nominale de Proposer(), pas l'ensemble des opérations financières.

## Qualification

Sur copie ou données synthétiques uniquement, jamais sur la base de production.

1. Suite adhésions/échéances existante : couverture inclusive, historique, chevauchement, création confirmée, périodes verrouillées, revalidation et doublons.
2. Nouveaux tests SQLite : comparaison exacte des propositions et alertes avec les lecteurs ponctuels, facturation individuelle/collective, plusieurs comptes et inscriptions, personnes morales, rattachements ambigus, absence de cache persistant, erreur SQL, rupture et reprise bornée. Charge de 40 enfants, 20 familles, 8 400 participations : vérifier une seule ouverture et autant de SELECT qu'avec 40 participations.
3. Recette MySQL jetable : comparer le résultat et les ouvertures physiques (pool désactivé pour la référence), puis tester la charge de 31 individus et 4 867 participations. Le scénario vérifie aussi l'absence de cotisations/prestations écrites pendant l'aperçu.
4. Exécuter les suites existantes de facturation, y compris sans cotisations, contrôle avant émission, annulations, sélection et concurrence.
5. Qualification Windows sur une copie de la base représentative, avec relevés TCP avant/après, durée et comparaison des propositions. Ne pas modifier le réseau. Ne pas émettre de vraies factures pendant la recette.

Les nombres de connexions attendus dans les tests ne sont pas des résultats mesurés tant que les tests n'ont pas été exécutés. Conserver les journaux CI et les mesures avant de déclarer PASS.

## Livraison et retour arrière

Après identification du commit réellement compilé, vérifier le delta avec la branche de production, intégrer uniquement le correctif validé sur la base de livraison appropriée, puis produire un candidat Windows installable et portable avec BUILD-INFO.txt et SHA256SUMS. Ne pas utiliser l'ancien workflow RC4 comme preuve d'une compilation RC11.1.

Avant mise à jour : conserver l'installateur/ZIP et le BUILD-INFO du programme en service ; vérifier une sauvegarde exploitable de la base et des paramètres sans les publier. Tester le nouveau candidat sur une copie isolée avant installation sur les postes. Pour revenir en arrière, fermer Noethys et réinstaller les binaires précédents avec leurs paramètres ; aucune migration de schéma n'est prévue par BUG-007. Ne jamais annuler des écritures financières réelles en restaurant automatiquement une ancienne sauvegarde : une éventuelle régularisation doit être traitée et contrôlée séparément.

Statut initial : candidat source à qualifier ; provenance RC11.1 et compilation installable non validées.

## Reprise RC11.2 sur wx (01/12/2026)

Le run 43951042067 identifie la construction réussie RC11.1 du 16/11/2026 sur wx (1f95d8a7ce841c92f552dfbee73c145a083c782e). Le candidat RC11.2 repart de wx 68127085057a4f197801fe3b474c95e478e3af1b. Les sections communes ont été comparées et adaptées sans remplacer le fichier wx entier par celui de main. Recette MySQL sur branche de travail : run 46669944217, 8 tests PASS, 322 -> 1 connexions pour 157 participations ; 4 867 participations, 1 connexion. Ces mesures ne valent pas encore validation du nouveau binaire.
