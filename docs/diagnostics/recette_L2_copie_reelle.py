# -*- coding: utf-8 -*-
"""Recette L2 sur une COPIE ISOLÉE ouverte en lecture seule (mode=ro).

Rejoue le contrôle de facturation L2 (UTILS_Adhesions_echeances._proposer,
qui appelle UTILS_Adhesions_couverture.ControleLot) pour les lots réellement
émis, avec et sans date de départ paramétrée (01/09/2025, injectée par une
vue TEMP propre à la connexion : aucune écriture dans la copie).
Usage : py -3.10 -I docs/diagnostics/recette_L2_copie_reelle.py <copie.sqlite> [<dossier_prive>]
Sortie : agrégats uniquement ; le texte nominatif n'est écrit que dans le
dossier privé hors dépôt, s'il est fourni.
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
from Utils import UTILS_Adhesions_couverture as C  # noqa: E402

D = datetime.date
LOTS = [
    ("ALSH septembre (152)", D(2026, 10, 1), D(2026, 9, 1), D(2026, 9, 30), [1, 68]),
    ("EMS (153)", D(2026, 10, 15), D(2026, 9, 1), D(2027, 8, 31), [58]),
    ("Sport sante (154)", D(2026, 10, 15), D(2026, 9, 1), D(2027, 8, 31), [71, 69, 70]),
    ("ALSH octobre (156)", D(2026, 11, 5), D(2026, 10, 1), D(2026, 10, 31), [1, 68]),
    ("ALSH novembre (157)", D(2026, 12, 1), D(2026, 11, 1), D(2026, 11, 30), [1, 68]),
    ("HYPO ALSH decembre (14/12)", D(2026, 12, 14), D(2026, 12, 1), D(2026, 12, 31), [1, 68]),
    ("HYPO ALSH janvier 2027 (03/02/2027)", D(2027, 2, 3), D(2027, 1, 1), D(2027, 1, 31), [1, 68]),
]


def main(base, prive=None):
    cn = sqlite3.connect("file:%s?mode=ro" % base.replace("\\", "/"), uri=True)
    nb_req = [0]

    def lire(req):
        nb_req[0] += 1
        return cn.execute(req).fetchall()
    for avec_parametre in (False, True):
        cn.execute("DROP VIEW IF EXISTS temp.parametres")
        if avec_parametre:
            cn.execute("CREATE TEMP VIEW parametres AS SELECT IDparametre, categorie, nom, parametre FROM main.parametres "
                       "UNION ALL SELECT -1, 'noethys_sl_adhesions_controle', 'type_1_debut', '2025-09-01'")
        print("\n== %s ==" % ("Date de depart parametree : 01/09/2025" if avec_parametre else "Sans date parametree (defaut)"))
        for nom, ref, debut, fin, acts in LOTS:
            # Mesure 1 : contrôle L2 seul (ControleLot).
            nb_req[0] = 0
            t = time.perf_counter()
            C.ControleLot(debut, fin, acts, None, lire=lire, aujourd_hui=ref)
            select_l2, duree_l2 = nb_req[0], time.perf_counter() - t
            # Mesure 2 : parcours complet, avec le même cache de titulaires que Proposer().
            cache = {}

            def lire_titulaire(req):
                if req not in cache:
                    cache[req] = tuple(lire(req))
                return cache[req]
            nb_req[0] = 0
            t = time.perf_counter()
            r = E._proposer(debut, fin, ref, min(ref, fin), acts, None, lire=lire,
                            acces=A._Lecteur(lire), acces_titulaire=A._Lecteur(lire_titulaire))
            duree = time.perf_counter() - t
            texte, synthese = E.TexteAnomalies(r)
            statuts = collections.Counter()
            for e in synthese:
                for m in e["motifs"]:
                    statuts[u"integrite" if m.startswith(u"intégrité") else m.split(" le ")[0]] += 1
            print("%-36s | depuis %s (%s) | personnes %3d | facturees %3d | integrite %d | propositions %2d"
                  " (couvertes retirees %d) | L2 : %d SELECT %.2fs | total : %d SELECT %.2fs | %s"
                  % (nom, r["debut_controle"], r["source_debut_controle"], len(synthese),
                     sum(1 for e in synthese if e["nb_facturees"]), len(r["integrite"]),
                     len(r["propositions"]), len(r["propositions_couvertes_retirees"]), select_l2, duree_l2, nb_req[0], duree,
                     dict(statuts)))
            if prive and avec_parametre:
                with open(os.path.join(prive, "L2_texte_%s.txt" % nom.split(" (")[0].replace(" ", "_")),
                          "w", encoding="utf-8") as fh:
                    fh.write(texte)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else None)
