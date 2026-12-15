# -*- coding: utf-8 -*-
"""Recette L7 sur la copie réelle isolée, LECTURE SEULE (mode=ro), agrégats.

A. Indicateur « Adhésion à régulariser » de la liste de facturation, sur les
   lots réels ou hypothétiques d'ALSH (mêmes lots que L5), à partir du seul
   contrôle de lot (moteur commun) : comptes signalés, catégories, une seule
   entrée par personne, durée, nombre de SELECT.
B. Lignes de la liste native liées à des inscriptions : inscriptions actives
   SANS fréquentation distinguées des anomalies liées à des participations
   (documentation des lignes « expirées » sur inscriptions non clôturées).
   Détail nominatif écrit HORS dépôt (dossier privé), jamais dans Git.
C. Ce qui est vu par les familles (champs de fusion, Connecthys) : liste
   « familles » contre liste interne ; aucun libellé d'intégrité, de « à
   vérifier », de décompte de participations ni d'inscription sans fréquentation.
D. Cohérence janvier 2027 : personnes « manquante/expirée » de l'indicateur
   contre la liste native (mode présents).
Aucune écriture, aucun envoi de courrier.
Usage : py -3.10 -I docs/diagnostics/recette_L7_copie_reelle.py <copie.sqlite> <dossier_prive>
"""
import collections
import datetime
import os
import sqlite3
import sys
import time
import types

RACINE = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path[:0] = [os.path.join(RACINE, "noethys")]
from Utils import UTILS_Adhesions as A  # noqa: E402
from Utils import UTILS_Adhesions_couverture as C  # noqa: E402
from Utils import UTILS_Adhesions_echeances as E  # noqa: E402
from Utils import UTILS_Cotisations_manquantes as CM  # noqa: E402

D = datetime.date
JOUR = D(2026, 12, 14)
LOTS = [
    ("ALSH octobre (deja emis)", D(2026, 12, 14), D(2026, 10, 1), D(2026, 10, 31), [1, 68]),
    ("ALSH novembre (157)", D(2026, 12, 1), D(2026, 11, 1), D(2026, 11, 30), [1, 68]),
    ("Toutes activites novembre", D(2026, 12, 14), D(2026, 11, 1), D(2026, 11, 30), None),
    ("ALSH decembre facture en janvier (hyp.)", D(2027, 1, 5), D(2026, 12, 1), D(2026, 12, 31), [1, 68]),
    ("ALSH janvier 2027 (hyp., 03/02)", D(2027, 2, 3), D(2027, 1, 1), D(2027, 1, 31), [1, 68]),
]
INTERDITS_FAMILLES = (u"intégrité", u"introuvable", u"à vérifier", u"participation", u"sans fréquentation")


def comptes_du_lot(lire, debut, fin, controle):
    """Approximation de UTILS_Facturation.GetDonnees : comptes payeurs du lot
    et prestations non facturées de la période (lecture seule)."""
    comptes = {}
    for cp, fam in lire("SELECT IDcompte_payeur, IDfamille FROM comptes_payeurs"):
        comptes[int(cp)] = {"IDfamille": int(fam) if fam is not None else None, "listeIDprestations": []}
    for IDp, cp in lire("SELECT IDprestation, IDcompte_payeur FROM prestations WHERE IDfacture IS NULL "
                        "AND date >= '%s' AND date <= '%s'" % (debut, fin)):
        if cp is not None and int(cp) in comptes:
            comptes[int(cp)]["listeIDprestations"].append(int(IDp))
    payeurs = set()
    for cps in controle["comptes_individus"].values():
        payeurs |= set(cps)
    return {cp: d for cp, d in comptes.items() if cp in payeurs}


def indicateur(base):
    cn = sqlite3.connect("file:%s?mode=ro" % base.replace("\\", "/"), uri=True)
    lire = lambda req: cn.execute(req).fetchall()
    cn.execute("CREATE TEMP VIEW parametres AS SELECT IDparametre, categorie, nom, parametre FROM main.parametres "
               "UNION ALL SELECT -1, 'noethys_sl_adhesions_controle', 'type_1_debut', '2025-09-01'")
    print("A. Indicateur « Adhesion a regulariser » (date de depart 01/09/2025, comme L5)")
    janvier = None
    for nom, ref, debut, fin, acts in LOTS:
        cache = {}

        def lt(req):
            if req not in cache:
                cache[req] = tuple(lire(req))
            return cache[req]
        compteur = {"n": 0}

        def lire_compte(req):
            compteur["n"] += 1
            return lire(req)
        t0 = time.time()
        r = E._proposer(debut, fin, ref, min(ref, fin), acts, None, lire=lire_compte,
                        acces=A._Lecteur(lire_compte), acces_titulaire=A._Lecteur(lt))
        t1 = time.time()
        _texte, synthese = E.TexteAnomalies(r)
        controle = {"statut": "verifie", "synthese": synthese, "financier": r["financier"], "noms": r["noms"]}
        comptes = comptes_du_lot(lire, debut, fin, r)
        t2 = time.time()
        ind = E.IndicateursFacturation(controle, comptes)
        t3 = time.time()
        cats = collections.Counter(c for v in ind.values() for p in v["personnes"] for c in p["categories"])
        doublons = sum(len(v["personnes"]) - len({p["IDindividu"] for p in v["personnes"]}) for v in ind.values())
        maxi = max([len(v["personnes"]) for v in ind.values()] or [0])
        print("\n== %s" % nom)
        print("   comptes du lot %d ; comptes avec indicateur %d (dont graves %d) ; personnes signalees %d ;"
              " max par compte %d ; doublons personne/compte %d"
              % (len(comptes), len(ind), sum(1 for v in ind.values() if v["grave"]),
                 sum(len(v["personnes"]) for v in ind.values()), maxi, doublons))
        print("   personnes par categorie : %s" % dict(cats))
        print("   etat financier des adhesions couvrantes : %s"
              % dict(collections.Counter(f["etat"] for f in r["financier"])))
        print("   controle + propositions %.2f s, %d SELECT ; indicateur %.3f s, 0 SELECT"
              % (t1 - t0, compteur["n"], t3 - t2))
        if nom.startswith("ALSH janvier"):
            janvier = ind
    cn.close()
    return janvier


def natives(base, prive):
    cn = sqlite3.connect("file:%s?mode=ro" % base.replace("\\", "/"), uri=True)
    lire = lambda req: cn.execute(req).fetchall()
    origine = C.SituationAdhesionsInscrits
    CM.UTILS_Titulaires = types.SimpleNamespace(GetTitulaires=lambda: {})
    C.SituationAdhesionsInscrits = lambda *a, **k: origine(*a, lire=lire, **k)
    try:
        t0 = time.time()
        situ = C.SituationAdhesionsInscrits(JOUR)
        duree = time.time() - t0
        interne = CM.GetListeCotisationsManquantes(dateReference=JOUR, concernes=True)
        familles = CM.GetListeCotisationsManquantes(dateReference=JOUR, concernes=True, destinataire="familles")
    finally:
        C.SituationAdhesionsInscrits = origine
    lignes = situ["lignes"]
    print("\nB. Liste native au %s : lignes (famille, individu, activite) en anomalie" % JOUR)
    classes = collections.Counter()
    for l in lignes:
        if l["statut"] == C.COUVERTE and not l["historique"]:
            continue
        if C.SansFrequentation(l):
            cle = "sans_frequentation"
        elif l["historique"]:
            cle = "participations_non_couvertes"
        elif l["hors_inscription"]:
            cle = "hors_inscription"
        else:
            cle = "frequente_ou_reserve"
        classes[(l["statut"], cle)] += 1
    for (statut, cle), n in sorted(classes.items()):
        print("   %-12s %-30s %5d" % (statut, cle, n))
    expirees_simples = [l for l in lignes if l["statut"] == C.EXPIREE and not l["historique"]]
    sf = [l for l in lignes if C.SansFrequentation(l)]
    print("   expirees sans participation non couverte : %d, dont sans aucune frequentation depuis le %s : %d"
          % (len(expirees_simples), situ["debut_controle"],
             sum(1 for l in expirees_simples if C.SansFrequentation(l))))
    # Dernière participation connue (toutes dates) des inscriptions sans fréquentation.
    derniere = {}
    for ind, act, d in lire("SELECT IDindividu, IDactivite, MAX(date) FROM consommations "
                            "WHERE etat IN ('reservation','present') GROUP BY IDindividu, IDactivite"):
        derniere[(int(ind), int(act) if act is not None else None)] = d
    anciennete = collections.Counter()
    for l in sf:
        d = derniere.get((l["IDindividu"], l["IDactivite"]))
        anciennete["jamais" if not d else str(d)[:4]] += 1
    print("   inscriptions sans frequentation : %d lignes, %d individus, %d familles ; derniere participation : %s"
          % (len(sf), len({l["IDindividu"] for l in sf}), len({l["IDfamille"] for l in sf}),
             dict(sorted(anciennete.items()))))
    acts = dict((int(i), n) for i, n in lire("SELECT IDactivite, nom FROM activites"))
    par_act = collections.Counter(acts.get(l["IDactivite"], l["IDactivite"]) for l in sf)
    print("   par activite : %s" % dict(par_act.most_common()))
    chemin = os.path.join(prive, "L7_inscriptions_sans_frequentation.tsv")
    with open(chemin, "w", encoding="utf-8") as f:
        f.write("IDfamille\tIDindividu\tnom\tprenom\tIDactivite\tactivite\tstatut\tadhesion_fin\tderniere_participation\n")
        for l in sorted(sf, key=lambda x: (x["IDfamille"] or 0, x["IDindividu"], x["IDactivite"])):
            nom, prenom = situ["noms"].get(l["IDindividu"], (u"", u""))
            fin = l["cotisation"]["date_fin"] if l["cotisation"] else ""
            f.write("%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\n" % (
                l["IDfamille"], l["IDindividu"], nom, prenom, l["IDactivite"], acts.get(l["IDactivite"], ""),
                l["statut"], fin, derniere.get((l["IDindividu"], l["IDactivite"])) or ""))
    print("   detail nominatif (hors depot) : %s" % chemin)

    print("\nC. Vu par les familles (champs de fusion, Connecthys)")
    f_int = {f for f, v in interne.items() if v["nbre"]}
    f_fam = {f for f, v in familles.items() if v["nbre"]}
    print("   familles : interne %d (dont integrite seule %d) | familles %d ; libelles interne %d | familles %d"
          % (len(f_int), sum(1 for f, v in interne.items() if not v["nbre"] and v["integrite"]), len(f_fam),
             sum(v["nbre"] for v in interne.values()), sum(v["nbre"] for v in familles.values())))
    print("   familles retirees de l'affichage public : %d ; ajoutees : %d" % (len(f_int - f_fam), len(f_fam - f_int)))
    textes = [v["cotisations"] for v in familles.values()] + [x[7] for v in familles.values() for x in v["liste"]]
    print("   libelles publics contenant un terme interdit %s : %d ; integrite exposee : %d"
          % (INTERDITS_FAMILLES, sum(1 for t in textes if any(m in t for m in INTERDITS_FAMILLES)),
             sum(1 for v in familles.values() if v["integrite"])))
    precisions = collections.Counter()
    for v in familles.values():
        for x in v["liste"]:
            precisions["(expirée le" in x[7] and "expiree" or "(commence le" in x[7] and "a_venir" or "absente"] += 1
    print("   libelles publics par nature : %s" % dict(precisions))
    print("   duree situation globale %.2f s ; %d SELECT" % (duree, situ["nb_select"]))
    cn.close()


def coherence(base, janvier):
    cn = sqlite3.connect("file:%s?mode=ro" % base.replace("\\", "/"), uri=True)
    lire = lambda req: cn.execute(req).fetchall()
    cn.execute("CREATE TEMP VIEW parametres AS SELECT IDparametre, categorie, nom, parametre FROM main.parametres "
               "UNION ALL SELECT -1, 'noethys_sl_adhesions_controle', 'type_1_debut', '2025-09-01'")
    j1, j2 = D(2027, 1, 1), D(2027, 1, 31)
    natif = {l["IDindividu"] for l in C.SituationAdhesionsInscrits(JOUR, presents=(j1, j2), activites=[1, 68],
                                                                    lire=lire)["lignes"]
             if l["statut"] in (C.ABSENTE, C.EXPIREE, C.A_VENIR)}
    ind = {p["IDindividu"] for v in (janvier or {}).values() for p in v["personnes"]
           if set(p["categories"]) & {"manquante", "expiree", "anticipee"}}
    print("\nD. Janvier 2027 (ALSH) : individus non couverts liste native %d | indicateur de facturation %d ;"
          " ecarts %d / %d (l'indicateur inclut l'historique depuis le 01/09/2025 et les structures titulaires)"
          % (len(natif), len(ind), len(natif - ind), len(ind - natif)))
    cn.close()


if __name__ == "__main__":
    janv = indicateur(sys.argv[1])
    natives(sys.argv[1], sys.argv[2])
    coherence(sys.argv[1], janv)
