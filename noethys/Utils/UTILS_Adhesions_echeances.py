# -*- coding: utf-8 -*-
"""P1 #426 : préparation explicite des cotisations à la clôture / facturation.

Aucun effet de bord lors de Proposer(). Les écritures ne commencent qu'après
confirmation sur l'écran de facturation et revalidation du cliché d'aperçu.
La sauvegarde des réservations ne déclenche JAMAIS ce service.
"""
import datetime

from Utils import UTILS_Adhesions as A


def _fenetre(date_debut, date_fin, date_reference):
    debut = A._en_date(date_debut)
    fin = A._en_date(date_fin)
    jour = A._en_date(date_reference) if date_reference else datetime.date.today()
    if debut is None or fin is None or debut > fin:
        raise ValueError(u"Dates de clôture/facturation incohérentes.")
    if jour > datetime.date.today():
        raise ValueError(u"La date de traitement ne peut pas être future.")
    return debut, fin, jour, min(jour, fin)


def _participants(debut, limite, activites, compte_payeur=None, lire=None):
    lire = A._lire if lire is None else lire
    liste = A._liste_sql(activites)
    filtre_payeur_c = (" AND IDcompte_payeur=%d" % int(compte_payeur)) if compte_payeur is not None else ""
    conso = lire("""SELECT DISTINCT IDindividu FROM consommations
    WHERE IDindividu IS NOT NULL AND IDactivite IN %s
    AND etat IN ('reservation', 'present') AND date>='%s' AND date<='%s'%s;"""
                    % (liste, debut, limite, filtre_payeur_c))
    presta = lire("""SELECT DISTINCT IDindividu FROM prestations
    WHERE IDindividu IS NOT NULL AND IDactivite IN %s
    AND categorie='consommation' AND date>='%s' AND date<='%s'%s
    AND NOT EXISTS (SELECT 1 FROM consommations c
        WHERE c.IDindividu=prestations.IDindividu
        AND c.IDactivite=prestations.IDactivite
        AND c.date=prestations.date);"""
                     % (liste, debut, limite, filtre_payeur_c))
    return sorted({int(row[0]) for row in conso + presta})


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
    """Contrôle annuel borné ; lecteurs optionnels pour la recette."""
    resultat = {"date_debut": debut, "date_fin": fin, "date_reference": jour,
                "date_limite": limite, "propositions": [], "a_verifier": [],
                "IDcompte_payeur": IDcompte_payeur}
    if limite < debut:
        return resultat
    # Une facture de décembre préparée en janvier reste rattachée à
    # décembre. Les anciennes prestations restent facturables sans
    # déclencher une régularisation des adhésions des années précédentes.
    borne_annee = datetime.date(limite.year, 1, 1)
    debut_controle = max(debut, borne_annee)
    config = A.ResoudreConfiguration(lire=lire)
    liees = set(A.GetActivitesConcernees(config["IDtype_cotisation"], lire=lire))
    retenues = sorted(liees.intersection(set(int(x) for x in liste_activites))
                     if liste_activites is not None else liees)
    resultat["activites"] = retenues
    if not retenues:
        return resultat
    groupes = {}
    for IDindividu in _participants(debut_controle, limite, retenues, IDcompte_payeur, lire=lire):
        # Relire les passages précédant le mois sélectionné, mais seulement
        # ceux de la même année. Les deux SELECT sont bornés en SQL.
        participations = A.GetParticipations(IDindividu, retenues, borne_annee,
                                              limite, acces=acces)
        for p in participations:
            if IDcompte_payeur is not None and p.get("IDcompte_payeur") != IDcompte_payeur:
                continue
            titulaire = A.ResoudreTitulaire(IDindividu, p, acces=acces_titulaire)
            if titulaire["motif"]:
                resultat["a_verifier"].append({"IDindividu": IDindividu, "date": p["date"],
                                               "motif": titulaire["motif"]})
                continue
            cle = titulaire["IDtitulaire"]
            groupes.setdefault(cle, []).append((IDindividu, p, titulaire))

    # Les durées configurées sont positives ou nulles. La fin calculée
    # à la dernière date facturable borne toutes les créations possibles.
    fin_chevauchement = A.CalculerDateFin(limite, config["duree"]) if groupes else limite
    for IDtitulaire, tuples in sorted(groupes.items()):
        # Une cotisation par titulaire et non par section, activité ou groupe.
        tuples.sort(key=lambda x: (x[1]["date"], x[0], x[1]["id"]))
        adhesions = A.GetAdhesions(IDtitulaire, config["IDtype_cotisation"], lire=lire,
                                    depuis=borne_annee, jusqu_a=fin_chevauchement)
        for IDindividu, participation, titulaire in tuples:
            jour_p = participation["date"]
            if any(A._est_valide(a, jour_p) for a in adhesions):
                continue
            if jour_p < debut_controle:
                resultat["a_verifier"].append({
                    "IDindividu": IDindividu, "IDtitulaire": IDtitulaire,
                    "date": jour_p, "motif": "premiere_participation_anterieure"})
                break
            fin_cotisation = A.CalculerDateFin(jour_p, config["duree"])
            chevauchement = any(a["date_debut"] <= fin_cotisation and
                                a["date_fin"] >= jour_p for a in adhesions)
            if chevauchement:
                resultat["a_verifier"].append({
                    "IDindividu": IDindividu, "IDtitulaire": IDtitulaire,
                    "date": jour_p, "motif": "chevauchement"})
                break
            # La date de la prestation est celle du traitement du mois,
            # bornée à la fin de période : elle figure DANS l'aperçu.
            date_comptable = limite
            if date_comptable < jour_p:
                raise AssertionError("Prestation antérieure à la participation")
            # Une seule proposition par titulaire pour cette fenêtre.
            resultat["propositions"].append({
                "IDindividu": IDindividu,
                "IDtitulaire": IDtitulaire,
                "IDcompte_payeur": titulaire["IDcompte_payeur"],
                "participation": participation,
                "date_debut": jour_p, "date_fin": fin_cotisation,
                "date_prestation": date_comptable,
                "montant": config["montant"],
                "IDtype_cotisation": config["IDtype_cotisation"],
            })
            break
    return resultat


def Empreinte(propositions):
    """Cliché de proposition : vérifié intégralement avant la moindre écriture."""
    return tuple(sorted((
        int(p["IDindividu"]), int(p["IDtitulaire"]),
        int(p["IDcompte_payeur"]), str(p["date_debut"]),
        str(p["date_fin"]), str(p["date_prestation"]),
        p["participation"]["source"], int(p["participation"]["id"]),
        str(p["montant"]), int(p["IDtype_cotisation"])
    ) for p in propositions))


def Executer(proposition_validee, liste_activites=None, IDcompte_payeur=None,
             IDutilisateur=None, confirmation=False, selection_titulaires=None):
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
    config = A.ResoudreConfiguration()
    source_activites = (liste_activites if liste_activites is not None else
                        proposition_validee.get("activites", []))
    source_payeur = (IDcompte_payeur if IDcompte_payeur is not None else
                     proposition_validee.get("IDcompte_payeur"))
    actuel = Proposer(debut, fin, jour, source_activites, source_payeur)
    if (Empreinte(actuel["propositions"]) != Empreinte(proposition_validee["propositions"])
            or actuel["a_verifier"] != proposition_validee["a_verifier"]):
        raise ValueError(u"Les participations ou les cotisations ont changé : recalcul de l'aperçu obligatoire.")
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
        creation = A.CreerAdhesion(
            p["IDindividu"], p["participation"], config,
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


