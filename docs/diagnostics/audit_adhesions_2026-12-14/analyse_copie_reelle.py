# -*- coding: utf-8 -*-
"""Audit 14/12/2026 - analyse LECTURE SEULE (mode=ro) d'une copie isolee.

Usage : python -I analyse_copie_reelle.py <copie.sqlite> <dossier_prive_hors_git>
Affiche uniquement des AGREGATS. Ecrit le detail nominatif dans le dossier prive.
"""
import collections, os, sqlite3, sys

ICI = os.path.dirname(os.path.abspath(__file__))


def main(base, prive):
    cn = sqlite3.connect("file:%s?mode=ro" % base.replace("\\", "/"), uri=True)
    sql = open(os.path.join(ICI, "diagnostic_prestations_sans_adhesion.sql"), encoding="utf-8").read()
    corps = sql[sql.index("WITH parts"):sql.index("-- (1)")]
    lignes = cn.execute(corps + "SELECT IDconso, IDindividu, IDactivite, date, etat, IDcompte_payeur, "
                        "IDfamille_payeur, IDfacture, montant_presta, statut_adhesion, nature, facturation "
                        "FROM classe").fetchall()
    noms_act = dict(cn.execute("SELECT IDactivite, nom FROM activites"))
    print("participations/absences sur activites soumises (2026) :", len(lignes))

    agg = collections.Counter()
    indiv = collections.defaultdict(lambda: {"dates": [], "fact": 0, "act": set(), "statut": set(), "fam": set()})
    for (IDc, ind, act, d, etat, cp, fam, fac, mt, statut, nature, facturation) in lignes:
        agg[(d[:7], act, nature, statut, facturation)] += 1
        if nature == "participation" and statut != "couverte" and d >= "2026-09-01":
            x = indiv[ind]
            x["dates"].append(d); x["act"].add(act); x["statut"].add(statut); x["fam"].add(fam)
            if fac is not None:
                x["fact"] += 1

    print("\n== Agregat mois x activite x nature x statut x facturation (hors 'couverte') ==")
    for k in sorted(agg):
        if k[3] != "couverte":
            print("%s | act %-3s %-30s | %-13s | %-8s | %-12s | %d" % (k[0], k[1], (noms_act.get(k[1]) or "")[:30], k[2], k[3], k[4], agg[k]))

    aujourdhui = "2026-12-14"
    passes = {i: v for i, v in indiv.items() if min(v["dates"]) <= aujourdhui}
    factures = {i: v for i, v in passes.items() if v["fact"] > 0}
    futurs = {i: v for i, v in indiv.items() if min(v["dates"]) > aujourdhui}
    print("\n== Saison 2026-2027 (participations reservation/present >= 2026-09-01, non couvertes) ==")
    print("individus distincts :", len(indiv))
    print("  dont avec participation passee (<= %s) :" % aujourdhui, len(passes))
    print("  dont avec au moins une conso deja FACTUREE :", len(factures))
    print("  dont uniquement reservations futures :", len(futurs))
    print("  repartition statut :", collections.Counter("/".join(sorted(v["statut"])) for v in indiv.values()))
    print("  repartition 1re participation (mois) :", sorted(collections.Counter(min(v["dates"])[:7] for v in indiv.values()).items()))
    print("  multi-activites :", sum(1 for v in indiv.values() if len(v["act"]) > 1))
    par_act = collections.Counter(a for v in indiv.values() for a in v["act"])
    print("  par activite :", {"%s %s" % (a, (noms_act.get(a) or "")[:20]): n for a, n in sorted(par_act.items())})

    os.makedirs(prive, exist_ok=True)
    with open(os.path.join(prive, "detail_individus_non_couverts.tsv"), "w", encoding="utf-8") as f:
        f.write("IDindividu\tnom\tprenom\tIDfamilles\tactivites\tpremiere\tderniere\tnb\tnb_facturees\tstatut\n")
        for i, v in sorted(indiv.items()):
            r = cn.execute("SELECT nom, prenom FROM individus WHERE IDindividu=?", (i,)).fetchone() or ("", "")
            f.write("%s\t%s\t%s\t%s\t%s\t%s\t%s\t%d\t%d\t%s\n" % (
                i, r[0], r[1], ",".join(str(x) for x in v["fam"]), ",".join(str(a) for a in sorted(v["act"])),
                min(v["dates"]), max(v["dates"]), len(v["dates"]), v["fact"], "/".join(sorted(v["statut"]))))
    print("\ndetail nominatif ecrit hors depot :", os.path.join(prive, "detail_individus_non_couverts.tsv"))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
