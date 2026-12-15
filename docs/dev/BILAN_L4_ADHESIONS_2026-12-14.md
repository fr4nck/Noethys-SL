# Bilan du lot L4 — synthèse Connecthys alignée sur les règles communes (14/12/2026)

**Statut : livré pour revue. Rien n'est commité ni poussé, la production n'est pas touchée et L6 n'est pas engagé.**

Arbre de travail : `F:\Dev\Noethys-SL-L0L1-2026-12-14` (*detached HEAD* sur `wx` @ `4eaaf4c8`, aucune branche créée). `UTILS_Portail_situation.py` n'existe que sur `wx` : L4 est donc propre à wx, et son report vers main ou qt sera à qualifier séparément.

Hors périmètre : l'envoi des confirmations Connecthys aux deux adresses des familles relève du chantier indépendant **CONNECTHYS-MAIL-MULTI-01** ; il n'est pas traité ici.

## 1. Ce qui change dans la synthèse familiale (encadré « Adhésion » existant)

- **Contrôle aux dates des réservations DEMANDÉES**, et non plus à la date du jour.
  - Pour chaque enfant, chaque date et chaque activité de la demande, les **règles communes** (L1/L3/L5) déterminent si une adhésion d'un type exigé par l'activité est valable **à cette date**.
  - Cette adhésion peut être portée par l'enfant, par la famille (type famille) ou par la structure titulaire.
  - Les périodes civiles, saisonnières et glissantes sont prises telles qu'enregistrées.
- **Adhésions acquises dans d'autres activités reconnues** : tout type exigé par l'activité convient, ce qui inclut une licence multisport ou une adhésion familiale si l'activité les exige.
- **Seules les activités qui exigent une adhésion sont contrôlées.** Une activité sans obligation ne produit aucune alerte.
- **Ajouts, modifications et suppressions :**
  - seuls les ajouts (lignes `portail_reservations` d'état 1) exigent une couverture ;
  - une suppression ne génère **jamais** d'anomalie ;
  - une modification (suppression + ajout) n'est contrôlée que sur la nouvelle date.
- **Plusieurs enfants, dates et activités** : une ligne par enfant, dans le libellé existant. Exemples :
  - « Jean : adhésion valable jusqu'au 31/12/2026 pour 1 date(s) demandée(s) — réglée ; adhésion expirée le 31/12/2026 pour 2 date(s) demandée(s) du 06/01/2027 au 13/01/2027 » ;
  - « Tom : aucune adhésion pour 2 date(s) demandée(s) du 06/01/2027 au 20/01/2027 ».
- **Statuts distingués :**

  | Volet | Valeurs |
  |---|---|
  | Couverture | adhésion valable ; absente (« aucune adhésion ») ; expirée le… ; à venir (« commençant le… ») ; à vérifier (motif) |
  | État financier de l'adhésion couvrante | réglée ; facturée, non réglée ; non facturée ; saisie sans facturation ; gratuite ; prestation introuvable |

- **Titre de l'encadré**, en couleur :
  - « Adhésion valable pour les dates demandées » ou « Aucune adhésion requise pour cette demande » : vert ;
  - « Adhésion à vérifier pour des dates demandées » : orange ;
  - « Adhésion manquante pour des dates demandées » : rouge ;
  - « Adhésion : vérification indisponible ».
- **Troisième libellé :** il liste les activités concernées. L'infobulle reprend le détail et le nombre de suppressions.
- **Aucune adhésion n'est créée** depuis Connecthys : le traitement est en lecture seule, ce que vérifie une empreinte des tables.
- **Ergonomie :**
  - mêmes trois libellés, aucune nouvelle commande, aucun menu, aucun paramètre, aucun clic supplémentaire ;
  - solde du jour, taux d'annulation, historique et factures impayées **inchangés** ;
  - une panne de la nouvelle évaluation affiche « vérification indisponible » sans masquer ces indicateurs.

**Compatibilité :** `LireSituation(..., IDaction=None)`. Sans demande, l'ancienne clé `adhesion`, à la date du jour, est conservée telle quelle : 22 tests existants passent, ainsi que l'export HTML `FormaterSituationHtml`, inchangé.

## 2. Fichiers

| Fichier | Modification |
|---|---|
| `noethys/Utils/UTILS_Portail_situation.py` | `AdhesionsDemande(db, IDaction, IDfamille)` (nouveau, lecture seule, règles communes) ; `LireSituation(..., IDaction=None)` ; clé `adhesions_demande` |
| `noethys/Dlg/DLG_Saisie_portail_demande.py` | `MAJ_situation` transmet l'`IDaction` de la demande ; `_AfficherAdhesionsDemande` remplit les 3 libellés existants |
| `tests/test_noethys_sl_adhesions_l4.py` (nouveau) | 13 tests obligatoires, dont les 2 vérifications L5 |
| `tests/test_noethys_sl_adhesions_l5.py` | L'outil d'interface accepte un dictionnaire de paramètres réutilisé (vérification renforcée) |
| `tests/test_noethys_sl_adhesions_couverture_mysql.py` | + synthèse par demande sur MySQL et MariaDB |
| `docs/diagnostics/recette_L4_copie_reelle.py` | Rejeu en lecture seule |

## 3. Les deux vérifications demandées sur L5

1. **Les anciennes cotisations non facturées d'un exercice antérieur exigent une validation explicite.** Démontré :
   - décochée par défaut ;
   - absente du lot sans choix ;
   - intégrée seulement si l'opérateur la coche ;
   - **jamais reprise implicitement** par un nouveau contrôle sur le **même** dictionnaire de paramètres, puisque `cotisations_incluses` est remis à vide à chaque contrôle.

   Test `test_cotisation_anterieure_non_facturee_jamais_reprise_sans_nouveau_choix`. Côté `GetDonnees`, le même point est couvert par les tests L5 `test_cotisation_d_une_saison_passee…` et `test_integration_sur_choix_explicite…`.
2. **Les anomalies historiques restent visibles quand la date de départ est renseignée.** Démontré : avec la date de départ au 01/09/2025, une participation non couverte d'octobre 2025 reste signalée aux lots de novembre 2026, de janvier 2027 et de **septembre 2027** (changement de saison), alors que les adhésions courantes existent. Elle disparaît **uniquement** après la régularisation. Test `test_anomalie_historique_persistante_avec_date_de_depart_jusqu_a_regularisation`.

## 4. Qualification

| Recette | Résultat |
|---|---|
| `test_noethys_sl_adhesions_l4` | **13/13 OK** |
| SQLite `adhesions*` (251), `facturation*` (24), `connecthys_situation` (22) | **OK**. Il reste 2 échecs attendus (L6) |
| Ensemble `test_connecthys*` (282) | OK, sauf l'échec d'environnement **préexistant** `test_connecthys_ui3c1_reconciliation`, identique sur la base 4eaaf4c8 |
| **MySQL 5.7.44** local jetable | **54/54 OK, 0 ignoré**, y compris la synthèse par demande et les reprises Connecthys MySQL existantes |
| **MariaDB 11.8.6** local jetable | **54/54 OK, 0 ignoré** |
| Suite complète SQLite | Voir l'addendum |

## 5. Rejeu sur la copie réelle de Pêle-Mêle (lecture seule, agrégats)

### A. Demandes Connecthys réelles portant sur des dates à partir du 01/11/2026 : 367 demandes

| Ancienne synthèse (date du jour) → nouvelle (dates demandées) | Demandes |
|---|---|
| « en cours » → **conforme** | 153 |
| « en cours » → **manquante** (l'adhésion expire **avant** les dates demandées) | **39** : faux négatifs corrigés |
| alerte → **manquante** | 6 |
| alerte → **aucune adhésion requise** (suppressions seules ou activité sans obligation) | **6** : fausses alertes supprimées |
| « en cours » → aucune adhésion requise (suppressions seules ou activité sans obligation) | 163 |

Par enfant : 153 « valable jusqu'au… », **39 « expirée le… »**, 6 « aucune adhésion ».

### B. Enfants dont l'adhésion se termine le 31/12/2026 et qui ont des réservations en janvier 2027

- 302 enfants ont une adhésion qui se termine le 31/12/2026.
- **98** d'entre eux ont des réservations ALSH ou d'une autre activité soumise en janvier 2027. Leurs réservations réelles de janvier ont été regroupées en 79 demandes virtuelles (une par famille, table temporaire de la connexion, aucune écriture).
- Ancienne synthèse au 14/12/2026 : **98 « Adhésion en cours »**.
- Nouvelle synthèse : **98 « adhésion expirée le 31/12/2026 pour N date(s) demandée(s) du … au … »**, soit 79 demandes « Adhésion manquante pour des dates demandées ».
- Écart avec les 106 cas de l'audit et les 108 renouvellements : ici, seuls les enfants dont **la dernière adhésion** finit le 31/12/2026 **et** qui ont des réservations **en janvier** sont comptés. L'audit couvrait toute la saison et toutes les fins d'adhésion en cours de saison.

## 6. Points d'attention

- **« Aucune adhésion requise pour cette demande »** (169 demandes réelles, surtout des suppressions) : l'encadré ne montre alors plus l'adhésion de l'enfant à la date du jour. C'est voulu (pas d'alerte sur une annulation), mais à confirmer en recette avec le directeur.
- **Absence de date de départ fixe :** la synthèse Connecthys ne dépend pas de cette date (elle contrôle les dates demandées). L'avertissement reste propre à la facturation.
- **L6 (liste native)** reste à faire : 2 tests en échec attendu, plus l'affichage des 6 anomalies d'intégrité, qui ne sont toujours pas réparées.

## Addendum — suite complète SQLite après L4

| Suite | Tests | Échecs | Erreurs | Ignorés | Échecs attendus |
|---|---|---|---|---|---|
| Base `wx` 4eaaf4c8 | 3 320 | 1 | 4 | 131 | 0 |
| Après L5 | 3 407 | 1 | 4 | 140 | 2 |
| **Après L4** | **3 421** | **1** | **4** | 141 | **2** (L6) |

- **Mêmes 5 échecs et erreurs d'environnement**, test par test.
- **Aucune régression.**
- Le *segmentation fault* à la sortie (code 139), après les tests Mailjet, se reproduit à l'identique. C'est l'incident indépendant documenté, non bloquant.

## Reprise

- Patch hors dépôt : `F:\Dev\Noethys-SL-qualif-bdd\L4_worktree.patch`.
- Journaux : `qualif-*-1805*.log`, `suite-complete-sqlite-L4.log`.
- Rejeu : `F:\Dev\Noethys-SL-Audit-PRIVE-2026-12-14\recette_L4_sortie.txt`.

REPRISE=PASS
