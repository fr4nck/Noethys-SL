# -*- coding: utf-8 -*-
"""Description de reservations Connecthys : lecture seule et rendu HTML.

L'inscription de chaque ligne determine l'enfant, l'activite et le groupe.
Ne modifie ni les donnees de la demande ni ses regles de traitement.
"""
from html import escape


def LireReservations(db, IDaction):
    if getattr(db, "echec", 0):
        raise RuntimeError("Connexion indisponible")
    requete = """SELECT r.date, r.etat, u.nom, r.IDinscription,
           ins.IDinscription,
           CASE WHEN ins.IDinscription IS NOT NULL THEN ins.IDindividu ELSE act.IDindividu END,
           p.nom, p.prenom,
           COALESCE(ins.IDactivite, u.IDactivite, per.IDactivite), a.nom,
           g.IDgroupe, g.nom
        FROM portail_reservations r
        LEFT JOIN portail_actions act ON act.IDaction = r.IDaction
        LEFT JOIN portail_unites u ON u.IDunite = r.IDunite
        LEFT JOIN portail_periodes per ON per.IDperiode = act.IDperiode
        LEFT JOIN inscriptions ins ON ins.IDinscription = r.IDinscription
        LEFT JOIN individus p ON p.IDindividu =
            CASE WHEN ins.IDinscription IS NOT NULL THEN ins.IDindividu ELSE act.IDindividu END
        LEFT JOIN activites a ON a.IDactivite = COALESCE(ins.IDactivite, u.IDactivite, per.IDactivite)
        LEFT JOIN groupes g ON g.IDgroupe = ins.IDgroupe AND g.IDactivite = ins.IDactivite
        WHERE r.IDaction = ?
        ORDER BY r.date, r.IDunite, r.IDreservation;"""
    if getattr(db, "isNetwork", False):
        requete = requete.replace("?", "%s")
    db.cursor.execute(requete, (int(IDaction),))
    return list(db.cursor.fetchall())


def _texte(valeur):
    return "" if valeur is None else str(valeur).strip()


def FormaterReservations(lignes, date_complete, traduire=lambda texte: texte):
    """Retourne l'en-tete et toutes les puces, dans l'ordre des lignes SQL."""
    _ = traduire

    def contexte(ligne):
        date, etat, unite, IDinscription, inscription, personne, nom, prenom, activite, accueil, groupe, nom_groupe = ligne
        identite = " ".join(x for x in (_texte(nom), _texte(prenom)) if x)
        identite = identite or _("Nom de l'enfant non retrouvé")
        libelle = _texte(accueil) or _("Accueil non identifié")
        nom_groupe = _texte(nom_groupe)
        if nom_groupe and nom_groupe != libelle:
            libelle += " — " + nom_groupe
        if inscription is None:
            libelle += " (" + _("inscription non retrouvée ; référence portail") + ")"
        # Les identifiants distinguent les homonymes et les groupes/sites.
        cle = (personne, activite, groupe, inscription is None,
               IDinscription if inscription is None else None)
        if inscription is None:
            # La personne de l'action ne prouve pas l'identite de l'enfant
            # lorsque l'inscription historique n'existe plus.
            return cle, (_("Personne de la demande : %s (enfant non confirmé) | Accueil : %s") %
                         (escape(identite), escape(libelle)))
        return cle, (_("Enfant : %s | Accueil : %s") %
                     (escape(identite), escape(libelle)))

    if not lignes:
        return "", ["<li>%s</li>" % _("Aucune réservation détaillée retrouvée.")]

    contextes = [contexte(ligne) for ligne in lignes]
    multiple = len({cle for cle, libelle in contextes}) > 1
    if multiple:
        entete = "<b>%s</b><br>" % _("Plusieurs enfants ou accueils concernés (voir chaque réservation).")
    else:
        entete = "<b>%s</b><br>" % contextes[0][1]
    resultat = []
    for ligne, (_cle, libelle) in zip(lignes, contextes):
        date, etat, unite = ligne[:3]
        if etat in (1, "1"):
            action = _("Ajout")
        elif etat in (0, "0"):
            action = _("Suppression")
        else:
            action = _("État de réservation non reconnu")
        jour = date_complete(date)
        detail = _("%s du %s (%s)") % (
            escape(action), escape(str(jour)),
            escape(_texte(unite) or _("Unité non retrouvée")))
        if multiple:
            detail += " — " + libelle
        resultat.append("<li>%s</li>" % detail)
    return entete, resultat
