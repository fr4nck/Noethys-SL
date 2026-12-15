# -*- coding: utf-8 -*-
"""P1 #426 : préparation explicite des cotisations à la clôture / facturation.

Aucun effet de bord lors de Proposer(). Les écritures ne commencent qu'après
confirmation sur l'écran de facturation et revalidation du cliché d'aperçu.
La sauvegarde des réservations ne déclenche JAMAIS ce service.
"""
import datetime

from Utils import UTILS_Adhesions as A
from Utils import UTILS_Adhesions_couverture as C


def _fenetre(date_debut, date_fin, date_reference):
    debut = A._en_date(date_debut)
    fin = A._en_date(date_fin)
    jour = A._en_date(date_reference) if date_reference else datetime.date.today()
    if debut is None or fin is None or debut > fin:
        raise ValueError(u"Dates de clôture/facturation incohérentes.")
    if jour > datetime.date.today():
        raise ValueError(u"La date de traitement ne peut pas être future.")
    return debut, fin, jour, min(jour, fin)


def Proposer(date_debut, date_fin, date_reference=None, liste_activites=None,
             IDcompte_payeur=None):
    """Liste les créations proposées, sans écriture. Refuse tout jour à venir.

    BUG-009 : au plus l'année civile de la dernière date facturable
    (min(date_fin, date_reference)), même si des prestations antérieures
    sont incluses. Dans cette seule année, un premier passage non couvert
    avant le début sélectionné reste à vérifier manuellement. Les adhésions
    déjà valides et les chevauchements restent contrôlés.
    """
    debut, fin, jour, limite = _fenetre(date_debut, date_fin, date_reference)
    if limite < debut:
        return _proposer(debut, fin, jour, limite, liste_activites, IDcompte_payeur)

    # Une seule connexion physique de lecture par tentative. Ne pas dépendre
    # du pooling (MySQLdb ne le gère pas) ni conserver de cache entre deux
    # aperçus, ou entre l'aperçu et la revalidation avant les écritures.
    # Sur rupture reconnue, reprendre au plus une fois TOUT le contrôle
    # avec une nouvelle connexion : jamais mélanger deux résultats partiels.
    for tentative in range(2):
        DB = A.GestionDB.DB(pooling=False)
        try:
            def lire(req):
                return A._lire_sur_connexion(DB, req)

            cache_titulaires = {}

            def lire_titulaire(req):
                # Clé : SQL complet, incluant IDinscription, IDcompte_payeur,
                # IDindividu ou IDfamille selon la recherche. Ne jamais
                # confondre deux participations d'un individu multi-payeur.
                # Mémoriser seulement les lectures réussies, même vides.
                if req not in cache_titulaires:
                    cache_titulaires[req] = tuple(lire(req))
                return cache_titulaires[req]

            return _proposer(debut, fin, jour, limite, liste_activites,
                             IDcompte_payeur, lire=lire,
                             acces=A._Lecteur(lire),
                             acces_titulaire=A._Lecteur(lire_titulaire))
        except Exception as exc:
            erreur = (getattr(DB, "derniere_erreur_sql", None)
                      or getattr(DB, "erreur", None) or exc)
            if (tentative != 0 or not getattr(DB, "isNetwork", False)
                    or A._code_erreur_sql(erreur) not in A._CODES_SQL_RECONNEXION):
                raise
        finally:
            DB.Close()


def _proposer(debut, fin, jour, limite, liste_activites, IDcompte_payeur,
              lire=None, acces=None, acces_titulaire=None):
    """Contrôle et propositions d'un lot, sur la même connexion.

    L2 : anomalies des personnes facturées (UTILS_Adhesions_couverture),
    visibles jusqu'à régularisation, indépendamment des factures émises, du
    mois, de l'année ou de la saison.
    L3 : unité par défaut à DATES FIXES -> une proposition par titulaire et
    par période d'unité.
    L5 (révision BUG-009) : unité par défaut à DURÉE -> même moteur, par
    enchaînement de durées depuis la première participation non couverte
    (plus de borne annuelle ni de masquage du mois courant). Protections
    BUG-009 conservées : historique borné par le début de contrôle (charge,
    BUG-007), passé non bloquant, régularisations antérieures décochées par
    défaut, rattachement d'une facture de décembre préparée en janvier à
    décembre, aucune ancienne cotisation non facturée intégrée sans choix
    explicite, rééditions inchangées.
    """
    controle = C.ControleLot(debut, fin, liste_activites, IDcompte_payeur, lire=lire, aujourd_hui=jour)
    resultat = _proposer_periodes(debut, fin, jour, limite, liste_activites, IDcompte_payeur,
                                  controle, acces_titulaire=acces_titulaire)
    retirees = [p for p in resultat["propositions"]
                if (p["participation"]["source"], int(p["participation"]["id"])) in controle["couvertes"]]
    if retirees:
        resultat["propositions"] = [p for p in resultat["propositions"] if p not in retirees]
    resultat["propositions_couvertes_retirees"] = [int(p["IDtitulaire"]) for p in retirees]
    for cle in ("anomalies", "futures", "integrite", "debut_controle", "source_debut_controle",
                "erreur_debut_controle", "noms", "activites_noms", "IDtype_creation",
                "cotisations_anterieures", "exercice", "financier", "comptes_individus"):
        resultat[cle] = controle[cle]
    return resultat


def _signaler_payeurs(g, resultat):
    """Participation sans payeur déterminable : à vérifier, jamais déclencheuse."""
    vus = {(a.get("IDindividu"), a["motif"]) for a in resultat["a_verifier"]}
    for p in g["participations"]:
        if p.get("payeur_indetermine") and (p["IDindividu"], "payeur_indeterminable") not in vus:
            resultat["a_verifier"].append({"IDindividu": p["IDindividu"], "date": p["date"],
                                           "motif": "payeur_indeterminable"})
            vus.add((p["IDindividu"], "payeur_indeterminable"))


def _chevauche_future(controle, IDtitulaire, IDtype, jour, debut, fin):
    """Une adhésion du titulaire qui commence APRÈS la date du jour et
    chevauche la période proposée doublerait une couverture future : la
    création est laissée à vérifier. Un chevauchement avec une adhésion déjà
    commencée (ancienne période) est admis : c'est la transition."""
    for c in controle.get("index_cotisations", {}).get(("individu", IDtitulaire), ()):
        if (c["IDtype_cotisation"] == IDtype and c["date_debut"] is not None and c["date_fin"] is not None
                and c["date_debut"] > jour and c["date_debut"] <= fin and c["date_fin"] >= debut):
            return True
    return False


def _participation_historique(p):
    """Participation au format de UTILS_Adhesions.GetParticipations."""
    return {"date": p["date"], "source": p["source"], "id": int(p["id"]),
            "IDcompte_payeur": p["IDcompte_payeur"], "IDinscription": p.get("IDinscription"),
            "IDactivite": p["IDactivite"]}


def _ordre(p):
    return (p["date"], 0 if p["source"] == "consommation" else 1, p["id"])


def _proposer_periodes(debut, fin, jour, limite, liste_activites, IDcompte_payeur, controle,
                       acces_titulaire=None):
    """L3 : une proposition au plus par titulaire et par période d'unité.

    - Dates et tarif : ceux de l'unité à dates fixes contenant les
      participations (aucune date ni montant en dur, aucun prorata).
    - Catégorie : 'courante' (participation non couverte dans le lot,
      cochée par défaut) ; 'anterieure' (uniquement avant le lot : saison
      ou mois passés, à valider humainement, décochée par défaut) ;
      'anticipee' (uniquement des séances futures DÉJÀ FACTURABLES du lot,
      décochée par défaut). Une réservation future sans prestation ne
      déclenche jamais de proposition : elle est seulement signalée.
    - Chevauchement avec une ancienne période admis (transition), doublon
      exact refusé à la création, sous verrou.
    """
    parametrage = controle["parametrage"]
    IDtype = controle["IDtype_creation"]
    mode = controle["mode_creation"] or "duree"
    resultat = {"date_debut": debut, "date_fin": fin, "date_reference": jour,
                "date_limite": limite, "propositions": [], "a_verifier": [],
                "IDcompte_payeur": IDcompte_payeur, "mode": mode,
                "activites": sorted(int(x) for x in liste_activites) if liste_activites is not None else None}
    if limite < debut or IDtype is None:
        return resultat
    if mode == "duree":
        return _proposer_durees(debut, fin, jour, limite, IDcompte_payeur, controle, resultat,
                                acces_titulaire=acces_titulaire)
    cles = set()
    for g in controle["groupes"]:
        _signaler_payeurs(g, resultat)
        passees = sorted((p for p in g["participations"] if p["date"] is not None and p["date"] <= limite
                          and not p.get("payeur_indetermine")), key=_ordre)
        a_venir = sorted((p for p in g["participations"] if p["date"] is not None and jour < p["date"] <= fin
                          and not p.get("payeur_indetermine")), key=_ordre)
        if passees:
            categorie = "courante" if any(p["date"] >= debut for p in passees) else "anterieure"
            declencheur = passees[0]
        else:
            facturables = [p for p in a_venir if p.get("avec_prestation")]
            if not facturables:
                continue  # réservation future seule : signalement, jamais de création
            categorie, declencheur = "anticipee", facturables[0]
        base = {"IDindividu": declencheur["IDindividu"], "IDtitulaire": g["IDtitulaire"],
                "date": declencheur["date"]}
        unite = g["unite"]
        if unite is None:
            resultat["a_verifier"].append(dict(base, motif="unite_periode_absente"))
            continue
        if unite["montant"] is None:
            resultat["a_verifier"].append(dict(base, motif="tarif_absent"))
            continue
        if IDtype not in parametrage["exiges"].get(declencheur["IDactivite"], ()):
            resultat["a_verifier"].append(dict(base, motif="activite_hors_type_adhesion"))
            continue
        participation = _participation_historique(declencheur)
        titulaire = A.ResoudreTitulaire(declencheur["IDindividu"], participation, acces=acces_titulaire)
        if titulaire["motif"]:
            resultat["a_verifier"].append(dict(base, motif=titulaire["motif"]))
            continue
        if IDcompte_payeur is not None and titulaire["IDcompte_payeur"] != IDcompte_payeur:
            continue
        cle = (titulaire["IDtitulaire"], unite["IDunite_cotisation"])
        if cle in cles:
            continue
        cles.add(cle)
        if _chevauche_future(controle, titulaire["IDtitulaire"], IDtype, jour,
                             unite["date_debut"], unite["date_fin"]):
            resultat["a_verifier"].append(dict(base, IDtitulaire=titulaire["IDtitulaire"], motif="chevauchement"))
            continue
        periode = {"date_debut": unite["date_debut"], "date_fin": unite["date_fin"],
                   "IDunite_cotisation": unite["IDunite_cotisation"], "montant": unite["montant"],
                   "label_prestation": unite.get("label_prestation"), "nom_unite": unite["nom"],
                   "categorie": categorie}
        resultat["propositions"].append({
            "IDindividu": declencheur["IDindividu"],
            "IDtitulaire": titulaire["IDtitulaire"],
            "IDcompte_payeur": titulaire["IDcompte_payeur"],
            "participation": participation,
            "date_debut": unite["date_debut"], "date_fin": unite["date_fin"],
            "date_prestation": limite,
            "montant": unite["montant"],
            "IDtype_cotisation": IDtype,
            "IDunite_cotisation": unite["IDunite_cotisation"],
            "nom_unite": unite["nom"],
            "categorie": categorie,
            "nb_participations": len(passees) + len(a_venir),
            "periode": periode,
        })
    return resultat


def _proposer_durees(debut, fin, jour, limite, IDcompte_payeur, controle, resultat, acces_titulaire=None):
    """L5 : unités à durée glissante. Segments successifs [d, d + durée]
    ouverts sur chaque participation non couverte qui n'est pas déjà dans un
    segment ; une réservation future sans prestation n'ouvre jamais de
    segment. Catégories et revalidation identiques au mode « périodes »."""
    parametrage = controle["parametrage"]
    IDtype = controle["IDtype_creation"]
    unite = C.UniteDuree(parametrage, IDtype)
    cles = set()
    for g in controle["groupes"]:
        _signaler_payeurs(g, resultat)
        parts = sorted((p for p in g["participations"] if p["date"] is not None and p["date"] <= fin
                        and not (limite < p["date"] <= jour) and not p.get("payeur_indetermine")), key=_ordre)
        segments = []
        for p in parts:
            if segments and p["date"] <= segments[-1]["date_fin"]:
                segments[-1]["parts"].append(p)
                continue
            if p["date"] > jour and not p.get("avec_prestation"):
                continue  # réservation future seule : jamais déclencheuse
            if unite is None:
                segments.append({"date_debut": p["date"], "date_fin": p["date"], "parts": [p]})
                continue
            segments.append({"date_debut": p["date"], "date_fin": A.CalculerDateFin(p["date"], unite["duree"]),
                             "parts": [p]})
        for seg in segments:
            declencheur = seg["parts"][0]
            passees = [p for p in seg["parts"] if p["date"] <= limite]
            if passees:
                categorie = "courante" if any(p["date"] >= debut for p in passees) else "anterieure"
            else:
                categorie = "anticipee"
            base = {"IDindividu": declencheur["IDindividu"], "IDtitulaire": g["IDtitulaire"],
                    "date": declencheur["date"]}
            if unite is None:
                resultat["a_verifier"].append(dict(base, motif="unite_periode_absente"))
                continue
            if unite["montant"] is None:
                resultat["a_verifier"].append(dict(base, motif="tarif_absent"))
                continue
            if IDtype not in parametrage["exiges"].get(declencheur["IDactivite"], ()):
                resultat["a_verifier"].append(dict(base, motif="activite_hors_type_adhesion"))
                continue
            participation = _participation_historique(declencheur)
            titulaire = A.ResoudreTitulaire(declencheur["IDindividu"], participation, acces=acces_titulaire)
            if titulaire["motif"]:
                resultat["a_verifier"].append(dict(base, motif=titulaire["motif"]))
                continue
            if IDcompte_payeur is not None and titulaire["IDcompte_payeur"] != IDcompte_payeur:
                continue
            cle = (titulaire["IDtitulaire"], seg["date_debut"])
            if cle in cles:
                continue
            cles.add(cle)
            if _chevauche_future(controle, titulaire["IDtitulaire"], IDtype, jour,
                                 seg["date_debut"], seg["date_fin"]):
                resultat["a_verifier"].append(dict(base, IDtitulaire=titulaire["IDtitulaire"], motif="chevauchement"))
                continue
            periode = {"date_debut": seg["date_debut"], "date_fin": seg["date_fin"],
                       "IDunite_cotisation": unite["IDunite_cotisation"], "montant": unite["montant"],
                       "label_prestation": unite.get("label_prestation"), "nom_unite": unite["nom"],
                       "categorie": categorie}
            resultat["propositions"].append({
                "IDindividu": declencheur["IDindividu"],
                "IDtitulaire": titulaire["IDtitulaire"],
                "IDcompte_payeur": titulaire["IDcompte_payeur"],
                "participation": participation,
                "date_debut": seg["date_debut"], "date_fin": seg["date_fin"],
                "date_prestation": limite,
                "montant": unite["montant"],
                "IDtype_cotisation": IDtype,
                "IDunite_cotisation": unite["IDunite_cotisation"],
                "nom_unite": unite["nom"],
                "categorie": categorie,
                "nb_participations": len(seg["parts"]),
                "periode": periode,
            })
    return resultat


MOTIFS_LISIBLES = {
    C.ABSENTE: u"aucune adhésion",
    C.EXPIREE: u"adhésion expirée",
    C.A_VENIR: u"adhésion commençant après ces dates",
    C.INDETERMINEE: u"situation à vérifier",
    "titulaire_ambigu": u"plusieurs structures titulaires",
    "payeur_indeterminable": u"payeur indéterminable",
    "dates_cotisation_illisibles": u"dates d'adhésion incomplètes",
    "date_participation_illisible": u"date de participation illisible",
    "unite_periode_absente": u"aucune unité de cotisation ne couvre cette période",
    "type_creation_indetermine": u"type d'adhésion par défaut non déterminé",
    "chevauchement": u"chevauchement avec une adhésion existante",
    "premiere_participation_anterieure": u"participation antérieure non couverte",
    "prestation_introuvable": u"prestation de l'adhésion introuvable",
}

LIGNES_MAX = 25


def _fr(d):
    return d.strftime("%d/%m/%Y") if d else u"?"


def SyntheseAnomalies(propo):
    """Une entrée par personne (titulaire), activités et périodes fusionnées.

    Distingue les participations PASSÉES non couvertes (adhésion manquante)
    des participations FUTURES non couvertes comprises dans la période
    facturée (facturation anticipée). Les anomalies d'intégrité et les
    'a_verifier' de création sont rattachées à la même personne : jamais
    deux lignes pour une même personne.
    """
    noms = propo.get("noms", {}) or {}
    acts = propo.get("activites_noms", {}) or {}
    par_titulaire = {}

    def entree(IDtitulaire):
        e = par_titulaire.get(IDtitulaire)
        if e is None:
            e = par_titulaire[IDtitulaire] = {
                "IDtitulaire": IDtitulaire,
                "nom": (noms.get(IDtitulaire, u"Individu n°%d" % IDtitulaire) if IDtitulaire
                        else u"Personne non identifiée"),
                "individus": set(), "activites": set(), "periodes": [], "futures": [], "motifs": [],
                "nb": 0, "nb_facturees": 0, "comptes_payeurs": set(), "familles": set(), "integrite": [],
                "anterieures": [], "statuts": set(), "verifier": []}
        return e

    groupes = list(propo.get("anomalies", []) or []) + list(propo.get("futures", []) or [])
    for g in groupes:
        e = entree(int(g["IDtitulaire"]))
        e["individus"] |= set(g["individus"])
        e["activites"] |= {a for a in g["activites"] if a is not None}
        e["comptes_payeurs"] |= set(g["comptes_payeurs"])
        e["familles"] |= set(g.get("familles", ()))
        nom_unite = g["unite"]["nom"] if g.get("unite") else None
        passees = g.get("passees", g.get("participations"))
        a_venir = g.get("a_venir", [])
        if passees is None:   # groupe sans détail (compatibilité) : tout est passé
            passees = None
        if passees is None or passees:
            e["statuts"].add(g["statut"])   # L7 : statut des participations passées
            if passees is None:
                debut_p, fin_p, nb, nb_f = g["premiere"], g["derniere"], g["nb"], g["nb_facturees"]
            else:
                dates = [p["date"] for p in passees]
                debut_p, fin_p, nb = min(dates), max(dates), len(passees)
                nb_f = sum(1 for p in passees if p.get("IDfacture") is not None)
            e["periodes"].append((debut_p, fin_p, nom_unite))
            e["nb"] += nb
            e["nb_facturees"] += nb_f
        if a_venir:
            dates = [p["date"] for p in a_venir]
            e["futures"].append((min(dates), max(dates), nom_unite, len(a_venir),
                                 sum(1 for p in a_venir if p.get("avec_prestation"))))
        motif = MOTIFS_LISIBLES.get(g["statut"], g["statut"])
        if g["statut"] == C.EXPIREE and g.get("derniere_fin"):
            motif = u"adhésion expirée le %s" % _fr(g["derniere_fin"])
        if g["statut"] == C.A_VENIR and g.get("prochain_debut"):
            motif = u"adhésion commençant le %s" % _fr(g["prochain_debut"])
        for m in [motif] + [MOTIFS_LISIBLES.get(x, x) for x in sorted(g["motifs"])]:
            if m not in e["motifs"]:
                e["motifs"].append(m)
    titulaires_anomalies = set(par_titulaire)
    for a in propo.get("a_verifier", []) or []:
        ID = a.get("IDtitulaire") or a.get("IDindividu")
        ID = int(ID) if ID is not None else 0  # 0 : personne non identifiée
        if a["motif"] == "premiere_participation_anterieure" and ID in titulaires_anomalies:
            continue  # déjà listée avec sa période non couverte
        e = entree(ID)
        e["verifier"].append(a["motif"])
        m = MOTIFS_LISIBLES.get(a["motif"], a["motif"])
        if m not in e["motifs"]:
            e["motifs"].append(m)
    for i in propo.get("integrite", []) or []:
        if i["IDindividu"] is None:
            continue
        e = entree(int(i["IDindividu"]))
        e["integrite"].append(i)
        if i.get("IDfamille") is not None:
            e["familles"].add(i["IDfamille"])
        e["motifs"].append(u"intégrité : adhésion n°%d (%s → %s) liée à une prestation introuvable" % (
            i["IDcotisation"], _fr(i["date_debut"]), _fr(i["date_fin"])))
    for c in propo.get("cotisations_anterieures", []) or []:
        e = entree(int(c["IDindividu"]) if c["IDindividu"] else 0)
        e["anterieures"].append(c)
        if c["IDcompte_payeur"] is not None:
            e["comptes_payeurs"].add(c["IDcompte_payeur"])
        if c["IDfamille"] is not None:
            e["familles"].add(c["IDfamille"])
        e["motifs"].append(u"cotisation non facturée du %s (« %s », %s €) exclue de ce lot%s" % (
            _fr(c["date"]), c["label"] or u"", (u"%.2f" % c["montant"]) if c["montant"] is not None else u"?",
            u" — période verrouillée : régularisation manuelle" if c["verrouillee"]
            else u" — intégrable sur choix explicite"))
    # L7 : une personne sans participation propre au lot (intégrité seule,
    # à vérifier) est rattachée aux comptes payeurs où elle est facturée.
    comptes_individus = propo.get("comptes_individus", {}) or {}
    for e in par_titulaire.values():
        if not e["comptes_payeurs"]:
            for ID in {e["IDtitulaire"]} | e["individus"]:
                e["comptes_payeurs"] |= set(comptes_individus.get(ID, ()))
    resultat = []
    for e in sorted(par_titulaire.values(), key=lambda x: (x["nom"], x["IDtitulaire"])):
        morceaux = [e["nom"]]
        autres = sorted(noms.get(i, u"n°%d" % i) for i in e["individus"] if i != e["IDtitulaire"])
        if autres:
            morceaux.append(u"(pour %s)" % u", ".join(autres))
        if e["activites"]:
            morceaux.append(u"— %s" % u", ".join(sorted(acts.get(a, u"Activité %d" % a) for a in e["activites"])))
        if e["periodes"]:
            morceaux.append(u"— non couvert : %s" % u" ; ".join(
                u"du %s au %s%s" % (_fr(d), _fr(f), (u" [%s]" % n) if n else u"")
                for d, f, n in sorted(e["periodes"], key=lambda x: (x[0] or datetime.date.min))))
            morceaux.append(u"(%d participation(s), dont %d déjà facturée(s))" % (e["nb"], e["nb_facturees"]))
        if e["futures"]:
            morceaux.append(u"— à venir non couvert : %s" % u" ; ".join(
                u"du %s au %s%s (%d réservation(s), dont %d facturée(s) à l'avance)"
                % (_fr(d), _fr(f), (u" [%s]" % n) if n else u"", nb, nbp)
                for d, f, n, nb, nbp in sorted(e["futures"], key=lambda x: (x[0] or datetime.date.min))))
        morceaux.append(u"— %s" % u" ; ".join(e["motifs"]))
        e["texte"] = u" ".join(morceaux)
        if e["anterieures"] and not e["periodes"] and not e["futures"] and not e["integrite"] \
                and len(e["motifs"]) == len(e["anterieures"]):
            e["section"] = "non_facturee"
        elif e["futures"] and not e["periodes"] and not e["integrite"] and not e["anterieures"] \
                and len(e["motifs"]) <= 1:
            e["section"] = "future"
        else:
            e["section"] = "manquante"
        resultat.append(e)
    return resultat


def TexteAnomalies(propo, lignes_max=LIGNES_MAX):
    """Texte nominatif pour la boîte existante (aucune nouvelle fenêtre).

    Deux sections distinctes : adhésions actuellement manquantes, puis
    périodes futures non couvertes (facturation anticipée). L'absence de
    date de départ fixe est signalée explicitement.
    """
    synthese = SyntheseAnomalies(propo)
    if not synthese:
        return u"", synthese
    manquantes = [e for e in synthese if e["section"] == "manquante"]
    futures = [e for e in synthese if e["section"] == "future"]
    non_facturees = [e for e in synthese if e["section"] == "non_facturee"]
    lignes, restant = [], lignes_max
    for titre, liste in ((u"ADHÉSIONS MANQUANTES (participations passées) :", manquantes),
                         (u"PÉRIODES FUTURES NON COUVERTES (facturation anticipée, rien n'est encore dû) :", futures),
                         (u"COTISATIONS ANTÉRIEURES NON FACTURÉES (jamais intégrées automatiquement) :",
                          non_facturees)):
        if not liste:
            continue
        lignes.append(titre)
        lignes.extend(u"• " + e["texte"] for e in liste[:max(restant, 0)])
        restant -= len(liste)
        lignes.append(u"")
    if len(synthese) > lignes_max:
        lignes.append(u"… et %d autre(s) personne(s), enregistrée(s) dans l'historique si vous poursuivez."
                      % (len(synthese) - lignes_max))
    source = {"parametre": u"date saisie dans le type d'adhésion",
              "periode_unite": u"début de la période de l'unité de cotisation, par défaut",
              "annee_civile": u"1er janvier, par défaut"}.get(propo.get("source_debut_controle"), u"")
    entete = u"Adhésions à régulariser : %d personne(s). Contrôle depuis le %s (%s)." % (
        len(synthese), _fr(propo.get("debut_controle")), source)
    if propo.get("source_debut_controle") not in (None, "parametre"):
        entete += (u"\nATTENTION : aucune date de départ fixe n'est saisie dans le type d'adhésion ; "
                   u"les participations antérieures au %s ne sont pas contrôlées et une anomalie plus "
                   u"ancienne peut ne plus apparaître." % _fr(propo.get("debut_controle")))
    if propo.get("erreur_debut_controle"):
        entete += u"\nATTENTION : date de départ du contrôle illisible ou en double dans le type d'adhésion."
    return entete + u"\n\n" + u"\n".join(lignes).rstrip(), synthese


# ---------------------------------------------------------------- L7 : liste de facturation

# Catégories distinctes de l'indicateur « Adhésion à régulariser », dans
# l'ordre d'affichage. 'grave' : la couverture elle-même fait défaut ou
# doit être vérifiée ; sinon la couverture existe et seul le suivi
# (facturation, règlement, anticipation) est à faire.
CATEGORIES_INDICATEUR = (
    ("manquante", u"manquante", True),
    ("expiree", u"expirée", True),
    ("a_verifier", u"à vérifier", True),
    ("integrite", u"anomalie d'intégrité", True),
    ("non_facturee", u"non facturée", False),
    ("non_reglee", u"non réglée", False),
    ("anticipee", u"période facturée à l'avance non couverte", False),
)
LIBELLES_INDICATEUR = {c: l for c, l, _g in CATEGORIES_INDICATEUR}
_ORDRE_INDICATEUR = {c: i for i, (c, _l, _g) in enumerate(CATEGORIES_INDICATEUR)}
_GRAVES = {c for c, _l, g in CATEGORIES_INDICATEUR if g}


def _categories_synthese(e):
    """Catégories d'une entrée de SyntheseAnomalies (une personne)."""
    cats = set()
    for statut in e.get("statuts", ()):
        if statut == C.EXPIREE:
            cats.add("expiree")
        elif statut in (C.ABSENTE, C.A_VENIR):
            cats.add("manquante")
        else:
            cats.add("a_verifier")
    if any(m != "premiere_participation_anterieure" for m in e.get("verifier", ())):
        cats.add("a_verifier")
    if e.get("integrite"):
        cats.add("integrite")
    if e.get("anterieures"):
        cats.add("non_facturee")
    if e.get("futures") and not cats:
        cats.add("anticipee")
    return cats


def IndicateursFacturation(controle, comptes):
    """L7 : indicateur « Adhésion à régulariser » de la liste de facturation.

    `controle` : résultat du contrôle de lot déjà calculé avant l'aperçu
    (DLG_Factures_generation._controle_cotisations, moteur commun) ;
    `comptes` : {IDcompte_payeur: dictCompte de UTILS_Facturation}.
    Aucune lecture en base, aucune connexion : uniquement le contrôle existant.

    Retour {IDcompte_payeur: {'categories': [...], 'grave': bool,
    'personnes': [{'IDindividu', 'nom', 'categories'}], 'texte': str}}.
    Une seule entrée par personne et par compte (catégories fusionnées).
    """
    resultat = {}
    if not controle:
        return resultat
    comptes = comptes or {}
    if controle.get("statut") == "indisponible":
        for IDcp in comptes:
            resultat[IDcp] = {"categories": ["indisponible"], "grave": True, "personnes": [],
                              "texte": u"Contrôle des adhésions indisponible"}
        return resultat
    familles_comptes = {}
    for IDcp, d in comptes.items():
        fam = (d or {}).get("IDfamille")
        if fam is not None:
            familles_comptes.setdefault(fam, set()).add(IDcp)

    def cibles(comptes_payeurs, familles):
        c = {cp for cp in (comptes_payeurs or ()) if cp in comptes}
        if not c:
            for fam in familles or ():
                c |= familles_comptes.get(fam, set())
        return c

    personnes = {}   # (IDcompte_payeur, IDindividu) -> entrée

    def ajouter(IDcp, IDindividu, nom, cats):
        cle = (IDcp, IDindividu)
        p = personnes.setdefault(cle, {"IDindividu": IDindividu, "nom": nom, "categories": set()})
        p["categories"] |= set(cats)

    prestations_du_lot = {}
    for IDcp, d in comptes.items():
        prestations_du_lot[IDcp] = set((d or {}).get("listeIDprestations") or ())
    noms = {}
    for e in controle.get("synthese") or []:
        noms[e["IDtitulaire"]] = e["nom"]
        cats = _categories_synthese(e)
        if not cats:
            continue
        for IDcp in cibles(e.get("comptes_payeurs"), e.get("familles")):
            # Une ancienne cotisation non facturée intégrée à CE lot n'est plus à régulariser.
            cats_cp = set(cats)
            if "non_facturee" in cats_cp and e.get("anterieures") and all(
                    c["IDprestation"] in prestations_du_lot[IDcp] for c in e["anterieures"]):
                cats_cp.discard("non_facturee")
            if cats_cp:
                ajouter(IDcp, e["IDtitulaire"], e["nom"], cats_cp)
    for f in controle.get("financier") or []:
        cat = "non_reglee" if f["etat"] == C.FACTUREE_NON_REGLEE else "non_facturee"
        for IDcp in cibles(f.get("comptes_payeurs"), f.get("familles")):
            if cat == "non_facturee" and f.get("IDprestation") in prestations_du_lot[IDcp]:
                continue   # facturée dans ce lot
            for ind in f.get("individus") or ():
                ajouter(IDcp, ind, noms.get(ind) or (controle.get("noms") or {}).get(ind)
                        or u"Individu n°%d" % ind, [cat])
    for (IDcp, _ind), p in personnes.items():
        r = resultat.setdefault(IDcp, {"categories": set(), "personnes": []})
        r["categories"] |= p["categories"]
        r["personnes"].append(p)
    for IDcp, r in resultat.items():
        r["categories"] = sorted(r["categories"], key=_ORDRE_INDICATEUR.get)
        r["grave"] = bool(set(r["categories"]) & _GRAVES)
        r["personnes"].sort(key=lambda p: (p["nom"] or u"", p["IDindividu"] or 0))
        for p in r["personnes"]:
            p["categories"] = sorted(p["categories"], key=_ORDRE_INDICATEUR.get)
        r["texte"] = u" ; ".join(u"%s : %s" % (p["nom"], u", ".join(LIBELLES_INDICATEUR[c] for c in p["categories"]))
                                 for p in r["personnes"])
    return resultat


def Empreinte(propositions):
    """Cliché de proposition : vérifié intégralement avant la moindre écriture."""
    return tuple(sorted((
        int(p["IDindividu"]), int(p["IDtitulaire"]),
        int(p["IDcompte_payeur"]), str(p["date_debut"]),
        str(p["date_fin"]), str(p["date_prestation"]),
        p["participation"]["source"], int(p["participation"]["id"]),
        str(p["montant"]), int(p["IDtype_cotisation"]),
        str(p.get("IDunite_cotisation")), str(p.get("categorie"))
    ) for p in propositions))


def CleProposition(p):
    """Identifiant d'une proposition pour la sélection humaine."""
    return (int(p["IDtitulaire"]), str(p["date_debut"]))


def Executer(proposition_validee, liste_activites=None, IDcompte_payeur=None,
             IDutilisateur=None, confirmation=False, selection_titulaires=None,
             selection_propositions=None):
    """Applique uniquement un cliché confirmé. Une variation => STOP sans écriture.

    Les contrôles dans CreerAdhesion sont refaits sous verrou transactionnel.
    Aucun retour ne doit être masqué : des créations partielles exigent
    un nouveau contrôle avant tout aperçu ou émission de facture.
    """
    if confirmation is not True:
        raise ValueError(u"Création financière refusée sans confirmation explicite.")
    if not isinstance(proposition_validee, dict):
        raise ValueError("Proposition de facturation absente")
    debut, fin, jour, _limite = _fenetre(
        proposition_validee["date_debut"], proposition_validee["date_fin"],
        proposition_validee["date_reference"])
    source_activites = (liste_activites if liste_activites is not None else
                        proposition_validee.get("activites", []))
    source_payeur = (IDcompte_payeur if IDcompte_payeur is not None else
                     proposition_validee.get("IDcompte_payeur"))
    actuel = Proposer(debut, fin, jour, source_activites, source_payeur)
    if (Empreinte(actuel["propositions"]) != Empreinte(proposition_validee["propositions"])
            or actuel["a_verifier"] != proposition_validee["a_verifier"]
            or actuel.get("mode") != proposition_validee.get("mode")):
        raise ValueError(u"Les participations ou les cotisations ont changé : recalcul de l'aperçu obligatoire.")
    if actuel["propositions"]:
        # Le type et son nom viennent du paramétrage ; dates, unité et tarif
        # de chaque proposition (periode_imposee), dans les deux modes.
        noms_types = dict(A._lire("SELECT IDtype_cotisation, nom FROM types_cotisations;"))
        config = {"IDtype_cotisation": actuel["IDtype_creation"],
                  "nom_type": noms_types.get(actuel["IDtype_creation"], u""),
                  "label_prestation": None, "nom_unite": None, "IDunite_cotisation": None,
                  "montant": None, "duree": None}
    if selection_propositions is not None:
        cles_proposees = {CleProposition(p) for p in actuel["propositions"]}
        cles = {(int(t), str(d)) for t, d in selection_propositions}
        if not cles.issubset(cles_proposees):
            raise ValueError(u"La selection des cotisations ne correspond plus a l'apercu.")
        retenues = [p for p in actuel["propositions"] if CleProposition(p) in cles]
        selection_titulaires = sorted({int(p["IDtitulaire"]) for p in retenues})
    else:
        retenues = None
    # Le choix de l'operateur est une liste de titulaires, et non une
    # autorisation globale de facturer toutes les cotisations proposees.
    # Absence de selection = compatibilite avec les anciens appelants.
    titulaires_proposes = {int(p["IDtitulaire"]) for p in actuel["propositions"]}
    if selection_titulaires is None:
        selection = titulaires_proposes
    else:
        selection = {int(identifiant) for identifiant in selection_titulaires}
        if not selection.issubset(titulaires_proposes):
            raise ValueError(u"La selection des cotisations ne correspond plus a l'apercu.")
    resultats = []
    for p in actuel["propositions"]:
        if int(p["IDtitulaire"]) not in selection:
            continue
        if retenues is not None and p not in retenues:
            continue
        creation = A.CreerAdhesion(
            p["IDindividu"], p["participation"], config,
            periode_imposee=p.get("periode"),
            date_reference=jour, IDutilisateur=IDutilisateur,
            date_prestation=p["date_prestation"])
        resultats.append(creation)
        if creation["statut"] not in (A.STATUT_CREE, A.STATUT_RIEN):
            # Les créations précédentes, déjà validées, sont signalées :
            # jamais de réussite trompeuse ; l'opérateur doit relire.
            break
    return resultats


def AuditerCotisationsAnticipees(date_reference=None, lire=None):
    """Inventaire strict en lecture seule ; aucun appel de régularisation.

    Le lecteur optionnel sert à auditer une copie explicitement ouverte en
    lecture seule (outil tools/auditer_cotisations_rc7.py). Sans lecteur,
    conservation de l'API historique ; la connexion Noethys est fermée même
    en erreur. L'outil autonome est recommandé pour ne lire aucun profil réel.
    """
    from Utils.UTILS_Audit_cotisations import ConstruireInventaire
    jour = date_reference if date_reference is not None else datetime.date.today()
    if lire is not None:
        return ConstruireInventaire(lire, jour)["lignes"]
    DB = A.GestionDB.DB()
    try:
        if getattr(DB, "echec", 0):
            raise RuntimeError("Connexion impossible : audit interrompu")
        def lecteur(req):
            if DB.ExecuterReq(req) != 1:
                raise RuntimeError("Erreur SQL : audit interrompu, aucun résultat valide")
            return DB.ResultatReq()
        return ConstruireInventaire(lecteur, jour)["lignes"]
    finally:
        DB.Close()


