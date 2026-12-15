# -*- coding: utf-8 -*-
"""Audit 14/12/2026 - quantification du manque a facturer, LECTURE SEULE.

Une adhesion due au plus par individu (titulaire) et par saison PMSL
(1er septembre -> 31 aout, unites a dates fixes constatees en base).
Categories :
  certain  : participation passee facturee, aucune cotisation de quelque type
             que ce soit pour l'individu ni sa famille sur la saison,
             titulaire non ambigu (pas de personne morale, payeur unique)
  probable : idem mais l'individu a une cotisation expiree (renouvellement
             attendu) ou une cotisation qui ne couvre qu'une partie de la saison
  ambigu   : personne morale dans la famille, plusieurs payeurs, cotisation
             famille ou d'un autre type, reservations futures seulement
Seule la categorie 'certain' est valorisee ; le montant unitaire est celui de
l'unite par defaut (hypothese, affichee).
Usage : py -3.10 -I quantifier_manque.py <copie.sqlite> <dossier_prive>
"""
import collections, os, sqlite3, sys

ICI = os.path.dirname(os.path.abspath(__file__))
AUJOURDHUI = "2026-12-14"


def classe_saison(cn, debut, fin):
    sql = open(os.path.join(ICI, "diagnostic_prestations_sans_adhesion.sql"), encoding="utf-8").read()
    corps = sql[sql.index("WITH parts"):sql.index("-- (1)")]
    corps = corps.replace("'2026-01-01'", "'%s'" % debut).replace("'2026-12-31'", "'%s'" % fin)
    return cn.execute(corps + "SELECT IDindividu, IDfamille_payeur, IDactivite, date, statut_adhesion, "
                      "nature, facturation, IDcompte_payeur FROM classe "
                      "WHERE nature='participation'").fetchall()


def main(base, prive):
    cn = sqlite3.connect("file:%s?mode=ro" % base.replace("\\", "/"), uri=True)
    morales = {r[0] for r in cn.execute(
        "SELECT r.IDfamille FROM rattachements r JOIN individus i ON i.IDindividu=r.IDindividu "
        "WHERE r.titulaire=1 AND i.IDcivilite IN (6,7,8,9)")}
    montant = cn.execute("SELECT montant FROM unites_cotisations WHERE defaut=1 AND IDtype_cotisation="
                         "(SELECT IDtype_cotisation FROM types_cotisations WHERE defaut=1)").fetchone()
    montant = float(montant[0]) if montant else 0.0
    print("Montant unitaire retenu (unite par defaut, hypothese) : %.2f" % montant)
    detail = []
    for saison, (d, f) in (("2025-2026", ("2025-09-01", "2026-08-31")),
                           ("2026-2027", ("2026-09-01", "2027-08-31"))):
        lignes = classe_saison(cn, d, f)
        par_ind = collections.defaultdict(list)
        for l in lignes:
            par_ind[l[0]].append(l)
        cat = collections.Counter(); fact_cat = collections.Counter()
        for ind, ls in par_ind.items():
            non_couv = [l for l in ls if l[4] != "couverte"]
            if not non_couv:
                continue
            passees = [l for l in non_couv if l[3] <= AUJOURDHUI]
            facturees = [l for l in non_couv if l[6] == "facturee"]
            familles = {l[1] for l in ls}
            payeurs = {l[7] for l in ls}
            a_cotis_saison = cn.execute(
                "SELECT COUNT(*) FROM cotisations WHERE IDindividu=? AND date_fin>=? AND date_debut<=?",
                (ind, d, f)).fetchone()[0]
            a_cotis_famille = cn.execute(
                "SELECT COUNT(*) FROM cotisations k JOIN types_cotisations t USING(IDtype_cotisation) "
                "WHERE t.type='famille' AND k.IDfamille IN (%s)" % ",".join(str(x or 0) for x in familles)
            ).fetchone()[0]
            if not passees:
                c = "ambigu(reservations_futures_seulement)"
            elif familles & morales or len(payeurs) > 1 or a_cotis_famille:
                c = "ambigu(titulaire/payeur/famille)"
            elif a_cotis_saison:
                c = "probable(couverture_partielle_saison)"
            elif any(l[4] == "expiree" for l in non_couv):
                c = "probable(adhesion_expiree)"
            else:
                c = "certain"
            cat[c] += 1
            if facturees:
                fact_cat[c] += 1
            detail.append((saison, ind, c, len(non_couv), len(facturees), min(l[3] for l in non_couv),
                           ",".join(sorted({str(l[2]) for l in non_couv}))))
        print("\nSaison %s : individus avec participation(s) non couverte(s) par categorie" % saison)
        for c in sorted(cat):
            print("  %-42s %4d  (dont avec consos deja facturees : %d)" % (c, cat[c], fact_cat[c]))
        print("  Manque a facturer CERTAIN (1 adhesion/individu/saison) : %d x %.2f = %.2f EUR"
              % (cat["certain"], montant, cat["certain"] * montant))
        prob = sum(v for k, v in cat.items() if k.startswith("probable"))
        print("  Montant supplementaire PROBABLE (non certain) : %d x %.2f = %.2f EUR" % (prob, montant, prob * montant))
    os.makedirs(prive, exist_ok=True)
    with open(os.path.join(prive, "quantification_par_individu.tsv"), "w", encoding="utf-8") as fh:
        fh.write("saison\tIDindividu\tcategorie\tnb_participations_non_couvertes\tnb_facturees\tpremiere\tactivites\n")
        for row in detail:
            fh.write("\t".join(str(x) for x in row) + "\n")
    print("\nDetail par identifiant ecrit hors depot :", os.path.join(prive, "quantification_par_individu.tsv"))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
