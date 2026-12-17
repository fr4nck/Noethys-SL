#!/usr/bin/env python
# -*- coding: utf-8 -*-
#------------------------------------------------------------------------
# Application :    Noethys, gestion multi-activités
# Site internet :  www.noethys.com
# Auteur:           Ivan LUCAS
# Copyright:       (c) 2010-11 Ivan LUCAS
# Licence:         Licence GNU GPL
#------------------------------------------------------------------------
# Noethys-SL L6 (14/12/2026) : la liste native s'appuie EXCLUSIVEMENT sur le
# moteur commun (Utils.UTILS_Adhesions_couverture), comme la facturation et
# Connecthys. Signature et format de retour conservés.
#  - l'adhésion individuelle d'un enfant ne couvre plus toute sa famille ;
#  - une adhésion qui expire bientôt n'est plus comptée comme manquante ;
#  - adhésions familiales, de structure et d'autres activités reconnues ;
#  - anomalies historiques conservées dans le périmètre de contrôle ;
#  - anomalies d'intégrité identifiées à part (clé "integrite") ;
#  - aucune donnée réparée, aucun doublon.


import Chemins
from Utils.UTILS_Traduction import _
import GestionDB
import datetime

from Utils import UTILS_Titulaires


def DateEngEnDateDD(dateEng):
    return datetime.date(int(dateEng[:4]), int(dateEng[5:7]), int(dateEng[8:10]))


def _fr(d):
    return d.strftime("%d/%m/%Y") if d else u"?"


# Dernière panne de lecture (None si la dernière liste a été calculée).
DERNIERE_ERREUR = None

_ORDRE_VALIDE = {"ok": 0, "attention": 1, "pasok": 2}


def _precision(statut, cotisation, historique, sans_frequentation=None, familles=False):
    """Précision lisible ajoutée au libellé (absence, expiration, à venir...).
    `familles` (L7) : précision factuelle seulement (dates de l'adhésion),
    jamais de décompte de participations présenté comme une dette."""
    from Utils import UTILS_Adhesions_couverture as C
    morceaux = []
    if statut == C.EXPIREE and cotisation:
        morceaux.append(_(u"expirée le %s") % _fr(cotisation["date_fin"]))
    elif statut == C.A_VENIR and cotisation:
        morceaux.append(_(u"commence le %s") % _fr(cotisation["date_debut"]))
    elif statut == C.INDETERMINEE:
        morceaux.append(_(u"à vérifier"))
    if familles:
        return u", ".join(morceaux)
    if sans_frequentation:
        morceaux.append(_(u"inscription active sans fréquentation depuis le %s") % _fr(sans_frequentation))
    if historique:
        dates = [h["date"] for h in historique if h["date"]]
        if dates:
            morceaux.append(_(u"%d participation(s) non couverte(s) du %s au %s")
                            % (len(historique), _fr(min(dates)), _fr(max(dates))))
    return u", ".join(morceaux)


def NomAffiche(noms, IDindividu):
    """RC12.1 (A3) : nom à afficher pour un individu dans un libellé d'adhésion.
    Prénom s'il existe ; sinon le nom (personne morale, section associative,
    individu saisi sans prénom) ; en dernier recours « individu n°X ».
    Jamais de libellé incomplet du type « Adhésion annuelle de  »."""
    nom, prenom = noms.get(IDindividu, (u"", u"")) if IDindividu is not None else (u"", u"")
    qui = (prenom or u"").strip() or (nom or u"").strip()
    if not qui and IDindividu is not None:
        qui = _(u"individu n°%d") % IDindividu
    return qui


def Entrees(situation, destinataire="interne"):
    """Entrées dédoublonnées par (famille, type, individu ou None si familial),
    au format historique :
    (IDfamille, IDtype_cotisation, nom, type, prenom, IDindividu, valide, label).
    'pasok' = manquante (absente, expirée, à venir, à vérifier ou anomalie
    historique) ; 'attention' = valable mais expire bientôt ; 'ok' sinon.
    L7 : une inscription active sans aucune fréquentation est signalée comme
    telle (distincte des anomalies liées à des participations).
    `destinataire="familles"` : seulement ce qui peut être montré aux familles
    (VisibleFamilles), libellés factuels."""
    from Utils import UTILS_Adhesions_couverture as C
    familles = destinataire == "familles"
    types = situation["parametrage"]["types"] if situation["parametrage"] else {}
    noms = situation["noms"]
    entrees = {}
    for l in situation["lignes"]:
        if familles and not C.VisibleFamilles(l):
            continue
        if l["statut"] in C.STATUTS_ANOMALIE or l["historique"]:
            valide = "pasok"
        elif l["expiration_proche"]:
            valide = "attention"
        else:
            valide = "ok"
        prenom = noms.get(l["IDindividu"], (u"", u""))[1]
        for IDtype in l["types"]:
            t = types.get(IDtype) or {}
            genre = t.get("type")
            ind = None if genre == "famille" else l["IDindividu"]
            cle = (l["IDfamille"], IDtype, ind)
            e = entrees.setdefault(cle, {"IDfamille": l["IDfamille"], "IDtype": IDtype, "nom": t.get("nom") or u"",
                                         "type": genre, "prenom": prenom if ind is not None else None,
                                         "qui": NomAffiche(noms, ind) if ind is not None else None,
                                         "IDindividu": ind, "valide": "ok", "statut": None, "cotisation": None,
                                         "historique": [], "fin": None, "sans_frequentation": None})
            if valide == "pasok":
                # Toutes les lignes en anomalie sans fréquentation -> marqueur ;
                # une seule ligne fréquentée suffit à l'ôter.
                sf = C.SansFrequentation(l)
                e["sans_frequentation"] = sf if e["sans_frequentation"] is None else (e["sans_frequentation"] and sf)
            if l["historique"]:
                e["historique"].extend(l["historique"])
            if _ORDRE_VALIDE[valide] > _ORDRE_VALIDE[e["valide"]]:
                e["valide"] = valide
            if l["statut"] in C.STATUTS_ANOMALIE and e["statut"] is None:
                e["statut"], e["cotisation"] = l["statut"], l["cotisation"]
            if valide == "attention" and l["cotisation"]:
                e["fin"] = l["cotisation"]["date_fin"]
    resultat = {}
    for cle, e in entrees.items():
        if e["type"] == "famille" or e["IDindividu"] is None:
            label = e["nom"]
        else:
            label = _(u"%s de %s") % (e["nom"], e["qui"])
        if e["valide"] == "pasok":
            precision = _precision(e["statut"], e["cotisation"], e["historique"],
                                   situation.get("debut_controle") if e["sans_frequentation"] else None,
                                   familles=familles)
        elif e["valide"] == "attention":
            precision = _(u"expire le %s") % _fr(e["fin"])
        else:
            precision = u""
        if precision:
            label = u"%s (%s)" % (label, precision)
        resultat[cle] = (e["IDfamille"], e["IDtype"], e["nom"], e["type"], e["prenom"], e["IDindividu"],
                         e["valide"], label)
    return resultat


def LibellesIntegrite(situation):
    """{IDfamille: [libellés]} des anomalies d'intégrité (jamais réparées)."""
    types = situation["parametrage"]["types"] if situation["parametrage"] else {}
    noms = situation["noms"]
    resultat = {}
    for i in situation["integrite"]:
        if i["IDfamille"] is not None:
            fam = i["IDfamille"]
        else:
            # Une seule ligne par anomalie (pas de doublon entre familles).
            fam = min(situation["familles_individus"].get(i["IDindividu"], ()) or [None])
        nom_type = (types.get(i.get("IDtype_cotisation")) or {}).get("nom") or _(u"Adhésion")
        qui = NomAffiche(noms, i["IDindividu"]) if i["IDindividu"] else u""
        label = _(u"%s n°%d%s : prestation n°%d introuvable") % (
            nom_type, i["IDcotisation"], (_(u" de %s") % qui) if qui else u"", i["IDprestation"])
        resultat.setdefault(fam, []).append(label)
    return resultat


def GetListeCotisationsManquantes(dateReference=None, listeActivites=None, presents=None, concernes=False,
                                  destinataire="interne"):
    """`destinataire="familles"` (L7) pour tout ce qui est vu par les familles
    (champs de fusion des courriers et courriels, Connecthys) : aucune anomalie
    d'intégrité, aucune situation « à vérifier », aucune inscription sans
    fréquentation, aucune anomalie seulement passée ; libellés factuels."""
    if dateReference == None :
        dateReference = datetime.date.today()
    from Utils import UTILS_Adhesions_couverture as C
    global DERNIERE_ERREUR
    DERNIERE_ERREUR = None
    try :
        situation = C.SituationAdhesionsInscrits(dateReference, activites=listeActivites, presents=presents)
    except Exception as erreur :
        # Jamais bloquant (facturation, PDF, champs de fusion, synchronisation) :
        # comme l'ancienne liste, une lecture impossible ne lève pas d'exception ;
        # la panne est mémorisée pour que la fenêtre de liste l'affiche.
        import traceback
        traceback.print_exc()
        DERNIERE_ERREUR = u"%s" % erreur
        return {}
    dictDonnees = Entrees(situation, destinataire)
    # Les anomalies techniques d'intégrité ne sont jamais exposées aux familles.
    integrite = {} if destinataire == "familles" else LibellesIntegrite(situation)

    # Répartition par famille
    dictCotisations = {}
    for key, valeurs in dictDonnees.items() :
        dictCotisations.setdefault(valeurs[0], []).append(valeurs)
    for IDfamille in integrite :
        dictCotisations.setdefault(IDfamille, [])

    # Formatage des données
    dictFinal = {}
    titulaires = UTILS_Titulaires.GetTitulaires()
    for IDfamille, listeTemp in dictCotisations.items() :
        listeTemp.sort(key=lambda v: (v[2] or u"", v[4] or u"", v[1], v[5] or 0))
        if IDfamille != None and IDfamille in titulaires :
            nomTitulaires = titulaires[IDfamille]["titulairesSansCivilite"]
        else :
            nomTitulaires = _(u"Aucun titulaire")
        listeCotisations = []
        listeDetailCotisations = []
        for cotisation in listeTemp :
            labelCotisation = cotisation[7]
            # Seules les adhésions MANQUANTES sont comptées ('attention' =
            # valable mais expire bientôt : jamais manquante).
            if cotisation[6] == "pasok" and labelCotisation not in listeCotisations :
                listeCotisations.append(labelCotisation)
                listeDetailCotisations.append(cotisation)
        texteCotisations = ", ".join(listeCotisations)
        anomalies = integrite.get(IDfamille, [])

        if concernes == False or (concernes == True and (len(listeCotisations) > 0 or len(anomalies) > 0)) :
            dictFinal[IDfamille] = {"titulaires" : nomTitulaires, "cotisations" : texteCotisations,
                                    "nbre" : len(listeCotisations), "liste" : listeDetailCotisations,
                                    "integrite" : anomalies}

    return dictFinal




if __name__ == '__main__':
    print(GetListeCotisationsManquantes(dateReference=datetime.date(2012, 11, 16), listeActivites=None, presents=None, concernes=False))
