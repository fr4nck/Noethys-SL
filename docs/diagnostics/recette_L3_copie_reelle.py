# -*- coding: utf-8 -*-
"""Recette L3 sur une COPIE ISOLÉE ouverte en lecture seule (mode=ro).

1. Rejoue les lots réels et hypothétiques avec le moteur L3 (création sur
   l'unité à dates fixes), avec la date de départ 01/09/2025 injectée par une
   vue TEMP (aucune écriture).
2. Lot de janvier 2027 : contrôle des propositions (dates, tarifs,
   doublons, couverture) et rapprochement avec les « 108 renouvellements »
   de l'audit (participations de la saison 2026-2027 après expiration).
Usage : py -3.10 -I docs/diagnostics/recette_L3_copie_reelle.py <copie.sqlite> [<dossier_prive>]
Agrégats seulement ; identifiants techniques uniquement dans le dossier privé.
"""
import collections
import datetime
import os
import sqlite3
import sys
import time

RACINE = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, os.path.join(RACINE, "noethys"))
from Utils import UTILS_Adhesions as A  # noqa: E402
from Utils import UTILS_Adhesions_echeances as E  # noqa: E402

D = datetime.date
LOTS = [
    ("ALSH novembre (157)", D(2026, 12, 1), D(2026, 11, 1), D(2026, 11, 30), [1, 68]),
    ("ALSH decembre (hyp., 14/12)", D(2026, 12, 14), D(2026, 12, 1), D(2026, 12, 31), [1, 68]),
    ("EMS anticipe (hyp., 14/12)", D(2026, 12, 14), D(2026, 12, 1), D(2027, 8, 31), [58]),
    ("Sport sante anticipe (hyp.)", D(2026, 12, 14), D(2026, 12, 1), D(2027, 8, 31), [71, 69, 70]),
    ("ALSH janvier 2027 (hyp., 03/02)", D(2027, 2, 3), D(2027, 1, 1), D(2027, 1, 31), [1, 68]),
]


def main(base, prive=None):
    cn = sqlite3.connect("file:%s?mode=ro" % base.replace("\\", "/"), uri=True)
    lire = lambda req: cn.execute(req).fetchall()
    cn.execute("CREATE TEMP VIEW parametres AS SELECT IDparametre, categorie, nom, parametre FROM main.parametres "
               "UNION ALL SELECT -1, 'noethys_sl_adhesions_controle', 'type_1_debut', '2025-09-01'")
    resultats = {}
    for nom, ref, debut, fin, acts in LOTS:
        cache = {}

        def lire_titulaire(req):
            if req not in cache:
                cache[req] = tuple(lire(req))
            return cache[req]
        t = time.perf_counter()
        r = E._proposer(debut, fin, ref, min(ref, fin), acts, None, lire=lire,
                        acces=A._Lecteur(lire), acces_titulaire=A._Lecteur(lire_titulaire))
        duree = time.perf_counter() - t
        resultats[nom] = r
        props = r["propositions"]
        cles = [E.CleProposition(p) for p in props]
        print("\n== %s : mode %s, %.2fs" % (nom, r.get("mode"), duree))
        print("   propositions : %d | par categorie %s | par periode %s | montants %s | doublons titulaire/periode %d"
              % (len(props), dict(collections.Counter(p.get("categorie") for p in props)),
                 dict(collections.Counter("%s->%s" % (p["date_debut"], p["date_fin"]) for p in props)),
                 dict(collections.Counter(p["montant"] for p in props)), len(cles) - len(set(cles))))
        print("   a verifier : %s" % dict(collections.Counter(a["motif"] for a in r["a_verifier"])))
        texte, synthese = E.TexteAnomalies(r)
        print("   personnes signalees : %d (manquantes %d, futures seules %d)"
              % (len(synthese), sum(1 for e in synthese if e["section"] == "manquante"),
                 sum(1 for e in synthese if e["section"] == "future")))
    # Janvier 2027 : couverture déjà acquise -> aucune proposition (contrôle direct)
    r = resultats["ALSH janvier 2027 (hyp., 03/02)"]
    proposes = {p["IDtitulaire"] for p in r["propositions"]}
    couvertes = 0
    for p in r["propositions"]:
        part = p["participation"]
        n = cn.execute("SELECT COUNT(*) FROM cotisations WHERE IDindividu=? AND date_debut<=? AND date_fin>=?",
                       (p["IDtitulaire"], str(part["date"]), str(part["date"]))).fetchone()[0]
        couvertes += 1 if n else 0
    print("\n== Janvier 2027 : propositions dont la participation declenchante est deja couverte : %d" % couvertes)
    # Rapprochement avec les 108 « renouvellements » de l'audit.
    saison = collections.defaultdict(list)
    for ind, act, date in cn.execute(
            "SELECT IDindividu, IDactivite, date FROM consommations WHERE date>='2026-09-01' AND date<='2027-08-31' "
            "AND etat IN ('reservation','present') AND IDactivite IN (SELECT IDactivite FROM cotisations_activites)"):
        saison[ind].append((act, date))
    renouv = set()
    for ind, parts in saison.items():
        cots = cn.execute("SELECT date_debut, date_fin FROM cotisations WHERE IDindividu=? AND date_fin>='2026-09-01' "
                          "AND date_debut<='2027-08-31'", (ind,)).fetchall()
        if not cots:
            continue
        non = [d for a, d in parts if not any(c[0] <= d <= c[1] for c in cots)]
        if non and min(non) > max(c[1] for c in cots):
            renouv.add(ind)
    jan = {ind for ind, parts in saison.items() if any(a in (1, 68) and "2027-01-01" <= d <= "2027-01-31" for a, d in parts)}
    print("== Rapprochement : renouvellements audit %d | proposes janvier %d | communs %d"
          % (len(renouv), len(proposes), len(renouv & proposes)))
    print("   renouvellements sans participation ALSH/Club ados en janvier 2027 : %d" % len(renouv - jan))
    print("   renouvellements avec participation en janvier mais non proposes : %d" % len((renouv & jan) - proposes))
    print("   proposes hors renouvellements (aucune adhesion sur la saison) : %d" % len(proposes - renouv))
    if prive:
        with open(os.path.join(prive, "L3_rapprochement_janvier.tsv"), "w", encoding="utf-8") as fh:
            fh.write("IDindividu\trenouvellement_audit\tpropose_janvier\tparticipe_janvier\n")
            for ind in sorted(renouv | proposes):
                fh.write("%d\t%d\t%d\t%d\n" % (ind, ind in renouv, ind in proposes, ind in jan))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else None)
