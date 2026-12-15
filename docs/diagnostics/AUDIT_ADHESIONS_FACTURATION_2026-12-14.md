# Audit — contrôle des adhésions et facturation (Noethys-SL)

- **Date :** 14/12/2026.
- **Périmètre :** branche `wx` @ `4eaaf4c8` (tag `noethys-sl-0.1.0-rc.11.5`). Références de comparaison : `origin/main` @ `8e60674f`, `origin/qt` @ `ea441d12`.
- **Nature :** audit uniquement. Aucune modification de `noethys/` ni de `tests/`, de la base de production ou des factures. Aucun commit, aucun push.
- **Données :** copie isolée, chargée depuis la sauvegarde `Noethys_20261214_1414.nod` (base `pelemele_data`, dump d'un serveur MariaDB 11.8.6) dans un fichier SQLite privé, hors dépôt, ouvert en lecture seule (`mode=ro`). Le présent rapport ne contient que des **agrégats**. Le détail nominatif est conservé hors Git (voir § 11).

Conventions :
- **[DÉMONTRÉ]** : établi par la lecture du code **et** reproduit (scénario synthétique ou rejeu du moteur réel sur la copie) ;
- **[CONSTATÉ]** : mesuré sur la copie réelle ;
- **[HYPOTHÈSE]** : non démontré ;
- **[PROPOSITION]** : recommandation, non validée, qui n'est pas une décision d'architecture.

---

## 1. Synthèse fonctionnelle

1. **Trois logiques indépendantes coexistent et ne donnent pas la même réponse :**
   - la synthèse Connecthys du directeur ;
   - le contrôle de facturation propre à Noethys-SL, utilisé par le comptable ;
   - le contrôle natif Noethys « cotisations manquantes » : menu, fiche famille, impression des consommations, portail.

   Aucune ne vérifie le paiement. **[DÉMONTRÉ]**

2. **Le contrôle de facturation ne signale une adhésion manquante qu'une seule fois, au premier lot contenant la première participation non couverte de l'année civile.**
   - Aux lots suivants, la personne passe en « à vérifier : première participation antérieure ».
   - Aucune adhésion n'est alors proposée.
   - Le comptable ne voit qu'une boîte de dialogue générique : « N situation(s) … Continuer ? ». Elle n'indique **aucun nom**, et « Oui » permet d'émettre.
   - La disparition ne dépend **pas** de l'émission d'une facture. Elle dépend **uniquement du déplacement de la période facturée**. **[DÉMONTRÉ]** (scénarios A.a/A.b/A.c)

3. **Sur les lots réellement émis**, en rejouant le moteur de la version publiée à chaque date :
   - **ALSH octobre** (émis le 05/11) : 44 situations « à vérifier » ;
   - **ALSH novembre** (émis le 01/12) : 24 situations « à vérifier » et **0 proposition**.

   Avant RC11, la présence d'une seule situation « à vérifier » supprimait toutes les propositions du lot. Les lots de septembre et d'octobre 2026 (lots 152 à 154) ont probablement été émis avec une version qui ne contenait aucun contrôle. **[CONSTATÉ + HYPOTHÈSE de version, voir § 6.1]**

4. **Ampleur sur la saison 2026-2027** (au 14/12/2026), à raison d'une adhésion par personne et par saison :
   - **12 personnes en manque certain**, toutes déjà facturées pour leurs consommations : 90,00 € ;
   - **10 cas probables** (adhésion expirée non renouvelée) : 75,00 € ;
   - saison 2025-2026 : 16 cas certains (120,00 €) et 25 probables.

   **[CONSTATÉ]** L'enjeu financier est faible, l'enjeu administratif (assurance, statut d'adhérent) est réel.

5. **Risque imminent, au 01/01/2027.**
   - **106 enfants** de l'ALSH ont une adhésion « 2026 » (calendaire) qui expire le 31/12/2026, et des réservations à partir de janvier.
   - Connecthys les affiche aujourd'hui « en cours », car il raisonne à la date du jour et non à la date réservée.
   - Le lot de janvier fera apparaître ces cas sous forme de **propositions d'adhésions glissantes de 12 mois**, alors que la pratique de l'association combine trois modèles : année civile pour l'ALSH, saison pour l'EMS et le sport, durée glissante. **[CONSTATÉ]**

---

## 2. Cartographie des mécanismes

### 2.1 Modèle de données (inchangé par Noethys-SL)

```
familles ─< rattachements >─ individus ─< inscriptions >─ activites ─< cotisations_activites >─ types_cotisations ─< unites_cotisations
comptes_payeurs(IDfamille) ─< consommations(IDindividu, IDactivite, date, etat, IDprestation)
                           ─< prestations(categorie, date, montant, IDfacture, IDactivite, IDindividu)
cotisations(IDindividu XOR IDfamille, IDtype, IDunite, date_debut, date_fin, IDprestation, observations, activites)
     └── IDprestation → prestations(categorie='cotisation', IDactivite NULL)
factures ─< prestations.IDfacture ;  reglements ─< ventilation(IDprestation, montant)
```

- **Facturée** : `prestations.IDfacture IS NOT NULL`.
- **Réglée** : `SUM(ventilation.montant) >= prestations.montant`. Aucun indicateur n'est stocké.
- **Lien prestation → cotisation** : il n'en existe pas dans ce sens. Le lien n'existe que de la cotisation vers la prestation.
- **Lien tarif ↔ adhésion** : seule existe une condition tarifaire positive, `tarifs.cotisations`, testée dans `CTRL_Grille.VerificationCotisations` (`Ctrl/CTRL_Grille.py:4806-4823`). La notion d'« adhésion comprise dans le tarif » **n'existe pas** dans le code. Dans la copie réelle, aucun tarif n'utilise cette condition (0 sur 260). Deux cotisations « offertes » sont à 0 €.

### 2.2 Les trois moteurs

| | Natif « cotisations manquantes » | Synthèse Connecthys (SL) | Contrôle de facturation (SL) |
|---|---|---|---|
| Code | `Utils/UTILS_Cotisations_manquantes.py:24-208` ; copie dans `Ctrl/CTRL_Informations.py:875-1000` | `Utils/UTILS_Portail_situation.py:67-133`, appelé par `Dlg/DLG_Saisie_portail_demande.py:1314` | `Utils/UTILS_Adhesions_echeances.py:93-172`, branché dans `Dlg/DLG_Factures_generation.py:132-382` |
| Qui est contrôlé | Les inscrits (`statut='ok'`) des activités présentes dans `cotisations_activites` | La famille et l'individu de la demande, plus la personne morale titulaire | Les participants réels : consommations `reservation`/`present`, ou prestation `consommation` sans consommation, sur les activités liées **et cochées** |
| Activités | Uniquement celles soumises à cotisation | **Aucun filtre** : alerte même pour une activité sans obligation | Intersection de `cotisations_activites` et des activités cochées |
| Types d'adhésion reconnus | Tous les types liés à l'activité, y compris famille | Tous ; « reconnue » si carte, défaut ou nom contenant « adh » | **Uniquement** le type `individu` marqué `defaut=1` (`UTILS_Adhesions.py:318-377`) |
| Date de référence | Date du jour | **Date du jour**, jamais la date réservée | Date de **chaque** participation, dans la fenêtre `[max(début, 1er janvier), min(fin, aujourd'hui)]` |
| Paiement | Ignoré | Ignoré (solde et impayés affichés à part) | Ignoré |
| Particularités | Une adhésion valide d'un membre valide toute l'activité pour la famille (l.128-136) ; « attention » (15 jours ou moins) compté comme manquant ; activité sans `date_fin` exclue | Personne morale : `IDcivilite IN (6,7,8,9)` | Antérieur à la fenêtre → `a_verifier` puis `break` ; aucun nom affiché |

### 2.3 Facturation : parcours et points de contrôle

- **Collectif** (`Noethys.py:3035`) et **individuel** (`Dlg/DLG_Famille_factures.py:186-188`) passent par le **même** assistant, `DLG_Factures_generation`. Le parcours individuel force seulement `IDcompte_payeur`.
- La seule écriture est `UTILS_Factures_lot.EnregistrerLot`, appelée par `DLG_Factures_generation_selection.py:~292`.
- Contrôles :
  1. `PreparerCotisationsPourApercu` (l.132-306), au passage de la page 1 à la page 2 ;
  2. `VerifierCotisationsAvantEmission` (l.308-382), juste avant l'émission. Il ne vérifie que la **stabilité** du résultat depuis l'aperçu, et non l'absence d'anomalie.
- Sélection des prestations facturées : `UTILS_Facturation.GetDonnees`, avec `IDfacture IS NULL`, les dates, les catégories cochées et le filtre annuel BUG-009 (`_ConditionCotisationsAnnee`, l.68-78, appliqué l.230-233, 344 et 372).
- **Rappels** (`DLG_Rappels_generation*`, `UTILS_Rappels`) : aucun contrôle d'adhésion.
- **Grille** : la création automatique est coupée (`UTILS_Adhesions.AUTO_CREATION_SUSPENDUE = True`, l.73 ; `CTRL_Grille.py:5717`).
- **Noethys d'origine** (`2aefc4e1`, 2016) : aucun contrôle d'adhésion en facturation, seulement la case « Cotisations » qui inclut les prestations de cotisation. Le contrôle est un **ajout Noethys-SL**. Ce n'est pas une régression de fonctionnalité, mais il donne une **fausse assurance**.

---

## 3. Causes racines confirmées

### CR-1 — La fenêtre glissante fait disparaître l'anomalie **[DÉMONTRÉ]**

`UTILS_Adhesions_echeances._proposer` :
- l.104-105 : `debut_controle = max(debut, 1er janvier)` ;
- l.142-146 : si la première participation non couverte est antérieure à `debut_controle`, le moteur produit `a_verifier: premiere_participation_anterieure` puis `break`.

Conséquence : **aucune proposition, même pour les participations du mois facturé.**

| Scénario (enfant sans adhésion, ALSH dès octobre) | Résultat du contrôle |
|---|---|
| Lot octobre (avant facture) | PROPOSITION |
| A.a — même lot octobre relancé **après** émission de la facture | **PROPOSITION** : la facture n'efface rien |
| A.b — lot novembre, octobre **jamais facturé** | **À VÉRIFIER** (antérieure) |
| A.b′ — lot oct.+nov. (période élargie) | PROPOSITION |
| A.c — lot novembre, octobre facturé | À VÉRIFIER (antérieure) |

**C'est le déplacement de la période, et non l'émission, qui fait disparaître l'anomalie.**

### CR-2 — Le signalement résiduel est anonyme et franchissable sans trace **[DÉMONTRÉ]**

`DLG_Factures_generation.py:186-197` affiche « %d situation(s) de cotisation nécessitent un examen manuel … Continuer la préparation ? ». La boîte ne contient aucun nom et aucune liste, et ne laisse aucune trace. « Oui » permet de poursuivre.

Parcours complet B.nov (synthétique) :
- l'étape 1 n'affiche que la boîte « Cotisations à vérifier » ;
- l'étape 2 renvoie `True` ;
- l'étape 3 émet la facture : 2 consommations, **0 cotisation**.

Le motif `premiere_participation_anterieure` est d'ailleurs **permanent** jusqu'à la fin de l'année civile.

### CR-3 — Versions publiées antérieures : propositions supprimées et bruit massif **[DÉMONTRÉ dans le code, CONSTATÉ par rejeu]**

- **RC8.1 à RC10.55** : dès qu'**une** situation « à vérifier » existe, la fonction s'arrête (« AUCUNE cotisation automatique ne sera créée dans cette opération. Continuer… ? »). Les propositions des autres enfants **ne sont jamais présentées**.
- **RC8.1 à RC11** : la recherche des participations antérieures remonte au **1er janvier 1900**. Toute participation passée non couverte, même de plusieurs années, produit une alerte.

Rejeu sur la copie (état actuel) :

| Lot | ALSH sept. | EMS | Sport santé | ALSH oct. | ALSH nov. |
|---|---|---|---|---|---|
| Moteur RC10.55 / RC11 | 7 prop. / 21 à vérif. | 1 / 8 | 7 / 7 | 2 / **44** | **0 / 24** |
| Moteur actuel (RC11.5, BUG-009) | 7 / 3 | 1 / 5 | 7 / 0 | 2 / 16 | 0 / 9 |

L'opérateur a donc été exposé à des avertissements nombreux et non nominatifs, ce qui favorise l'habitude de cliquer « Oui » (fatigue d'alerte). **Aucune adhésion `[adhesion-auto]` n'existe dans la base** : aucune proposition n'a jamais été acceptée. **[CONSTATÉ]**

### CR-4 — Contournements sans paramètre ni droit dédiés **[DÉMONTRÉ]**

1. Décocher « Cotisations » dans les types de prestations désactive les deux contrôles (l.141 et 315). Scénario B.oct.sans_type_cotisation : facture émise, aucune boîte affichée.
2. Décocher les titulaires proposés n'exige aucun motif et ne laisse aucune trace (scénario B.oct.decoche).
3. « Oui » sur une panne du contrôle (l.167-184 et 337-351).
4. Activité non cochée, ou absente de `cotisations_activites` : silence (C5).
5. Période future : `limite = min(aujourd'hui, fin)`.

### CR-5 — Faux positifs de la facturation et risque de double adhésion **[DÉMONTRÉ]**

Seul le type individuel par défaut est reconnu. Une adhésion **de type famille** ou **d'un autre type**, par exemple une licence multisport « adhésion incluse », donne une PROPOSITION en facturation, alors que Connecthys l'affiche « en_cours » (C2.autre_type, C2.famille). Si l'opérateur l'accepte, c'est une **double facturation**.

Ce risque est **latent chez Pêle-Mêle**, qui n'a qu'un seul type, individuel. **[CONSTATÉ]**

### CR-6 — Le modèle de l'adhésion automatique ne correspond pas à la pratique **[CONSTATÉ]**

L'adhésion proposée est une unité glissante de 12 mois (unité 11 `j0-m0-a1`), qui démarre à la première participation. Or, sur les cotisations valides en 2026 :
- 318 sont saisies sur l'unité 11 avec des dates **calendaires 01/01 → 31/12/2026** (ALSH) ;
- 388 sont sur des unités **saison 01/09 → 31/08** (unités 12 et 13 ; l'unité 13 est l'unité par défaut).

**[HYPOTHÈSE]** Ce décalage peut expliquer que les propositions n'aient jamais été retenues.

### CR-7 — Connecthys et natif : divergences et faux résultats **[DÉMONTRÉ]**

- **Connecthys raisonne à la date du jour** (`LireSituation` est appelé sans date, `DLG_Saisie_portail_demande.py:1314`) :
  - une demande pour janvier 2027 affiche « en cours » alors que l'adhésion expire le 31/12 (faux négatif ; 106 enfants concernés) ;
  - une adhésion saisie après coup efface la trace des mois non couverts (C6 : Connecthys « en_cours », facturation « à vérifier ») ;
  - il alerte aussi pour une activité **non soumise** à adhésion (C5, faux positif).
- **Natif** :
  - fondé sur les inscriptions ;
  - une seule adhésion valide dans la famille suffit pour l'activité (frères et sœurs) ;
  - « attention » (15 jours ou moins) est compté comme manquant ;
  - les activités sans `date_fin` sont exclues ;
  - il ne voit pas l'adhésion portée par une personne morale.

### CR-8 — Passage du 31/12 au 01/01 **[DÉMONTRÉ]**

Cycles C7 (enfant jamais couvert) :

| Lot | Lancé le | Résultat |
|---|---|---|
| Octobre | 05/11 | PROPOSITION |
| Novembre | 01/12 | À VÉRIFIER |
| Décembre | 31/12 | À VÉRIFIER |
| Décembre | 05/01/2027 | À VÉRIFIER (l'année reste 2026, conformément à BUG-009) |
| Janvier 2027 | 03/02 | **PROPOSITION datée du 06/01/2027** |

- Le trou d'octobre à décembre 2026 n'est **plus jamais** contrôlé.
- H2 : une cotisation saisie en décembre 2026 (prestation datée 2026) mais non facturée avant le 01/01 est **exclue** du lot de janvier, même avec `date_anterieure`, et **exclue des reports**. Elle reste due en base, sans alerte.
- Ces deux points découlent de la décision métier BUG-009 du 01/12/2026 (`docs/diagnostics/ADHESIONS_ANNEE_BUG009.md`), qui prévoit une facturation « ancienne explicite sur sa période ». Le contrôle n'avertit pas de ce reliquat.

---

## 4. Hypothèses restant à vérifier

- **H1 — Version installée à chaque date de lot.** Aucune version Noethys-SL n'est enregistrée en base : `parametres.fichier.version = 1.3.4.4` est la version interne, inchangée. La reconstitution s'appuie sur les dates de tags et de publication (§ 6.1) et suppose une installation au plus tôt à la publication. **À confirmer sur le poste du comptable** : « À propos », ou `BUILD-INFO.txt` de l'installation.
- **H2 — Réponses données aux boîtes** (« Oui », décochage). Rien n'est journalisé, donc ce n'est pas démontrable sur les données. Seul l'effet est constaté : 0 adhésion automatique.
- **H3 — Volonté métier : TRANCHÉE le 14/12/2026** (voir § 12). Les nouvelles adhésions sont établies sur la saison du 1er septembre au 31 août, avec des dates paramétrables. Les dates existantes sont conservées et une adhésion valide couvre toutes les activités. Les données montrent des cotisations saisies à 7,50 € sur l'EMS (saison), donc **non comprises** dans le tarif.
- **H4 — Encodage / MySQL 5.7.** La production est sur MariaDB 11.8, avec des dates en `VARCHAR(10)` comparées comme des chaînes, identiques en SQLite. Les requêtes du moteur n'utilisent aucune fonction de date. Aucun écart moteur n'est identifié ; non testé sur un serveur réel (aucun serveur local).
- **H5 — Reconstitution de l'état à la date des lots.** Elle repose sur `date_saisie` des cotisations et des consommations. Les suppressions ultérieures ne sont pas visibles. Les résultats « reconstitués » et « actuels » sont identiques à ±1.

---

## 5. Scénarios de reproduction et résultats

Le harnais est `docs/diagnostics/audit_adhesions_2026-12-14/scenarios_audit.py`. Il utilise une base fictive SQLite (`tests/_fixtures_noethys_db`, garde réseau) et le **code réel**. Sortie complète : `resultats_scenarios.txt`.

| # | Situation | Facturation (SL) | Connecthys | Natif |
|---|---|---|---|---|
| C1 | ALSH depuis octobre sans adhésion, lot octobre | PROPOSITION | absente | manquante |
| C1 | Même enfant, lot novembre (octobre facturé) | **À VÉRIFIER, anonyme** | absente | manquante |
| C2 | Adhésion d'un autre type (multisport) | **PROPOSITION (double)** | en_cours | OK |
| C2 | Adhésion de type famille | **PROPOSITION (double)** | en_cours | manquante* |
| C3 | Adhésion de saison expirée le 31/08, lot septembre | PROPOSITION | expirée | manquante |
| C3 | Idem, lot octobre | **À VÉRIFIER** | expirée | manquante |
| C4 | Adhésion facturée, non réglée | silence | en_cours | OK (reste dû 7,50 € visible seulement dans le solde) |
| C5 | Activité non soumise à adhésion | silence | **absente (faux +)** | silence |
| C5 | Lot ne cochant qu'une activité non liée alors qu'une liée est fréquentée | **silence** | — | — |
| C6 | Adhésion saisie le 20/11 après factures d'octobre | À VÉRIFIER (nov.) / chevauchement (oct.+nov.) | **en_cours** | OK |
| C7 | 3 cycles sans adhésion, puis janvier 2027 | P → V → V → V → P (2027) | absente | manquante |
| F | `present` / `reservation` | PROPOSITION | | |
| F | `absentj` / `absenti` facturées, `attente`, `refus` | silence | | |
| F | Réservation future | silence | | |
| F | Prestation de consommation sans conso (forfait) | PROPOSITION | | |
| B | Parcours complet, propositions toutes décochées | Factures émises, 0 adhésion, aucune trace | | |
| B | Case « Cotisations » décochée | Aucune boîte, factures émises | | |
| B | Proposition acceptée | Adhésion `[adhesion-auto]` unité 11, du 07/10/2026 au 07/10/2027, facturée dans le lot | | |
| H | Saisie manuelle a posteriori (prestation datée du jour), lot suivant | Cotisation facturée dans le lot suivant, **factures antérieures inchangées** | | |
| H2 | Cotisation 2026 non facturée, lot janvier 2027 | **Exclue**, reste non facturée | | |

\* Le natif ne reconnaît que les types liés à l'activité dans `cotisations_activites`.

Tests existants (référence, non modifiés) :
- `test_noethys_sl_adhesions*` : 152 tests, OK (9 ignorés : MySQL) ;
- `test_noethys_sl_facturation*` : 23, OK ;
- `test_connecthys_situation` : 22, OK ;
- `test_noethys_sl_audit_cotisations*` : 31, OK.

**Aucun de ces tests ne couvre la persistance de l'alerte d'un cycle à l'autre, ni la cohérence entre les moteurs.**

---

## 6. Données réelles (copie isolée, agrégats)

### 6.1 Lots émis depuis septembre 2026, et version probable

| Lot (`IDlot`) | Émis le | Période | Activités | Types | Version publiée à cette date | Contrôle |
|---|---|---|---|---|---|---|
| 152 ALSH septembre | 01/10 | 01/09 → 30/09 | 1 ; 68 | conso ; **cotisation** ; … | ≤ RC7 | **aucun** (introduit en RC8.1, 19/10) |
| 153 EMS / 154 Sport santé | 15/10 | 01/09/2026 → 31/08/2027 | 58 / 69-71 | idem | ≤ RC8 | **aucun** |
| 156 ALSH octobre | 05/11 | 01/10 → 31/10 | 1 ; 68 | idem | RC10.5x | 44 « à vérifier », propositions masquées |
| 157 ALSH novembre | 01/12 | 01/11 → 30/11 | 1 ; 68 | idem | RC11 (ou RC11.x) | 24 « à vérifier », 0 proposition |

- La case « Cotisations » était **cochée** dans tous les lots : le contournement n° 1 n'a pas été utilisé.
- La version installée reste une **hypothèse** (H1).

### 6.2 Paramétrage réel

- Un seul type, « Adhésion annuelle », individuel, par défaut.
- Treize unités. L'unité par défaut est « 2026-2027 » (dates fixes, 7,50 €) ; la seule unité à durée est la 11.
- Toutes les activités actives sont liées dans `cotisations_activites`.
- Aucune famille avec personne morale ne figure parmi les anomalies.
- Le moteur de facturation résout l'unité 11 : la configuration est valide, il n'y a pas de chemin de panne.

### 6.3 Anomalies

- **Saison 2026-2027**, sur les participations `reservation`/`present` non couvertes au 14/12 :

  | Catégorie | Personnes |
  |---|---|
  | Certain | 12 (11 ALSH, 1 EMS) |
  | Probable (adhésion expirée) | 10 (dont 7 en sport santé, adhésion de saison 2025-2026 expirée le 31/08) |
  | Ambigu (réservations futures seulement) | 110, dont **106** avec une adhésion calendaire 2026 qui expire le 31/12/2026 |

  Les 22 personnes certaines ou probables ont **toutes** des consommations déjà facturées. L'analyse détaillée relève 24 personnes non couvertes depuis le 01/09, dont 22 ont une participation passée.
- **Saison 2025-2026** : 16 certains, 5 expirés et 20 couvertures partielles, tous facturés.
- **Paiement** des 547 adhésions valides depuis le 01/09/2026 : 3 non facturées, 9 non soldées. Ce sont des défauts de paiement, **distincts** des absences d'adhésion.
- **Manque à facturer certain** : 90,00 € (2026-2027) et 120,00 € (2025-2026), sur la base de l'unité par défaut à 7,50 €. Ce montant est une hypothèse de tarif. Les cas probables (75,00 € et 187,50 €) ne sont **pas** comptés comme des dettes certaines.

### 6.4 Comment reproduire

Les scripts sont dans `docs/diagnostics/audit_adhesions_2026-12-14/`, à lancer avec `py -3.10`, l'interpréteur qui dispose de wx et de dateutil :
- `charger_dump_sqlite.py <archive.nod> pelemele_data.sql <sortie.sqlite>` : charge la copie, hors dépôt ;
- `analyse_copie_reelle.py <copie> <dossier_privé>` : agrégats ;
- `simuler_lots_reels.py <copie>` : rejoue le moteur RC11.5 et les moteurs des tags RC10.55 et RC11 ;
- `quantifier_manque.py <copie> <dossier_privé>` : catégories et montants ;
- `diagnostic_prestations_sans_adhesion.sql` : requête autonome en lecture seule, compatible SQLite ≥ 3.25, MariaDB ≥ 10.2 et MySQL ≥ 8 (CTE ; MySQL 5.7 à adapter).

La copie a été indexée localement, sur le fichier privé uniquement, pour les performances.

---

## 7. Risques

- **Administratifs.**
  - Des enfants fréquentent sans statut d'adhérent, ce qui pose une question d'assurance et de conformité statutaire de l'accueil associatif.
  - Les listes divergent selon l'écran consulté.
  - Il n'existe aucune trace des décisions de dispense.
- **Financiers.** Le manque à facturer est faible et certain (voir § 6.3). Deux risques s'y ajoutent :
  - des propositions massives au premier lot de 2027, avec un modèle glissant qui ne correspond pas à la pratique ;
  - une double adhésion si un second type ou une adhésion familiale sont introduits plus tard.
- **Fonctionnels.**
  - Fatigue d'alerte : des boîtes anonymes et répétées habituent l'utilisateur à cliquer « Oui ».
  - Le contrôle disparaît après le premier mois.
  - Connecthys est aveugle aux réservations futures.
  - Le natif ne reconnaît pas les adhésions portées par une personne morale.
  - La facturation ne reconnaît pas les adhésions de type famille ni celles d'un autre type.

---

## 8. Recommandations [PROPOSITIONS, à valider avant toute correction]

### P0 — Faire en sorte que l'anomalie ne disparaisse plus

1. **Une seule règle de couverture**, `EtatAdhesion(individu, date, activite)`. Elle reconnaît tout type d'adhésion paramétré comme valant adhésion, ainsi que les adhésions de famille et de personne morale. Elle distingue `absente`, `expiree`, `a_venir` et `couverte`, et n'est pas chargée du paiement. Elle serait utilisée par la facturation, Connecthys et le natif (fiche famille, liste).
2. **Le contrôle de facturation examine les participations du lot elles-mêmes**, y compris celles déjà facturées des mois précédents de la saison. Une participation antérieure non couverte reste une **anomalie listée**, pas un `break` silencieux.
3. **La boîte « à vérifier » existante affiche la liste nominative** (enfant, première date non couverte, motif) au lieu d'un simple compteur. Elle n'ajoute ni fenêtre ni menu.

### P1 — Rendre les décisions visibles et traçables

4. Journaliser dans l'`historique` existant la décision « émis malgré N anomalies » ou « dispensé », avec utilisateur et date. C'est une trace, pas un verrou, conformément au principe « l'opérateur décide ».
5. Faire raisonner Connecthys à la **date de la réservation demandée** (au minimum, à la dernière date demandée) et le limiter aux activités soumises.
6. Aligner le modèle d'adhésion automatique sur la décision du 14/12/2026 : une adhésion de saison, dont les dates sont paramétrées (voir § 12), à la place de l'unité glissante de 12 mois.

### P2 — Rattrapage

7. **Régularisation sans toucher aux factures émises**, démontrée en H : une cotisation saisie avec une prestation datée dans la période courante est reprise par le lot suivant. Le risque se situe à la fin de l'année (H2). Prévoir que le contrôle signale les cotisations de l'année précédente restées non facturées, sans lever automatiquement la règle BUG-009, qui relève d'une décision métier.
8. **Aucune régularisation automatique.** Fournir aux opérateurs, hors dépôt, la liste nominative de travail (§ 11).

---

## 9. Plan de tests de non-régression (à écrire avec la correction)

1. Persistance de l'alerte : sans adhésion, l'enfant est signalé de façon nominative aux lots d'octobre, de novembre et de décembre (vérifie CR-1 et CR-2).
2. Indépendance vis-à-vis de l'émission : un lot relancé après facture produit le même signalement (cas A.a).
3. Une adhésion de type famille, d'un autre type reconnu ou d'une personne morale donne « couverte » dans les **trois** écrans (vérifie CR-5).
4. Une activité non soumise ne déclenche aucune alerte, y compris dans Connecthys (vérifie CR-7).
5. Une réservation en janvier avec une adhésion qui expire le 31/12 est signalée dans Connecthys lors du traitement en décembre.
6. Les états `absentj`/`absenti`/`attente`/`refus`, ainsi que les réservations futures, se comportent selon une règle explicite et documentée.
7. Passage du 31/12 au 01/01 : lot de décembre lancé en janvier ; reliquat de cotisation 2026 non facturée signalé.
8. Le principe du 16/11/2026 est respecté : l'opérateur peut toujours émettre. La décision est tracée, rien n'est bloqué.
9. Les tests actuels (228) restent verts ; même jeu de tests sous MySQL 5.7 et MariaDB.
10. Factures existantes inchangées : comparer un instantané avant/après (cas H).

---

## 10. Amélioration ergonomique minimale [PROPOSITION]

- **Facturation**, dans la boîte existante « Cotisations à vérifier » : remplacer « N situation(s) » par la liste des enfants concernés, avec la date de première participation non couverte. Garder les choix Oui/Non.
- **Facturation**, dans la liste existante de sélection des factures (`OL_Factures_generation_selection`) : un repère « adhésion à vérifier » sur la ligne de la famille, visible avant émission.
- **Connecthys**, dans l'encadré « Adhésion » existant : préciser « expire avant la date demandée » et la date de fin.
- **Aucun** nouveau menu, aucun nouveau tableau de bord, aucun nouveau paramètre utilisateur.

---

## 11. Données personnelles et emplacements

- **Copie et résultats nominatifs**, hors Git, dans `F:\Dev\Noethys-SL-Audit-PRIVE-2026-12-14\` :
  - `pelemele_audit.sqlite` : copie indexée ;
  - `detail_individus_non_couverts.tsv` ;
  - `quantification_par_individu.tsv` ;
  - `sortie_analyse.txt`.
- **Sauvegarde source** `F:\Dev\Noethys-SL-BDD4Dev\Noethys_20261214_1414.nod` : lue en flux, jamais modifiée.
- **Fichiers de diagnostic** dans `docs/diagnostics/` : non commités (consigne : aucun commit ni push).

## 12. Décision métier du 14/12/2026 et conséquences pour l'audit

### 12.1 Décision (texte de la direction, résumé fidèle)

1. Toute adhésion existante conserve ses dates de validité initiales. Aucune modification rétroactive des adhésions ni des factures.
2. Les nouvelles adhésions sont établies sur la saison associative, du 1er septembre au 31 août.
3. Une adhésion valide couvre l'ensemble des activités de l'association.
4. Aucune nouvelle adhésion n'est générée tant que l'individu en possède une valable.
5. La coexistence de plusieurs périodes de validité est normale pendant la transition.
6. Les adhésions manquantes restent signalées jusqu'à leur régularisation, indépendamment des changements de mois, d'année ou de saison.
7. Les dates de début et de fin de saison sont paramétrables et non inscrites en dur.
8. L'harmonisation se fait par extinction naturelle des anciennes périodes.

### 12.2 Écarts entre le code actuel (wx 4eaaf4c8) et la décision [DÉMONTRÉ par les § 3 et 5]

| Point de la décision | Comportement actuel | Écart |
|---|---|---|
| 2. Saison 01/09 → 31/08 | Adhésion proposée = unité glissante de 12 mois depuis la première participation (`ResoudreConfiguration` **refuse** une unité à dates fixes, `UTILS_Adhesions.py:364-365`) | **Majeur** |
| 3. Toute activité couverte | Couverture indépendante de l'activité (conforme). En revanche, seul le type individuel par défaut est reconnu en facturation, et Connecthys alerte pour des activités non soumises | Partiel (CR-5, CR-7) |
| 4. Pas de nouvelle adhésion si une est valable | Vérifié **à la date de chaque participation** (conforme). Mais une adhésion d'un autre type ou de type famille n'est pas vue (CR-5) | Partiel |
| 5. Chevauchements normaux | Tout chevauchement donne `a_verifier: chevauchement` sans proposition (`echeances.py:148-154`) | **Majeur** pendant la transition (voir 12.3) |
| 6. Signalement persistant | Disparaît au mois suivant (CR-1) et au changement d'année (CR-8) ; libellé anonyme (CR-2) | **Majeur** |
| 7. Dates paramétrables | Fenêtre de contrôle et filtre de facturation bornés à l'**année civile** dans le code (`echeances.py:104`, `UTILS_Facturation._ConditionCotisationsAnnee`, BUG-009) | **Majeur**. La borne annuelle BUG-009 est à réexaminer au regard de cette décision, puisqu'elle est postérieure et plus précise |
| 1. et 8. Pas de rétroactivité | Aucune écriture rétroactive dans le code actuel (conforme) | — |

Le point 6 rend caduc, pour le **contrôle** (pas pour la facturation des prestations anciennes), le principe BUG-009 selon lequel « les passages plus anciens ne bloquent plus ». Un signalement persistant n'est pas un blocage : il reste compatible avec le principe « l'opérateur décide ».

### 12.3 Transition mesurée sur la copie réelle [CONSTATÉ]

Le périmètre est de 414 personnes ayant au moins une participation (réservation ou présence) sur une activité soumise, pendant la saison 2026-2027 :

| Situation | Personnes | Conséquence avec la nouvelle règle |
|---|---|---|
| Couvertes toute la saison (adhésion 2026-2027) | 196 | Rien |
| Couvertes sur toutes leurs dates réservées, sans couvrir toute la saison | 86 | Rien tant qu'aucune réservation ne dépasse la fin de validité |
| Adhésion qui **expire en cours de saison**, avec réservations après l'expiration (surtout l'adhésion calendaire 2026 qui expire le 31/12) | **108** | Une adhésion de saison 2026-2027 devient due à la première date non couverte. Elle **chevauchera** l'ancienne (01/09 → 31/12), ce que le point 5 autorise. Le code actuel les classerait en « chevauchement / à vérifier » |
| Aucune adhésion sur la saison | 24 | Dues. 22 ont des participations passées, toutes déjà facturées ; ce sont les 12 « certains » et 10 « probables » du § 6.3 |

### 12.4 Points d'application restant à préciser (sans remettre en cause la décision)

- **Q1 — Montant d'une adhésion de saison qui chevauche une adhésion encore valable quelques mois** (les 108 cas ci-dessus) : plein tarif ou prorata ? Au tarif actuel de 7,50 €, cela représente 810 € au premier lot de 2027 si toutes sont émises au plein tarif. La décision ne fixe pas le montant ; par défaut, l'audit retient le plein tarif de l'unité de saison.
- **Q2 — Paramétrage des dates de saison.** Deux options réutilisent l'existant, sans nouveau menu :
  - **(a)** l'unité de cotisation par défaut à dates fixes (aujourd'hui l'unité 13 « 2026-2027 », `defaut=1`), à recréer chaque année ;
  - **(b)** un couple jour/mois de début de saison, enregistré dans la table `parametres` et saisi dans la fenêtre existante du type de cotisation, avec une unité de saison calculée.

  (a) ne demande aucun nouveau paramètre mais impose une action annuelle. (b) est pérenne. **[PROPOSITION : (b)]**, à arbitrer.
- **Q3 — Adhésion manquante d'une saison terminée** (par exemple 2025-2026) : point 6 => elle reste signalée. Faut-il la régulariser avec une adhésion de cette saison passée, dont la prestation est datée du jour ? Le cas H a montré qu'une prestation datée du jour est bien reprise sans toucher aux factures émises.
- **Q4 — Reconnaissance des « adhésions »** : quels types de cotisation valent adhésion (indicateur `carte` ou `defaut`, ou liste explicite) ? Chez Pêle-Mêle, un seul type existe aujourd'hui.

### 12.5 Ajouts au plan de non-régression (§ 9)

11. Une nouvelle adhésion est créée sur la saison paramétrée (01/09 → 31/08) ; un changement du paramètre est pris en compte sans modifier le code.
12. Adhésion calendaire valide jusqu'au 31/12 et réservation en janvier : une adhésion de saison est proposée, le chevauchement est accepté et aucune alerte « chevauchement » bloquante n'apparaît. Avant le 31/12, rien n'est proposé.
13. Une adhésion valable, quel que soit le type reconnu, empêche toute nouvelle proposition, pour toutes les activités.
14. Une adhésion manquante d'octobre 2026 reste signalée en novembre, en janvier 2027 et en septembre 2027, jusqu'à la saisie de la régularisation.
15. Les adhésions et les factures existantes sont strictement inchangées : instantané avant/après.

## 13. Reprise (AGT-015)

- Les entrées, scripts et résultats sont sur disque persistant (`F:`), pas dans `%TEMP%`.
- Relecture vérifiée après écriture : rapport, scripts, SQL et sorties sont présents et relisibles.
- Le dépôt Git n'a pas changé en dehors de `docs/diagnostics/` (fichiers non suivis).
- **Prochaine étape :** validation humaine de ce rapport, puis décision métier (H3, modèle d'adhésion), puis conception de la correction sur `main`, à porter sur `wx` et `qt` selon l'invariant de non-régression.

`REPRISE=PASS`
