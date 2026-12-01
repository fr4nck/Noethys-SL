# BUG-008 — processus Noethys résiduels à la fermeture

## Constat
Le 01/12/2026, l'installateur RC11.2 a présenté six occurrences de Noethys.exe à fermer alors que l'opérateur indique avoir fermé la fenêtre. La capture ne prouve ni six PID distincts, ni l'origine des processus, ni la version de chacun. Elle indique que Restart Manager estime que des applications utilisent encore des fichiers. L'opérateur confirme ensuite que la fermeture automatique proposée par Setup échoue : il doit annuler l'installation, terminer les processus via le Gestionnaire des tâches, puis relancer Setup. Impact : mise à jour bloquée sans intervention manuelle ; priorité haute. Cause applicative non confirmée.

## Audit initial
- Noethys.MainFrame.Quitter conserve la sauvegarde automatique, le refus de fermeture et l'arrêt du worker Connecthys. CTRL_Portail_serveur.StopServeur signale l'arrêt, mais n'attend pas explicitement la fin du thread. Il ne faut pas interrompre une synchronisation ou une écriture pour obtenir un processus nul.
- UTILS_PDF_processus utilise multiprocessing.spawn, joint et termine le worker si nécessaire ; le binaire enfant porte également le nom Noethys.exe.
- Le serveur Nomadhys est optionnel ; sa présence sur le poste n'est pas établie.
- La recette de l'exécutable installé terminait le processus principal de force dans finally, et les vérifications du PDF ne comptaient pas les images résiduelles. Une CI verte ne démontrait donc pas la fermeture normale de l'arbre de processus.

## Action
Étendre la recette installée : inventaire par chemin exact du binaire fictif sur RUNNER_TEMP, fermeture GUI après traitement Connecthys, code de sortie zéro, trois relevés sans Noethys.exe, contrôle après chaque PDF réel. Aucune terminaison forcée pour obtenir PASS. Un nettoyage du processus de recette créé par Popen reste possible uniquement après échec. Les données et chemins de production ne sont jamais utilisés. Aucun changement de code applicatif, de Setup, de réseau, de sauvegardes ou de synchronisation à ce stade.

## Reproduction opérateur
Avant et après une fermeture normale, relever PID, PID parent, heure de création et chemin des seuls Noethys.exe ; vérifier si le chemin appartient à Noethys SL et si les processus persistent sans fenêtre. Ne jamais arrêter une facturation, sauvegarde ou synchronisation active pour réaliser cette mesure. Ne pas collecter la ligne de commande ou le journal métier (risque d'informations privées).

## Critères de résolution
Identifier le mécanisme exact, reproduire sur copie fictive ou poste sans opération active, corriger la cause et obtenir zéro processus résiduel après fermeture normale. Vérifier maintien de l'annulation d'une sauvegarde et des protections d'écriture. Aucune publication Hotfix supplémentaire tant que le correctif n'est pas qualifié.

Statut : anomalie observée, test de diagnostic renforcé ; cause applicative et correction non validées. RC11.2 et Hotfix déjà construits restent inchangés.

Recette Windows renforcée déclenchée sur le commit `ede2dd27098615664402fcbbdfac267997624ebf` : https://github.com/fr4nck/Noethys-SL/actions/runs/46681427948. Résultat non encore disponible lors de ce constat.
