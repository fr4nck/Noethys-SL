# -*- coding: utf-8 -*-
"""Suivi local d'une confirmation Connecthys envoyée sans éditeur.

Quand une confirmation (réponse à une demande, reçu, facture) n'est acceptée
que pour une partie des adresses de la famille, la demande reste « attente »
(aucun changement du protocole Connecthys). Le suivi conserve :
- les adresses déjà acceptées par le serveur d'envoi (jamais renvoyées) ;
- les adresses dont l'acceptation est incertaine (réponse perdue après
  transmission) : aucune relance automatique, contrôle manuel requis ;
- l'empreinte du document envoyé : un document modifié depuis est un nouvel
  envoi légitime à toutes les adresses ;
- l'indicateur « complet » : toutes les adresses acceptées ;
- (CONNECTHYS-MAIL-MULTI-01) les adresses visées par le premier envoi, les
  adresses en échec certain (message non transmis : nouvelle tentative
  autorisée vers elles seules) et les adresses « en cours » : écrites AVANT
  la transmission, elles deviennent incertaines si le logiciel s'arrête
  avant le compte rendu (aucun renvoi automatique après redémarrage).

Le suivi est conservé jusqu'à l'enregistrement de la demande validée
(EffacerConfirmationsCompletes, dans la même transaction que
portail_actions) ; seul un suivi complet est alors effacé. Une interruption
entre l'envoi et cet enregistrement ne provoque aucun renvoi.

Stockage : table native `parametres`, catégorie dédiée, valeur JSON, une ligne
par clé, écrite en une seule transaction. Cette catégorie n'est jamais lue
par la synchronisation Connecthys (catégorie `portail` uniquement) ; aucune
migration de schéma. Il ne s'agit pas d'une garantie « exactement une fois » :
le serveur de messagerie reste hors de toute transaction locale.
"""
import contextlib
import hashlib
import json
import re
import threading

import GestionDB

CATEGORIE = "noethys_sl_emails_acceptes"
DOCUMENTS = ("reponse", "recu", "facture")
_CLE = re.compile(r"^[a-z0-9_]{1,80}$")
DELAI_RESERVATION = 0  # secondes : un traitement simultané est refusé, pas attendu


class SuiviIllisible(Exception):
    """ Suivi présent mais inexploitable : aucun envoi automatique. """


class EnvoiEnCours(Exception):
    """ La même confirmation est déjà en cours de traitement. """


def _ensemble(adresses):
    return set(Normaliser(a) for a in (adresses or ()) if Normaliser(a))


class Suivi(object):
    def __init__(self, acceptees=(), incertaines=(), empreinte=None, complet=False,
                 echecs=(), en_cours=(), visees=()):
        self.acceptees = _ensemble(acceptees)
        self.incertaines = _ensemble(incertaines)
        self.empreinte = empreinte
        self.complet = bool(complet)
        self.echecs = _ensemble(echecs)
        self.en_cours = _ensemble(en_cours)
        self.visees = []
        for adresse in visees or ():
            adresse = Normaliser(adresse)
            if adresse and adresse not in self.visees:
                self.visees.append(adresse)

    def EstVide(self):
        return not (self.acceptees or self.incertaines or self.complet or self.echecs or self.en_cours)

    def Bloquees(self):
        """ Adresses jamais renvoyées automatiquement : acceptation
        incertaine, ou transmission commencée sans compte rendu (arrêt du
        logiciel pendant l'envoi). """
        return self.incertaines | self.en_cours

    def VersJSON(self):
        """ Format v2 de la RC11.5, complété par des champs facultatifs.
        Compatibilité de retour arrière : la RC11.5 ignore les champs
        ajoutés ; les adresses « en cours » figurent aussi dans
        `incertaines`, qu'elle sait lire : après un retour à la RC11.5, une
        transmission sans compte rendu n'est jamais renvoyée. """
        valeur = {"version": 2, "empreinte": self.empreinte, "complet": self.complet,
                  "acceptees": sorted(self.acceptees), "incertaines": sorted(self.incertaines | self.en_cours)}
        if self.echecs or self.en_cours or self.visees:
            valeur.update(echecs=sorted(self.echecs), en_cours=sorted(self.en_cours), visees=list(self.visees))
        return json.dumps(valeur, sort_keys=True)


def CleDemande(IDaction, document):
    """Clé d'une confirmation Connecthys : demande + document envoyé."""
    cle = "portail_action_%d_%s" % (int(IDaction), document)
    if not _CLE.match(cle):
        raise ValueError("Clé de suivi invalide : %r" % cle)
    return cle


def _verifier(cle):
    if not isinstance(cle, str) or not _CLE.match(cle):
        raise ValueError("Clé de suivi invalide : %r" % (cle,))


def Normaliser(adresse):
    return (adresse or u"").strip().lower()


def EmpreinteDocument(*elements):
    """ Empreinte stable d'un document (identifiants et valeurs qui le
    définissent) ; None si rien n'est connu. """
    if not elements:
        return None
    return hashlib.sha1(repr(elements).encode("utf-8")).hexdigest()


def EmpreinteLigne(table, champID, ID, champs):
    """ Empreinte d'une ligne (reçu : règlement, facture) ; None si la
    lecture échoue (empreinte inconnue : le suivi existant est conservé). """
    DB = GestionDB.DB()
    try:
        _requete(DB, "SELECT %s FROM %s WHERE %s=?" % (", ".join(champs), table, champID), [ID])
        lignes = DB.cursor.fetchall()
        return EmpreinteDocument(table, ID, [tuple(str(v) for v in ligne) for ligne in lignes])
    except Exception:
        return None
    finally:
        DB.Close()


def _requete(DB, req, valeurs=()):
    if getattr(DB, "echec", 0) == 1:
        raise RuntimeError(u"Base inaccessible : %s" % getattr(DB, "erreur", u""))
    if DB.isNetwork:
        req = req.replace("?", "%s")
    DB.cursor.execute(req, tuple(valeurs))


def _Decoder(texte):
    try:
        valeur = json.loads(texte or "")
    except ValueError:
        raise SuiviIllisible(u"Suivi illisible : %r" % ((texte or u"")[:200],))
    if isinstance(valeur, list):  # format initial : liste des adresses acceptées
        if not all(isinstance(v, str) for v in valeur):
            raise SuiviIllisible(u"Suivi illisible : adresses invalides.")
        return Suivi(acceptees=valeur)
    if (not isinstance(valeur, dict) or valeur.get("version") not in (2, 3)
            or not isinstance(valeur.get("acceptees"), list) or not isinstance(valeur.get("incertaines"), list)
            or not all(isinstance(v, str) for v in valeur["acceptees"] + valeur["incertaines"])):
        raise SuiviIllisible(u"Suivi illisible : format inattendu.")
    supplements = {}
    for champ in ("echecs", "en_cours", "visees"):
        liste = valeur.get(champ, [])
        if not isinstance(liste, list) or not all(isinstance(v, str) for v in liste):
            raise SuiviIllisible(u"Suivi illisible : format inattendu.")
        supplements[champ] = liste
    en_cours = _ensemble(supplements["en_cours"])
    incertaines = [a for a in valeur["incertaines"] if Normaliser(a) not in en_cours]
    return Suivi(valeur["acceptees"], incertaines, valeur.get("empreinte"), valeur.get("complet"),
                 **supplements)


def LireSuivi(cle):
    """ Suivi enregistré pour cette clé (vide si aucun). Lève SuiviIllisible
    si la valeur est corrompue ou en double, et toute erreur de lecture :
    jamais « rien d'accepté » par défaut. """
    _verifier(cle)
    DB = GestionDB.DB()
    try:
        _requete(DB, "SELECT parametre FROM parametres WHERE categorie=? AND nom=?;", [CATEGORIE, cle])
        lignes = DB.cursor.fetchall()
    finally:
        DB.Close()
    if not lignes:
        return Suivi()
    if len(lignes) > 1:
        raise SuiviIllisible(u"Suivi enregistré plusieurs fois.")
    return _Decoder(lignes[0][0])


def Lire(cle):
    """Ensemble des adresses (normalisées) déjà acceptées pour cette clé."""
    return LireSuivi(cle).acceptees


def Enregistrer(cle, suivi):
    """ Remplace le suivi de cette clé en une seule transaction (une seule
    ligne). `suivi` : Suivi, ou ensemble d'adresses acceptées. """
    _verifier(cle)
    if not isinstance(suivi, Suivi):
        suivi = Suivi(acceptees=suivi)
    DB = GestionDB.DB()
    try:
        try:
            _requete(DB, "DELETE FROM parametres WHERE categorie=? AND nom=?;", [CATEGORIE, cle])
            _requete(DB, "INSERT INTO parametres (categorie, nom, parametre) VALUES (?, ?, ?);",
                     [CATEGORIE, cle, suivi.VersJSON()])
            DB.connexion.commit()
        except Exception:
            if getattr(DB, "connexion", None) is not None:
                try:
                    DB.connexion.rollback()
                except Exception:
                    pass
            raise
    finally:
        DB.Close()


def Effacer(cle):
    _verifier(cle)
    DB = GestionDB.DB()
    try:
        _requete(DB, "DELETE FROM parametres WHERE categorie=? AND nom=?;", [CATEGORIE, cle])
        DB.connexion.commit()
    finally:
        DB.Close()


def EffacerConfirmationsCompletes(DB, IDaction):
    """ Dans la transaction en cours de DB (enregistrement de la demande
    validée) : supprime le suivi des seules confirmations complètes de cette
    demande. Un suivi partiel, incertain ou illisible est conservé. """
    cles = [CleDemande(IDaction, document) for document in DOCUMENTS]
    _requete(DB, "SELECT IDparametre, parametre FROM parametres WHERE categorie=? AND nom IN (?, ?, ?);",
             [CATEGORIE] + cles)
    for IDparametre, texte in list(DB.cursor.fetchall()):
        try:
            complet = _Decoder(texte).complet
        except SuiviIllisible:
            complet = False
        if complet:
            _requete(DB, "DELETE FROM parametres WHERE IDparametre=?;", [IDparametre])


# -- État des notifications (CONNECTHYS-MAIL-MULTI-01) ----------------------
# Statut des notifications d'une demande, distinct de l'état de la demande :
# une notification partielle ou en échec n'annule jamais le traitement.
NOTIF_AUCUNE = "aucune"
NOTIF_COMPLETE = "complete"
NOTIF_PARTIELLE = "partielle"
NOTIF_ECHEC = "echec"
NOTIF_A_VERIFIER = "a_verifier"
NOTIF_ILLISIBLE = "illisible"

LIBELLES_NOTIFICATION = {
    NOTIF_AUCUNE: u"Aucune notification",
    NOTIF_COMPLETE: u"Acceptée par le serveur d'envoi",
    NOTIF_PARTIELLE: u"Notification partielle",
    NOTIF_ECHEC: u"Notification en échec",
    NOTIF_A_VERIFIER: u"Notification à vérifier",
    NOTIF_ILLISIBLE: u"Suivi illisible",
}


def EtatNotification(suivi, email_date=None):
    """ Statut des notifications d'une demande, sans requête.

    `suivi` : Suivi, None (aucun suivi) ou SuiviIllisible. Retourne un dict :
    statut, libelle, acceptees, echecs, a_verifier, visees. « Acceptée »
    signifie acceptée par le serveur d'envoi (SMTP ou Mailjet), jamais
    « livrée » : la remise effective n'est connue que par le suivi Mailjet
    (UTILS_Suivi_mailjet), jamais pour SMTP. """
    if isinstance(suivi, SuiviIllisible):
        statut = NOTIF_ILLISIBLE
        return {"statut": statut, "libelle": LIBELLES_NOTIFICATION[statut], "acceptees": [],
                "echecs": [], "a_verifier": [], "visees": []}
    suivi = suivi if suivi is not None else Suivi()
    a_verifier = sorted(suivi.Bloquees() - suivi.acceptees)
    echecs = sorted(suivi.echecs - suivi.acceptees - set(a_verifier))
    acceptees = sorted(suivi.acceptees)
    if a_verifier:
        statut = NOTIF_A_VERIFIER
    elif suivi.complet or (email_date is not None and not echecs):
        statut = NOTIF_COMPLETE
    elif acceptees:
        statut = NOTIF_PARTIELLE
    elif echecs:
        statut = NOTIF_ECHEC
    else:
        statut = NOTIF_AUCUNE
    return {"statut": statut, "libelle": LIBELLES_NOTIFICATION[statut], "acceptees": acceptees,
            "echecs": echecs, "a_verifier": a_verifier, "visees": list(suivi.visees)}


def LibelleColonneNotification(suivi, email_date=None):
    """ Colonne « Notification » de la liste des demandes. RC12.1 (décision de
    la direction du 17/12/2026) : vide quand aucune notification n'a été faite
    ou quand toutes les adresses ont été acceptées ; seuls les envois non
    aboutis (partiel, échec, à vérifier, suivi illisible) sont signalés. """
    etat = EtatNotification(suivi, email_date)
    if etat["statut"] in (NOTIF_AUCUNE, NOTIF_COMPLETE):
        return u""
    return etat["libelle"]


def TexteNotification(etat, email_date=None):
    """ Libellé factuel de l'état des notifications (écran de traitement des
    demandes) ; chaîne vide si aucune notification ou si toutes les adresses
    ont été acceptées (RC12.1 (décision du 17/12/2026) : seuls les envois non aboutis sont signalés,
    la fiche affiche alors la date d'envoi d'origine Noethys). """
    statut = etat["statut"]
    if statut in (NOTIF_AUCUNE, NOTIF_COMPLETE):
        return u""
    if statut == NOTIF_ILLISIBLE:
        return u"Suivi des notifications illisible : vérifiez l'historique des emails"
    total = len(set(etat["visees"]) | set(etat["acceptees"]) | set(etat["echecs"]) | set(etat["a_verifier"]))
    morceaux = [u"%s : %d/%d acceptée(s)" % (etat["libelle"], len(etat["acceptees"]), total)]
    if etat["echecs"]:
        morceaux.append(u"en échec : %s" % u", ".join(etat["echecs"]))
    if etat["a_verifier"]:
        morceaux.append(u"à vérifier avant tout renvoi : %s" % u", ".join(etat["a_verifier"]))
    return u" ; ".join(morceaux)


def LireSuivisDemandes(IDactions, document="reponse"):
    """ Suivis de plusieurs demandes en UNE requête (liste des demandes).
    Retourne {IDaction: Suivi | SuiviIllisible}. Une demande sans suivi est
    absente du résultat. Lève l'erreur de lecture (jamais « vide » par défaut). """
    if document not in DOCUMENTS:
        raise ValueError(document)
    voulus = set(int(ID) for ID in IDactions if ID not in (None, ""))
    if not voulus:
        return {}
    motif = re.compile(r"^portail_action_(\d+)_%s$" % document)
    DB = GestionDB.DB()
    try:
        _requete(DB, "SELECT nom, parametre FROM parametres WHERE categorie=?;", [CATEGORIE])
        lignes = DB.cursor.fetchall()
    finally:
        DB.Close()
    resultat, vus = {}, set()
    for nom, texte in lignes:
        trouve = motif.match(nom or "")
        if not trouve or int(trouve.group(1)) not in voulus:
            continue
        IDaction = int(trouve.group(1))
        if IDaction in vus:
            resultat[IDaction] = SuiviIllisible(u"Suivi enregistré plusieurs fois.")
            continue
        vus.add(IDaction)
        try:
            resultat[IDaction] = _Decoder(texte)
        except SuiviIllisible as err:
            resultat[IDaction] = err
    return resultat


_RESERVEES = set()
_VERROU_LOCAL = threading.Lock()


@contextlib.contextmanager
def Reserver(cle):
    """ Empêche le traitement simultané d'une même confirmation : dans ce
    processus (double clic, réentrance) et, en base MySQL, entre postes
    (verrou nommé tenu pendant l'envoi). Lève EnvoiEnCours. """
    _verifier(cle)
    with _VERROU_LOCAL:
        if cle in _RESERVEES:
            raise EnvoiEnCours(cle)
        _RESERVEES.add(cle)
    DB = None
    nom = None
    try:
        DB = GestionDB.DB()
        if getattr(DB, "isNetwork", False) and getattr(DB, "echec", 0) != 1:
            nom = "CONCAT('noethys_suivi_email_', LEFT(MD5(DATABASE()), 12), '_%s')" % cle
            DB.cursor.execute("SELECT GET_LOCK(%s, %d);" % (nom, DELAI_RESERVATION))
            obtenu = DB.cursor.fetchall()
            if not obtenu or obtenu[0][0] != 1:
                nom = None
                raise EnvoiEnCours(cle)
        yield
    finally:
        try:
            if nom is not None:
                DB.cursor.execute("SELECT RELEASE_LOCK(%s);" % nom)
                DB.cursor.fetchall()
        except Exception:
            pass  # libéré de toute façon à la fermeture de la connexion
        finally:
            if DB is not None:
                DB.Close()
            with _VERROU_LOCAL:
                _RESERVEES.discard(cle)
