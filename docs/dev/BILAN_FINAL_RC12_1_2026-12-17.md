# Bilan final de qualification — Noethys SL 0.1.0-rc.12.1 (17/12/2026)

Statut : **qualification terminée, en attente du GO de publication de la direction.** Rien n'a été publié. Les corrections n'ont pas été reportées vers `main` ni vers `qt`. Les verdicts métier reviennent à la direction ; ce bilan rapporte des contrôles, sans valider à sa place.

## 1. Candidat officiel

| Élément | Valeur |
|---|---|
| Branche / commit | `wx` @ `c7c70137a6a3b1131ac38447396267af4481cd81` (fast-forward depuis `b7fdd84f`) ; `main` `8e60674f` et `qt` `ea441d12` inchangés |
| Construction | GitHub Actions, workflow RC12 existant adapté (`noethys-sl-rc12-windows.yml`), run 50000423560, artefact 17092044569 (expire le 16/01/2027) |
| Setup | `Noethys-SL-0.1.0-rc.12.1-Setup.exe` — SHA-256 `880a74b7070ab798eb4c2e0250a2dd906a8913a53294c21b4723d2f93fe3c781` |
| Portable | `Noethys-SL-0.1.0-rc.12.1-Windows-portable.zip` — SHA-256 `66a1f3c2f8f1dcb52ffd921fc102f3fd50d5368063a578e93f33584405a65a89` |
| Empreintes | revérifiées le 17/12/2026 avec `sha256sum -c` sur `SHA256SUMS.txt` téléchargé : **OK / OK** |
| `QUALIFICATION-RC12.1.json` | source `c7c70137`, branche `wx`, `production_authorized: false` |
| Candidat local v2 | non publié, conformément au mandat |

## 2. Qualification automatisée (point 6 du mandat)

Tous les runs GitHub sur `c7c70137` sont en **succès** :
- 50000423560 : candidat RC12.1 (Setup installé, portable, MySQL 5.7.44, étape contenant `test_ui432g_lanceur_recette` sur runner Windows) ;
- 50000423394 : CI rapide ;
- 50000423353 : qualification Connecthys isolée ;
- 50000423369 : Connecthys MySQL 5.7, base jetable locale.

En local, sur l'arbre identique :
- **SQLite** : 3613 tests. Seul `test_ui432g_lanceur_recette` échoue, à cause de l'environnement : la stratégie PowerShell CurrentUser est `Restricted` sur le poste, n'a pas été modifiée, et l'échec est identique sur RC12. Ce test est qualifié en CI (point 4 du mandat).
- **MySQL 5.7.44** : 216/216 OK.
- **MariaDB 11.8.6** : 216/216 OK.

## 3. Ergonomie 1366×768 à 125 % (point 2 du mandat)

Deux défauts réels sont corrigés dans `54a33427` :
- **génération des factures** : la hauteur minimale de la page 1 empêchait le redimensionnement ;
- **liste des demandes** : elle n'était pas ramenée dans la zone utile.

Preuves :
- le test `tests/test_rc121_ergonomie.py::PetitEcranCommandesAccessiblesTests` échoue sur la source v2 et passe avec la correction ;
- la mesure sur source, sur 5 configurations, ne montre aucun dépassement : génération en 772×576, liste des demandes en 900×576 ;
- les grands écrans sont inchangés.

Recette graphique E1–E4 : 2 contrôles OK et 4 écarts **liés à la méthode de l'outil**, pas au logiciel :
- L'outil compare la taille naturelle de la fenêtre aux 5 surfaces logiques, sans pouvoir modifier l'affichage réel du poste (2560×1440). Il n'observe donc pas le réajustement (`AjusterAZoneUtile`), qui dépend de la zone cliente réelle.
- Les mêmes écarts étaient relevés sur la v2.
- La preuve de la correction repose donc sur le test automatisé et sur la mesure de source.
- **Limite assumée** : aucune vérification visuelle n'a été faite sur un écran physique 1366×768 à 125 %. Elle reste recommandée à la direction sur un poste réel.

## 4. Recette graphique finale du candidat officiel (point 8 du mandat)

Elle a été jouée sur le portable officiel (`Noethys.exe` `584e6d0a…`), dans un fichier fictif, avec une capture SMTP locale : aucun courriel réel, aucune production, horloge inchangée. Une seule instance de Noethys était ouverte à la fois, avec arrêt au premier incident.

| Parcours | Résultat de l'outil | Remarque |
|---|---|---|
| F3 (lot sans case Cotisations) | 8 OK | |
| C1 (notification à 2 destinataires) | 4 OK | 2 messages, aucune autre adresse visible |
| C4 (refus SMTP, nouvelle tentative ciblée) | 7 OK, 1 écart | écart de **lecture de l'outil** : le motif se trouve dans une zone de texte que l'outil n'a pas lue ; la capture `C4/02-envoi-1-boite-1.png` montre « Refusé par le serveur de messagerie : le message n'a pas été accepté », sans « incertain ». Libellés sans accents (« confirme », « Reessayer », « Arreter ») : constat de forme à arbitrer |
| C7 bis (annulation du choix des adresses) | 3 OK | non présentée comme un échec |
| C8 puis C8-forçage (A4 hors capacité) | 6 OK | confirmation explicite, place de Hugo conservée, trace « Réservation confirmée hors capacité », réponse recalculée |
| E1–E4 | 2 OK, 4 écarts | méthode de l'outil, voir § 3 |
| F11 (RecetteCharge) | 7 OK | 154 comptes, 0,6 s |
| C10 (508 demandes) | 5 OK | 0,4 s, aucune fenêtre figée |
| **F7** (rejoué, point 1 du mandat) | 18 OK | colonne, couleurs, menu, détail, recherche, exports, aperçu, aucune écriture |
| **F10** (rejoué) | 6 OK, 1 écart | écart déjà connu en RC12 et v2 : la fiche famille ne s'ouvre pas par double-clic depuis cette liste |
| **R2** (rejoué, avec R1, sous RC11.5) | 4 OK | historique et « Informations sur le fichier » sans erreur, aucun renvoi automatique |

Preuves réutilisées du candidat v2 (code inchangé dans ces parcours) : C2/C3, C3 bis, persistance du suivi, C6, C9, R3, A2. Preuves réutilisées de RC12 : F4, F5, F6, F8, F9.

## 5. Incident « fenêtre de traitement masquée » (C5) — point 3 du mandat

**C5 reste un incident non corrigé.** Aucune correction du logiciel n'a été faite à ce titre.

- **17/12, premier essai de campagne (invalidé)**, état consigné dans `INCIDENT-fenetre-masquee-2` :
  - un état comparable est réapparu : liste des demandes masquée et fenêtre principale désactivée ;
  - il est survenu **après une erreur de l'outil** (C1 interrompu, boîte finale laissée ouverte), quand le scénario suivant a fermé la fiche par `WM_CLOSE` et cliqué par message « Fermer » sur la liste, alors que ces fenêtres étaient **inactives** sous une boîte modale ;
  - l'instance bloquée (lancée par la campagne) a dû être arrêtée par son PID.
- **Reproduction contrôlée**, sur une base restaurée à chaque fois :
  - en observation seule, avec l'opérateur qui lit la boîte 30 s : fiche et liste restent visibles (`REPRO-observation`) ;
  - avec lecture UIA pendant l'envoi : fiche et liste restent visibles (`REPRO-uia`) ;
  - avec un `WM_CLOSE` envoyé à la fiche inactive pendant la boîte finale (geste **non humain**) : la fiche est masquée, puis disparaît (`REPRO-wmclose`).
- **Conclusion factuelle** :
  - l'occurrence du 17/12 s'explique par un geste de l'outil, impossible au clavier ou à la souris sur une fenêtre désactivée ;
  - rien ne prouve que l'occurrence initiale de C5 (v2, essai 1) ait la même cause ;
  - C5 reste donc un **incident non reproduit par des gestes humains, cause non établie**.
- L'outil refuse désormais de fermer une fenêtre de traitement inactive.

## 6. Données et intégrité des preuves

- Les manifestes RC12 (640 fichiers) sont intacts.
- Manifeste de la v2 RC12.1 (596 fichiers) : 2 écarts attendus.
  - `capture-smtp/journal.txt` : journal en ajout continu.
  - `outils/recette.ps1` : la garde a été étendue au port 3404 et au dossier du portable officiel ; ce changement est documenté.
- Nouveau manifeste `MANIFESTE_RC12_1_OFFICIEL_PREUVES.sha256` : 291 fichiers ; SHA-256 du manifeste `5f087c3630a91614852d1ba54da1be43d85a60b3f35f2999544a8dc81af7396b`.
- L'essai invalidé est conservé à part (`_essai1-instances-concurrentes`), sans être compté dans les résultats.
- Les bases MariaDB jetables sont arrêtées proprement. La capture SMTP et le maintien d'éveil sont arrêtés. La stratégie PowerShell n'a pas été modifiée.

## 7. Points soumis à la direction avant le GO de publication

1. Résultats métier de F7, F10 et R2 rejoués, et de C8-forçage (A4).
2. C5 : la publication peut-elle se faire avec cet incident ouvert, non reproduit par des gestes humains ?
3. Écart connu de F10 : la fiche famille ne s'ouvre pas par double-clic.
4. Libellés non accentués de la boîte de nouvelle tentative (« Reessayer », « Arreter », « n'est pas confirme ») : préexistants, hors périmètre A3 ?
5. Vérification visuelle facultative sur un écran physique 1366×768 à 125 %.

Ensuite, après le GO : publication de la prerelease RC12.1 depuis le run 50000423560, puis report qualifié vers `main` et `qt`.

REPRISE=PASS : candidat, empreintes, preuves et scripts sont sur `F:` (`F:\Dev\Noethys-SL-qualif-bdd\candidat-rc121-c7c70137`, `…\recette-rc121\preuves-officiel-c7c70137`), relus depuis le disque après la campagne.
