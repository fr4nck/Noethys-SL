-- =====================================================================
-- Audit adhésions / facturation Noethys-SL — 14/12/2026
-- Diagnostic RETROSPECTIF, LECTURE SEULE (SELECT uniquement).
-- Compatible : SQLite >= 3.25, MariaDB >= 10.2, MySQL >= 8.0 (CTE).
--   MySQL 5.7 : remplacer les CTE par des sous-requêtes (non fourni).
-- Dates stockées en texte 'AAAA-MM-JJ' (VARCHAR(10) sous MySQL) :
--   comparaisons lexicographiques, aucune fonction de date utilisée.
-- Paramètres à adapter (littéraux) :
--   :debut = '2026-01-01'   :fin = '2026-12-31'
-- Sortie AGREGEE (aucune donnée nominative). La variante détaillée en fin
-- de fichier ne renvoie que des identifiants techniques.
-- =====================================================================
--
-- Définitions (identiques au moteur Noethys-SL de facturation, élargies) :
--  * participation = consommation etat IN ('reservation','present')
--    sur une activité soumise à cotisation (table cotisations_activites).
--    Les absences (absentj/absenti), attente et refus sont comptées à part.
--  * couverture large = toute cotisation (tout type) valide à la date de la
--    participation pour : l'individu lui-même, OU la famille du payeur
--    (cotisation de type famille), OU la personne morale titulaire
--    (IDcivilite 6..9) de la famille du payeur.
--  * couverture "moteur facturation" = seulement le type individuel par
--    défaut, porté par l'individu ou la personne morale (UTILS_Adhesions).
--  * statut de la participation non couverte :
--      expiree   : une cotisation de l'individu existe avec date_fin < date
--      future    : une cotisation existe mais commence après la date
--      absente   : aucune cotisation de l'individu
-- ---------------------------------------------------------------------

WITH parts AS (
  SELECT c.IDconso, c.IDindividu, c.IDactivite, c.date, c.etat,
         c.IDcompte_payeur, cp.IDfamille AS IDfamille_payeur,
         p.IDfacture, p.montant AS montant_presta
  FROM consommations c
  JOIN cotisations_activites ca ON ca.IDactivite = c.IDactivite
  LEFT JOIN comptes_payeurs cp ON cp.IDcompte_payeur = c.IDcompte_payeur
  LEFT JOIN prestations p ON p.IDprestation = c.IDprestation
  WHERE c.date >= '2026-01-01' AND c.date <= '2026-12-31'
  GROUP BY c.IDconso, c.IDindividu, c.IDactivite, c.date, c.etat,
           c.IDcompte_payeur, cp.IDfamille, p.IDfacture, p.montant
),
classe AS (
  SELECT parts.*,
    CASE WHEN EXISTS (
      SELECT 1 FROM cotisations k
      JOIN types_cotisations t ON t.IDtype_cotisation = k.IDtype_cotisation
      WHERE k.date_debut <= parts.date AND k.date_fin >= parts.date
        AND ( (t.type = 'individu' AND k.IDindividu = parts.IDindividu)
           OR (t.type = 'famille' AND k.IDfamille = parts.IDfamille_payeur)
           OR (t.type = 'individu' AND k.IDindividu IN (
                 SELECT r.IDindividu FROM rattachements r
                 JOIN individus i ON i.IDindividu = r.IDindividu
                 WHERE r.IDfamille = parts.IDfamille_payeur AND r.titulaire = 1
                   AND i.IDcivilite IN (6, 7, 8, 9))) )
    ) THEN 'couverte'
    WHEN EXISTS (SELECT 1 FROM cotisations k WHERE k.IDindividu = parts.IDindividu
                 AND k.date_fin < parts.date) THEN 'expiree'
    WHEN EXISTS (SELECT 1 FROM cotisations k WHERE k.IDindividu = parts.IDindividu
                 AND k.date_debut > parts.date) THEN 'future'
    ELSE 'absente' END AS statut_adhesion,
    CASE WHEN parts.etat IN ('reservation', 'present') THEN 'participation'
         WHEN parts.etat IN ('absentj', 'absenti') THEN 'absence'
         ELSE parts.etat END AS nature,
    CASE WHEN parts.IDfacture IS NOT NULL THEN 'facturee' ELSE 'non_facturee' END AS facturation
  FROM parts
)
-- (1) Agrégat par mois / activité / nature / statut / facturation
SELECT substr(date, 1, 7) AS mois, IDactivite, nature, statut_adhesion, facturation,
       COUNT(*) AS nb_consos, COUNT(DISTINCT IDindividu) AS nb_individus
FROM classe
GROUP BY substr(date, 1, 7), IDactivite, nature, statut_adhesion, facturation
ORDER BY mois, IDactivite, nature, statut_adhesion, facturation;

-- (2) Variante détaillée (identifiants uniquement) — à n'exporter que hors dépôt :
-- remplacer le SELECT final par :
--   SELECT IDindividu, IDfamille_payeur, IDactivite, MIN(date) AS premiere,
--          MAX(date) AS derniere, COUNT(*) AS nb, SUM(facturation='facturee') AS nb_facturees,
--          statut_adhesion
--   FROM classe WHERE nature = 'participation' AND statut_adhesion <> 'couverte'
--   GROUP BY IDindividu, IDfamille_payeur, IDactivite, statut_adhesion;
