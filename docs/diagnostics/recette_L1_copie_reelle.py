# -*- coding: utf-8 -*-
"""Recette L1 sur une COPIE ISOLÉE ouverte en lecture seule (mode=ro).

Usage : py -3.10 -I docs/diagnostics/recette_L1_copie_reelle.py <copie.sqlite>
Affiche uniquement des agrégats (aucun nom). Ne se connecte à aucun serveur.
"""
import collections
import os
import sqlite3
import sys
import time

RACINE = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, os.path.join(RACINE, "noethys"))
from Utils import UTILS_Adhesions_couverture as C  # noqa: E402


def main(base):
    cn = sqlite3.connect("file:%s?mode=ro" % base.replace("\\", "/"), uri=True)
    lire = lambda req: cn.execute(req).fetchall()
    for depuis, jusqu_a, libelle in (("2025-09-01", "2027-08-31", "Perimetre D1 (01/09/2025 ->)"),
                                     ("2016-01-01", "2027-08-31", "Diagnostic etendu (2016 ->)")):
        t = time.perf_counter()
        parts, _par, nb_part = C.CouvertureParticipations(depuis, jusqu_a, lire=lire, avec_session=True)
        t1 = time.perf_counter() - t
        t = time.perf_counter()
        groupes, nb = C.AnomaliesAdhesion(depuis, jusqu_a, lire=lire, avec_session=True)
        t2 = time.perf_counter() - t
        print("\n== %s : %d participations, %d SELECT, couverture %.2fs, anomalies %.2fs"
              % (libelle, len(parts), nb_part, t1, t2))
        print("statuts :", dict(collections.Counter(p["statut"] for p in parts)))
        par_unite = collections.Counter()
        passees = collections.Counter()
        for g in groupes:
            u = g["unite"]
            cle = u["nom"] if u else "(aucune unite)"
            par_unite[cle] += 1
            if g["premiere"] and str(g["premiere"]) <= "2026-12-14":
                passees[(cle, g["statut"], g["nb_facturees"] > 0)] += 1
        print("anomalies (titulaire x periode) par unite :", dict(par_unite))
        print("dont avec participation passee (unite, statut, deja facturee) :")
        for k in sorted(passees):
            print("   ", k, passees[k])
        motifs = collections.Counter(m for g in groupes for m in g["motifs"])
        print("motifs :", dict(motifs))
    ids = [r[0] for r in cn.execute("SELECT IDcotisation FROM cotisations WHERE date_fin >= '2026-09-01'")]
    t = time.perf_counter()
    etats = C.EtatFinancierAdhesions(ids, lire=lire)
    print("\n== Etat financier des %d adhesions valides apres le 01/09/2026 (%.2fs) :" % (len(ids), time.perf_counter() - t),
          dict(collections.Counter(v["etat"] for v in etats.values())))


if __name__ == "__main__":
    main(sys.argv[1])
