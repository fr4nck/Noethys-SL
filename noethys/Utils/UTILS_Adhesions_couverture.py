# -*- coding: utf-8 -*-
"""Règles communes de couverture des adhésions (lot L1, lecture seule).

Source unique destinée à la facturation, à Connecthys et aux listes natives
(plan docs/dev/PLAN_CORRECTION_ADHESIONS_2026-12-14.md). Aucune écriture.

Règles (décision PMSL du 14/12/2026, générique pour toute association) :
- une participation (consommation 'reservation'/'present', ou prestation
  'consommation' sans consommation le même jour) sur une activité soumise
  (table cotisations_activites) est COUVERTE si une cotisation d'un type exigé
  pour cette activité est valide À LA DATE DE LA PARTICIPATION (bornes
  incluses), portée par :
    * l'individu lui-même (type 'individu') ;
    * la famille du payeur (type 'famille') ;
    * la personne morale titulaire de la famille du payeur (type 'individu').
  Une cotisation individuelle d'un autre membre ne couvre jamais l'individu.
- sinon : 'expiree' (une cotisation exigée du même porteur a pris fin avant),
  'a_venir' (elle commence après), 'absente' (aucune), ou 'indeterminee'
  (titulaire ambigu, dates illisibles).
- l'état financier (facturée, réglée) est SÉPARÉ de la couverture.
- les périodes de validité viennent du paramétrage existant
  (unites_cotisations à dates fixes, ou durée glissante) : aucune date ni
  aucun montant n'est inscrit dans ce module.

Performance (BUG-007) : une seule connexion de lecture par appel et un
nombre CONSTANT de SELECT, indépendant du nombre de participations ; le
classement est fait en mémoire.
"""
import datetime

from Utils import UTILS_Adhesions as A

ETATS_PARTICIPATION = ("reservation", "present")
CIVILITES_PERSONNE_MORALE = (6, 7, 8, 9)

COUVERTE = "couverte"
EXPIREE = "expiree"
A_VENIR = "a_venir"
ABSENTE = "absente"
INDETERMINEE = "indeterminee"
NON_SOUMISE = "non_soumise"
STATUTS_ANOMALIE = (ABSENTE, EXPIREE, A_VENIR, INDETERMINEE)

SANS_PRESTATION = "sans_prestation"
NON_FACTUREE = "non_facturee"
FACTUREE_NON_REGLEE = "facturee_non_reglee"
REGLEE = "reglee"
GRATUITE = "gratuite"
PRESTATION_INTROUVABLE = "prestation_introuvable"


# ---------------------------------------------------------------- lecture

class _Session(object):
    """Une connexion de lecture (pooling=False) ouverte une fois, comptée."""

    def __init__(self, lire=None):
        self._lire_externe = lire
        self._DB = None
        self.nb_select = 0

    def __enter__(self):
        if self._lire_externe is None:
            self._DB = A.GestionDB.DB(pooling=False)
        return self

    def __exit__(self, *exc):
        if self._DB is not None:
            self._DB.Close()
            self._DB = None

    def lire(self, req):
        self.nb_select += 1
        if self._lire_externe is not None:
            return list(self._lire_externe(req))
        return list(A._lire_sur_connexion(self._DB, req))


def _texte_date(valeur):
    d = _date_ou_none(valeur)
    if d is None:
        raise ValueError(u"Date invalide : %r" % (valeur,))
    return str(d)


def _date_ou_none(valeur):
    try:
        return A._en_date(valeur)
    except (TypeError, ValueError, IndexError):
        return None


def _filtre_ids(colonne, ids):
    if ids is None:
        return ""
    ids = [int(x) for x in ids]
    if not ids:
        return " AND 1=0"
    return " AND %s IN %s" % (colonne, A._liste_sql(ids))


# ---------------------------------------------------------------- paramétrage

def LireParametrage(session):
    """Types exigés par activité, types, unités, personnes morales (4 SELECT)."""
    exiges = {}
    for IDactivite, IDtype in session.lire(
            "SELECT IDactivite, IDtype_cotisation FROM cotisations_activites;"):
        if IDactivite is not None and IDtype is not None:
            exiges.setdefault(int(IDactivite), set()).add(int(IDtype))
    types = {}
    for IDtype, nom, genre, carte, defaut in session.lire(
            "SELECT IDtype_cotisation, nom, type, carte, defaut FROM types_cotisations;"):
        types[int(IDtype)] = {"nom": nom, "type": genre, "carte": carte, "defaut": defaut}
    unites = []
    for (IDunite, IDtype, nom, montant, defaut, duree, debut, fin, label) in session.lire(
            "SELECT IDunite_cotisation, IDtype_cotisation, nom, montant, defaut, duree, "
            "date_debut, date_fin, label_prestation FROM unites_cotisations;"):
        unites.append({"IDunite_cotisation": int(IDunite),
                       "IDtype_cotisation": int(IDtype) if IDtype is not None else None,
                       "nom": nom, "montant": float(montant) if montant is not None else None,
                       "defaut": defaut, "duree": duree or None,
                       "date_debut": _date_ou_none(debut), "date_fin": _date_ou_none(fin),
                       "label_prestation": label or None})
    morales = {}
    for IDfamille, IDindividu in session.lire(
            "SELECT r.IDfamille, r.IDindividu FROM rattachements r "
            "JOIN individus i ON i.IDindividu = r.IDindividu "
            "WHERE r.titulaire = 1 AND i.IDcivilite IN %s;" % A._liste_sql(CIVILITES_PERSONNE_MORALE)):
        morales.setdefault(int(IDfamille), set()).add(int(IDindividu))
    return {"exiges": exiges, "types": types, "unites": unites, "morales": morales}


def UnitesPeriodes(parametrage, IDtype_cotisation):
    """Unités à dates fixes valides (début <= fin) d'un type."""
    return [u for u in parametrage["unites"]
            if u["IDtype_cotisation"] == IDtype_cotisation and u["date_debut"] is not None
            and u["date_fin"] is not None and u["date_debut"] <= u["date_fin"]]


def _cycle(u):
    return (u["date_debut"].month, u["date_debut"].day, u["date_fin"].month, u["date_fin"].day)


def UniteContenant(parametrage, IDtype_cotisation, date):
    """Unité à dates fixes dont la période contient `date` (bornes incluses).

    Plusieurs candidates (transition entre pratiques) : d'abord celles qui
    suivent le MÊME CYCLE que l'unité par défaut du type (mêmes jour et mois
    de début et de fin : saison 01/09-31/08, année civile...), puis l'unité
    par défaut, puis la période qui commence le plus tard, la plus courte,
    le plus petit identifiant (déterministe).
    Aucune : None (l'appelant signale 'unite_periode_absente')."""
    date = A._en_date(date)
    periodes = UnitesPeriodes(parametrage, IDtype_cotisation)
    candidates = [u for u in periodes if u["date_debut"] <= date <= u["date_fin"]]
    if not candidates:
        return None
    defauts_type = [u for u in periodes if u["defaut"] in (1, True, "1")]
    cycle = _cycle(defauts_type[0]) if len(defauts_type) == 1 else None
    return sorted(candidates, key=lambda u: (
        0 if cycle is not None and _cycle(u) == cycle else 1,
        0 if u["defaut"] in (1, True, "1") else 1,
        -u["date_debut"].toordinal(),
        (u["date_fin"] - u["date_debut"]).days,
        u["IDunite_cotisation"]))[0]


# ---------------------------------------------------------------- participations

def _lire_participations(session, depuis, jusqu_a, activites, IDcompte_payeur, individus):
    filtres = (_filtre_ids("c.IDactivite", activites) +
               _filtre_ids("c.IDindividu", individus) +
               (" AND c.IDcompte_payeur = %d" % int(IDcompte_payeur) if IDcompte_payeur is not None else ""))
    consos = session.lire(
        "SELECT c.IDconso, c.IDindividu, c.IDactivite, c.date, c.etat, c.IDcompte_payeur, "
        "cp.IDfamille, p.IDfacture, c.IDinscription, p.IDprestation, cp.IDcompte_payeur "
        "FROM consommations c "
        "LEFT JOIN inscriptions ins ON ins.IDinscription = c.IDinscription "
        "LEFT JOIN comptes_payeurs cp ON cp.IDcompte_payeur = COALESCE(c.IDcompte_payeur, ins.IDcompte_payeur) "
        "LEFT JOIN prestations p ON p.IDprestation = c.IDprestation "
        "WHERE c.IDindividu IS NOT NULL AND c.etat IN ('reservation', 'present') "
        "AND c.date >= '%s' AND c.date <= '%s'%s;" % (depuis, jusqu_a, filtres))
    filtres_p = filtres.replace("c.", "p.")
    prestas = session.lire(
        "SELECT p.IDprestation, p.IDindividu, p.IDactivite, p.date, p.IDcompte_payeur, "
        "cp.IDfamille, p.IDfacture "
        "FROM prestations p "
        "LEFT JOIN comptes_payeurs cp ON cp.IDcompte_payeur = p.IDcompte_payeur "
        "WHERE p.IDindividu IS NOT NULL AND p.categorie = 'consommation' "
        "AND p.date >= '%s' AND p.date <= '%s'%s "
        "AND NOT EXISTS (SELECT 1 FROM consommations c2 WHERE c2.IDindividu = p.IDindividu "
        "AND c2.IDactivite = p.IDactivite AND c2.date = p.date);" % (depuis, jusqu_a, filtres_p))
    resultat = []
    for IDconso, ind, act, date, etat, cp, fam, fac, insc, IDp, cp_resolu in consos:
        resultat.append({"source": "consommation", "id": int(IDconso), "IDindividu": int(ind),
                         "IDactivite": int(act) if act is not None else None,
                         "date": _date_ou_none(date), "etat": etat,
                         "IDcompte_payeur": int(cp) if cp is not None else None,
                         "IDfamille_payeur": int(fam) if fam is not None else None,
                         "IDfacture": int(fac) if fac is not None else None,
                         "IDinscription": int(insc) if insc is not None else None,
                         "avec_prestation": IDp is not None,
                         "IDcompte_payeur_resolu": int(cp_resolu) if cp_resolu is not None else None})
    for IDp, ind, act, date, cp, fam, fac in prestas:
        resultat.append({"source": "prestation", "id": int(IDp), "IDindividu": int(ind),
                         "IDactivite": int(act) if act is not None else None,
                         "date": _date_ou_none(date), "etat": None,
                         "IDcompte_payeur": int(cp) if cp is not None else None,
                         "IDfamille_payeur": int(fam) if fam is not None else None,
                         "IDfacture": int(fac) if fac is not None else None,
                         "IDinscription": None, "avec_prestation": True,
                         "IDcompte_payeur_resolu": int(cp) if (cp is not None and fam is not None) else None})
    # Payeur introuvable : l'unique famille de rattachement (comme
    # UTILS_Adhesions._resoudre_payeur) ; sinon payeur indéterminable.
    sans = sorted({p["IDindividu"] for p in resultat if p["IDfamille_payeur"] is None})
    if sans:
        candidats = {}
        for ind, cp, fam in session.lire(
                "SELECT r.IDindividu, cp.IDcompte_payeur, cp.IDfamille FROM rattachements r "
                "LEFT JOIN comptes_payeurs cp ON cp.IDfamille = r.IDfamille "
                "WHERE r.IDindividu IN %s;" % A._liste_sql(sans)):
            if cp is not None:
                candidats.setdefault(int(ind), []).append((int(cp), int(fam)))
        for p in resultat:
            if p["IDfamille_payeur"] is None:
                uniques = candidats.get(p["IDindividu"], [])
                if len(uniques) == 1:
                    p["IDcompte_payeur_resolu"], p["IDfamille_payeur"] = uniques[0]
    for p in resultat:
        p["payeur_indetermine"] = p["IDfamille_payeur"] is None
    return resultat


def _lire_cotisations(session, types_exiges):
    """Toutes les cotisations des types exigés (table de petite taille)."""
    if not types_exiges:
        return []
    lignes = session.lire(
        "SELECT IDcotisation, IDindividu, IDfamille, IDtype_cotisation, IDunite_cotisation, "
        "date_debut, date_fin, IDprestation FROM cotisations "
        "WHERE IDtype_cotisation IN %s;" % A._liste_sql(sorted(types_exiges)))
    return [{"IDcotisation": int(i), "IDindividu": int(ind) if ind is not None else None,
             "IDfamille": int(fam) if fam is not None else None, "IDtype_cotisation": int(t),
             "IDunite_cotisation": int(u) if u is not None else None,
             "date_debut": _date_ou_none(d), "date_fin": _date_ou_none(f),
             "IDprestation": int(p) if p is not None else None}
            for i, ind, fam, t, u, d, f, p in lignes]


# ---------------------------------------------------------------- classement

def _porteurs(participation, parametrage):
    """(cles de porteurs admissibles, motif d'indetermination)."""
    fam = participation["IDfamille_payeur"]
    cles = {("individu", participation["IDindividu"])}
    motif = None
    if fam is not None:
        cles.add(("famille", fam))
        morales = parametrage["morales"].get(fam, set())
        if len(morales) > 1:
            motif = "titulaire_ambigu"
        for m in morales:
            cles.add(("individu", m))
    return cles, motif


def _cle_cotisation(cot, parametrage):
    genre = (parametrage["types"].get(cot["IDtype_cotisation"]) or {}).get("type")
    if genre == "famille":
        # Une cotisation famille est portée par sa famille, jamais par un individu.
        return ("famille", cot["IDfamille"]) if cot["IDfamille"] is not None else None
    # Type individuel : porté par l'individu (une saisie avec IDfamille seul
    # n'est pas attribuable à un individu précis : ignorée, signalée en lecture).
    return ("individu", cot["IDindividu"]) if cot["IDindividu"] is not None else None


def ClasserParticipation(p, parametrage, index_cotisations):
    types = parametrage["exiges"].get(p["IDactivite"])
    if not types:
        return NON_SOUMISE, None, None
    if p["date"] is None:
        return INDETERMINEE, None, "date_participation_illisible"
    cles, motif = _porteurs(p, parametrage)
    candidats = [c for cle in cles for c in index_cotisations.get(cle, ())
                 if c["IDtype_cotisation"] in types]
    illisibles = False
    valides, passees, futures = [], [], []
    for c in candidats:
        if c["date_debut"] is None or c["date_fin"] is None or c["date_fin"] < c["date_debut"]:
            illisibles = True
            continue
        if c["date_debut"] <= p["date"] <= c["date_fin"]:
            valides.append(c)
        elif c["date_fin"] < p["date"]:
            passees.append(c)
        else:
            futures.append(c)
    if valides:
        return COUVERTE, sorted(valides, key=lambda c: (c["date_fin"], c["IDcotisation"]))[-1], None
    if motif:
        return INDETERMINEE, None, motif
    if illisibles:
        return INDETERMINEE, None, "dates_cotisation_illisibles"
    if passees:
        return EXPIREE, max(passees, key=lambda c: (c["date_fin"], c["IDcotisation"])), None
    if futures:
        return A_VENIR, min(futures, key=lambda c: (c["date_debut"], c["IDcotisation"])), None
    return ABSENTE, None, None


def _index(cotisations, parametrage):
    index = {}
    for c in cotisations:
        cle = _cle_cotisation(c, parametrage)
        if cle is not None:
            index.setdefault(cle, []).append(c)
    return index


def CouvertureParticipations(depuis, jusqu_a, activites=None, IDcompte_payeur=None,
                             individus=None, lire=None, avec_session=False):
    """Classe chaque participation à SA date. Lecture seule, SELECT constants.

    `depuis`/`jusqu_a` sont obligatoires : aucune borne n'est implicite ici
    (le périmètre historique est choisi par l'appelant).
    Retour : liste de dict (participation + 'statut', 'cotisation', 'motif').
    """
    depuis, jusqu_a = _texte_date(depuis), _texte_date(jusqu_a)
    if depuis > jusqu_a:
        raise ValueError(u"Période de contrôle incohérente.")
    with _Session(lire) as session:
        parametrage = LireParametrage(session)
        tous_types = set().union(*parametrage["exiges"].values()) if parametrage["exiges"] else set()
        participations = _lire_participations(session, depuis, jusqu_a, activites,
                                              IDcompte_payeur, individus)
        index = _index(_lire_cotisations(session, tous_types), parametrage)
        for p in participations:
            statut, cot, motif = ClasserParticipation(p, parametrage, index)
            p["statut"], p["cotisation"], p["motif"] = statut, cot, motif
        participations.sort(key=lambda p: (p["date"] or datetime.date.min, p["IDindividu"],
                                           p["source"], p["id"]))
        if avec_session:
            return participations, parametrage, session.nb_select
        return participations


# ---------------------------------------------------------------- anomalies

def _titulaire(p, parametrage):
    morales = parametrage["morales"].get(p["IDfamille_payeur"], set()) if p["IDfamille_payeur"] else set()
    if len(morales) == 1:
        return next(iter(morales))
    return p["IDindividu"]


def ModeCreation(parametrage, IDtype_creation=None):
    """'periode' si l'unité par défaut (unique) du type d'adhésion est à
    dates fixes (saison, année civile...) ; sinon 'duree' (comportement
    historique, unités glissantes). None si aucun type d'adhésion."""
    IDtype = IDtype_creation if IDtype_creation is not None else TypeCreation(parametrage)
    if IDtype is None:
        return None
    unites = [u for u in parametrage["unites"] if u["IDtype_cotisation"] == IDtype]
    defauts = [u for u in unites if u["defaut"] in (1, True, "1")]
    if len(defauts) == 1 and not defauts[0]["duree"] and defauts[0]["date_debut"] and defauts[0]["date_fin"]:
        return "periode"
    return "duree"


def UniteDuree(parametrage, IDtype_creation):
    """Unité à durée glissante du type : celle par défaut, sinon l'unique."""
    unites = [u for u in parametrage["unites"] if u["IDtype_cotisation"] == IDtype_creation and u["duree"]]
    defauts = [u for u in unites if u["defaut"] in (1, True, "1")]
    if len(defauts) == 1:
        return defauts[0]
    return unites[0] if len(unites) == 1 else None


def SoustraireDuree(date, duree):
    """Date - durée 'jX-mY-aZ' (inverse de UTILS_Adhesions.CalculerDateFin)."""
    import re
    from dateutil import relativedelta
    m = re.match(r"^j(\d+)-m(\d+)-a(\d+)$", str(duree or "").strip())
    if m is None:
        raise ValueError(u"Durée d'unité invalide : %r" % (duree,))
    j, mo, a = [int(x) for x in m.groups()]
    return A._en_date(date) - relativedelta.relativedelta(days=j, months=mo, years=a)


def ExerciceCotisations(parametrage, date_limite):
    """L5 (révision BUG-009) : exercice des cotisations d'un lot.

    - Mode « périodes » : période de l'unité à dates fixes contenant la
      dernière date facturable (saison, année civile... selon le paramétrage).
    - Mode « durée » : de (dernière date facturable - durée de l'unité)
      à la dernière date facturable.
    - Dernier recours (aucune unité exploitable) : année civile.
    Retour (debut, fin, source). Une facture de décembre préparée en janvier
    garde l'exercice de décembre (la date limite est min(fin, référence)).
    """
    date_limite = A._en_date(date_limite)
    IDtype = TypeCreation(parametrage)
    if IDtype is not None:
        if ModeCreation(parametrage, IDtype) == "periode":
            unite = UniteContenant(parametrage, IDtype, date_limite)
            if unite is not None:
                return unite["date_debut"], unite["date_fin"], "periode_unite"
        unite = UniteDuree(parametrage, IDtype)
        if unite is not None:
            return SoustraireDuree(date_limite, unite["duree"]), date_limite, "duree_unite"
    return datetime.date(date_limite.year, 1, 1), datetime.date(date_limite.year, 12, 31), "annee_civile"


def TypeCreation(parametrage):
    """Type d'adhésion par défaut (individuel, unique), sinon None."""
    defauts = [t for t, v in parametrage["types"].items()
               if v["type"] == "individu" and v["defaut"] in (1, True, "1")]
    return defauts[0] if len(defauts) == 1 else None


def AnomaliesAdhesion(depuis, jusqu_a, activites=None, IDcompte_payeur=None, individus=None,
                      IDtype_creation=None, lire=None, avec_session=False):
    """Regroupe les participations non couvertes par titulaire et par période due.

    Période due : unité à dates fixes du type de création contenant la date
    de la participation (une adhésion au plus par titulaire et par période) ;
    sans unité correspondante : période None et motif 'unite_periode_absente'
    si le type de création n'a que des unités à dates fixes.
    Les participations déjà facturées restent des anomalies (persistance).
    """
    participations, parametrage, nb = CouvertureParticipations(
        depuis, jusqu_a, activites, IDcompte_payeur, individus, lire=lire, avec_session=True)
    resultat = _Grouper(participations, parametrage, IDtype_creation)
    if avec_session:
        return resultat, nb
    return resultat


def _Grouper(participations, parametrage, IDtype_creation=None):
    """Mode « périodes » : un groupe par titulaire et par période d'unité.
    Mode « durée » : un groupe par titulaire (les durées successives sont
    calculées par le moteur de propositions)."""
    if IDtype_creation is None:
        IDtype_creation = TypeCreation(parametrage)
    a_duree = any(u["duree"] for u in parametrage["unites"]
                  if u["IDtype_cotisation"] == IDtype_creation)
    par_periodes = ModeCreation(parametrage, IDtype_creation) != "duree"
    groupes = {}
    for p in participations:
        if p["statut"] not in STATUTS_ANOMALIE:
            continue
        unite = UniteContenant(parametrage, IDtype_creation, p["date"]) \
            if (par_periodes and IDtype_creation is not None and p["date"] is not None) else None
        cle = (_titulaire(p, parametrage), unite["IDunite_cotisation"] if unite else None)
        g = groupes.get(cle)
        if g is None:
            g = groupes[cle] = {
                "IDtitulaire": cle[0], "unite": unite, "individus": set(), "activites": set(),
                "comptes_payeurs": set(), "familles": set(), "statuts": set(), "motifs": set(),
                "premiere": p["date"], "derniere": p["date"], "nb": 0, "nb_facturees": 0,
                "premiere_participation": p, "derniere_fin": None, "prochain_debut": None,
                "participations": []}
        cot = p.get("cotisation")
        if p["statut"] == EXPIREE and cot and cot["date_fin"] and \
                (g["derniere_fin"] is None or cot["date_fin"] > g["derniere_fin"]):
            g["derniere_fin"] = cot["date_fin"]
        if p["statut"] == A_VENIR and cot and cot["date_debut"] and \
                (g["prochain_debut"] is None or cot["date_debut"] < g["prochain_debut"]):
            g["prochain_debut"] = cot["date_debut"]
        g["participations"].append(p)
        g["individus"].add(p["IDindividu"])
        g["activites"].add(p["IDactivite"])
        payeur = p.get("IDcompte_payeur_resolu") or p["IDcompte_payeur"]
        if payeur is not None:
            g["comptes_payeurs"].add(payeur)
        if p["IDfamille_payeur"] is not None:
            g["familles"].add(p["IDfamille_payeur"])
        g["statuts"].add(p["statut"])
        if p["motif"]:
            g["motifs"].add(p["motif"])
        if p["date"] is not None:
            if g["premiere"] is None or p["date"] < g["premiere"]:
                g["premiere"], g["premiere_participation"] = p["date"], p
            if g["derniere"] is None or p["date"] > g["derniere"]:
                g["derniere"] = p["date"]
        g["nb"] += 1
        if p["IDfacture"] is not None:
            g["nb_facturees"] += 1
    resultat = []
    for g in groupes.values():
        if g["unite"] is None and IDtype_creation is not None and not a_duree:
            g["motifs"].add("unite_periode_absente")
        if IDtype_creation is None:
            g["motifs"].add("type_creation_indetermine")
        g["montant"] = g["unite"]["montant"] if g["unite"] else None
        g["statut"] = (INDETERMINEE if INDETERMINEE in g["statuts"] else
                       EXPIREE if EXPIREE in g["statuts"] else
                       A_VENIR if A_VENIR in g["statuts"] else ABSENTE)
        resultat.append(g)
    resultat.sort(key=lambda g: (g["premiere"] or datetime.date.min, g["IDtitulaire"]))
    return resultat


# ---------------------------------------------------------------- périmètre

CATEGORIE_DEBUT_CONTROLE = "noethys_sl_adhesions_controle"


def NomParametreDebutControle(IDtype_cotisation):
    return "type_%d_debut" % int(IDtype_cotisation)


def LireDebutControle(session, IDtype_cotisation):
    """Date de départ saisie dans la fenêtre du type (ou None).
    Retour (date, erreur) : une valeur multiple ou illisible n'est jamais
    devinée ; elle est signalée et le comportement par défaut s'applique."""
    if IDtype_cotisation is None:
        return None, None
    lignes = session.lire(
        "SELECT parametre FROM parametres WHERE categorie='%s' AND nom='%s';"
        % (CATEGORIE_DEBUT_CONTROLE, NomParametreDebutControle(IDtype_cotisation)))
    valeurs = [l[0] for l in lignes if l[0] not in (None, "")]
    if not valeurs:
        return None, None
    if len(set(valeurs)) > 1:
        return None, "debut_controle_ambigu"
    d = _date_ou_none(valeurs[0])
    if d is None:
        return None, "debut_controle_illisible"
    return d, None


def DebutControle(parametrage, IDtype_creation, debut_lot, date_parametree):
    """Début du contrôle historique d'un lot.

    - Date saisie dans le type d'adhésion : utilisée telle quelle, elle
      n'avance JAMAIS automatiquement (année, saison).
    - Sinon (comportement par défaut documenté) : début de la période de
      l'unité à dates fixes contenant le début du lot ; à défaut, début du
      lot moins la durée de l'unité glissante (L5) ; en dernier recours,
      1er janvier de l'année du début du lot.
    Retour (date, source) : 'parametre' | 'periode_unite' | 'duree_unite' | 'annee_civile'.
    """
    debut_lot = A._en_date(debut_lot)
    if date_parametree is not None:
        return date_parametree, "parametre"
    unite = UniteContenant(parametrage, IDtype_creation, debut_lot) if IDtype_creation else None
    if unite is not None:
        return unite["date_debut"], "periode_unite"
    unite = UniteDuree(parametrage, IDtype_creation) if IDtype_creation else None
    if unite is not None:
        return SoustraireDuree(debut_lot, unite["duree"]), "duree_unite"
    return datetime.date(debut_lot.year, 1, 1), "annee_civile"


def _lire_integrite(session, individus, familles, depuis, tous=False):
    """Adhésions dont la prestation liée n'existe plus (anomalie d'intégrité),
    limitées à celles encore valables depuis le début du contrôle.
    `tous` (L6, listes natives) : toutes les adhésions concernées, même sans
    fréquentation récente. Lecture seule : rien n'est réparé."""
    conditions = []
    if individus:
        conditions.append("k.IDindividu IN %s" % A._liste_sql(sorted(individus)))
    if familles:
        conditions.append("k.IDfamille IN %s" % A._liste_sql(sorted(familles)))
    if not conditions and not tous:
        return []
    lignes = session.lire(
        "SELECT k.IDcotisation, k.IDindividu, k.IDfamille, k.IDprestation, k.date_debut, k.date_fin, "
        "k.IDtype_cotisation "
        "FROM cotisations k LEFT JOIN prestations p ON p.IDprestation = k.IDprestation "
        "WHERE k.IDprestation IS NOT NULL AND p.IDprestation IS NULL "
        "AND (k.date_fin IS NULL OR k.date_fin >= '%s')%s;"
        % (depuis, (" AND (%s)" % " OR ".join(conditions)) if conditions else ""))
    return [{"IDcotisation": int(i), "IDindividu": int(ind) if ind is not None else None,
             "IDfamille": int(fam) if fam is not None else None, "IDprestation": int(p),
             "date_debut": _date_ou_none(d), "date_fin": _date_ou_none(f), "motif": "prestation_introuvable",
             "IDtype_cotisation": int(t) if t is not None else None}
            for i, ind, fam, p, d, f, t in lignes]


def _lire_anterieures_non_facturees(session, payeurs, debut_exercice):
    """Prestations 'cotisation' jamais facturées, datées avant l'exercice du
    lot, des comptes payeurs du lot, SANS borne inférieure : une dette non
    facturée ne disparaît jamais (changement d'année ou de saison, date de
    départ absente). Jamais intégrées automatiquement (BUG-009) : listées
    pour une régularisation explicite. Période verrouillée signalée."""
    if not payeurs:
        return []
    lignes = session.lire(
        "SELECT p.IDprestation, p.IDcompte_payeur, p.IDfamille, p.IDindividu, p.date, p.label, p.montant "
        "FROM prestations p WHERE p.categorie='cotisation' AND p.IDfacture IS NULL "
        "AND p.date < '%s' AND p.IDcompte_payeur IN %s;"
        % (debut_exercice, A._liste_sql(sorted(payeurs))))
    if not lignes:
        return []
    verrous = [(str(d)[:10], str(f)[:10]) for d, f, vp, vc in session.lire(
        "SELECT date_debut, date_fin, verrou_prestations, verrou_cotisations FROM periodes_gestion;")
        if vp == 1 or vc == 1]
    resultat = []
    for IDp, cp, fam, ind, date, label, montant in lignes:
        d = str(date)[:10]
        resultat.append({"IDprestation": int(IDp), "IDcompte_payeur": int(cp) if cp is not None else None,
                         "IDfamille": int(fam) if fam is not None else None,
                         "IDindividu": int(ind) if ind is not None else None,
                         "date": _date_ou_none(date), "label": label,
                         "montant": float(montant) if montant is not None else None,
                         "verrouillee": any(a <= d <= b for a, b in verrous)})
    return resultat


def ControleLot(debut_lot, fin_lot, activites_lot, IDcompte_payeur=None, lire=None, aujourd_hui=None,
                avec_futures=True):
    """Contrôle d'un lot de facturation sur UNE connexion, SELECT constants.

    1. Personnes facturées : participations du lot (activités cochées).
    2. Leur historique non couvert, du début de contrôle à la dernière date
       facturable (min(fin du lot, aujourd'hui)), sur TOUTES les activités
       soumises : une anomalie reste visible tant qu'elle n'est pas
       régularisée, que des factures aient été émises ou non.
    3. Anomalies d'intégrité (prestation d'adhésion introuvable).
    4. (L3) Participations FUTURES comprises dans la période facturée
       (facturation anticipée) : classées à part ('futures'), jamais
       confondues avec les adhésions actuellement manquantes.
    Aucune écriture.
    """
    debut_lot, fin_lot = A._en_date(debut_lot), A._en_date(fin_lot)
    jour = A._en_date(aujourd_hui) if aujourd_hui else datetime.date.today()
    limite = min(fin_lot, jour)
    jusqu_a = fin_lot if avec_futures else limite
    resultat = {"anomalies": [], "futures": [], "groupes": [], "integrite": [], "couvertes": set(),
                "cotisations_anterieures": [], "exercice": None, "financier": [], "comptes_individus": {},
                "non_couvertes": set(), "mode_creation": None, "IDtype_creation": None, "parametrage": None,
                "debut_controle": None, "source_debut_controle": None, "erreur_debut_controle": None,
                "limite": limite, "noms": {}, "activites_noms": {}, "nb_select": 0}
    with _Session(lire) as session:
        parametrage = LireParametrage(session)
        IDtype = TypeCreation(parametrage)
        resultat.update(mode_creation=ModeCreation(parametrage, IDtype), IDtype_creation=IDtype,
                        parametrage=parametrage)
        resultat["exercice"] = ExerciceCotisations(parametrage, limite)
        date_param, erreur = LireDebutControle(session, IDtype)
        debut, source = DebutControle(parametrage, IDtype, debut_lot, date_param)
        resultat.update(debut_controle=debut, source_debut_controle=source, erreur_debut_controle=erreur)
        if jusqu_a >= debut_lot:
            lot = _lire_participations(session, str(debut_lot), str(jusqu_a),
                                       activites_lot, IDcompte_payeur, None)
        else:
            lot = []
        individus = sorted({p["IDindividu"] for p in lot})
        if individus and jusqu_a >= debut:
            historique = _lire_participations(session, str(debut), str(jusqu_a), None, None, individus)
            tous_types = set().union(*parametrage["exiges"].values()) if parametrage["exiges"] else set()
            index = _index(_lire_cotisations(session, tous_types), parametrage)
            resultat["index_cotisations"] = index
            for p in historique:
                p["statut"], p["cotisation"], p["motif"] = ClasserParticipation(p, parametrage, index)
                cle = (p["source"], p["id"])
                if p["statut"] == COUVERTE:
                    resultat["couvertes"].add(cle)
                elif p["statut"] in STATUTS_ANOMALIE:
                    resultat["non_couvertes"].add(cle)
            groupes = _Grouper(historique, parametrage, IDtype)
            for g in groupes:
                g["passees"] = [p for p in g["participations"] if p["date"] is not None and p["date"] <= jour]
                g["a_venir"] = [p for p in g["participations"] if p["date"] is not None and p["date"] > jour]
            resultat["groupes"] = groupes
            resultat["anomalies"] = [g for g in groupes if g["passees"] or not g["a_venir"]]
            resultat["futures"] = [g for g in groupes if g["a_venir"] and not g["passees"]]
            familles = {p["IDfamille_payeur"] for p in historique if p["IDfamille_payeur"] is not None}
            porteurs = set(individus) | {m for f in familles for m in parametrage["morales"].get(f, ())}
            resultat["integrite"] = _lire_integrite(session, porteurs, familles, str(debut))
            payeurs = {p.get("IDcompte_payeur_resolu") or p["IDcompte_payeur"] for p in lot}
            payeurs.discard(None)
            resultat["cotisations_anterieures"] = _lire_anterieures_non_facturees(
                session, payeurs, str(resultat["exercice"][0]))
            # L7 : personnes du lot -> comptes payeurs (indicateur de la liste
            # de facturation, une seule alerte par personne et par compte).
            for p in lot:
                cp = p.get("IDcompte_payeur_resolu") or p["IDcompte_payeur"]
                if cp is not None:
                    resultat["comptes_individus"].setdefault(p["IDindividu"], set()).add(cp)
            # L7 : état financier des adhésions qui COUVRENT les participations
            # du lot (non facturée / facturée non réglée), même connexion,
            # 2 SELECT constants au plus. Couverture et paiement restent distincts.
            couvrantes = {}
            for p in historique:
                if p["statut"] != COUVERTE or not p["cotisation"] or p["date"] is None or p["date"] < debut_lot:
                    continue
                c = couvrantes.setdefault(p["cotisation"]["IDcotisation"], {
                    "cotisation": p["cotisation"], "individus": set(), "comptes_payeurs": set(), "familles": set()})
                c["individus"].add(p["IDindividu"])
                cp = p.get("IDcompte_payeur_resolu") or p["IDcompte_payeur"]
                if cp is not None:
                    c["comptes_payeurs"].add(cp)
                if p["IDfamille_payeur"] is not None:
                    c["familles"].add(p["IDfamille_payeur"])
            if couvrantes:
                etats = EtatFinancierAdhesions(sorted(couvrantes), lire=session.lire)
                for IDc, c in sorted(couvrantes.items()):
                    e = etats.get(IDc) or {}
                    if e.get("etat") in (NON_FACTUREE, FACTUREE_NON_REGLEE):
                        cot = c["cotisation"]
                        resultat["financier"].append({
                            "IDcotisation": IDc, "etat": e["etat"], "montant": e["montant"], "regle": e["regle"],
                            "IDfacture": e["IDfacture"], "IDprestation": cot["IDprestation"],
                            "IDtype_cotisation": cot["IDtype_cotisation"], "date_debut": cot["date_debut"],
                            "date_fin": cot["date_fin"], "individus": sorted(c["individus"]),
                            "comptes_payeurs": sorted(c["comptes_payeurs"]), "familles": sorted(c["familles"])})
            ids_anterieures = {c["IDindividu"] for c in resultat["cotisations_anterieures"] if c["IDindividu"]}
            ids = set(porteurs) | {g["IDtitulaire"] for g in groupes} | ids_anterieures
            ids |= {i["IDindividu"] for i in resultat["integrite"] if i["IDindividu"]}
            for ID, nom, prenom in session.lire(
                    "SELECT IDindividu, nom, prenom FROM individus WHERE IDindividu IN %s;" % A._liste_sql(sorted(ids))):
                resultat["noms"][int(ID)] = (u"%s %s" % (nom or u"", prenom or u"")).strip()
            acts = sorted({a for g in groupes for a in g["activites"] if a is not None})
            if acts:
                for ID, nom in session.lire("SELECT IDactivite, nom FROM activites WHERE IDactivite IN %s;"
                                            % A._liste_sql(acts)):
                    resultat["activites_noms"][int(ID)] = nom or (u"Activité %d" % int(ID))
        resultat["nb_select"] = session.nb_select
    return resultat


# ---------------------------------------------------------------- L6 : listes natives

DELAI_EXPIRATION_PROCHE = 15   # jours : seuil historique des listes natives (« attention »)
FIN_LECTURE = "9999-12-31"     # L7 : lecture sans borne de fin (réservations à venir)
STATUTS_ACTUELS_FAMILLES = (ABSENTE, EXPIREE, A_VENIR)


def SansFrequentation(ligne):
    """L7 : inscription active, statut non couvert, mais aucune participation
    (passée ou réservée) depuis le début du contrôle : situation administrative
    (inscription non clôturée ?), pas une anomalie liée à des participations."""
    return (ligne["statut"] in STATUTS_ANOMALIE and not ligne["historique"]
            and not ligne["dates"] and ligne.get("frequentation") is False)


def VisibleFamilles(ligne):
    """L7 : ce qui peut être présenté AUX FAMILLES (champs de fusion des
    courriers, Connecthys) : une adhésion actuellement absente, expirée ou
    pas encore commencée, pour un inscrit qui fréquente ou a réservé.
    Jamais : intégrité, situation à vérifier, inscription sans fréquentation,
    anomalie seulement passée (régularisation interne)."""
    if ligne["statut"] not in STATUTS_ACTUELS_FAMILLES or ligne.get("hors_inscription"):
        return False
    return not SansFrequentation(ligne)
_GRAVITE = {COUVERTE: 0, A_VENIR: 2, INDETERMINEE: 2, EXPIREE: 3, ABSENTE: 3}


def SituationAdhesionsInscrits(date_reference, activites=None, presents=None, familles=None,
                               individus=None, lire=None, delai=DELAI_EXPIRATION_PROCHE):
    """L6 : situation d'adhésion pour les listes natives (liste des
    cotisations manquantes, fiches famille et individu, listings).

    Règles communes (ClasserParticipation), PAR INDIVIDU et par activité
    soumise : l'adhésion individuelle d'un enfant ne couvre jamais son frère ;
    une adhésion familiale couvre la famille ; celle d'une structure (personne
    morale titulaire) couvre ses inscrits ; tout type exigé par l'activité
    convient, d'où qu'il ait été acquis. Dates de validité telles
    qu'enregistrées (civiles, saisons, glissantes).

    - Sans `presents` : inscrits actifs au `date_reference`, classés à cette
      date. Une adhésion valable qui expire dans `delai` jours sans
      renouvellement est signalée 'expiration_proche', JAMAIS manquante.
      S'y ajoutent les participations passées non couvertes depuis le début
      du contrôle configuré (DebutControle, comme la facturation) : une
      anomalie historique reste visible jusqu'à régularisation.
    - Avec `presents=(d1, d2)` : participations de la période, classées à
      LEUR date (mêmes dates que la facturation et Connecthys).
    - Anomalies d'intégrité (prestation d'adhésion introuvable) à part, même
      sans fréquentation récente. Aucune écriture, aucune réparation.

    Une ligne par (famille, individu, activité) : aucun doublon.
    """
    jour = A._en_date(date_reference)
    res = {"lignes": [], "integrite": [], "noms": {}, "familles_individus": {}, "parametrage": None,
           "debut_controle": None, "source_debut_controle": None, "erreur_debut_controle": None,
           "date_reference": jour, "presents": presents, "nb_select": 0}
    individus_demandes = None if individus is None else sorted({int(i) for i in individus})
    familles = None if familles is None else sorted({int(f) for f in familles})
    with _Session(lire) as session:
        parametrage = LireParametrage(session)
        res["parametrage"] = parametrage
        soumises = set(parametrage["exiges"])
        if activites:
            soumises &= {int(a) for a in activites}
        IDtype = TypeCreation(parametrage)
        date_param, erreur = LireDebutControle(session, IDtype)
        debut, source = DebutControle(parametrage, IDtype, jour, date_param)
        res.update(debut_controle=debut, source_debut_controle=source, erreur_debut_controle=erreur)
        individus_lus = individus_demandes
        if familles is not None and individus_lus is None:
            individus_lus = sorted({int(i) for (i,) in session.lire(
                "SELECT IDindividu FROM rattachements WHERE IDcategorie IN (1, 2)%s;"
                % _filtre_ids("IDfamille", familles)) if i is not None})
        lignes = {}

        def ligne(fam, ind, act):
            cle = (fam, ind, act)
            if cle not in lignes:
                lignes[cle] = {"IDfamille": fam, "IDindividu": ind, "IDactivite": act,
                               "types": sorted(parametrage["exiges"].get(act, ())),
                               "statut": None, "cotisation": None, "motif": None,
                               "expiration_proche": False, "dates": [], "historique": [],
                               "hors_inscription": False, "frequentation": None}
            return lignes[cle]

        def fusionner(l, statut, cot, motif):
            if l["statut"] is None or _GRAVITE[statut] > _GRAVITE[l["statut"]]:
                l["statut"], l["cotisation"], l["motif"] = statut, cot, motif

        if soumises:
            tous_types = set().union(*parametrage["exiges"].values())
            index = _index(_lire_cotisations(session, tous_types), parametrage)
            if presents is None:
                filtres = _filtre_ids("ins.IDactivite", sorted(soumises))
                if familles is not None:
                    filtres += _filtre_ids("ins.IDfamille", familles)
                if individus_demandes is not None:
                    filtres += _filtre_ids("ins.IDindividu", individus_demandes)
                for ind, fam, act, fam_cp in session.lire(
                        "SELECT ins.IDindividu, ins.IDfamille, ins.IDactivite, cp.IDfamille "
                        "FROM inscriptions ins "
                        "LEFT JOIN activites a ON a.IDactivite = ins.IDactivite "
                        "LEFT JOIN comptes_payeurs cp ON cp.IDcompte_payeur = ins.IDcompte_payeur "
                        "WHERE ins.statut = 'ok' AND ins.IDindividu IS NOT NULL "
                        "AND (ins.date_desinscription IS NULL OR ins.date_desinscription >= '%s') "
                        "AND (a.date_fin IS NULL OR a.date_fin >= '%s')%s;" % (jour, jour, filtres)):
                    fam = int(fam) if fam is not None else (int(fam_cp) if fam_cp is not None else None)
                    payeur = int(fam_cp) if fam_cp is not None else fam
                    p = {"IDindividu": int(ind), "IDactivite": int(act), "date": jour, "IDfamille_payeur": payeur}
                    statut, cot, motif = ClasserParticipation(p, parametrage, index)
                    l = ligne(fam, int(ind), int(act))
                    fusionner(l, statut, cot, motif)
                    if statut == COUVERTE and (cot["date_fin"] - jour).days <= delai:
                        # Renouvellement déjà saisi : pas d'alerte.
                        suite = dict(p, date=cot["date_fin"] + datetime.timedelta(days=1))
                        if ClasserParticipation(suite, parametrage, index)[0] != COUVERTE:
                            l["expiration_proche"] = True
                # Historique non couvert, dans le périmètre de contrôle configuré.
                # L7 : la même lecture (sans borne de fin) indique si l'inscrit a
                # fréquenté ou réservé l'activité depuis le début du contrôle :
                # une inscription active SANS fréquentation (souvent non clôturée)
                # n'est pas une anomalie liée à des participations.
                if jour >= debut:
                    par_individu_activite = {}
                    for cle, l in lignes.items():
                        par_individu_activite.setdefault((cle[1], cle[2]), l)
                    frequentes = set()
                    for p in _lire_participations(session, str(debut), FIN_LECTURE, sorted(soumises),
                                                  None, individus_lus):
                        if familles is not None and p["IDfamille_payeur"] not in familles:
                            continue
                        frequentes.add((p["IDindividu"], p["IDactivite"]))
                        if p["date"] is not None and p["date"] > jour:
                            continue   # réservation à venir : fréquentation, pas historique
                        statut, cot, motif = ClasserParticipation(p, parametrage, index)
                        if statut not in STATUTS_ANOMALIE:
                            continue
                        l = (lignes.get((p["IDfamille_payeur"], p["IDindividu"], p["IDactivite"]))
                             or par_individu_activite.get((p["IDindividu"], p["IDactivite"])))
                        if l is None:
                            l = ligne(p["IDfamille_payeur"], p["IDindividu"], p["IDactivite"])
                            l["hors_inscription"] = True
                            par_individu_activite[(p["IDindividu"], p["IDactivite"])] = l
                        l["historique"].append({"date": p["date"], "statut": statut, "motif": motif,
                                                "source": p["source"], "id": p["id"],
                                                "IDfacture": p.get("IDfacture")})
                    for (fam, ind, act), l in lignes.items():
                        l["frequentation"] = (ind, act) in frequentes
            else:
                d1, d2 = _texte_date(presents[0]), _texte_date(presents[1])
                for p in _lire_participations(session, d1, d2, sorted(soumises), None, individus_lus):
                    if familles is not None and p["IDfamille_payeur"] not in familles:
                        continue
                    statut, cot, motif = ClasserParticipation(p, parametrage, index)
                    if statut == NON_SOUMISE:
                        continue
                    l = ligne(p["IDfamille_payeur"], p["IDindividu"], p["IDactivite"])
                    l["dates"].append(p["date"])
                    fusionner(l, statut, cot, motif)
        if presents is None:
            if activites or familles is not None or individus_demandes is not None:
                inds = {l["IDindividu"] for l in lignes.values()} | set(individus_lus or ())
                fams = {l["IDfamille"] for l in lignes.values() if l["IDfamille"] is not None} | set(familles or ())
                porteurs = inds | {m for f in fams for m in parametrage["morales"].get(f, ())}
                res["integrite"] = _lire_integrite(session, porteurs, fams, str(debut))
            else:
                res["integrite"] = _lire_integrite(session, None, None, str(debut), tous=True)
        ids = ({l["IDindividu"] for l in lignes.values()} |
               {i["IDindividu"] for i in res["integrite"] if i["IDindividu"]})
        if ids:
            for ID, nom, prenom in session.lire(
                    "SELECT IDindividu, nom, prenom FROM individus WHERE IDindividu IN %s;"
                    % A._liste_sql(sorted(ids))):
                res["noms"][int(ID)] = (nom or u"", prenom or u"")
            for ID, fam in session.lire(
                    "SELECT IDindividu, IDfamille FROM rattachements WHERE IDcategorie IN (1, 2) "
                    "AND IDindividu IN %s;" % A._liste_sql(sorted(ids))):
                if fam is not None:
                    res["familles_individus"].setdefault(int(ID), set()).add(int(fam))
        res["nb_select"] = session.nb_select
    for l in lignes.values():
        l["historique"].sort(key=lambda h: (h["date"] or datetime.date.min, h["source"], h["id"]))
        l["dates"].sort()
        if l["statut"] is None:   # plus inscrit : seul l'historique non couvert le fait apparaître
            l["statut"] = l["historique"][-1]["statut"] if l["historique"] else COUVERTE
    res["lignes"] = sorted(lignes.values(), key=lambda l: (l["IDfamille"] or 0, l["IDindividu"], l["IDactivite"]))
    return res


# ---------------------------------------------------------------- financier

def EtatFinancierAdhesions(IDcotisations, lire=None):
    """État financier distinct de la couverture (2 SELECT au plus).
    Retour : {IDcotisation: {'etat', 'montant', 'regle', 'IDfacture'}}"""
    ids = sorted({int(x) for x in IDcotisations})
    if not ids:
        return {}
    with _Session(lire) as session:
        lignes = session.lire(
            "SELECT k.IDcotisation, k.IDprestation, p.montant, p.IDfacture "
            "FROM cotisations k LEFT JOIN prestations p ON p.IDprestation = k.IDprestation "
            "WHERE k.IDcotisation IN %s;" % A._liste_sql(ids))
        prestations = sorted({int(l[1]) for l in lignes if l[1] is not None})
        regle = {}
        if prestations:
            for IDp, somme in session.lire(
                    "SELECT IDprestation, SUM(montant) FROM ventilation "
                    "WHERE IDprestation IN %s GROUP BY IDprestation;" % A._liste_sql(prestations)):
                regle[int(IDp)] = float(somme or 0.0)
    resultat = {}
    for IDc, IDp, montant, fac in lignes:
        if IDp is None:
            etat, m, r = SANS_PRESTATION, None, 0.0
        elif montant is None:
            # IDprestation renseigné mais prestation introuvable : à vérifier.
            etat, m, r = PRESTATION_INTROUVABLE, None, regle.get(int(IDp), 0.0)
        else:
            m = float(montant)
            r = regle.get(int(IDp), 0.0)
            if m <= 0.0:
                etat = GRATUITE
            elif r + 0.005 >= m:
                etat = REGLEE
            elif fac is None:
                etat = NON_FACTUREE
            else:
                etat = FACTUREE_NON_REGLEE
        resultat[int(IDc)] = {"etat": etat, "montant": m, "regle": r,
                              "IDfacture": int(fac) if fac is not None else None}
    return resultat
