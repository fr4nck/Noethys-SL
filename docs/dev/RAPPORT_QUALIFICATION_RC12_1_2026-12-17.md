# Rapport consolidé de qualification — Noethys SL 0.1.0 RC12.1 (17/12/2026)

> Résultats **techniques** uniquement. Le verdict métier appartient à l'opérateur ; aucun scénario n'est déclaré « validé » ici.
> Aucun commit, push, tag ni publication. Aucune intervention sur la production, aucun courriel réel (capture locale 127.0.0.1:2525, adresses `@example.test`), horloge du poste inchangée.

## 1. Identification

| Élément | Valeur |
|---|---|
| Référence gelée | RC12 `1d3d78b3` (inchangée, toujours référence de la recette RC12 suspendue) |
| Source RC12.1 | worktree `F:\Dev\Noethys-SL-L0L1-2026-12-14`, HEAD détaché `b7fdd84f` + modifications locales non commitées |
| Patch du candidat | `recette-rc121\rc121-v2-modifications.patch` — SHA256 `a8436d1a…d40a` |
| Candidat qualifié (v2) | `Noethys.exe` SHA256 `4203661bcd39e2720dfb8ae9ee772000270a0951e2c5937b51da7c027b2e626a` ; `base_library.zip` `ce5aaaba…e342` (PyInstaller 6.22.3, wxPython 4.2.5) |
| Candidat abandonné (v1) | `05c15924…` — conservé dans `recette-rc121\candidat-v1-05c15924\` (défaut § 3.1) |
| Version affichée | `0.1.0-rc.12.1` ; version interne 1.3.4.4 inchangée |
| Manifeste des preuves RC12.1 | `recette-rc121\MANIFESTE_RC12_1_PREUVES.sha256` (596 fichiers) — SHA256 `a4e94872…6170`, contrôle `sha256sum -c` : 596/596 OK |
| Preuves RC12 | `recette-rc12\MANIFESTE_RC12_PREUVES.sha256` : **640/640 OK** en fin de campagne ; empreinte du manifeste `18652339…` inchangée |

Détail des lots, des tests adaptés et du déroulé : `docs/dev/JOURNAL_RC12_1_2026-12-16.md` (§ 2 à 5.4).

## 2. Tests automatisés

| Arbre | Exécutions | **Tests uniques** | Résultat |
|---|---|---|---|
| RC12 gelé `1d3d78b3` | 3 563 | **3 495** | OK le 16/12 ; le 17/12, mêmes échecs `test_ui432g_lanceur_recette` que la RC12.1 (voir ci-dessous) |
| RC12.1 v2 | 3 611 | **3 536** (3 495 + 41 nouveaux) | OK hors `test_ui432g_lanceur_recette` ; 190 ignorés |

- Comptage sans double compte : identifiants `module.classe.test` dédupliqués (`build-rc121\comptage-rc121-v2.json` : 62 tests rejoués par plusieurs suites ne sont comptés qu'une fois).
- `test_ui432g_lanceur_recette` : 5 échecs et 16 erreurs, **identiques sur l'arbre RC12 gelé**. Cause : la stratégie d'exécution PowerShell du compte (CurrentUser) vaut désormais `Restricted`. Elle n'a pas été modifiée par la qualification, conformément à la consigne de ne toucher à aucun paramètre de sécurité. Ce module passait le 16/12. Classement : **environnement**, pas un écart RC12.1.
- MariaDB 11.8 jetable : 81 tests `*_mysql` OK sur la RC12.1 et sur la RC12 (16/12). Le correctif v2 ne touche que la construction de la fiche wx, sans effet sur ces tests.
- Test graphique `test_connecthys_gui_recette_wx` (bureau actif) : 5/5 OK sur la v2. Sur la v1, il échouait 5/5 : c'est lui qui a confirmé le défaut du § 3.1.

### Tests existants adaptés : six, tous justifiés

| # | Test | Motif |
|---|---|---|
| 1 | `test_connecthys_reprises…test_finalisation_atomique_avec_la_demande` | Suivi conservé après validation (persistance demandée) |
| 2 | `test_connecthys_confirmation_partielle…test_signature_historique_de_envoi_email_famille_conservee` | Paramètre facultatif `renvoi_volontaire` ajouté en dernière position |
| 3 | `test_connecthys_ui3c1_reconciliation…test_echec_portail_actions_retente_sql_seul_et_preserve_rc9` | Persistance du suivi |
| 4 | `test_connecthys_ui3c_sauvegarde…test_finalisation_refusee_preserve_confirmations_complete_et_partielle` | Persistance du suivi |
| 5 | `test_connecthys_reprises_mysql…test_finalisation_atomique_de_la_demande` | Persistance du suivi ; panne simulée déplacée sur l'écriture réelle |
| 6 | `test_connecthys_gui_recette_wx` (géométrie, test 05) | Bloc « Traitement » hors zone défilante (E3) ; contrôle **renforcé** pour Envoyer et Éditeur |

Pour chacun, l'ancien et le nouvel attendu figurent dans le journal (§ 2 et § 5.2), ainsi que les assertions conservées. Aucune assertion n'a été retirée sans remplacement. Copies d'origine : `recette-rc121\tests-nouveaux\`.

## 3. Défauts trouvés par la campagne

### 3.1 Fiche de demande qui ne s'ouvrait plus (v1) — corrigé en v2

Le lot 5 sortait le bloc « Traitement » de la zone défilante, mais ses contrôles restaient enfants de `scroll_contenu`. Résultat : `wxAssertionError CheckExpectedParentIs`, et la fiche ne s'ouvrait pas.

- Détecté par les scénarios C1 et C2/C3 sur la v1, puis confirmé en source.
- Correction : les contrôles du bloc restent enfants de la fiche.
- Non-régression : un test de construction réelle de la fiche a été ajouté. Il échoue sur le source non corrigé et passe sur la v2.
- Candidat reconstruit (v2). Détail : journal § 5.2.

### 3.2 Fiche masquée après « Réessayer » (C5, essai 1) — non reproduit

Lors du premier passage de C5 sur la v2, la fiche de la demande est restée ouverte mais invisible après la fin de l'envoi. La liste et la fenêtre principale étaient inactives et la touche Échap restait sans effet ; l'instance a dû être arrêtée (avec autorisation de l'opérateur).

- Le script s'était interrompu sur la boîte « Réessayer / Arrêter ». La suite avait été jouée par un second script : `C5-essai1-*`, avec `etat-fiche-masquee.txt` et `ecran-fiche-masquee.png`.
- **Rejeu complet depuis l'état de départ** : C5 a été rejoué avec la même séquence de gestes (attente, « Réessayer », accusés de réception). La fiche est restée **visible et active** (contrôle explicite OK).
- La campagne a ensuite enchaîné C6 (fiche du poste 1 visible jusqu'à sa fermeture) et A2 (fiche fermée normalement après les boîtes) sans récidive.
- Classement : **non reproduit**, à surveiller. Aucune correction n'a été faite. Si l'opérateur rencontre à nouveau une fenêtre de Noethys inactive sans boîte visible, il faut le signaler avec une capture.

## 4. Campagne graphique sur le candidat v2

Les interactions sont celles d'un utilisateur, avec la session console active :
- clics souris réels, ou motif UIA Invoke sur des boutons de boîtes actives ;
- jamais de `BM_CLICK` sur une fenêtre inactive.

Données : fichier fictif « Recette », restauré à l'état de départ avant le rejeu de C5. « RecetteCharge » est utilisé pour F11 et C10. La base B est une **instance MariaDB jetable propre à la RC12.1** (127.0.0.1:3404) ; la base B de la RC12 (3403) n'a pas été modifiée.

| Scénario | Contrôles OK / écarts | Lecture technique | Comparaison RC12 |
|---|---|---|---|
| F3 | 8 / 0 | Conforme | identique |
| F7 | 19 / 1 | Écart lié aux **données** : PETIT en rouge au lieu d'orange, car l'adhésion 2026-2027 de Léo, créée pendant F2/F6 de la RC12, est absente des données de départ RC12.1 | même logique |
| F10 | 5 / 2 | PETIT présent : même cause de données. Double-clic sans ouverture de la fiche famille : **identique en RC12**. **A3 corrigé** : « Adhésion annuelle de CLUB FICTIF - SECTION A » | A3 : corrigé |
| F10-fusion / témoin | 5 / 1 et 7 / 1 | **A5 corrigé** dans les courriels reçus : champs vides fusionnés, prénoms corrects. L'écart « destinataires » vient de la lecture de la colonne d'icônes par l'outil, identique en RC12 ; la capture montre bien `@example.test` | A5 : corrigé |
| F11 (lot ≥ 100 comptes) | 7 / 0 | Contrôle 0,0 s, liste de 154 lignes en 0,6 s, aucune fenêtre figée | identique |
| C1 | 4 / 0 | 2 messages distincts, sans Cc ni Bcc ; demande « Traité » | — (bloqué en v1) |
| C2/C3 | 15 / 0 | Seule Julie est notifiée ; 6 adresses exclues ; 5 motifs au journal | — (bloqué en v1) |
| C3 bis (fiche + envoi) | 2 / 0 et 5 / 0 | Adresse d'Eric retirée par sa fiche ; seule Anne est notifiée | identique |
| **C4 — A1** | 8 / 0 | Le refus 550 est classé **en échec** (suivi `echecs`, pas `incertaines`). Le libellé « Refusé par le serveur de messagerie » est affiché. Le nouvel essai vise **Eva seule**, Luc n'est jamais renvoyé. Liste « Notification partielle » | **corrigé** (RC12 : refus classé incertain) |
| **Persistance** (ETUDE-RENVOI) | 6 / 0 | Confirmation « Message déjà envoyé » ; Non = 0 envoi ; Oui = renvoi volontaire tracé ; réponse modifiée = envoi sans confirmation ; suivi conservé après fermeture et après réouverture | **nouveau** |
| C5 (rejeu) | 4 / 1 | Après un arrêt brutal : « Notification à vérifier » et aucun renvoi automatique. Après modification de la réponse : Alain reçoit le nouveau document, la fiche reste visible, l'état « à vérifier » est maintenu. L'écart vient de **l'outil** : la ligne `07:23:51 ACCEPTE lent.bea` est la libération, par la capture locale, du message d'origine retenu (en-tête `Date` 07:20:51, sans la réponse modifiée, fichier `20261217-072351-026.eml`). Ce n'est pas un renvoi | conforme |
| C6 (deux postes, base B) | 3 / 0 | Le poste 2 obtient « déjà en cours d'envoi » ; un seul envoi par adresse ; suivi base B `incertaines=[lent.bea]` | identique |
| **Persistance après changement de poste** | 3 / 0 | Le poste 2 relit le suivi du poste 1 : « Notification à vérifier : 2/3 acceptée(s) ; à vérifier avant tout renvoi : lent.bea… » ; aucun envoi | **nouveau** |
| **C7 bis — C7** | 3 / 0 | Boîte de choix conservée ; une **annulation n'est plus présentée comme un échec** ; aucun envoi | **corrigé** |
| C7 | 1 / 2 | Famille à **une seule adresse** : pas de boîte de choix, envoi direct. Déjà « non concluant » en RC12 pour la même raison ; le contrôle réel est C7 bis | identique |
| C8 | (relevé) | « Automatique » met la réservation **en attente** (capacité atteinte) ; l'opérateur garde « Manuel » | identique |
| **C8-forçage — A4** | 6 / 0 | Confirmation explicite « Capacité dépassée » ; réservation enregistrée ; place de Hugo conservée ; historique « Réservation confirmée hors capacité » ; **réponse recalculée : « 1 réservation validée. »** | **corrigé** |
| C9 | 2 / 0 | Situation « manquante » / « expirée » aux dates demandées ; aucune écriture | identique |
| A2 (refus + fermeture de la fiche) | 2 / 0 | Après « Arrêter » sur le refus, puis accusés de réception : fiche visible et active, fermée par un clic réel. Le script d'origine ne gérait pas la nouvelle boîte « Réessayer / Arrêter » d'A1 ; il a été adapté | A2 : artefact d'outil confirmé |
| E1–E4 (outil) | 2 / 4 | E3 à 1366×768 et 1920×1080 en 100/125 % : **plus d'écart** en 100 % ni en 1920/125 %. Les écarts restants à 1366×768 en 125 % viennent de ce que la fiche et la génération se dimensionnent **à la construction** sur l'écran réel ; l'outil ne fait que réduire la fenêtre après coup | amélioré |
| E3 (mesure de la vraie fiche) | 5 configurations sans dépassement | Fiche construite par le code RC12.1 avec la zone utile simulée : 1010×576 à 1366×768/125 %, aucun bouton hors zone (`E3-mesure-source\`) | **corrigé** |
| C10 (500 demandes) | 5 / 0 | Ouverture 1,1 s ; 508 lignes ; colonne « Notification » lisible | identique |
| R3 (RC11.5 + RC12.1 sur la base B) | 4 / 0 | La RC11.5 s'ouvre pendant que la RC12.1 est ouverte ; liste et historique sans erreur ; aucune facturation | identique |
| **RC12.1 après la RC11.5** (base B) | 3 / 0 | Suivi toujours lu et affiché « à vérifier » ; aucun envoi | **nouveau** |
| R1/R2 (RC11.5 sur une copie SQLite) | 4 / 1 + 1 / 0 | Ouverture normale ; aucun renvoi automatique ; « Informations sur le fichier » sans erreur. Écart lié aux **données** : aucune trace d'adhésion F4/F5, ces scénarios n'ayant pas été rejoués (logique inchangée). Aperçu de la liste des factures : non applicable (0 facture). Seule écriture de la RC11.5 : « Fermeture du fichier » | même logique |

**Scénarios repris de la RC12, sans rejeu (logique inchangée)** : F4, F5, F6, F8 (intégrité des factures), F9 (dispense, 39/39 tests).

## 5. Coexistence avec la RC11.5 (SQLite et MariaDB)

- **Schéma** : aucune modification (`git diff -- noethys/Data` vide), version interne 1.3.4.4.
- **Ascendante** : la RC12.1 ouvre les données préparées (format RC11.5/RC12) et la base B convertie par son propre code.
- **Descendante, SQLite** : la RC11.5 ouvre la copie de la base exploitée par la RC12.1 (R1/R2), sans erreur ni renvoi.
- **Descendante, MariaDB** : la RC11.5 travaille sur la base B en même temps que la RC12.1 (R3), lit les suivis écrits par la RC12.1 (champs supplémentaires ignorés) et n'émet rien.
- **Retour à la RC12.1** : après le passage de la RC11.5, la RC12.1 relit le suivi intact.
- **Limite documentée** (journal § 2) : si une demande validée est **ré-enregistrée sous la RC11.5**, celle-ci efface le suivi complet, comme avant. La RC12.1 ne propose alors plus la confirmation de renvoi pour cette demande. Ce cas n'a pas été provoqué dans la campagne.

## 6. Points de vigilance du mandat

| Point | Statut technique | Preuve |
|---|---|---|
| Adaptations de tests justifiées | 6, toutes avec ancien et nouvel attendu | § 2 |
| Recalcul de la réponse A4 | « 1 réservation validée. » | C8-forçage |
| Persistance après fermeture | OK | ETUDE-RENVOI (B, D) |
| Persistance après redémarrage | OK | C5 (arrêt brutal puis relance) |
| Persistance après changement de poste | OK | PERSISTANCE-POSTE2, PERSISTANCE-APRES-RC115 |
| Contenu réel des courriels à plusieurs destinataires | OK : messages distincts, sans Cc ni Bcc, champs fusionnés | C1, F10-fusion, `.eml` capturés |
| Schéma RC11.5 ascendant et descendant | OK | § 5 |
| Comptage unique des tests | 3 536 contre 3 495 | § 2 |
| Empreintes des preuves RC12 en fin de campagne | 640/640 OK | § 1 |

## 7. Écarts résiduels et limites

1. **E4 — liste « Traitement des demandes »** à 1366×768 en 125 % : la fenêtre (900×700) dépasse la zone utile (1092×576), et « Fermer » sort de la zone. Cette fenêtre n'est pas couverte par le lot 5 ; l'écart est identique à RC12.
2. **E1/E2 — génération de factures** à 1366×768 en 125 % : l'adaptation à la construction (`AjusterAZoneUtile`) est présente dans le code, mais n'a pas pu être mesurée sur un écran réel de cette taille. Une vérification sur un poste 1366×768 réel est recommandée.
3. **Fiche masquée (§ 3.2)** : non reproduite, à surveiller.
4. **Double-clic sur la liste F10** sans ouverture de la fiche famille : comportement identique à RC12, hors périmètre RC12.1.
5. **Environnement** : la stratégie PowerShell CurrentUser vaut `Restricted` (`test_ui432g`). C'est à décider par l'opérateur ; rien n'a été modifié.
6. **F7** (dette technique) et **F8** : statut inchangé, selon l'arbitrage.

## 8. Outil de qualification (hors dépôt)

Modifications de `F:\Dev\Noethys-SL-qualif-bdd\outil-qualification-gui`, toutes sans effet sur le code de Noethys :
- chemins normalisés ;
- échelle DPI lue sur le moniteur ;
- port de la base B paramétrable (`qualif.json` : `base_b.port = 3404`) ;
- gestion de la boîte « Réessayer / Arrêter » d'A1 (C5, A2) ;
- contrôle explicite de la visibilité de la fiche (C5).

Nouveaux scripts :
- `c4_rc121_fin.py`, `c5_rc121_fin.py`, `c6_rc121_fin.py` ;
- `persistance_poste2.py`, `lancer_poste.py` ;
- `recette-rc121\outils\convertir_base_b_rc121.py`, `mesure_e3_source.py`.

L'ancienne configuration est conservée dans `qualif.rc12.json`.

## 9. Reprise (AGT-015)

Les preuves, le candidat, les sauvegardes et les manifestes sont dans des emplacements persistants :
- `F:\Dev\Noethys-SL-qualif-bdd\recette-rc121\` ;
- le worktree, pour ce rapport et le journal.

Aucun élément n'est stocké uniquement dans `%TEMP%`. Le patch v2 s'applique en sens inverse sur le worktree sans conflit ; les modifications locales sont préservées et non commitées. **REPRISE=PASS**.

Prochaine étape : **verdict métier de l'opérateur** sur la RC12.1. Ensuite, sur autorisation explicite uniquement, commit sur la branche canonique concernée (`wx`, avec report des parties communes sur `main`) et mise à jour de `Versions.txt` et de `REPRISE_CODEX.md`.
