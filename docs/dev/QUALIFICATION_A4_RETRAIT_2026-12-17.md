# Qualification ciblée — retrait de la confirmation A4 (décision « Réservations » du 17/12/2026)

**Statut : `0.1.0-rc.12.2` publiée en prerelease le 17/12/2026 (§ 7).** Le correctif est sur `wx` @ `55b816fd`. **Aucun candidat n'est construit et rien n'est publié.** La prerelease `noethys-sl-0.1.0-rc.12.1` (`3b7742fd`) reste inchangée.

Références :
- [décision fonctionnelle permanente](../governance/DECISION_RESERVATIONS_CAPACITE_2026-12-17.md) ;
- [directive « L'utilisateur est maître à bord »](../governance/DIRECTIVE_UTILISATEUR_MAITRE_A_BORD.md) ;
- [inventaire des écarts](DIRECTIVE_UTILISATEUR_INVENTAIRE_2026-12-17.md).

## 1. Périmètre du correctif

| Fichier | Changement |
|---|---|
| `noethys/Ctrl/CTRL_Grille_cases.py` | Suppression de `ConfirmerHorsCapacite` et de ses deux appels (`CaseStandard.ModifieEtat`, `CaseMultihoraires.ModifieEtat`). Le code est identique à celui d'avant A4 (RC12, `1d3d78b3`), aux commentaires près. |
| `noethys/Ctrl/CTRL_Grille.py` | Suppression de la trace « Réservation confirmée hors capacité ». Le fichier est **identique** à celui de `1d3d78b3`. |
| `tests/test_directive_utilisateur_maitre_a_bord.py` | 9 tests : directive documentée ; aucune confirmation ni trace « hors capacité » (wx et Qt) ; reprise attente → réservation sur une activité complète, cases standard et multihoraires, toute boîte interdite ; option « Blocage si complet » inchangée ; automatismes. |
| `tests/test_rc121_hors_capacite.py` | Retrait des tests qui exigeaient la confirmation A4 ; les tests du recalcul de la réponse Connecthys sont conservés. |

Sans changement : le traitement automatique (mise en attente), le recalcul de la réponse (`ReponseReservationsEnregistrees`), et l'option historique « Blocage si complet » avec sa valeur par défaut.

## 2. Contrôles automatisés

| Contrôle | Résultat |
|---|---|
| Nouveaux tests sur le code de la prerelease RC12.1 | 4 échecs, attendus : la trace et la confirmation A4 sont présentes, et la reprise manuelle ouvre une boîte |
| Nouveaux tests avec le correctif | 9/9 OK |
| Tests voisins (Connecthys, RC12.1, grille, portail, directive) | 507 tests OK (69 ignorés : wx ou MySQL absents pour certains) |
| Suite SQLite complète (3620 tests) | voir § 5 |
| CI rapide sur `5acf9354` | run 50033312125 : **success** (le run de `55b816fd` a été annulé, remplacé par le push suivant) |
| MySQL 5.7.44 et MariaDB 11.8.6 | non requis par le correctif (aucun SQL modifié) ; à rejouer avec la construction du candidat |

## 3. Recette graphique, à jouer sur le futur candidat officiel

Fichier fictif « Recette » restauré à son état de départ, capture SMTP locale, une seule instance de Noethys.

| Scénario | Attendu |
|---|---|
| **V4-C8** (`scenarios/v4_c8_reprise_sans_confirmation.py`) : 13/01/2027, activité complète (Hugo, 1 place), Léo en attente → « Réservation » dans le menu de la case | Aucune boîte ; Léo en réservation, Hugo conservé ; historique d'origine seulement, sans mention « capacité » ; réponse « 1 réservation validée. » |
| C8 (scénario existant) : traitement **automatique** d'une demande sur l'activité complète | Réservation placée en attente (point 1) |
| Saisie d'une **nouvelle** consommation sur une unité complète, option « Blocage si complet » active par défaut | Question historique de Noethys **inchangée** (point 6) ; aucune autre boîte |
| Liste des demandes et fiche après la reprise | État et réponse conformes aux réservations enregistrées (point 5) |

Les preuves des autres parcours (C1, C4, cas incertain) sur `3b7742fd` restent valables : ces fichiers ne sont pas modifiés.

## 4. Décision attendue avant la construction

- **Numéro de version** : `0.1.0-rc.12.1` est déjà publié. Le prochain candidat doit porter un autre numéro, par exemple `0.1.0-rc.12.2`, ce qui implique la mise à jour de `Identite.py`, d'une nouvelle section `Versions.txt`, de la note de version et du marqueur du workflow existant.
- Ensuite : construction par la CI existante, téléchargement et vérification des empreintes, recette graphique du § 3, bilan. **Aucune publication sans l'accord de Franck.**

## 5. Résultats

- **Suite SQLite complète sur `55b816fd`** (`F:\Dev\Noethys-SL-qualif-bdd\suite-complete-sqlite-55b816fd.log`) : 3620 tests.
  - 21 échecs de `test_ui432g_lanceur_recette` : environnement, identiques à la référence RC12.1. Ce test passe en CI Windows.
  - **1 échec révélé** : `test_vanilla_mailjet_email_confirmation`, qui exigeait encore une boîte après un envoi réussi depuis la fiche.
- **Analyse de cet échec** :
  - il vient du commit `be37e989` (succès silencieux), donc il est déjà présent dans la source de la prerelease RC12.1 `3b7742fd` ;
  - le binaire publié se comporte conformément à la décision ; seul ce test n'avait pas été mis à jour ;
  - la CI du candidat ne lance pas ce module (elle lance une liste ciblée de modules), et mes contrôles locaux de `be37e989` ne couvraient que des modules ciblés : l'écart n'a donc pas été vu avant la publication ;
  - **correction** : le test vérifie désormais l'absence de boîte après un succès, en gardant la boîte d'échec et la mémorisation de la date (10/10 OK).
- **Suite complète sur `5acf9354`** (`suite-complete-sqlite-5acf9354.log`) : 3620 tests ; il ne reste que les 21 échecs d'environnement connus de `test_ui432g_lanceur_recette`, identiques à la référence. **Aucune régression.**
- Arrêt du processus Python à la fermeture après la fin de la suite (segfault de nettoyage wx) : les résultats étaient déjà écrits.

## 6. Candidat officiel 0.1.0-rc.12.2 (17/12/2026)

**Identification**
- Commit `1e17e1f204b1cea4f1e8d2f07bdbc641003bae39` sur `wx`, marqueur `[candidate rc12.2]`.
- Run GitHub Actions **50036935542** (workflow existant `noethys-sl-rc12-windows.yml`) : succès, aucun contrôle retiré.
- `Noethys-SL-0.1.0-rc.12.2-Setup.exe` : `31350fe4bb59b599d5be27377e4af5a56b937cce8c0ed39084e6b5c44cb9faf0`.
- `Noethys-SL-0.1.0-rc.12.2-Windows-portable.zip` : `10b8b98a44a0e9f062c8319d23c6d752997c8e115585159396176bd1040de4ab`.
- Empreintes recalculées après téléchargement : identiques à `SHA256SUMS.txt` ; `BUILD-INFO.txt` cite le commit et la version publique 0.1.0-rc.12.2.

**Contrôles**

| Contrôle | Résultat |
|---|---|
| Candidat Windows (tests ciblés, dont `test_directive_utilisateur_maitre_a_bord` et `test_vanilla_mailjet_email_confirmation` ; build ; Setup installé ; portable ; provenance) | run 50036935542 : succès |
| CI rapide | run 50036935213 : succès |
| MySQL Connecthys 5.7 jetable | run 50037007336 : succès |
| MySQL 5.7.44 local (19 modules) | 216/216 OK (1 ignoré volontairement) |
| MariaDB 11.8.6 local (19 modules) | 216/216 OK (1 ignoré volontairement) |
| Tests `test_noethys_sl_*` (changelog, workflows, adhésions…) | 1727 OK |

**Recette graphique sur le portable officiel** (fichier fictif « Recette » restauré, capture SMTP locale, session console)

| Scénario | Résultat |
|---|---|
| C8 — traitement **automatique** d'une demande sur l'activité complète (13/01/2027, 1 place prise par Hugo) | Léo placé **en attente** ; fiche « 1 réservation en attente. » (point 1) |
| V4-C8 — reprise **manuelle** attente → « Réservation » | 6 contrôles OK : **aucune boîte** ; Léo en réservation ; Hugo conservé ; historique d'origine seulement ; aucune mention « capacité » ; fiche « 1 réservation validée. » (points 2 à 5) |

- Preuves : `F:\Dev\Noethys-SL-qualif-bdd\recette-rc121\preuves-officiel-1e17e1f2\` ; manifeste `MANIFESTE_RC12_2_1e17e1f2_PREUVES.sha256` (20 fichiers, `b35a3f5c…ce00`).
- **Non joué graphiquement** : la saisie d'une *nouvelle* consommation sur une unité complète avec « Blocage si complet ». Ce code n'est pas modifié (point 6) ; le test `test_parametre_historique_blocage_si_complet_inchange` en garde la valeur par défaut.
- Capture SMTP arrêtée, Noethys fermé, aucun courriel réel.

À la date du bilan, la prerelease `noethys-sl-0.1.0-rc.12.1` est inchangée. REPRISE=PASS (artefact, preuves et manifeste sur disque persistant).

## 7. Publication

**Publication du 17/12/2026 (accord de la direction)** : prerelease GitHub `noethys-sl-0.1.0-rc.12.2` (https://github.com/fr4nck/Noethys-SL/releases/tag/noethys-sl-0.1.0-rc.12.2), tag sur `1e17e1f2`.
- Fichiers publiés exclusivement depuis le run 50036935542 : Setup, ZIP portable, `SHA256SUMS.txt`, `QUALIFICATION-RC12.2.json`, `BUILD-INFO.txt`.
- Empreintes vérifiées avant publication (retéléchargement du run, identique au candidat recetté) et après publication (téléchargement depuis la release et empreintes GitHub) : Setup `31350fe4…9faf0`, ZIP `10b8b98a…de4ab`.
- Aucun workflow déclenché par la publication ; aucun déploiement en production. La prerelease RC12.1 reste en ligne, inchangée.
- Copies locales : `F:\Dev\Noethys-SL-qualif-bdd\publication-rc122-1e17e1f2\`.
