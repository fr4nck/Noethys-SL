#!/usr/bin/env python
# -*- coding: utf-8 -*-
#------------------------------------------------------------------------
# Application :    Noethys, gestion multi-activités
# Site internet :  www.noethys.com
# Auteur:           Ivan LUCAS
# Copyright:       (c) 2010-11 Ivan LUCAS
# Licence:         Licence GNU GPL
#------------------------------------------------------------------------


import Chemins
from Utils.UTILS_Traduction import _
import wx
import socket
import os
import sys
import time
import threading
import GestionDB
import FonctionsPerso
import re
import traceback
import base64
from Utils import UTILS_Html2text
from Utils import UTILS_Titulaires
from Utils import UTILS_Parametres
from Dlg import DLG_Messagebox

import smtplib
import six
from six.moves.email_mime_multipart import MIMEMultipart
from six.moves.email_mime_base import MIMEBase
from six.moves.email_mime_text import MIMEText
from six.moves.email_mime_image import MIMEImage
from email.utils import COMMASPACE, formatdate
from email.header import Header
from email.utils import formatdate, formataddr
from email import encoders
import mimetypes

from Outils import mail

# Import pour permettre compilation windows
from Outils.mail import base, smtp

def _TexteUtf8(valeur):
    """Normalise en texte Python 3 sans masquer l'erreur d'origine."""
    if isinstance(valeur, bytes):
        return valeur.decode("utf-8", errors="replace")
    return six.text_type(valeur)




def EnvoiEmailFamille(parent=None, IDfamille=None, nomDoc="", categorie="", listeAdresses=[], visible=True, log=None, CreationPDF=None, IDmodele=None, cle_suivi=None, empreinte=None, renvoi_volontaire=False):
    """Envoie un document à la famille. Renvoie True seulement si TOUTES les
    adresses visées ont été acceptées par le serveur d'envoi.

    cle_suivi (confirmations Connecthys envoyées sans éditeur) : voir
    UTILS_Emails_acceptes. Les adresses déjà acceptées pour ce document
    (même empreinte) ne reçoivent pas de nouveau le message ; une
    acceptation incertaine ou un suivi illisible bloque tout envoi
    automatique ; la même confirmation n'est jamais traitée deux fois en
    même temps. RC12.1 : le suivi est conservé après l'enregistrement de la
    demande ; un message identique déjà accepté n'est renvoyé que sur
    confirmation explicite de l'opérateur (renvoi_volontaire=True).
    Retourne None si l'opérateur annule le choix des adresses (ni succès,
    ni échec d'envoi)."""
    if cle_suivi is not None and not visible:
        from Utils import UTILS_Emails_acceptes as Suivis
        try:
            with Suivis.Reserver(cle_suivi):
                return _EnvoiEmailFamilleSuivi(parent, IDfamille, nomDoc, categorie, listeAdresses, log,
                                               CreationPDF, IDmodele, cle_suivi, empreinte, renvoi_volontaire)
        except Suivis.EnvoiEnCours:
            if log : log.EcritLog(_(u"Cette confirmation est déjà en cours d'envoi : aucun second envoi simultané."))
            return False
    resultat, dlg = _EnvoyerDocument(parent, IDfamille, nomDoc, categorie, listeAdresses, visible, CreationPDF, IDmodele)
    if dlg is not None:
        interruption = getattr(dlg, "interruption_envoi", None)
        if interruption is None:
            _JournaliserResultat(log, resultat, dlg)
        dlg.Destroy()
        _SupprimerPDF(nomDoc)
        if interruption is not None:
            raise interruption
    return resultat


def _EnvoiEmailFamilleSuivi(parent, IDfamille, nomDoc, categorie, listeAdresses, log, CreationPDF, IDmodele, cle_suivi, empreinte,
                            renvoi_volontaire=False):
    """ Envoi suivi adresse par adresse (CONNECTHYS-MAIL-MULTI-01) :
    - chaque destinataire reçoit son propre message (DLG_Mailer) ;
    - les adresses à transmettre sont écrites « en cours » AVANT l'envoi :
      un arrêt du logiciel pendant l'envoi les rend incertaines, jamais
      renvoyées automatiquement ;
    - chaque acceptation est enregistrée dès qu'elle survient ;
    - les échecs certains (message non transmis) sont mémorisés : une
      nouvelle tentative ne vise qu'eux (et une adresse jamais servie) ;
    - une adresse incertaine n'est jamais renvoyée automatiquement, sans
      empêcher l'envoi aux autres adresses. """
    from Utils import UTILS_Emails_acceptes as Suivis
    N = Suivis.Normaliser
    try:
        suivi = Suivis.LireSuivi(cle_suivi)
    except Exception as err:
        # Jamais « rien d'accepté » par défaut : le suivi reste en place.
        if log : log.EcritLog(_(u"[ERREUR] Suivi des adresses acceptées illisible pour %s (%s) : aucun envoi automatique. "
                                u"Vérifiez l'historique des emails puis utilisez l'éditeur d'emails.") % (cle_suivi, err))
        return False
    if suivi.empreinte is not None and empreinte is not None and suivi.empreinte != empreinte:
        # Document modifié : nouvel envoi légitime, sauf vers les adresses
        # dont l'acceptation précédente est incertaine (« à vérifier » :
        # jamais de renvoi automatique, même d'un document corrigé).
        precedentes = suivi.Bloquees() - suivi.acceptees
        if log : log.EcritLog(_(u"Document modifié depuis l'envoi précédent : nouvel envoi à toutes les adresses."))
        suivi = Suivis.Suivi(incertaines=precedentes, visees=suivi.visees)
    if empreinte is not None:
        suivi.empreinte = empreinte
    if suivi.en_cours:
        # Envoi précédent interrompu avant son compte rendu (arrêt du logiciel).
        if log : log.EcritLog(_(u"Envoi précédent interrompu sans compte rendu pour : %s. Ces adresses ont peut-être reçu "
                                u"le message : aucune relance automatique.") % u", ".join(sorted(suivi.en_cours)))
        suivi.incertaines |= suivi.en_cours - suivi.acceptees
        suivi.en_cours = set()
    if renvoi_volontaire and suivi.complet and not suivi.Bloquees():
        # RC12.1 : renvoi d'un message identique déjà accepté, uniquement sur
        # confirmation explicite de l'opérateur (jamais automatique).
        if log : log.EcritLog(_(u"Renvoi volontaire confirmé par l'opérateur : le message déjà accepté est renvoyé "
                                u"à toutes les adresses (%s).") % u", ".join(sorted(suivi.acceptees)))
        suivi = Suivis.Suivi(empreinte=suivi.empreinte, visees=suivi.visees)

    if len(listeAdresses) == 0:
        listeAdresses = GetAdresseFamille(IDfamille)
        if listeAdresses is False:
            return None   # choix des adresses annulé par l'opérateur
        if len(listeAdresses) == 0:
            return False
    visees, vues = [], set()
    for adresse in listeAdresses:
        if N(adresse) and N(adresse) not in vues:
            vues.add(N(adresse))
            visees.append(adresse)
    for adresse in visees:
        if N(adresse) not in suivi.visees:
            suivi.visees.append(N(adresse))
    bloquees = [a for a in visees if N(a) in suivi.Bloquees() and N(a) not in suivi.acceptees]
    if bloquees:
        if log : log.EcritLog(_(u"Acceptation incertaine lors d'un envoi précédent pour : %s. Aucune relance automatique vers "
                                u"ces adresses : vérifiez le suivi du serveur d'envoi, puis utilisez l'éditeur d'emails si nécessaire.")
                              % u", ".join(bloquees))
    restantes = [a for a in visees if N(a) not in suivi.acceptees and N(a) not in suivi.Bloquees()]
    if not restantes:
        if bloquees:
            _EnregistrerSuivi(cle_suivi, suivi, log)
            return False
        if log : log.EcritLog(_(u"L'Email avait déjà été accepté pour toutes les adresses lors d'un envoi précédent : aucun renvoi."))
        if not suivi.complet:
            suivi.complet = True
            _EnregistrerSuivi(cle_suivi, suivi, log)
        return True
    if suivi.acceptees and log:
        log.EcritLog(_(u"Envoi limité aux adresses non encore acceptées (%d sur %d).") % (len(restantes), len(visees)))

    # Écriture préalable : sans elle, aucun envoi (un arrêt pendant l'envoi
    # ne doit jamais permettre un second envoi aux mêmes adresses).
    a_transmettre = set(N(a) for a in restantes)
    suivi.en_cours |= a_transmettre
    suivi.echecs -= a_transmettre
    suivi.complet = False
    try:
        Suivis.Enregistrer(cle_suivi, suivi)
    except Exception as err:
        if log : log.EcritLog(_(u"[ERREUR] Suivi des notifications non enregistré avant l'envoi (%s) : aucun envoi, "
                                u"pour qu'une interruption ne provoque jamais de double envoi.") % err)
        return False

    def rappel_acceptation(message):
        nouvelles = (_Destinataires([message]) & a_transmettre) - suivi.acceptees
        if nouvelles:
            suivi.acceptees |= nouvelles
            suivi.en_cours -= nouvelles
            _EnregistrerSuivi(cle_suivi, suivi, log)

    resultat, dlg = _EnvoyerDocument(parent, IDfamille, nomDoc, categorie, restantes, False, CreationPDF, IDmodele,
                                      rappel_acceptation=rappel_acceptation)
    if dlg is None:
        # Aucun message préparé (document non généré) : rien n'a été transmis.
        suivi.en_cours -= a_transmettre
        _EnregistrerSuivi(cle_suivi, suivi, log)
        return False
    acceptees = _Destinataires(dlg.listeSucces or []) & a_transmettre
    nouvelles_incertaines = (_Destinataires(getattr(dlg, "listeIncertains", None) or [])
                             & a_transmettre) - acceptees
    interruption = getattr(dlg, "interruption_envoi", None)
    if interruption is not None:
        # Envoi interrompu : les adresses non confirmées ont peut-être reçu
        # le message ; aucune relance automatique.
        nouvelles_incertaines |= a_transmettre - acceptees - suivi.acceptees
        resultat = False
        if log : log.EcritLog(_(u"[ERREUR] Envoi interrompu (%s). Adresses acceptées avant l'interruption : %s.")
                              % (interruption, u", ".join(sorted(acceptees | (suivi.acceptees & a_transmettre))) or u"-"))
    suivi.acceptees |= acceptees
    nouvelles_incertaines -= suivi.acceptees
    echecs = a_transmettre - suivi.acceptees - nouvelles_incertaines
    suivi.incertaines |= nouvelles_incertaines
    suivi.echecs = (suivi.echecs | echecs) - suivi.acceptees
    suivi.en_cours -= a_transmettre
    suivi.complet = set(N(a) for a in visees) <= suivi.acceptees
    resultat = bool(resultat) and suivi.complet
    _EnregistrerSuivi(cle_suivi, suivi, log)
    if nouvelles_incertaines and log:
        log.EcritLog(_(u"Acceptation incertaine pour : %s. Aucune relance automatique.") % u", ".join(sorted(nouvelles_incertaines)))
    if echecs and log:
        log.EcritLog(_(u"Envoi en échec pour : %s. Une nouvelle tentative ne visera que les adresses non encore acceptées.")
                     % u", ".join(sorted(echecs)))
    _JournaliserResultat(log, resultat, dlg)
    dlg.Destroy()
    _SupprimerPDF(nomDoc)
    return resultat


# -- Classement commun des échecs d'envoi (RC12.1, A1) ------------------------
# Un refus EXPLICITE du serveur prouve que le message n'a pas été accepté :
# c'est un échec certain, qu'une nouvelle tentative peut viser. Seules les
# véritables incertitudes de transmission (coupure, délai dépassé, exception
# sans réponse du serveur après le début de l'envoi, arrêt du logiciel)
# restent « incertaines » et ne sont jamais relancées automatiquement.
ECHEC_CONNEXION = "connexion"   # rien n'a été transmis (connexion non établie)
ECHEC_REFUS = "refus"           # refus explicite du serveur (SMTP 4xx/5xx, HTTP 4xx)
ECHEC_INCERTAIN = "incertain"   # le serveur a peut-être accepté le message


def ClasserEchecEnvoi(erreur, phase, detail=None):
    """ Même règle pour l'envoi unique, le lot SMTP et le lot Mailjet. """
    if phase == "connexion":
        return ECHEC_CONNEXION
    if isinstance(erreur, (smtplib.SMTPRecipientsRefused, smtplib.SMTPSenderRefused)):
        return ECHEC_REFUS
    if isinstance(erreur, smtplib.SMTPDataError):
        code = getattr(erreur, "smtp_code", None)
        if isinstance(code, int) and 400 <= code < 600:
            return ECHEC_REFUS
    if isinstance(erreur, ErreurMailjet):
        texte = detail if detail is not None else six.text_type(erreur)
        if re.search(r"HTTP 4\d\d\b", texte or u""):
            return ECHEC_REFUS
    return ECHEC_INCERTAIN


def _Destinataires(messages):
    return set((d or u"").strip().lower() for message in messages for d in getattr(message, "destinataires", []))


def _EnregistrerSuivi(cle_suivi, suivi, log):
    from Utils import UTILS_Emails_acceptes as Suivis
    try:
        Suivis.Enregistrer(cle_suivi, suivi)
    except Exception as err:
        if log : log.EcritLog(_(u"[ERREUR] Suivi des adresses acceptées non enregistré (%s). Adresses déjà acceptées : %s. "
                                u"Ne relancez pas l'envoi sans vérifier l'historique des emails.")
                              % (err, u", ".join(sorted(suivi.acceptees)) or u"-"))


def _JournaliserResultat(log, resultat, dlg):
    if resultat:
        if log : log.EcritLog(_(u"L'Email a été accepté par le serveur d'envoi."))
    elif len(dlg.listeSucces or []) > 0:
        if log : log.EcritLog(_(u"Envoi partiel : certains Emails ont été acceptés par le serveur d'envoi."))
    else:
        if log : log.EcritLog(_(u"L'email n'a pas été envoyé."))


def _EnvoyerDocument(parent, IDfamille, nomDoc, categorie, listeAdresses, visible, CreationPDF, IDmodele, rappel_acceptation=None):
    """ Prépare et envoie le document ; retourne (tout accepté, dialogue).
    rappel_acceptation(message) : appelé à chaque message accepté (envoi
    sans éditeur), voir DLG_Mailer._SignalerAcceptation. """
    # Création du PDF
    if CreationPDF != None :
        temp = CreationPDF
    else :
        temp = parent.CreationPDF
    dictChamps = temp(nomDoc=nomDoc, afficherDoc=False)
    if dictChamps in (False, None) :
        if categorie == "recu_reglement":
            _SupprimerPDF(nomDoc)
        return False, None

    # Lot B RC10.5 : un recu genere mais vide, absent ou tronque n'est
    # pas un document transmissible. Ne concerne que les recus, pas les
    # autres types de pieces jointes ni les formats historiques du portail.
    if categorie == "recu_reglement" and nomDoc not in (False, None, ""):
        from Utils import UTILS_Documents_Controle_RC105
        if not UTILS_Documents_Controle_RC105.PDFPretPourEnvoi(nomDoc):
            _SupprimerPDF(nomDoc)
            return False, None

    if nomDoc != False :
        liste_pieces = [nomDoc,]
    else :
        liste_pieces = []

    # Recherche adresse famille
    if len(listeAdresses) == 0 :
        listeAdresses = GetAdresseFamille(IDfamille)
        if listeAdresses is False :
            # RC12.1 (C7) : annulation volontaire du choix des adresses, qui
            # n'est pas un échec d'envoi.
            return None, None
        if len(listeAdresses) == 0 :
            return False, None

    # DLG Mailer
    listeDonnees = []
    for adresse in listeAdresses :
        listeDonnees.append({
            "adresse" : adresse,
            # "pieces" : liste_pieces,
            "champs" : dictChamps,
            })
    from Dlg import DLG_Mailer
    dlg = DLG_Mailer.Dialog(parent, categorie=categorie, afficher_confirmation_envoi=visible)
    if rappel_acceptation is not None:
        dlg.rappel_acceptation = rappel_acceptation
    dlg.SetDonnees(listeDonnees, modificationAutorisee=True)
    dlg.SetPiecesJointes(liste_pieces)
    if IDmodele == None :
        dlg.ChargerModeleDefaut()
    else :
        dlg.ChargerModele(IDmodele)

    if visible == True :
        # Fenêtre visible
        dlg.ShowModal()
    else :
        # Fenêtre cachée. Une interruption pendant l'envoi ne doit pas faire
        # oublier les messages déjà acceptés : l'erreur est rendue à l'appelant.
        try :
            dlg.OnBoutonEnvoyer(None)
        except Exception as err :
            dlg.interruption_envoi = err
            return False, dlg

    # Un lot partiellement accepté ne valide pas le document, quel que soit
    # le moteur (SMTP ou Mailjet).
    resultat = getattr(dlg, "envoi_complet", None)
    if resultat is None:
        # Dialogue d'envoi sans cet indicateur : même critère, recalculé.
        visees = {(a or u"").strip().lower() for a in listeAdresses}
        resultat = bool(visees) and visees <= _Destinataires(dlg.listeSucces or [])

    return bool(resultat), dlg


def _SupprimerPDF(nomDoc):
    """ Suppression du PDF temporaire, après fermeture du dialogue d'envoi. """
    if nomDoc != False :
        try :
            os.remove(nomDoc)
        except :
            pass


def CleSuiviDemande(IDaction, document):
    """Clé de suivi des adresses acceptées pour une confirmation Connecthys ;
    None si la demande n'a pas d'identifiant (aucun suivi, comportement normal)."""
    if IDaction in (None, ""):
        return None
    from Utils import UTILS_Emails_acceptes
    return UTILS_Emails_acceptes.CleDemande(IDaction, document)


def ValidationEmail(email):
    if re.match("^.+\\@(\\[?)[a-zA-Z0-9\\-\\.]+\\.([a-zA-Z]{2,3}|[0-9]{1,3})(\\]?)$", email) != None:
        return True
    else :
        return False


def GetAdresseExpDefaut():
    """ Retourne les paramètres de l'adresse d'expéditeur par défaut """
    return GetAdresseExp(IDadresse=None)

def GetAdresseExp(IDadresse=None):
    """ Si IDadresse = None, retourne l'adresse par défaut"""
    if IDadresse == None :
        condition = "defaut=1"
    else :
        condition = "IDadresse=%d" % IDadresse
    # Récupération des données
    DB = GestionDB.DB()        
    req = """SELECT IDadresse, moteur, adresse, nom_adresse, motdepasse, smtp, port, defaut, connexionAuthentifiee, startTLS, utilisateur, parametres
    FROM adresses_mail WHERE %s ORDER BY adresse;""" % condition
    DB.ExecuterReq(req)
    listeDonnees = DB.ResultatReq()
    DB.Close()
    if len(listeDonnees) == 0 : return None
    IDadresse, moteur, adresse, nom_adresse, motdepasse, smtp, port, defaut, auth, startTLS, utilisateur, parametres = listeDonnees[0]
    dictAdresse = {"adresse":adresse, "moteur": moteur, "nom_adresse":nom_adresse, "motdepasse":motdepasse,
                   "smtp":smtp, "port":port, "auth" : auth, "startTLS":startTLS, "utilisateur" : utilisateur, "parametres": parametres}
    return dictAdresse

def ResoudreAdresseConfiguree(valeur=u"", dictAdressesIndividus={}, IDfamille=None, rattachements=None):
    """ Résout une configuration d'envoi par email d'une famille, au format
    "IDindividu;categorie;adresse" (cf. DLG_Selection_email.GetValeur) :
    - membre de la famille : "IDindividu;perso|travail;" (adresse vide) ;
    - adresse libre : ";;adresse".

    Retourne (adresse, None) si une adresse est utilisable, sinon
    (None, motif) : la famille ne doit alors jamais disparaître du lot sans
    être signalée. rattachements (ensemble de (IDindividu, IDfamille)) est
    optionnel : s'il est fourni, un membre qui n'est plus rattaché à la
    famille est refusé au lieu de recevoir le document de cette famille. """
    try :
        IDindividu, categorie, adresse = (valeur or u"").split(";")
    except ValueError :
        return None, _(u"configuration d'envoi illisible")

    if IDindividu != "" :
        try :
            IDindividu = int(IDindividu)
        except ValueError :
            return None, _(u"configuration d'envoi illisible")
        if IDindividu not in dictAdressesIndividus :
            return None, _(u"destinataire configuré introuvable")
        if rattachements is not None and IDfamille is not None and (IDindividu, IDfamille) not in rattachements :
            return None, _(u"destinataire configuré n'est plus rattaché à la famille")
        adresse = dictAdressesIndividus[IDindividu].get(categorie, None)

    adresse = (adresse or u"").strip()
    if adresse == u"" :
        return None, _(u"adresse email vide")
    return adresse, None


def GetRattachementsFamilles(DB):
    """ Ensemble des (IDindividu, IDfamille) rattachés, pour ResoudreAdresseConfiguree(). """
    DB.ExecuterReq("""SELECT IDindividu, IDfamille FROM rattachements;""")
    return set((IDindividu, IDfamille) for IDindividu, IDfamille in DB.ResultatReq())


def GetAdresseFamille(IDfamille=None, choixMultiple=True, muet=False, nomTitulaires=None):
    """ Récupère l'adresse email de la famille """
    # Récupération du nom de la famille
    if nomTitulaires == None :
        dictTitulaires = UTILS_Titulaires.GetTitulaires([IDfamille,])
        if IDfamille in dictTitulaires:
            nomTitulaires = dictTitulaires[IDfamille]["titulairesSansCivilite"]
        else :
            nomTitulaires = _(u"Famille inconnue")
    # Récupération des adresses mails de chaque membre de la famille
    DB = GestionDB.DB()
    req = """
    SELECT 
    rattachements.IDindividu, IDcategorie,
    individus.nom, individus.prenom, individus.mail, individus.travail_mail
    FROM rattachements 
    LEFT JOIN individus ON individus.IDindividu = rattachements.IDindividu
    WHERE IDcategorie=1 AND titulaire=1 AND IDfamille=%d
    ;""" % IDfamille
    DB.ExecuterReq(req)
    listeDonnees = DB.ResultatReq()
    DB.Close() 
    listeAdresses = []
    listeTemp = []
    for IDindividu,  IDcategorie, nom, prenom, mailPerso, mailTravail in listeDonnees :
        if mailPerso != None and mailPerso != "" and mailPerso not in listeTemp :
            listeAdresses.append((_(u"%s (Adresse perso de %s)") % (mailPerso, prenom), mailPerso))
            listeTemp.append(mailPerso)
        if mailTravail != None and mailTravail != "" and mailTravail not in listeTemp :
            listeAdresses.append((_(u"%s (Adresse pro de %s)") % (mailTravail, prenom), mailTravail))
            listeTemp.append(mailTravail)
    if len(listeAdresses) == 0 :
        if muet == False :
            dlg = wx.MessageDialog(None, _(u"Aucun titulaire de la famille de %s ne dispose d'adresse mail !") % nomTitulaires, "Erreur", wx.OK | wx.ICON_EXCLAMATION)
            dlg.ShowModal()
            dlg.Destroy()
        return []
    elif len(listeAdresses) == 1 :
        listeMails = [listeAdresses[0][1],]
    else:
        listeLabels = []
        listeMails = []
        for label, adresse in listeAdresses :
            listeLabels.append(label)
        if choixMultiple == True :
            dlg = wx.MultiChoiceDialog(None, _(u"%d adresses internet sont disponibles pour la famille de %s.\nSélectionnez celles que vous souhaitez utiliser puis cliquez sur le bouton 'Ok' :") % (len(listeAdresses), nomTitulaires), _(u"Choix d'adresses Emails"), listeLabels)
        else :
            dlg = wx.SingleChoiceDialog(None, _(u"%d adresses internet sont disponibles pour la famille de %s.\nSélectionnez celle que vous souhaitez utiliser puis cliquez sur le bouton 'Ok' :") % (len(listeAdresses), nomTitulaires), _(u"Choix d'une adresse Email"), listeLabels)
        dlg.SetSize((450, -1))
        dlg.CenterOnScreen() 
        if dlg.ShowModal() == wx.ID_OK :
            if choixMultiple == True :
                selections = dlg.GetSelections()
            else :
                selections = [dlg.GetSelection(),]
            dlg.Destroy()
            if len(selections) == 0 :
                dlg = wx.MessageDialog(None, _(u"Vous n'avez sélectionné aucune adresse mail !"), "Erreur", wx.OK | wx.ICON_EXCLAMATION)
                dlg.ShowModal()
                dlg.Destroy()
                return []
            for index in selections :
                listeMails.append(listeAdresses[index][1])
        else:
            dlg.Destroy()
            return False
    
    if choixMultiple == True :
        return listeMails
    else :
        return listeMails[0]

# -------------------------------------------------------------------------------------------------------
# CONNECTHYS-MAIL-MULTI-01 : destinataires des notifications de réservation,
# sans interface et sans paramètre.

ORIGINE_PERSO = "perso"
MOTIFS_EXCLUSION = {
    "famille_archivee": u"dossier famille archivé",
    "deces": u"responsable décédé",
    "individu_archive": u"fiche du responsable archivée",
    "non_titulaire": u"responsable non titulaire du dossier",
    "pro": u"adresse professionnelle, jamais utilisée automatiquement",
    "invalide": u"adresse invalide",
    "doublon": u"adresse en double",
}
_ADRESSE_NOTIFICATION = re.compile(
    r"^[^@\s;,<>()\[\]\"']+@[A-Za-z0-9](?:[A-Za-z0-9-]*[A-Za-z0-9])?"
    r"(?:\.[A-Za-z0-9](?:[A-Za-z0-9-]*[A-Za-z0-9])?)*\.[A-Za-z]{2,63}$")


def AdresseNotificationValide(adresse):
    """ Contrôle syntaxique d'une adresse (aucune requête réseau). Accepte
    les domaines de premier niveau longs (.info, .email), contrairement à
    ValidationEmail() conservé pour ses appelants historiques. """
    adresse = (adresse or u"").strip()
    return (3 <= len(adresse) <= 254 and ".." not in adresse
            and _ADRESSE_NOTIFICATION.match(adresse) is not None
            and len(adresse.split("@")[0]) <= 64)


def _SeparerAdresses(texte):
    """ Un champ peut contenir plusieurs adresses (« a@x.fr; b@y.fr »).
    Séparateurs « ; » et « , » seulement : une adresse contenant une espace
    est invalide, jamais tronquée (« jean dupont@x.fr » n'est pas « dupont@x.fr »). """
    return [a.strip() for a in re.split(r"[;,]+", (texte or u"")) if a.strip()]


def AdressesNotificationFamilles(liste_IDfamille=(), DB=None):
    """ Destinataires des notifications de réservation, pour plusieurs
    familles, en deux requêtes par tranche de 500 familles (traitement
    collectif des demandes). Aucune boîte de dialogue.

    Règles (CONNECTHYS-MAIL-MULTI-01, précisées le 15/12/2026) :
    - toutes les adresses personnelles valides des titulaires du dossier ;
    - une adresse professionnelle n'est jamais utilisée automatiquement :
      Noethys n'a pas de désignation propre aux notifications, et une
      adresse choisie pour les factures, reçus ou avis de dépôt
      (familles.email_*) ne vaut pas autorisation pour les réservations ;
      l'opérateur peut l'ajouter dans l'éditeur d'emails ;
    - un responsable non titulaire, un enfant ou un contact n'est jamais
      destinataire automatique ;
    - restrictions existantes : dossier famille archivé, responsable
      décédé ou fiche archivée (mêmes critères que la synchronisation
      Connecthys) ;
    - aucune limite du nombre d'adresses, dédoublonnage sans casse.

    Retourne {IDfamille: {"adresses": [...], "exclues": [...]}} ; chaque
    élément est un dict (adresse, IDindividu, prenom, origine | motif). Une
    erreur de lecture est levée : jamais « aucune adresse » par défaut. """
    ids = sorted(set(int(ID) for ID in liste_IDfamille if ID not in (None, "")))
    resultat = dict((ID, {"adresses": [], "exclues": []}) for ID in ids)
    if not ids:
        return resultat
    fermer = DB is None
    if fermer:
        DB = GestionDB.DB()
    familles, membres = {}, []
    try:
        if getattr(DB, "echec", 0) == 1:
            raise RuntimeError(_(u"Base inaccessible : %s") % getattr(DB, "erreur", u""))
        for index in range(0, len(ids), 500):
            bloc = u", ".join(str(ID) for ID in ids[index:index + 500])
            DB.cursor.execute(u"SELECT IDfamille, etat FROM familles WHERE IDfamille IN (%s);" % bloc)
            for IDfamille, etat in DB.cursor.fetchall():
                familles[IDfamille] = etat
            DB.cursor.execute(u"""SELECT rattachements.IDfamille, rattachements.IDindividu, rattachements.titulaire,
            individus.prenom, individus.mail, individus.travail_mail, individus.deces, individus.etat
            FROM rattachements
            LEFT JOIN individus ON individus.IDindividu = rattachements.IDindividu
            WHERE rattachements.IDcategorie=1 AND rattachements.IDfamille IN (%s)
            ORDER BY rattachements.IDfamille, rattachements.titulaire DESC, rattachements.IDrattachement;""" % bloc)
            membres.extend(DB.cursor.fetchall())
    finally:
        if fermer:
            DB.Close()

    vues = dict((ID, set()) for ID in ids)
    for IDfamille, IDindividu, titulaire, prenom, mail, travail_mail, deces, etat in membres:
        if IDfamille not in resultat or IDindividu is None:
            continue
        etat_famille = familles.get(IDfamille)
        candidats = []
        for categorie, texte in (("perso", mail), ("travail", travail_mail)):
            for adresse in _SeparerAdresses(texte):
                candidats.append((categorie, adresse))
        for categorie, adresse in candidats:
            if etat_famille is not None:
                motif = "famille_archivee"
            elif deces == 1:
                motif = "deces"
            elif etat is not None:
                motif = "individu_archive"
            elif categorie == "travail":
                motif = "pro"
            elif not titulaire:
                motif = "non_titulaire"
            elif not AdresseNotificationValide(adresse):
                motif = "invalide"
            elif adresse.strip().lower() in vues[IDfamille]:
                motif = "doublon"
            else:
                motif = None
            element = {"adresse": adresse.strip(), "IDindividu": IDindividu, "prenom": prenom}
            if motif is None:
                vues[IDfamille].add(adresse.strip().lower())
                element["origine"] = ORIGINE_PERSO
                resultat[IDfamille]["adresses"].append(element)
            else:
                element["motif"] = motif
                resultat[IDfamille]["exclues"].append(element)
    return resultat


def AdressesNotificationFamille(IDfamille, DB=None):
    """ Destinataires des notifications de réservation d'une famille. """
    if IDfamille in (None, ""):
        return {"adresses": [], "exclues": []}
    return AdressesNotificationFamilles([IDfamille], DB=DB)[int(IDfamille)]


def TexteExclusionsNotification(exclues):
    """ Libellés des adresses écartées (journal de la demande). """
    return [u"%s (%s) : %s" % (e["adresse"], e.get("prenom") or u"?", MOTIFS_EXCLUSION.get(e["motif"], e["motif"]))
            for e in exclues]


# -------------------------------------------------------------------------------------------------------

def GetAdressesFamilles(liste_IDfamille=[]):
    dictTitulaires = UTILS_Titulaires.GetTitulaires()

    # Sélection des adresses mail
    liste_actions = [
        ("all", _(u"Toutes les adresses de la famille")),
        ("one_perso_first", _(u"Une seule adresse par famille (perso en priorité)")),
        ("one_pro_first", _(u"Une seule adresse par famille (pro en priorité)")),
        ("all_perso", _(u"Toutes les adresses personnelles de la famille")),
        ("all_pro", _(u"Toutes les adresses professionnelles de la famille")),
        ("all_perso_first", _(u"Toutes les adresses personnelles de la famille en priorité")),
        ("all_pro_first", _(u"Toutes les adresses professionnelles de la famille en priorité")),
        ("selection", _(u"Je veux sélectionner les adresses pour chaque famille")),
        ]
    dlg = wx.SingleChoiceDialog(None, u"Quelles adresses internet souhaitez-vous utiliser ?", u"Sélection des adresses", [label for code, label in liste_actions], wx.CHOICEDLG_STYLE)
    dlg.SetSize((350, 240))
    dlg.CenterOnScreen()
    if dlg.ShowModal() == wx.ID_OK:
        code_action = liste_actions[dlg.GetSelection()][0]
        dlg.Destroy()
    else:
        dlg.Destroy()
        return False

    # Importation des toutes les adresses existantes
    DB = GestionDB.DB()
    req = """
    SELECT IDfamille, rattachements.IDindividu,
    individus.nom, individus.prenom, individus.mail, individus.travail_mail
    FROM rattachements 
    LEFT JOIN individus ON individus.IDindividu = rattachements.IDindividu
    WHERE IDcategorie=1 AND titulaire=1
    ;"""
    DB.ExecuterReq(req)
    liste_adresses = DB.ResultatReq()
    DB.Close()
    dict_individus = {}
    for IDfamille, IDindividu, nom, prenom, mail_perso, mail_pro in liste_adresses:
        if IDfamille not in dict_individus:
            dict_individus[IDfamille] = []
        dict_individus[IDfamille].append({"IDindividu": IDindividu, "nom": nom, "prenom": prenom, "mail_perso": mail_perso, "mail_pro": mail_pro})

    # Création du dict de résultats
    dict_adresses = {}
    listeFamillesAvecAdresses = []
    liste_anomalies = []

    def Ajouter_adresse(IDfamille, adresse):
        if adresse not in (None, ""):
            if IDfamille not in dict_adresses:
                dict_adresses[IDfamille] = []
            if adresse not in dict_adresses[IDfamille]:
                dict_adresses[IDfamille].append(adresse)
                if IDfamille not in listeFamillesAvecAdresses:
                    listeFamillesAvecAdresses.append(IDfamille)

    # Toutes les adresses
    if code_action == "all":
        for IDfamille, liste_individus in dict_individus.items():
            for dict_individu in liste_individus:
                Ajouter_adresse(IDfamille, dict_individu["mail_perso"])
                Ajouter_adresse(IDfamille, dict_individu["mail_pro"])

    # Toutes les adresses perso
    if code_action == "all_perso":
        for IDfamille, liste_individus in dict_individus.items():
            for dict_individu in liste_individus:
                Ajouter_adresse(IDfamille, dict_individu["mail_perso"])

    # Toutes les adresses pro
    if code_action == "all_pro":
        for IDfamille, liste_individus in dict_individus.items():
            for dict_individu in liste_individus:
                Ajouter_adresse(IDfamille, dict_individu["mail_pro"])

    # L'adresse personnelle en priorité
    if code_action == "all_perso_first":
        for IDfamille, liste_individus in dict_individus.items():
            for dict_individu in liste_individus:
                if dict_individu["mail_perso"] not in ("", None):
                    Ajouter_adresse(IDfamille, dict_individu["mail_perso"])
                else:
                    Ajouter_adresse(IDfamille, dict_individu["mail_pro"])

    # L'adresse professionnelle en priorité
    if code_action == "all_pro_first":
        for IDfamille, liste_individus in dict_individus.items():
            for dict_individu in liste_individus:
                if dict_individu["mail_pro"] not in ("", None):
                    Ajouter_adresse(IDfamille, dict_individu["mail_pro"])
                else:
                    Ajouter_adresse(IDfamille, dict_individu["mail_perso"])

    # Une adresse par famille (perso en priorité)
    if code_action == "one_perso_first":
        for IDfamille, liste_individus in dict_individus.items():
            liste_temp = []
            for dict_individu in liste_individus:
                if dict_individu["mail_perso"] not in ("", None): liste_temp.append((1, dict_individu["mail_perso"]))
                if dict_individu["mail_pro"] not in ("", None): liste_temp.append((2, dict_individu["mail_pro"]))
            liste_temp.sort()
            if len(liste_temp) > 0:
                Ajouter_adresse(IDfamille, liste_temp[0][1])

    # Une adresse par famille (pro en priorité)
    if code_action == "one_pro_first":
        for IDfamille, liste_individus in dict_individus.items():
            liste_temp = []
            for dict_individu in liste_individus:
                if dict_individu["mail_perso"] not in ("", None): liste_temp.append((2, dict_individu["mail_perso"]))
                if dict_individu["mail_pro"] not in ("", None): liste_temp.append((1, dict_individu["mail_pro"]))
            liste_temp.sort()
            if len(liste_temp) > 0:
                Ajouter_adresse(IDfamille, liste_temp[0][1])

    # Je veux sélectionner les adresses
    if code_action == "selection":
        for IDfamille in liste_IDfamille :
            nom_titulaires = dictTitulaires[IDfamille]["titulairesSansCivilite"]
            adresses = GetAdresseFamille(IDfamille, choixMultiple=True, muet=True, nomTitulaires=nom_titulaires)
            if adresses == False:
                return False
            for adresse in adresses:
                Ajouter_adresse(IDfamille, adresse)

    # Annonce les anomalies trouvées
    for IDfamille in liste_IDfamille:
        if IDfamille not in listeFamillesAvecAdresses:
            if IDfamille in dictTitulaires:
                nom_titulaires = dictTitulaires[IDfamille]["titulairesSansCivilite"]
            else:
                nom_titulaires = _(u"Titulaires inconnus")
            liste_anomalies.append(nom_titulaires)

    if len(liste_anomalies) > 0 and len(liste_anomalies) != len(liste_IDfamille):
        intro = _(u"%d des familles sélectionnées n'ont pas d'adresse Email :") % len(liste_anomalies)
        conclusion = _(u"Souhaitez-vous quand même continuer avec les autres destinataires ?")
        detail = u"\n".join([nom for nom in liste_anomalies])
        dlgErreur = DLG_Messagebox.Dialog(None, titre=_(u"Avertissement"), introduction=intro, detail=detail, conclusion=conclusion, icone=wx.ICON_EXCLAMATION, boutons=[_(u"Oui"), _(u"Non"), _(u"Annuler")])
        reponse = dlgErreur.ShowModal()
        dlgErreur.Destroy()
        if reponse != 0:
            return False

    # Dernière vérification avant transfert
    if len(dict_adresses) == 0 :
        dlg = wx.MessageDialog(None, _(u"Il ne reste finalement aucune adresse internet !"), _(u"Erreur"), wx.OK | wx.ICON_EXCLAMATION)
        dlg.ShowModal()
        dlg.Destroy()
        return False

    # Renvoie le dict des adresses
    return dict_adresses






# -------------------------------------------------------------------------------------------------------


class Message():
    def __init__(self, destinataires=[], sujet="", texte_html="", fichiers=[], images=[], champs={}):
        self.destinataires = destinataires
        self.sujet = sujet
        self.fichiers = fichiers
        self.images = images
        self.texte_html = texte_html
        self.champs = champs

        # Corrige le pb des images embarquées
        index = 0
        for img in images:
            img = img.replace(u"\\", u"/")
            img = img.replace(u":", u"%3a")
            self.texte_html = self.texte_html.replace(u"file:/%s" % img, u"cid:image%d" % index)
            index += 1

        # Conversion du html en texte plain
        self.texte_plain = UTILS_Html2text.html2text(self.texte_html)

    def AttacheImagesIncluses(self, email=None):
        index = 0
        for img in self.images:
            fp = open(img, 'rb')
            msgImage = MIMEImage(fp.read())
            fp.close()
            msgImage.add_header('Content-ID', '<image%d>' % index)
            msgImage.add_header('Content-Disposition', 'inline', filename=img)
            email.attach(msgImage)
            index += 1

    def AttacheFichiersJoints(self, email=None):
        for fichier in self.fichiers:
            """Guess the content type based on the file's extension. Encoding
            will be ignored, altough we should check for simple things like
            gzip'd or compressed files."""
            ctype, encoding = mimetypes.guess_type(fichier)
            if ctype is None or encoding is not None:
                # No guess could be made, or the file is encoded (compresses), so
                # use a generic bag-of-bits type.
                ctype = 'application/octet-stream'
            maintype, subtype = ctype.split('/', 1)
            if maintype == 'text':
                # Lecture en octets puis décodage explicite (UTF-8, sinon
                # détection) : ne dépend plus de l'encodage local du poste.
                with open(fichier, 'rb') as fp:
                    texte, encodage = FonctionsPerso.DecoderTexteFichier(fp.read())
                part = MIMEText(texte, _subtype=subtype, _charset="utf-8")
            elif maintype == 'image':
                fp = open(fichier, 'rb')
                part = MIMEImage(fp.read(), _subtype=subtype)
                fp.close()
            else:
                fp = open(fichier, 'rb')
                part = MIMEBase(maintype, subtype)
                part.set_payload(fp.read())
                fp.close()
                # Encode the payload using Base64
                encoders.encode_base64(part)
            # Set the filename parameter
            nomFichier = os.path.basename(fichier)
            if type(nomFichier) == six.text_type:
                nomFichier = FonctionsPerso.Supprime_accent(nomFichier)
            # changement cosmetique pour ajouter les guillements autour du filename
            part.add_header('Content-Disposition', "attachment; filename=\"%s\"" % nomFichier)
            email.attach(part)

    def GetLabelDestinataires(self):
        return ";".join(self.destinataires)



def Messagerie(backend='smtp', **kwds):
    # Ancien moteur SMTP
    if backend == "smtp_obsolete":
        klass = SmtpV1(**kwds)
    # Nouveau moteur SMTP
    elif backend == "smtp":
        klass = SmtpV2(**kwds)
    # Mailjet
    elif backend == "mailjet":
        klass = Mailjet(**kwds)
    else:
        klass = SmtpV2(**kwds)
    return klass




class Base_messagerie():
    def __init__(self, hote=None, port=None, utilisateur=None, motdepasse=None, email_exp=None, nom_exp=None, timeout=None, use_tls=False, fail_silently=False, parametres=None):
        self.hote = hote
        self.port = port
        self.utilisateur = utilisateur
        self.motdepasse = motdepasse
        self.email_exp = email_exp
        self.nom_exp = nom_exp
        self.timeout = timeout
        self.use_tls = use_tls
        self.fail_silently = fail_silently
        self.parametres = parametres

        if self.utilisateur == "" : self.utilisateur = None
        if self.motdepasse == "" : self.motdepasse = None

        # Timeout
        timeout = UTILS_Parametres.Parametres(mode="get", categorie="email", nom="timeout", valeur=None)
        if timeout not in ("", None):
            self.timeout = int(timeout)

        # Préparation de l'adresse d'expédition
        if self.nom_exp not in ("", None):
            self.from_email = u"%s <%s>" % (self.nom_exp, self.email_exp)
        else :
            self.from_email = self.email_exp

        # Formatage des paramètres
        self.dict_parametres = {}
        if parametres not in ("", None):
            liste_parametres = parametres.split("##")
            for texte in liste_parametres:
                nom, valeur = texte.split("==")
                self.dict_parametres[nom] = valeur


    # Libellé du service qui ACCEPTE le message : un succès signifie
    # uniquement que ce service l'a accepté pour envoi, jamais qu'il a été
    # remis au destinataire (Noethys ne suit pas la distribution).
    LIBELLE_SERVICE = _(u"le serveur de messagerie")

    def Connecter(self):
        pass

    def Envoyer(self, message=None):
        pass

    def Fermer(self):
        pass


def _ExigerAcceptation(resultat):
    """ Comme l'envoi unitaire (DLG_Mailer) : False, 0 ou None, par exemple aucun
        destinataire non vide, n'est jamais compté comme un message accepté. """
    if resultat in (False, 0, None):
        raise RuntimeError(_(u"Le serveur de messagerie n'a pas confirmé l'envoi."))
    return resultat


def _NotifierSucces(callback_succes, message):
    """Appelle callback_succes(message) juste après l'acceptation d'un message
    (historique au fil de l'eau). Une erreur du rappel est journalisée mais
    n'interrompt jamais le lot : le message est déjà accepté."""
    if callback_succes is None:
        return
    try:
        callback_succes(message)
    except Exception as err:
        print(("Erreur lors de la mémorisation d'un envoi : %s" % _TexteUtf8(err)))
        traceback.print_exc(file=sys.stdout)


class SmtpV1(Base_messagerie):
    def __init__(self, **kwds):
        Base_messagerie.__init__(self, **kwds)

    def Connecter(self):
        try :
            if self.motdepasse == None: self.motdepasse = ""
            if self.utilisateur == None: self.utilisateur = ""

            if self.utilisateur == None and self.motdepasse == None:
                # Envoi standard
                self.connection = smtplib.SMTP(self.hote, timeout=self.timeout)
            else:
                # Si identification SSL nécessaire :
                self.connection = smtplib.SMTP(self.hote, self.port, timeout=self.timeout)
                self.connection.ehlo()
                if self.use_tls == True:
                    self.connection.starttls()
                    self.connection.ehlo()
                self.connection.login(self.utilisateur.encode('utf-8'), self.motdepasse.encode('utf-8'))
        except smtplib.SMTPException:
            if not self.fail_silently:
                raise

    def Envoyer(self, message=None):
        # Création du message
        email = MIMEMultipart('alternative')
        # msg['Message-ID'] = make_msgid()

        # if accuseReception == True:
        #     msg['Disposition-Notification-To'] = adresseExpediteur

        email.attach(MIMEText(message.texte_plain.encode('utf-8'), 'plain', 'utf-8'))
        email.attach(MIMEText(message.texte_html.encode('utf-8'), 'html', 'utf-8'))

        tmpmsg = email
        email = MIMEMultipart('mixed')
        email.attach(tmpmsg)

        # Ajout des headers à ce Multipart
        if self.nom_exp in ("", None):
            email['From'] = self.email_exp
        else:
            sender = Header(self.nom_exp, "utf-8")
            sender.append(self.email_exp, "ascii")
            email['From'] = sender  # formataddr((nomadresseExpediteur, adresseExpediteur))
        email['To'] = ";".join(message.destinataires)
        email['Date'] = formatdate(localtime=True)
        email['Subject'] = message.sujet

        message.AttacheImagesIncluses(email)
        message.AttacheFichiersJoints(email)

        try:
            self.connection.sendmail(self.email_exp, message.destinataires, email.as_string())
        except smtplib.SMTPException:
            if not self.fail_silently:
                raise
            return False
        return True

    def Fermer(self):
        self.connection.close()





class SmtpV2(Base_messagerie):
    def __init__(self, **kwds):
        Base_messagerie.__init__(self, **kwds)

    def Connecter(self):
        try :
            self.connection = mail.get_connection(backend='Outils.mail.smtp.EmailBackend', fail_silently=self.fail_silently,
                                             host=self.hote, port=self.port, username=self.utilisateur, password=self.motdepasse,
                                             use_tls=self.use_tls, use_ssl=False, timeout=self.timeout, ssl_keyfile=None, ssl_certfile=None)
            self.connection.open()
        except smtplib.SMTPException:
            if not self.fail_silently:
                raise


    def Envoyer(self, message=None):
        headers = {}

        # Accusé de réception
        notification = self.dict_parametres.get("notification", 0)
        if notification == "1":
            headers["Return-Receipt-To"] = self.from_email
            headers["Disposition-Notification-To"] = self.from_email

        email = mail.EmailMultiAlternatives(
            subject=message.sujet,
            body=message.texte_plain,
            from_email=self.from_email,
            to=message.destinataires,
            connection=self.connection,
            headers=headers,
        )

        email.attach_alternative(message.texte_html, "text/html")

        message.AttacheImagesIncluses(email)
        message.AttacheFichiersJoints(email)

        resultat = email.send()
        return resultat

    def Fermer(self):
        self.connection.close()

    def Envoyer_lot(self, messages=[], dlg_progress=None, afficher_confirmation_envoi=True, callback_succes=None):
        """ Envoi des messages par lot. callback_succes(message) est appelé
        dès qu'un message est accepté (historique au fil de l'eau). """
        # Si envoi par lot activé
        nbre_mails_lot = self.dict_parametres.get("nbre_mails", None)
        duree_pause = self.dict_parametres.get("duree_pause", None)

        # Envoi des mails
        index = 1
        index_lot = 1
        listeAnomalies = []
        listeSucces = []
        ne_pas_signaler_erreurs = False
        for message in messages:
            while True:
                adresse = message.GetLabelDestinataires()
                labelAdresse = _TexteUtf8(adresse)
                label = _(u"Envoi %d/%d : %s...") % (index, len(messages), labelAdresse)

                # Si la dlg_progress a été fermée, on la réouvre
                if dlg_progress == None:
                    dlg_progress = wx.ProgressDialog(_(u"Envoi des mails"), _(u""), maximum=len(messages) + 1, parent=None)
                    dlg_progress.SetSize((450, 140))
                    dlg_progress.CenterOnScreen()
                dlg_progress.Update(index, label)

                # Envoi
                erreur = None
                try:
                    _ExigerAcceptation(self.Envoyer(message))
                    listeSucces.append(message)
                    _RetirerAnomalies(listeAnomalies, message)
                    _NotifierSucces(callback_succes, message)
                except smtplib.SMTPServerDisconnected:
                    erreur = "deconnexion"
                except Exception as err:
                    erreur = err

                # Tentative de reconnexion du serveur de messagerie puis renvoi du mail
                if erreur == "deconnexion":
                    print("Reconnexion au serveur de messagerie...")
                    try:
                        self.Connecter()
                        _ExigerAcceptation(self.Envoyer(message))
                        listeSucces.append(message)
                        _RetirerAnomalies(listeAnomalies, message)
                        _NotifierSucces(callback_succes, message)
                        erreur = None
                    except Exception as err:
                        traceback.print_exc(file=sys.stdout)
                        erreur = err

                if erreur != None:
                    if six.PY2:
                        err = str(erreur).decode("utf8")
                    else:
                        err = six.text_type(erreur)
                    listeAnomalies.append((message, err))
                    print(("Erreur dans l'envoi d'un mail : %s..." % err))

                    if ne_pas_signaler_erreurs == False:

                        # Fermeture de la dlg_progress
                        dlg_progress.Destroy()
                        dlg_progress = None

                        # Affichage de l'erreur
                        intro = _(u"L'erreur suivante a été détectée :")
                        detail = err
                        if index <= len(messages) - 1:
                            conclusion = _(u"Souhaitez-vous quand même continuer l'envoi des autres emails ?")
                            boutons = [_(u"Réessayer"), _(u"Continuer"),
                                       _(u"Continuer et ne plus signaler les erreurs"), _(u"Arrêter")]
                        else:
                            conclusion = None
                            boutons = [_(u"Réessayer"), _(u"Arrêter"), ]
                        dlgErreur = DLG_Messagebox.Dialog(None, titre=_(u"Erreur"), introduction=intro, detail=detail,
                                                          conclusion=conclusion, icone=wx.ICON_ERROR, boutons=boutons)
                        reponse = dlgErreur.ShowModal()
                        dlgErreur.Destroy()
                        if reponse == 0:
                            continue
                        if reponse == 2:
                            ne_pas_signaler_erreurs = True
                        if reponse == 3:
                            _AfficherCompteRendu(self, messages, listeSucces, listeAnomalies, messages[index:], afficher_confirmation_envoi)
                            return listeSucces
                break

            # Petit pause après chaque message
            if len(messages) > 1:
                time.sleep(1)

            # Envoi par lot
            if nbre_mails_lot and len(messages) > 1:
                if index_lot >= int(nbre_mails_lot):
                    time.sleep(int(duree_pause))
                    index_lot = 0
                index_lot += 1

            index += 1

        # Fin de la gauge
        if dlg_progress != None:
            dlg_progress.Update(index, _(u"Fin de l'envoi."))
            dlg_progress.Destroy()

        # Bilan : acceptés / en échec / non tentés
        _AfficherCompteRendu(self, messages, listeSucces, listeAnomalies, [], afficher_confirmation_envoi)

        return listeSucces






# Étapes réelles traversées pour l'envoi d'UN message via Mailjet
# (Mailjet.Envoyer_lot() / Mailjet.Envoyer()) : chacune correspond à une
# phase effectivement franchie, jamais à un pourcentage inventé.
_ETAPE_PREPARATION = 0
_ETAPE_PIECES_JOINTES = 1
_ETAPE_ENVOI_ET_ATTENTE = 2
_ETAPE_SUCCES = 3
_NB_ETAPES_PAR_MESSAGE = 4


def _FormaterTailleOctets(nb_octets):
    """"XXX Ko", arrondi -- jamais d'octets bruts, jamais de décimale."""
    if nb_octets <= 0:
        return u"0 Ko"
    return u"%d Ko" % max(1, round(nb_octets / 1024.0))


def _LibelleProgressionEnvoi(index, total, label_destinataire, sujet=None, etape_texte=None):
    """Construit le message affiché par la wx.ProgressDialog de
    Mailjet.Envoyer_lot(). Ne doit jamais recevoir ni afficher de clé API,
    de secret Mailjet, de mot de passe, ni le contenu complet du mail :
    seuls index/total, le libellé destinataire, le sujet (tronqué à 80
    caractères) et un texte d'étape lui sont transmis."""
    lignes = [
        _(u"Message %d/%d") % (index, total),
        _(u"Destinataire : %s") % label_destinataire,
    ]
    if sujet:
        sujet_tronque = sujet if len(sujet) <= 80 else sujet[:80] + u"..."
        lignes.append(_(u"Sujet : %s") % sujet_tronque)
    if etape_texte:
        lignes.append(etape_texte)
    return u"\n".join(lignes)


def _FermerProgressDialog(dlg_progress):
    """Détruit dlg_progress si elle existe encore, puis renvoie None.
    Idempotent : n'appelle jamais Destroy() deux fois sur le même objet
    (dlg_progress est systématiquement remise à None par l'appelant après
    cet appel)."""
    if dlg_progress is not None:
        dlg_progress.Destroy()
    return None


def _RetirerAnomalies(listeAnomalies, message):
    """Après un 'Réessayer' réussi, le message ne doit plus figurer en échec."""
    listeAnomalies[:] = [(m, e) for m, e in listeAnomalies if m is not message]


def _AfficherCompteRendu(messagerie, messages, listeSucces, listeAnomalies, listeNonTentes, afficher_confirmation_envoi, parent=None):
    """Bilan d'un lot en trois catégories distinctes : acceptés par le
    service d'envoi, en échec, non tentés (envoi arrêté). Mémorise aussi le
    bilan dans messagerie.dernier_bilan pour les appelants."""
    messagerie.dernier_bilan = {
        "acceptes": list(listeSucces),
        "echecs": list(listeAnomalies),
        "non_tentes": list(listeNonTentes),
    }
    avertissements_suivi = [m for m in listeSucces if getattr(m, 'mailjet_suivi_erreur', '')]
    messagerie.dernier_bilan['suivi_indisponible'] = list(avertissements_suivi)
    service = messagerie.LIBELLE_SERVICE

    # Tous acceptés
    if len(listeAnomalies) == 0 and len(listeNonTentes) == 0:
        if (afficher_confirmation_envoi == True or avertissements_suivi) and len(listeSucces) > 0:
            if len(listeSucces) == 1:
                texte = _(u"L'Email a été accepté par %s pour envoi.") % service
            else:
                texte = _(u"Les %d Emails ont été acceptés par %s pour envoi.") % (len(listeSucces), service)
            if any(getattr(m, 'mailjet_suivi_enregistre', False) for m in listeSucces):
                texte += u"\n\n" + _(u"Consultez leur remise dans Outils → Suivi Mailjet ou depuis l'historique.")
            else:
                texte += u"\n\n" + _(u"Noethys ne vérifie pas leur remise effective aux destinataires.")
            if avertissements_suivi:
                texte += u"\n\n" + _(u"Le suivi de %d message(s) n'a pas pu être enregistré. Les messages ont été acceptés : ne les renvoyez pas pour cette raison.") % len(avertissements_suivi)
            dlg = wx.MessageDialog(parent, texte, _(u"Fin de l'envoi"), wx.OK | wx.ICON_INFORMATION)
            dlg.ShowModal()
            dlg.Destroy()
        return

    # Un seul message en échec : l'erreur a déjà été affichée telle quelle
    if len(messages) <= 1 and len(listeNonTentes) == 0:
        return

    intro = _(u"%d Email(s) accepté(s) par %s, %d en échec, %d non tenté(s).") % (
        len(listeSucces), service, len(listeAnomalies), len(listeNonTentes))
    lignes = []
    if avertissements_suivi:
        lignes.append(_(u"Suivi indisponible pour %d message(s) accepté(s). Ne pas les renvoyer pour cette raison.") % len(avertissements_suivi))
    if listeAnomalies:
        lignes.append(_(u"En échec :"))
        for message, erreur in listeAnomalies:
            lignes.append(u"- %s : %s" % (_TexteUtf8(message.GetLabelDestinataires()), _TexteUtf8(erreur)))
    if listeNonTentes:
        lignes.append(_(u"Non tentés (envoi arrêté) :"))
        for message in listeNonTentes:
            lignes.append(u"- %s" % _TexteUtf8(message.GetLabelDestinataires()))
    # RC12.1 (décision du 17/12/2026) : sans éditeur (notifications Connecthys,
    # afficher_confirmation_envoi=False), les adresses déjà acceptées ne sont
    # pas énumérées ; seul leur nombre figure dans l'introduction.
    if listeSucces and afficher_confirmation_envoi:
        lignes.append(_(u"Acceptés par %s :") % service)
        for message in listeSucces:
            lignes.append(u"- %s" % _TexteUtf8(message.GetLabelDestinataires()))
    dlg = DLG_Messagebox.Dialog(parent, titre=_(u"Compte-rendu de l'envoi"), introduction=intro,
                                detail=u"\n".join(lignes), icone=wx.ICON_INFORMATION, boutons=[_(u"Ok"), ])
    dlg.ShowModal()
    dlg.Destroy()


class ErreurMailjet(Exception):
    """ Refus ou réponse inexploitable de l'API Mailjet. Le texte ne contient
    que le statut HTTP et les motifs renvoyés par Mailjet : jamais de clé
    API, de secret, d'en-tête Authorization ni le contenu du message. """
    pass


def _DetailErreurMailjet(donnees=None, status_code=None, texte_brut=None):
    """ Extrait un motif lisible d'une réponse d'erreur Mailjet (Send API
    v3.1) : ErrorMessage / ErrorCode / ErrorRelatedTo de chaque erreur, ou
    ErrorMessage global (ex. 401). Sans JSON exploitable, seul un extrait
    court du corps est conservé. """
    motifs = []
    if isinstance(donnees, dict):
        for message in (donnees.get("Messages") or []):
            if not isinstance(message, dict):
                continue
            for erreur in (message.get("Errors") or []):
                if not isinstance(erreur, dict):
                    continue
                motif = erreur.get("ErrorMessage") or erreur.get("ErrorIdentifier") or u""
                if erreur.get("ErrorCode"):
                    motif = u"%s [%s]" % (motif, erreur.get("ErrorCode"))
                if erreur.get("ErrorRelatedTo"):
                    motif = u"%s (%s)" % (motif, u", ".join(six.text_type(x) for x in erreur.get("ErrorRelatedTo")))
                motifs.append(motif)
        if not motifs and donnees.get("ErrorMessage"):
            motifs.append(six.text_type(donnees.get("ErrorMessage")))
    if not motifs and texte_brut:
        extrait = u" ".join(six.text_type(texte_brut).split())
        motifs.append(extrait[:200] + (u"..." if len(extrait) > 200 else u""))
    texte = u" ; ".join(motifs) if motifs else _(u"réponse inattendue de Mailjet")
    if status_code not in (None, 200, 201):
        texte = _(u"Mailjet a refusé le message (HTTP %s) : %s") % (status_code, texte)
    else:
        texte = _(u"Mailjet n'a pas accepté le message : %s") % texte
    return texte



class Mailjet(Base_messagerie):
    LIBELLE_SERVICE = u"Mailjet"

    def __init__(self, **kwds):
        Base_messagerie.__init__(self, **kwds)
        self._base_suivi = None
        self._suivi_initialise = False

    def Connecter(self):
        # Récupération des clés Mailjet
        api_key = self.dict_parametres.get("api_key", None)
        api_secret = self.dict_parametres.get("api_secret", None)
        if api_key == None or api_secret == None:
            raise ValueError(u"Les codes MAILJET ne sont pas valides.")

        # Connexion à Mailjet
        try:
            from mailjet_rest import Client
            self.connection = Client(auth=(api_key, api_secret), version='v3.1')
        except Exception as err:
            raise

        if not self._suivi_initialise and threading.current_thread() is threading.main_thread():
            self.PreparerSuivi()
        elif not self._suivi_initialise:
            # Appel hors Mailer sans preparation : signaler le suivi absent
            # apres acceptation, sans acceder a wx depuis ce travailleur.
            self._suivi_initialise = True

    def PreparerSuivi(self):
        # Capturer le fichier sur le thread UI avant l'envoi hors UI.
        self._suivi_initialise = True
        try:
            from Utils import UTILS_Suivi_mailjet
            self._base_suivi = UTILS_Suivi_mailjet.BaseCourante()
        except Exception:
            self._base_suivi = None

    # def Envoyer_archive(self, message=None, afficher_confirmation_envoi=False):
    #     self.Envoyer_lot(messages=[message,], afficher_confirmation_envoi=afficher_confirmation_envoi)
    #
    # def Envoyer_lot_archive(self, messages=[], dlg_progress=None, afficher_confirmation_envoi=True):
    #     """ Envoi des messages par lot """
    #     data = {"Messages": []}
    #     for message in messages:
    #
    #         # Préparation du message
    #         dict_message = {
    #             "From": {"Email": self.email_exp, "Name": self.nom_exp},
    #             "To": [{"Email": destinataire} for destinataire in message.destinataires],
    #             "Subject": message.sujet,
    #             "TextPart": message.texte_plain,
    #             "HTMLPart": message.texte_html,
    #             "Attachments": [],
    #             "InlinedAttachments": [],
    #         }
    #
    #         # Intégration des images incluses
    #         index = 0
    #         for fichier in message.images:
    #             ctype, encoding = mimetypes.guess_type(fichier)
    #             with open(fichier, "rb") as file:
    #                 Base64Content = base64.b64encode(file.read())
    #             nom_fichier = os.path.basename(fichier)
    #
    #             dict_fichier = {
    #                 "ContentType": ctype,
    #                 "Filename": nom_fichier,
    #                 "ContentID": "image%d" % index,
    #                 "Base64Content": Base64Content,
    #             }
    #             dict_message["InlinedAttachments"].append(dict_fichier)
    #             index += 1
    #
    #         # Intégration des pièces jointes
    #         for fichier in message.fichiers:
    #             ctype, encoding = mimetypes.guess_type(fichier)
    #             with open(fichier, "rb") as file:
    #                 Base64Content = base64.b64encode(file.read())
    #             nom_fichier = os.path.basename(fichier)
    #
    #             dict_fichier = {
    #                 "ContentType": ctype,
    #                 "Filename": nom_fichier,
    #                 "Base64Content": Base64Content,
    #             }
    #             dict_message["Attachments"].append(dict_fichier)
    #
    #         # Mémorisation du message
    #         data["Messages"].append(dict_message)
    #
    #     if wx.GetKeyState(wx.WXK_CONTROL) == True:
    #         from Utils import UTILS_Json
    #         UTILS_Json.Ecrire(nom_fichier=UTILS_Fichiers.GetRepTemp(fichier="appel_mailjet.txt"), data=data)
    #         return False
    #
    #     # Envoi de la requête à Mailjet
    #     resultats = self.connection.send.create(data=data)
    #     # print resultats.status_code
    #     # print resultats.json()
    #
    #     # Analyse des résultats
    #     liste_succes = []
    #     listeAnomalies = []
    #     index = 0
    #     for message in messages:
    #         resultat_message = resultats.json()["Messages"][index][u'Status']
    #         if resultat_message == u'success':
    #             liste_succes.append(message)
    #         else :
    #             listeAnomalies.append((message, resultat_message))
    #         index += 1
    #
    #     # Fin de la gauge
    #     if dlg_progress != None:
    #         dlg_progress.Update(index, _(u"Fin de l'envoi."))
    #         dlg_progress.Destroy()
    #
    #     # Si tous les Emails envoyés avec succès
    #     if len(listeAnomalies) == 0 and afficher_confirmation_envoi == True:
    #         if len(liste_succes) == 1:
    #             message = _(u"L'Email a été envoyé avec succès !")
    #         else:
    #             message = _(u"Les %d Emails ont été envoyés avec succès !") % len(liste_succes)
    #         dlg = wx.MessageDialog(None, message, _(u"Fin de l'envoi"), wx.OK | wx.ICON_INFORMATION)
    #         dlg.ShowModal()
    #         dlg.Destroy()
    #
    #     # Si Anomalies
    #     if len(listeAnomalies) > 0 and len(messages) > 1:
    #         if len(liste_succes) > 0:
    #             intro = _(u"%d Email(s) ont été envoyés avec succès mais les %d envois suivants ont échoué :") % (
    #             len(liste_succes), len(listeAnomalies))
    #         else:
    #             intro = _(u"Tous les envois ont lamentablement échoué :")
    #         lignes = []
    #         for message, erreur in listeAnomalies:
    #             adresse = message.GetLabelDestinataires()
    #             try:
    #                 lignes.append(u"- %s : %s" % (adresse.decode("utf8"), erreur))
    #             except:
    #                 lignes.append(u"- %s : %s" % (adresse, erreur))
    #         dlg = DLG_Messagebox.Dialog(None, titre=_(u"Compte-rendu de l'envoi"), introduction=intro,
    #                                     detail="\n".join(lignes), icone=wx.ICON_INFORMATION, boutons=[_(u"Ok"), ])
    #         dlg.ShowModal()
    #         dlg.Destroy()
    #
    #     return liste_succes


    def Envoyer(self, message=None):
        message.mailjet_ids = []
        # Préparation du message
        dict_message = {
            "From": {"Email": self.email_exp, "Name": self.nom_exp},
            "To": [{"Email": destinataire} for destinataire in message.destinataires],
            "Subject": message.sujet,
            "TextPart": message.texte_plain,
            "HTMLPart": message.texte_html,
            "Attachments": [],
            "InlinedAttachments": [],
        }

        # Intégration des images incluses
        index = 0
        for fichier in message.images:
            ctype, encoding = mimetypes.guess_type(fichier)
            with open(fichier, "rb") as file:
                # base64.b64encode() renvoie des bytes (Python 2 comme
                # Python 3 : en Python 2, bytes == str, .decode("ascii")
                # y fonctionne aussi puisque l'alphabet Base64 est ASCII
                # pur). mailjet_rest transmet ce dictionnaire directement à
                # json.dumps() (via requests) : sous Python 3, des bytes
                # non décodés y lèvent TypeError("Object of type bytes is
                # not JSON serializable") -- reproduit à l'exécution avant
                # correctif. Mailjet exige explicitement une chaîne ASCII.
                Base64Content = base64.b64encode(file.read()).decode("ascii")
            nom_fichier = os.path.basename(fichier)

            dict_fichier = {
                "ContentType": ctype,
                "Filename": nom_fichier,
                "ContentID": "image%d" % index,
                "Base64Content": Base64Content,
            }
            dict_message["InlinedAttachments"].append(dict_fichier)
            index += 1

        # Intégration des pièces jointes
        for fichier in message.fichiers:
            ctype, encoding = mimetypes.guess_type(fichier)
            with open(fichier, "rb") as file:
                Base64Content = base64.b64encode(file.read()).decode("ascii")
            nom_fichier = os.path.basename(fichier)

            dict_fichier = {
                "ContentType": ctype,
                "Filename": nom_fichier,
                "Base64Content": Base64Content,
            }
            dict_message["Attachments"].append(dict_fichier)

        # Envoi de la requête à Mailjet
        resultats = self.connection.send.create(data={"Messages": [dict_message,]})

        # Une acceptation par l'API ne prouve pas la remise au destinataire.
        status_code = getattr(resultats, "status_code", None)
        try:
            donnees = resultats.json()
        except Exception:
            donnees = None
        try:
            resultat = donnees["Messages"][0][u'Status']
        except (TypeError, KeyError, IndexError):
            resultat = None

        if resultat != u'success' or status_code not in (None, 200, 201):
            texte_brut = getattr(resultats, "text", None) if donnees is None else None
            detail = _DetailErreurMailjet(donnees, status_code, texte_brut)
            print(("Erreur envoi avec Mailjet : %s" % detail))
            raise ErreurMailjet(detail)

        for champ in ('To', 'Cc', 'Bcc'):
            destinataires = donnees["Messages"][0].get(champ, [])
            if isinstance(destinataires, (list, tuple)):
                for destinataire in destinataires:
                    if isinstance(destinataire, dict):
                        message.mailjet_ids.append((destinataire.get("Email"), destinataire.get("MessageUUID"),
                                                   destinataire.get("MessageID")))
        message.mailjet_suivi_enregistre = False
        message.mailjet_suivi_erreur = ''
        if self._suivi_initialise:
            try:
                from Utils import UTILS_Suivi_mailjet
                UTILS_Suivi_mailjet.Journal(self._base_suivi).Enregistrer(
                    self.dict_parametres.get('api_key'), self.email_exp, message.sujet, message.mailjet_ids)
                message.mailjet_suivi_enregistre = True
            except Exception:
                # Un envoi deja accepte ne doit JAMAIS etre reessaye parce
                # que le journal local/reseau est momentanement indisponible.
                message.mailjet_suivi_erreur = _(u"Message accepté ; enregistrement du suivi indisponible.")
        return resultat

    def Fermer(self):
        self.connection.close()

    def Envoyer_lot(self, messages=[], dlg_progress=None, afficher_confirmation_envoi=True, callback_succes=None):
        """ Envoi des messages par lot. callback_succes(message) est appelé
        dès qu'un message est accepté par Mailjet (historique au fil de l'eau). """
        index = 1
        total = len(messages)
        listeAnomalies = []
        listeSucces = []
        ne_pas_signaler_erreurs = False
        # Progression par étapes réellement franchies (préparation, pièces
        # jointes, envoi+attente, succès) et non plus un seul cran par
        # message entier : pour 1 message, l'ancien schéma
        # (maximum=len(messages)+1, un seul Update() avant l'envoi) laissait
        # la barre statique à 50% pendant toute la phase réelle d'envoi.
        maximum = total * _NB_ETAPES_PAR_MESSAGE + 1
        if dlg_progress is not None:
            # dlg_progress peut avoir été construite par l'appelant (ex.
            # DLG_Mailer.Envoyer(), qui l'utilise déjà pour afficher "Connexion
            # au serveur de messagerie...") avec un autre maximum : on aligne
            # sa plage sur notre propre schéma de progression, sans exiger de
            # l'appelant qu'il en connaisse le détail.
            dlg_progress.SetRange(maximum)

        for message in messages:
            while True:
                accepte = False
                try:
                    adresse = message.GetLabelDestinataires()
                    labelAdresse = _TexteUtf8(adresse)
                    sujet = _TexteUtf8(message.sujet) if message.sujet else None
                    base = (index - 1) * _NB_ETAPES_PAR_MESSAGE

                    # Si la dlg_progress a été fermée (ou n'a jamais existé), on la (ré)ouvre.
                    if dlg_progress is None:
                        dlg_progress = wx.ProgressDialog(_(u"Envoi des mails"), _(u""), maximum=maximum, parent=None)
                        dlg_progress.SetSize((450, 140))
                        dlg_progress.CenterOnScreen()

                    # 1. Préparation.
                    dlg_progress.Update(
                        base + _ETAPE_PREPARATION,
                        _LibelleProgressionEnvoi(index, total, labelAdresse, sujet),
                    )

                    # 2. Pièces jointes (images incluses + fichiers joints), si présentes.
                    fichiers_joints = list(message.images) + list(message.fichiers)
                    if fichiers_joints:
                        taille_totale = sum(
                            os.path.getsize(fichier) for fichier in fichiers_joints if os.path.exists(fichier)
                        )
                        if len(fichiers_joints) == 1:
                            etape_texte = _(u"Préparation de 1 pièce jointe (%s)...") % _FormaterTailleOctets(taille_totale)
                        else:
                            etape_texte = _(u"Préparation de %d pièces jointes (%s)...") % (
                                len(fichiers_joints), _FormaterTailleOctets(taille_totale),
                            )
                        dlg_progress.Update(
                            base + _ETAPE_PIECES_JOINTES,
                            _LibelleProgressionEnvoi(index, total, labelAdresse, sujet, etape_texte),
                        )

                    # 3. Connexion/envoi + attente de la réponse : un seul appel
                    # bloquant (mailjet_rest exécute la requête HTTP de façon
                    # synchrone -- aucun évènement wx n'est traité, donc aucune
                    # animation possible pendant l'attente réseau elle-même).
                    # Le libellé n'est donc affiché qu'une fois, juste avant
                    # l'appel : c'est le seul moment où il est garanti d'être
                    # réellement peint à l'écran avant le blocage.
                    dlg_progress.Update(
                        base + _ETAPE_ENVOI_ET_ATTENTE,
                        _LibelleProgressionEnvoi(
                            index, total, labelAdresse, sujet,
                            _(u"Envoi via Mailjet — attente de la réponse..."),
                        ),
                    )

                    _ExigerAcceptation(self.Envoyer(message))
                    accepte = True
                    listeSucces.append(message)
                    _RetirerAnomalies(listeAnomalies, message)
                    _NotifierSucces(callback_succes, message)

                    # 4. Succès.
                    dlg_progress.Update(
                        base + _ETAPE_SUCCES,
                        _LibelleProgressionEnvoi(index, total, labelAdresse, sujet, _(u"Envoi terminé avec succès")),
                    )
                except Exception as err:
                    # Toute exception survenue pendant la préparation, le
                    # calcul de taille des pièces jointes, l'appel à
                    # mailjet_rest (encodage + requête HTTP, dans Envoyer()),
                    # l'analyse de la réponse ou le formatage de l'erreur
                    # elle-même est capturée ici : aucune de ces phases ne
                    # doit laisser la dlg_progress ouverte dans un état
                    # incohérent.
                    try:
                        err_texte = _TexteUtf8(err)
                    except Exception:
                        # Filet ciblé : ne concerne que le formatage de
                        # l'erreur elle-même, ne masque jamais l'erreur
                        # d'origine (toujours mémorisée/affichée ensuite).
                        err_texte = repr(err)

                    if accepte:
                        # Une panne d'affichage après acceptation ne justifie jamais un renvoi.
                        print(("Message accepté par Mailjet ; affichage de progression impossible : %s" % err_texte))
                        dlg_progress = _FermerProgressDialog(dlg_progress)
                        break
                    listeAnomalies.append((message, err_texte))
                    print(("Erreur dans l'envoi d'un mail : %s..." % err_texte))
                    traceback.print_exc(file=sys.stdout)

                    if ne_pas_signaler_erreurs == False:

                        # La dlg_progress est toujours détruite avant
                        # l'affichage d'une boîte d'erreur bloquante, quelle
                        # que soit la phase où l'exception est survenue.
                        # Idempotent : jamais de double Destroy() (dlg_progress
                        # est remise à None juste après par _FermerProgressDialog).
                        dlg_progress = _FermerProgressDialog(dlg_progress)

                        # Affichage de l'erreur
                        intro = _(u"L'erreur suivante a été détectée :")
                        detail = err_texte
                        if index <= total - 1:
                            conclusion = _(u"Souhaitez-vous quand même continuer l'envoi des autres emails ?")
                            boutons = [_(u"Réessayer"), _(u"Continuer"),
                                       _(u"Continuer et ne plus signaler les erreurs"), _(u"Arrêter")]
                        else:
                            conclusion = None
                            boutons = [_(u"Réessayer"), _(u"Arrêter"), ]
                        dlgErreur = DLG_Messagebox.Dialog(None, titre=_(u"Erreur"), introduction=intro, detail=detail,
                                                          conclusion=conclusion, icone=wx.ICON_ERROR, boutons=boutons)
                        reponse = dlgErreur.ShowModal()
                        dlgErreur.Destroy()
                        if reponse == 0:
                            continue
                        if reponse == 2:
                            ne_pas_signaler_erreurs = True
                        if reponse == 3:
                            _AfficherCompteRendu(self, messages, listeSucces, listeAnomalies, messages[index:],
                                                afficher_confirmation_envoi)
                            return listeSucces
                break

            if total > 1:
                time.sleep(1)
            index += 1

        # Fin de la gauge
        if dlg_progress is not None:
            try:
                dlg_progress.Update(maximum, _(u"Fin de l'envoi."))
            except Exception as err:
                print(("Affichage de fin de lot Mailjet impossible : %s" % _TexteUtf8(err)))
            finally:
                dlg_progress = _FermerProgressDialog(dlg_progress)

        _AfficherCompteRendu(self, messages, listeSucces, listeAnomalies, [], afficher_confirmation_envoi)

        return listeSucces

    def Fermer(self):
        pass




if __name__ == u"__main__":
    # Préparation du message
    message = Message(destinataires=[""], sujet=u"Sujet du mail", texte_html="<p>Ceci est le <b>texte</b> html</p>", fichiers=[], images=[])

    # Envoi du message
    messagerie = Messagerie(backend='Mailjet', hote=None, port=None, utilisateur=None, motdepasse=None, email_exp=None, nom_exp=None, timeout=None, use_tls=False)
    messagerie.Connecter()
    messagerie.Envoyer(message)
    messagerie.Fermer()
