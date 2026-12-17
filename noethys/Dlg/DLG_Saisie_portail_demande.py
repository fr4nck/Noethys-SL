#!/usr/bin/env python
# -*- coding: utf-8 -*-
#------------------------------------------------------------------------
# Application :    Noethys, gestion multi-activités
# Site internet :  www.noethys.com
# Auteur:          Ivan LUCAS
# Copyright:       (c) 2010-16 Ivan LUCAS
# Licence:         Licence GNU GPL
#------------------------------------------------------------------------


import Chemins
from Utils import UTILS_Adaptations
from Utils.UTILS_Traduction import _
import wx
from Utils import UTILS_Attente
import wx.html as html
import datetime, re, os
import GestionDB
import FonctionsPerso
from Ctrl import CTRL_Bouton_image
from Utils import UTILS_Envoi_email
from Utils import UTILS_Diagnostic_ui
from Utils import UTILS_Etapes_ui
from Utils import UTILS_Emails_acceptes
from Utils import UTILS_Facturation
from Utils import UTILS_Dates
from Utils import UTILS_Texte
from Utils import UTILS_Dialogs
from Dlg import DLG_Badgeage_grille
from Utils.UTILS_Decimal import FloatToDecimal as FloatToDecimal
from Utils import UTILS_Config
from Utils import UTILS_Parametres
from Utils import UTILS_Portail_reservations as regles_reservations
from Utils import UTILS_Portail_reconciliation
from Utils import UTILS_Portail_situation
from Utils import UTILS_Portail_affichage
SYMBOLE = UTILS_Config.GetParametre("monnaie_symbole", u"€")


def ParseVentilationPaiement(ventilation):
    """Décode la ventilation Connecthys d'un paiement en ligne.

    Le format historique est une liste séparée par des virgules : ``F<ID>#<montant>``
    pour une facture et ``P<ID>#<montant>`` pour une période. Une entrée inconnue
    ou incomplète est rejetée explicitement afin de ne jamais réutiliser le type
    de l'élément précédent. Les segments vides périphériques sont tolérés pour
    rester compatibles avec une éventuelle virgule finale historique.
    """
    dict_paiements = {"facture": {}, "periode": {}}
    if ventilation is None or (u"%s" % ventilation).strip() == "":
        raise ValueError(u"ventilation vide")

    types = {"F": "facture", "P": "periode"}
    nbre_elements = 0
    valeurs = (u"%s" % ventilation).split(",")
    for index, valeur in enumerate(valeurs):
        valeur = valeur.strip()
        if not valeur:
            # Compatibilité historique : une unique virgule finale est tolérée.
            # Un segment vide en tête ou au milieu est en revanche une donnée
            # malformée et doit interrompre le traitement du paiement.
            if index == len(valeurs) - 1 and index > 0:
                continue
            raise ValueError(u"entrée de ventilation vide")
        type_impaye = types.get(valeur[0])
        if type_impaye is None:
            raise ValueError(u"type de ventilation inconnu : %s" % valeur[0])

        morceaux = valeur[1:].split("#")
        if len(morceaux) != 2 or not morceaux[0] or not morceaux[1]:
            raise ValueError(u"entrée de ventilation invalide : %s" % valeur)
        try:
            ID = int(morceaux[0])
            montant = float(morceaux[1])
        except (TypeError, ValueError):
            raise ValueError(u"entrée de ventilation invalide : %s" % valeur)

        dict_paiements[type_impaye][ID] = montant
        nbre_elements += 1

    if nbre_elements == 0:
        raise ValueError(u"ventilation vide")
    return dict_paiements

if 'phoenix' in wx.PlatformInfo:
    from wx.adv import DatePickerCtrl, DP_DROPDOWN, EVT_DATE_CHANGED
else :
    from wx import DatePickerCtrl, DP_DROPDOWN, EVT_DATE_CHANGED


DICT_RENSEIGNEMENTS = {"nom" : u"Nom", "prenom" : u"Prénom", "date_naiss" : u"Date de naissance", "cp_naiss" : u"CP de naissance", "ville_naiss" : u"Ville de naissance", "rue_resid" : u"Adresse - Rue", "cp_resid" : u"Adresse - CP", "ville_resid" : u"Adresse - Ville",
                    "tel_domicile" : u"Tél. Domicile", "tel_mobile" : u"Tél. Mobile", "mail" : u"Email", "profession" : u"Profession", "employeur" : u"Employeur", "travail_tel" : u"Tél. Pro.", "travail_mail" : u"Email Pro."}



class CTRL_Html(html.HtmlWindow):
    def __init__(self, parent, texte="", couleurFond=(255, 255, 255), style=wx.SIMPLE_BORDER):
        html.HtmlWindow.__init__(self, parent, -1, style=style)  # , style=wx.html.HW_NO_SELECTION | wx.html.HW_SCROLLBAR_NEVER | wx.NO_FULL_REPAINT_ON_RESIZE)
        self.parent = parent
        self.texte = ""
        if "gtk2" in wx.PlatformInfo:
            self.SetStandardFonts()
        self.SetBorders(3)
        self.couleurFond = couleurFond
        font = self.parent.GetFont()
        self.SetFont(font)
        self.SetTexte(texte)

    def SetTexte(self, texte=""):
        self.texte = texte
        self.SetPage(u"""<BODY><FONT SIZE=2 COLOR='#000000'>%s</FONT></BODY>""" % texte)
        #self.SetBackgroundColour(self.couleurFond)

    def GetTexte(self):
        return self.texte



class MyDatePickerCtrl(DatePickerCtrl):
    def __init__(self, parent):
        DatePickerCtrl.__init__(self, parent, -1, style=DP_DROPDOWN)
        self.parent = parent
        self.Bind(EVT_DATE_CHANGED, self.OnDateChanged)
        self.Bind(wx.EVT_CHILD_FOCUS, self.OnFocus)

    def OnFocus(self,event):
        event.Skip(False)       #évite la propagation vers le 'PySwigObject' object

    def SetDate(self, dateDD=None):
        jour = dateDD.day
        mois = dateDD.month-1
        annee = dateDD.year
        date = wx.DateTime()
        date.Set(jour, mois, annee)
        self.SetValue(date)

    def GetDate(self):
        date = self.GetValue()
        dateDD = datetime.date(date.GetYear(), date.GetMonth()+1, date.GetDay())
        return dateDD

    def OnDateChanged(self, event):
        # Le contenu peut etre loge dans une fenetre defilante pour garder
        # les boutons de traitement accessibles sur les petits ecrans.
        dialogue = wx.GetTopLevelParent(self)
        if dialogue is not None and callable(getattr(dialogue, "Sauvegarde", None)):
            dialogue.Sauvegarde()


# -------------------------------------------------------------------------------------------------------------------------------------------

class CTRL_Choix_modele(wx.Choice):
    def __init__(self, parent, categorie=None):
        wx.Choice.__init__(self, parent, -1)
        self.parent = parent
        self.categorie = categorie
        self.defaut = None
        self.MAJ()

    def SetCategorie(self, categorie=""):
        self.categorie = categorie
        self.defaut = None
        self.MAJ()
        self.SetID(self.defaut)

    def MAJ(self):
        selectionActuelle = self.GetID()
        listeItems = self.GetListeDonnees()
        #if len(listeItems) == 0 :
        #    self.Enable(False)
        #else:
        #    self.Enable(True)
        self.SetItems(listeItems)
        # Re-sélection après MAJ
        if selectionActuelle != None :
            self.SetID(selectionActuelle)
        else:
            # Sélection par défaut
            self.SetID(self.defaut)

    def GetListeDonnees(self):
        listeItems = []
        self.dictDonnees = {}
        if self.categorie == None :
            return listeItems

        DB = GestionDB.DB()
        req = """SELECT IDmodele, nom, description, defaut
        FROM modeles_emails
        WHERE categorie='%s'
        ORDER BY nom;""" % self.categorie
        DB.ExecuterReq(req)
        listeDonnees = DB.ResultatReq()
        DB.Close()
        index = 0
        for IDmodele, nom, description, defaut in listeDonnees :
            listeItems.append(nom)
            self.dictDonnees[index] = {"ID" : IDmodele}
            if defaut == 1 :
                self.defaut = IDmodele
            index += 1
        return listeItems

    def SetID(self, ID=None):
        for index, values in self.dictDonnees.items():
            if values != None and values["ID"] == ID :
                 self.SetSelection(index)

    def GetID(self):
        index = self.GetSelection()
        if index == -1 : return None
        return self.dictDonnees[index]["ID"]

# -------------------------------------------------------------------------------------------------------------------------------------------

class CTRL_Solde(wx.TextCtrl):
    def __init__(self, parent):
        wx.TextCtrl.__init__(self, parent, id=-1, size=(90, -1), name="panel_solde", style=wx.ALIGN_RIGHT|wx.TE_READONLY)
        self.parent = parent
        font = self.GetFont()
        font.SetWeight(wx.BOLD)
        self.SetFont(font)
        self.SetToolTip(wx.ToolTip(_(u"Solde du compte de la famille")))

    def MAJ(self, IDfamille=None):
        if IDfamille == None :
            self.SetSolde(FloatToDecimal(0.0))
            return

        DB = GestionDB.DB()
        req = """SELECT IDfamille, SUM(montant)
        FROM reglements
        LEFT JOIN comptes_payeurs ON comptes_payeurs.IDcompte_payeur = reglements.IDcompte_payeur
        WHERE IDfamille=%d
        GROUP BY IDfamille
        ;""" % IDfamille
        DB.ExecuterReq(req)
        listeReglements = DB.ResultatReq()
        dictReglements = {}
        for IDfamille, montant in listeReglements :
            if (IDfamille in dictReglements) == False :
                dictReglements[IDfamille] = FloatToDecimal(0.0)
                dictReglements[IDfamille] += FloatToDecimal(montant)

        # Récupération des prestations
        req = """SELECT IDfamille, SUM(montant)
        FROM prestations
        WHERE IDfamille=%d
        GROUP BY IDfamille
        ;""" % IDfamille
        DB.ExecuterReq(req)
        listePrestations = DB.ResultatReq()
        dict_soldes = {}
        for IDfamille, montant in listePrestations :
            montant = FloatToDecimal(montant)
            if (IDfamille in dictReglements) == True :
                regle = dictReglements[IDfamille]
            else :
                regle = FloatToDecimal(0.0)
            dict_soldes[IDfamille] = regle - montant

        DB.Close()

        # Affichage du solde
        if IDfamille in dict_soldes :
            solde = dict_soldes[IDfamille]
        else :
            solde = FloatToDecimal(0.0)
        self.SetSolde(solde)


    def SetSolde(self, montant=FloatToDecimal(0.0)):
        """ MAJ integrale du controle avec MAJ des donnees """
        if montant > FloatToDecimal(0.0):
            label = u"+ %.2f %s" % (montant, SYMBOLE)
            self.SetBackgroundColour("#C4BCFC")  # Bleu
        elif montant == FloatToDecimal(0.0):
            label = u"0.00 %s" % SYMBOLE
            self.SetBackgroundColour("#5DF020")  # Vert
        else:
            label = u"- %.2f %s" % (-montant, SYMBOLE)
            self.SetBackgroundColour("#F81515")  # Rouge
        self.SetValue(label)
        self.Layout()
        self.Refresh()

    def GetSolde(self):
        return self.GetValue()


# -------------------------------------------------------------------------------------------------------------------------------------------

# CONNECTHYS-MAIL-MULTI-01 : notifications de réservation (confirmation,
# refus, modification, suppression) envoyées sans boîte de choix à toutes
# les adresses retenues par UTILS_Envoi_email.AdressesNotificationFamille.
# Factures et reçus comptables : hors périmètre (choix d'adresse inchangé).
CATEGORIES_NOTIFICATION_MULTI = ("reservations",)


def _NotificationMulti(track):
    return getattr(track, "categorie", None) in CATEGORIES_NOTIFICATION_MULTI


def _EtatNotificationDemande(track):
    """ État des notifications de la réponse à une demande (une requête) ;
    None hors périmètre ou sans identifiant. """
    if not _NotificationMulti(track) or getattr(track, "IDaction", None) in (None, ""):
        return None
    from Utils import UTILS_Emails_acceptes
    try:
        suivi = UTILS_Emails_acceptes.LireSuivi(UTILS_Envoi_email.CleSuiviDemande(track.IDaction, "reponse"))
    except UTILS_Emails_acceptes.SuiviIllisible as err:
        suivi = err
    except Exception:
        return None
    if not isinstance(suivi, Exception) and suivi.EstVide():
        suivi = None
    return UTILS_Emails_acceptes.EtatNotification(suivi, getattr(track, "email_date", None))


def _DetailNotification(etat):
    """ Compte rendu affiché après un envoi NON abouti : seules les adresses
    en échec ou à vérifier sont citées (RC12.1, décision de la direction du
    17/12/2026 : un envoi réussi ne fait l'objet d'aucune boîte ni mention,
    plusieurs dizaines de réservations pouvant être traitées par jour). """
    if etat is None:
        return u""
    lignes = []
    if etat["echecs"]:
        lignes.append(_(u"En échec : %s\nUn nouveau clic sur « Envoyer » ne visera que les adresses non encore acceptées.")
                      % u", ".join(etat["echecs"]))
    if etat["a_verifier"]:
        lignes.append(_(u"Acceptation incertaine (le message a peut-être été reçu) : %s\nAucun renvoi automatique : "
                        u"vérifiez l'historique des emails ou le suivi Mailjet.") % u", ".join(etat["a_verifier"]))
    if not lignes:
        return u""
    return u"\n\n" + u"\n\n".join(lignes) + u"\n\n" + _(u"L'état de la demande n'est pas modifié par le résultat de la notification.")


def _RefuserTraitementReentrant(fonction):
    """Refuser uniquement les traitements simultanes, pas les reprises."""
    def executer(self, *args, **kwargs):
        if getattr(self, "_traitement_en_cours", False):
            return False
        self._traitement_en_cours = True
        try:
            if getattr(self.track, "categorie", None) == "reservations":
                try:
                    with UTILS_Portail_reconciliation.ExecutionExclusive(self.track.IDaction):
                        return fonction(self, *args, **kwargs)
                except UTILS_Portail_reconciliation.ReconciliationRequise as erreur:
                    journal = getattr(self.track, "EcritLog", None)
                    if callable(journal):
                        journal(_(u"[ERREUR] %s") % erreur)
                    return False
            return fonction(self, *args, **kwargs)
        finally:
            self._traitement_en_cours = False
    return executer

class Dialog(wx.Dialog):
    def __init__(self, parent, track=None, tracks=[]):
        wx.Dialog.__init__(self, parent, -1, style=wx.DEFAULT_DIALOG_STYLE|wx.RESIZE_BORDER|wx.MAXIMIZE_BOX|wx.MINIMIZE_BOX)
        diagnostic_recette = os.environ.get("NOETHYS_SL_RECETTE_CONNECTHYS_DIAGNOSTIC") == "1"
        if diagnostic_recette:
            print("RECETTE_CONNECTHYS_DIALOG_INIT_DEBUT", flush=True)
        self.track = track
        self.tracks = tracks
        # Garde local contre un second clic durant une boucle modale.
        self._traitement_en_cours = False
        # Une operation metier deja executee ne doit pas etre rejouee lorsque
        # seule la finalisation portail_actions a echoue.
        self._finalisation_en_attente = None
        self._finalisation_en_cours = False

        # Bandeau spécial
        self.panel_bandeau = wx.Panel(self, -1)
        self.panel_bandeau.SetBackgroundColour(wx.Colour(255, 255, 255))

        self.ctrl_image = wx.StaticBitmap(self.panel_bandeau, -1, wx.Bitmap(Chemins.GetStaticPath(u"Images/32x32/Calendrier_modifier.png"), wx.BITMAP_TYPE_ANY))
        self.label_action = wx.StaticText(self.panel_bandeau, -1, _(u"Réservation de dates"))
        self.label_action.SetFont(wx.Font(11, wx.DEFAULT, wx.NORMAL, wx.BOLD, 0, ""))
        self.ligne1 = wx.StaticLine(self.panel_bandeau, -1)
        self.label_horodatage = wx.StaticText(self.panel_bandeau, -1, _(u"Mardi 26 juillet a 14h10"))
        self.label_horodatage.SetFont(wx.Font(8, wx.DEFAULT, wx.NORMAL, wx.NORMAL, 0, ""))

        # Navigation
        self.bouton_premier = wx.BitmapButton(self.panel_bandeau, 10, wx.Bitmap(Chemins.GetStaticPath(u"Images/32x32/Premier.png"), wx.BITMAP_TYPE_ANY))
        self.bouton_precedent = wx.BitmapButton(self.panel_bandeau, 20, wx.Bitmap(Chemins.GetStaticPath(u"Images/32x32/Precedent.png"), wx.BITMAP_TYPE_ANY))
        self.bouton_precedent.SetMinSize((60, -1))
        self.bouton_suivant = wx.BitmapButton(self.panel_bandeau, 30, wx.Bitmap(Chemins.GetStaticPath(u"Images/32x32/Suivant.png"), wx.BITMAP_TYPE_ANY))
        self.bouton_suivant.SetMinSize((60, -1))
        self.bouton_dernier = wx.BitmapButton(self.panel_bandeau, 40, wx.Bitmap(Chemins.GetStaticPath(u"Images/32x32/Dernier.png"), wx.BITMAP_TYPE_ANY))
        self.ligne2 = wx.StaticLine(self.panel_bandeau, -1)

        # Demande
        self.box_demande_staticbox = wx.StaticBox(self, wx.ID_ANY, _(u"Demande"))

        self.label_famille = wx.StaticText(self, -1, _(u"Famille :"))
        self.ctrl_famille = wx.TextCtrl(self, -1, "", style=wx.TE_READONLY)
        self.ctrl_famille.SetBackgroundColour(wx.WHITE)
        font = self.ctrl_famille.GetFont()
        font.SetWeight(wx.BOLD)
        self.ctrl_famille.SetFont(font)

        self.bouton_famille = wx.BitmapButton(self, -1, wx.Bitmap(Chemins.GetStaticPath("Images/16x16/Famille.png"), wx.BITMAP_TYPE_ANY))

        # Le solde global est affiche dans la colonne "Soldes" des Informations.
        # Conserver ce controle masque pour le calcul et {SOLDE_FAMILLE}
        # dans les modeles de reponse email (compatibilite fonctionnelle).
        self.ctrl_solde = CTRL_Solde(self)
        self.ctrl_solde.Hide()

        self.label_description = wx.StaticText(self, -1, _(u"Description :"))
        self.ctrl_description = CTRL_Html(self, couleurFond=self.GetBackgroundColour())
        self.ctrl_description.SetMinSize((-1, 130))

        self.label_commentaire = wx.StaticText(self, -1, _(u"Commentaire :"))
        self.ctrl_commentaire = CTRL_Html(self, couleurFond=self.GetBackgroundColour())
        self.ctrl_commentaire.SetMinSize((-1, 40))

        self.label_informations = wx.StaticText(self, -1, _(u"Informations :"))
        self.ctrl_informations = CTRL_Html(self, couleurFond=self.GetBackgroundColour(),
                                          style=wx.BORDER_NONE)
        self.ctrl_informations.SetMinSize((-1, 40))

        if diagnostic_recette:
            print("RECETTE_CONNECTHYS_DIALOG_SITUATION_DEBUT", flush=True)
        self._ConstruireSituationFamille()
        if diagnostic_recette:
            print("RECETTE_CONNECTHYS_DIALOG_SITUATION_FIN", flush=True)

        # Traitement
        self.box_traitement_staticbox = wx.StaticBox(self, wx.ID_ANY, _(u"Traitement"))

        self.label_etat = wx.StaticText(self, -1, _(u"Etat :"), style=wx.ALIGN_RIGHT)
        self.radio_attente = wx.RadioButton(self, -1, _(u"En attente"), style=wx.RB_GROUP)
        self.radio_validation = wx.RadioButton(self, -1, _(u"Traité le"))
        self.ctrl_date_validation = MyDatePickerCtrl(self)

        self.image_email_reponse = wx.StaticBitmap(self, -1, wx.Bitmap(Chemins.GetStaticPath("Images/16x16/Emails_exp.png"), wx.BITMAP_TYPE_ANY))
        self.label_email_reponse = wx.StaticText(self, -1, "")

        self.label_reponse = wx.StaticText(self, -1, _(u"Réponse :"))
        self.ctrl_reponse = wx.TextCtrl(self, -1, "", style=wx.TE_MULTILINE)
        self.ctrl_reponse.SetMinSize((-1, 60))

        # Email
        self.label_email = wx.StaticText(self, -1, _(u"Email :"))
        self.bouton_envoyer = CTRL_Bouton_image.CTRL(self, texte=_(u"Envoyer"), cheminImage="Images/32x32/Emails_exp.png")
        self.bouton_editeur = CTRL_Bouton_image.CTRL(self, texte=_(u"Editeur d'Emails"), cheminImage="Images/32x32/Editeur_email.png")
        self.label_modele = wx.StaticText(self, -1, _(u"Modèle :"))
        self.ctrl_modele_email = CTRL_Choix_modele(self, categorie=None)
        self.ctrl_modele_email.SetMinSize((280, -1))
        self.bouton_gestion_modeles = wx.BitmapButton(self, -1, wx.Bitmap(Chemins.GetStaticPath(u"Images/16x16/Mecanisme.png"), wx.BITMAP_TYPE_ANY))

        # CTRL Grille des conso
        self.ctrl_grille = DLG_Badgeage_grille.CTRL(self)
        self.ctrl_grille.Show(False)

        # Commandes
        self.bouton_aide = CTRL_Bouton_image.CTRL(self, texte=_(u"Aide"), cheminImage="Images/32x32/Aide.png")
        self.bouton_automatique = CTRL_Bouton_image.CTRL(self, texte=_(u"Automatique"), cheminImage="Images/32x32/Magique.png")
        self.bouton_manuel = CTRL_Bouton_image.CTRL(self, texte=_(u"Manuel"), cheminImage="Images/32x32/Edition.png")
        self.bouton_fermer = CTRL_Bouton_image.CTRL(self, texte=_(u"Fermer"), cheminImage="Images/32x32/Fermer.png")

        # La demande, la situation familiale et les options de traitement
        # defilent ensemble. Bandeau et commandes restent fixes et accessibles
        # meme sur un ecran peu haut (fenetre 1024x768 / runner Windows).
        self.scroll_contenu = wx.ScrolledWindow(
            self, -1, style=wx.VSCROLL | wx.HSCROLL | wx.BORDER_NONE)
        controles_fixes = {
            self.panel_bandeau, self.ctrl_grille, self.bouton_aide,
            self.bouton_automatique, self.bouton_manuel,
            self.bouton_fermer, self.scroll_contenu,
            # RC12.1 (ergonomie) : le bloc « Traitement » est placé hors du
            # panneau défilant ; ses contrôles restent donc enfants de la fiche.
            self.box_traitement_staticbox, self.label_etat,
            self.radio_attente, self.radio_validation,
            self.ctrl_date_validation, self.image_email_reponse,
            self.label_email_reponse, self.label_reponse, self.ctrl_reponse,
            self.label_email, self.bouton_envoyer, self.bouton_editeur,
            self.label_modele, self.ctrl_modele_email,
            self.bouton_gestion_modeles,
        }
        for controle in tuple(self.GetChildren()):
            if controle not in controles_fixes:
                controle.Reparent(self.scroll_contenu)

        self.__set_properties()
        self.__do_layout()

        self.Bind(wx.EVT_BUTTON, self.OnNavigation, self.bouton_premier)
        self.Bind(wx.EVT_BUTTON, self.OnNavigation, self.bouton_precedent)
        self.Bind(wx.EVT_BUTTON, self.OnNavigation, self.bouton_suivant)
        self.Bind(wx.EVT_BUTTON, self.OnNavigation, self.bouton_dernier)
        self.Bind(wx.EVT_BUTTON, self.OnBoutonFamille, self.bouton_famille)
        self.Bind(wx.EVT_RADIOBUTTON, self.OnRadioEtat, self.radio_attente)
        self.Bind(wx.EVT_RADIOBUTTON, self.OnRadioEtat, self.radio_validation)
        self.Bind(wx.EVT_BUTTON, self.OnBoutonEnvoyer, self.bouton_envoyer)
        self.Bind(wx.EVT_BUTTON, self.OnBoutonEditeur, self.bouton_editeur)
        self.Bind(wx.EVT_BUTTON, self.OnBoutonModeles, self.bouton_gestion_modeles)
        self.Bind(wx.EVT_BUTTON, self.OnBoutonAide, self.bouton_aide)
        self.Bind(wx.EVT_BUTTON, self.OnBoutonAutomatique, self.bouton_automatique)
        self.Bind(wx.EVT_BUTTON, self.OnBoutonManuel, self.bouton_manuel)
        self.Bind(wx.EVT_BUTTON, self.OnBoutonFermer, self.bouton_fermer)
        self.Bind(wx.EVT_CLOSE, self.OnClose)

        # Diagnostic technique facultatif (aucun identifiant ni contenu metier).
        self._diag_ui = UTILS_Diagnostic_ui.Diagnostic(self, role="demande")

        # Init
        if diagnostic_recette:
            print("RECETTE_CONNECTHYS_DIALOG_IMPORT_DEBUT", flush=True)
        self.Importation()
        if diagnostic_recette:
            print("RECETTE_CONNECTHYS_DIALOG_IMPORT_FIN", flush=True)
        self.MAJ()
        if diagnostic_recette:
            print("RECETTE_CONNECTHYS_DIALOG_MAJ_FIN", flush=True)


    def _ConstruireSituationFamille(self):
        """Trois colonnes natives integrees a Demande > Informations."""
        self.panel_situation = wx.Panel(self, -1, style=wx.BORDER_NONE)
        self.panel_situation.SetToolTip(wx.ToolTip(
            _(u"Le solde au jour exclut les opérations futures. Les factures "
              u"sont recalculées selon les ventilations. Cette synthèse "
              u"n'effectue aucune écriture comptable.")))

        def titre(parent, texte):
            label = wx.StaticText(parent, -1, texte)
            police = label.GetFont()
            police.SetWeight(wx.BOLD)
            label.SetFont(police)
            return label

        self.situation_solde_carte = wx.Panel(
            self.panel_situation, -1, style=wx.BORDER_NONE)
        self.situation_factures_carte = wx.Panel(
            self.panel_situation, -1, style=wx.BORDER_NONE)
        self.situation_adhesion_carte = wx.Panel(
            self.panel_situation, -1, style=wx.BORDER_NONE)

        self.situation_solde_titre = titre(
            self.situation_solde_carte, _(u"Soldes"))
        self.situation_solde_jour = wx.StaticText(
            self.situation_solde_carte, -1, _(u"Solde du jour : —"),
            style=wx.ST_NO_AUTORESIZE)
        self.situation_solde_global = wx.StaticText(
            self.situation_solde_carte, -1, _(u"Solde global : —"),
            style=wx.ST_NO_AUTORESIZE)
        self.situation_solde_annulations = wx.StaticText(
            self.situation_solde_carte, -1, _(u"Taux d'annulation : —"),
            style=wx.ST_NO_AUTORESIZE)
        self.situation_solde_historique = wx.StaticText(
            self.situation_solde_carte, -1, _(u"Historique non disponible"),
            style=wx.ST_NO_AUTORESIZE)
        self.situation_solde_annulations.SetToolTip(wx.ToolTip(
            _(u"Historique des demandes de réservation de toute la famille "
              u"passées par le portail, traitées automatiquement ou "
              u"manuellement. Seules les demandes encore conservées "
              u"peuvent être prises en compte.")))
        sizer_soldes = wx.BoxSizer(wx.VERTICAL)
        sizer_soldes.Add(self.situation_solde_titre, 0, wx.ALL, 8)
        sizer_soldes.Add(self.situation_solde_jour, 0, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.BOTTOM, 8)
        sizer_soldes.Add(self.situation_solde_global, 0, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.BOTTOM, 7)
        sizer_soldes.Add(self.situation_solde_annulations, 0,
                         wx.EXPAND | wx.LEFT | wx.RIGHT | wx.BOTTOM, 7)
        sizer_soldes.Add(self.situation_solde_historique, 0,
                         wx.EXPAND | wx.LEFT | wx.RIGHT | wx.BOTTOM, 7)
        self.situation_solde_carte.SetSizer(sizer_soldes)

        self.situation_factures_titre = titre(
            self.situation_factures_carte, _(u"Factures impayées"))
        self.situation_factures_table = wx.ListCtrl(
            self.situation_factures_carte, -1,
            style=wx.LC_REPORT | wx.LC_SINGLE_SEL | wx.BORDER_SIMPLE)
        for indice, label, largeur in (
                (0, _(u"N° facture"), 75),
                (1, _(u"Période"), 67),
                (2, _(u"Montant"), 70),
                (3, _(u"Restant dû"), 78)):
            self.situation_factures_table.InsertColumn(
                indice, label, width=largeur)
        self.situation_factures_table.SetMinSize((-1, 85))
        self.situation_factures_total = wx.StaticText(
            self.situation_factures_carte, -1, _(u"Aucune facture impayée"),
            style=wx.ST_NO_AUTORESIZE)
        sizer_factures = wx.BoxSizer(wx.VERTICAL)
        sizer_factures.Add(self.situation_factures_titre, 0, wx.ALL, 7)
        sizer_factures.Add(self.situation_factures_table, 1,
                           wx.EXPAND | wx.LEFT | wx.RIGHT, 6)
        sizer_factures.Add(self.situation_factures_total, 0, wx.EXPAND | wx.ALL, 7)
        self.situation_factures_carte.SetSizer(sizer_factures)

        self.situation_adhesion_titre = titre(
            self.situation_adhesion_carte, _(u"Adhésion"))
        self.situation_adhesion_statut = wx.StaticText(
            self.situation_adhesion_carte, -1, _(u"À vérifier"),
            style=wx.ST_NO_AUTORESIZE)
        police_statut = self.situation_adhesion_statut.GetFont()
        police_statut.SetWeight(wx.BOLD)
        self.situation_adhesion_statut.SetFont(police_statut)
        self.situation_adhesion_dates = wx.StaticText(
            self.situation_adhesion_carte, -1, "",
            style=wx.ST_NO_AUTORESIZE)
        self.situation_adhesion_type = wx.StaticText(
            self.situation_adhesion_carte, -1, "",
            style=wx.ST_NO_AUTORESIZE)
        sizer_adhesion = wx.BoxSizer(wx.VERTICAL)
        sizer_adhesion.Add(self.situation_adhesion_titre, 0, wx.ALL, 8)
        sizer_adhesion.Add(self.situation_adhesion_statut, 0,
                          wx.EXPAND | wx.LEFT | wx.RIGHT | wx.BOTTOM, 8)
        sizer_adhesion.Add(self.situation_adhesion_dates, 0,
                          wx.EXPAND | wx.LEFT | wx.RIGHT | wx.BOTTOM, 8)
        sizer_adhesion.Add(self.situation_adhesion_type, 0,
                          wx.EXPAND | wx.LEFT | wx.RIGHT | wx.BOTTOM, 8)
        self.situation_adhesion_carte.SetSizer(sizer_adhesion)

        colonnes = wx.BoxSizer(wx.HORIZONTAL)
        # Donner un peu plus de place au tableau des factures (4 colonnes).
        for carte, proportion in ((self.situation_solde_carte, 3),
                                  (self.situation_factures_carte, 4),
                                  (self.situation_adhesion_carte, 3)):
            colonnes.Add(carte, proportion, wx.EXPAND | wx.LEFT | wx.RIGHT, 3)
        self.panel_situation.SetSizer(colonnes)
        self.panel_situation.SetMinSize((-1, 140))

    def __set_properties(self):
        self.SetTitle(_(u"Traitement des demandes"))
        self.bouton_premier.SetToolTip(wx.ToolTip(_(u"Cliquez ici pour accéder à la première demande de la liste")))
        self.bouton_precedent.SetToolTip(wx.ToolTip(_(u"Cliquez ici pour accéder à la demande précédente dans la liste")))
        self.bouton_suivant.SetToolTip(wx.ToolTip(_(u"Cliquez ici pour accéder à la demande suivante dans la liste")))
        self.bouton_dernier.SetToolTip(wx.ToolTip(_(u"Cliquez ici pour accéder à la dernière demande de la liste")))
        self.bouton_famille.SetToolTip(wx.ToolTip(_(u"Cliquez ici pour ouvrir la fiche famille")))
        self.radio_attente.SetToolTip(wx.ToolTip(_(u"Demande en attente")))
        self.radio_validation.SetToolTip(wx.ToolTip(_(u"Demande traitée")))
        self.ctrl_date_validation.SetToolTip(wx.ToolTip(_(u"Date de traitement de la demande")))
        self.ctrl_reponse.SetToolTip(wx.ToolTip(_(u"Cette réponse apparaîtra sur le portail et dans l'email de confirmation (si vous utilisez le mot-clé {DEMANDE_REPONSE} dans l'email). Cette réponse est générée automatiquement par Noethys mais vous pouvez la modifier librement.")))
        self.bouton_envoyer.SetToolTip(wx.ToolTip(_(u"Cliquez ici pour envoyer directement un email de réponse à la famille sans passer par l'éditeur d'Emails.")))
        self.bouton_editeur.SetToolTip(wx.ToolTip(_(u"Cliquez ici pour ouvrir l'éditeur d'Email afin d'envoyer un email de réponse à la famille")))
        self.ctrl_modele_email.SetToolTip(wx.ToolTip(_(u"Sélectionnez un modèle d'email")))
        self.bouton_gestion_modeles.SetToolTip(wx.ToolTip(_(u"Cliquez ici pour accéder à la gestion des modèles d'emails")))
        self.bouton_aide.SetToolTip(wx.ToolTip(_(u"Cliquez ici pour obtenir de l'aide")))
        self.bouton_automatique.SetToolTip(wx.ToolTip(_(u"Cliquez ici pour lancer le traitement automatique de cette demande")))
        self.bouton_manuel.SetToolTip(wx.ToolTip(_(u"Cliquez ici pour lancer le traitement manuel de cette demande")))
        self.bouton_fermer.SetToolTip(wx.ToolTip(_(u"Cliquez ici pour fermer la fenêtre")))
        self.SetMinSize((1010, 700))

    def __do_layout(self):
        grid_sizer_base = wx.FlexGridSizer(rows=5, cols=1, vgap=10, hgap=10)

        # Bandeau
        sizer_bandeau = wx.BoxSizer(wx.VERTICAL)
        grid_sizer_bandeau = wx.FlexGridSizer(rows=1, cols=3, vgap=10, hgap=10)

        # Image
        grid_sizer_bandeau.Add(self.ctrl_image, 0, wx.ALIGN_CENTER_VERTICAL, 0)

        # Titre
        sizer_titre = wx.BoxSizer(wx.VERTICAL)

        sizer_titre.Add(self.label_action, 0, 0, 0)
        sizer_titre.Add(self.ligne1, 0, wx.BOTTOM | wx.EXPAND | wx.TOP, 1)
        sizer_titre.Add(self.label_horodatage, 0, 0, 0)
        grid_sizer_bandeau.Add(sizer_titre, 1, wx.EXPAND, 0)

        # Navigation
        grid_sizer_navigation = wx.FlexGridSizer(rows=1, cols=4, vgap=5, hgap=5)
        grid_sizer_navigation.Add(self.bouton_premier, 0, 0, 0)
        grid_sizer_navigation.Add(self.bouton_precedent, 0, 0, 0)
        grid_sizer_navigation.Add(self.bouton_suivant, 0, 0, 0)
        grid_sizer_navigation.Add(self.bouton_dernier, 0, 0, 0)
        grid_sizer_bandeau.Add(grid_sizer_navigation, 1, wx.EXPAND, 0)

        grid_sizer_bandeau.AddGrowableCol(1)
        sizer_bandeau.Add(grid_sizer_bandeau, 1, wx.EXPAND | wx.ALL, 10)
        sizer_bandeau.Add(self.ligne2, 0, wx.EXPAND, 0)
        self.panel_bandeau.SetSizer(sizer_bandeau)
        grid_sizer_base.Add(self.panel_bandeau, 1, wx.EXPAND, 0)

        # Contenu
        grid_sizer_contenu = wx.FlexGridSizer(rows=2, cols=1, vgap=10, hgap=10)

        # Demande
        box_demande = wx.StaticBoxSizer(self.box_demande_staticbox, wx.VERTICAL)
        grid_sizer_demande = wx.FlexGridSizer(rows=4, cols=2, vgap=10, hgap=10)

        # Famille
        grid_sizer_demande.Add(self.label_famille, 0, wx.ALIGN_CENTER_VERTICAL | wx.ALIGN_RIGHT, 0)

        grid_sizer_famille = wx.FlexGridSizer(rows=1, cols=2, vgap=5, hgap=5)
        grid_sizer_famille.Add(self.ctrl_famille, 1, wx.EXPAND, 0)
        grid_sizer_famille.Add(self.bouton_famille, 0, 0, 0)
        grid_sizer_famille.AddGrowableCol(0)
        grid_sizer_demande.Add(grid_sizer_famille, 1, wx.EXPAND, 0)

        # Description
        grid_sizer_demande.Add(self.label_description, 0, wx.ALIGN_RIGHT, 0)
        grid_sizer_demande.Add(self.ctrl_description, 0, wx.EXPAND, 0)

        # Commentaire
        grid_sizer_demande.Add(self.label_commentaire, 0, wx.ALIGN_RIGHT, 0)
        grid_sizer_demande.Add(self.ctrl_commentaire, 0, wx.EXPAND, 0)

        # Informations
        grid_sizer_demande.Add(self.label_informations, 0, wx.ALIGN_RIGHT, 0)
        sizer_informations = wx.BoxSizer(wx.VERTICAL)
        sizer_informations.Add(self.ctrl_informations, 0, wx.EXPAND, 0)
        sizer_informations.Add(self.panel_situation, 0, wx.EXPAND, 0)
        grid_sizer_demande.Add(sizer_informations, 0, wx.EXPAND, 0)

        grid_sizer_demande.AddGrowableRow(1)
        grid_sizer_demande.AddGrowableCol(1)

        box_demande.Add(grid_sizer_demande, 1, wx.ALL | wx.EXPAND, 10)
        grid_sizer_contenu.Add(box_demande, 0, wx.EXPAND, 0)

        # Traitement
        box_traitement = wx.StaticBoxSizer(self.box_traitement_staticbox, wx.VERTICAL)
        grid_sizer_traitement = wx.FlexGridSizer(rows=3, cols=2, vgap=10, hgap=10)

        # Etat
        grid_sizer_traitement.Add(self.label_etat, 0, wx.ALIGN_CENTER_VERTICAL | wx.ALIGN_RIGHT, 0)
        self.label_etat.SetMinSize((self.label_commentaire.GetSize()[0], -1))

        self.grid_sizer_etat = wx.FlexGridSizer(rows=1, cols=6, vgap=5, hgap=5)
        self.grid_sizer_etat.Add(self.radio_attente, 0, wx.ALIGN_CENTER_VERTICAL, 0)
        self.grid_sizer_etat.Add(self.radio_validation, 0, wx.ALIGN_CENTER_VERTICAL, 0)
        self.grid_sizer_etat.Add(self.ctrl_date_validation, 0, wx.ALIGN_CENTER_VERTICAL, 0)
        self.grid_sizer_etat.Add( (5, 5), 0, wx.EXPAND, 0)
        self.grid_sizer_etat.Add(self.image_email_reponse, 0, wx.ALIGN_CENTER_VERTICAL, 0)
        self.grid_sizer_etat.Add(self.label_email_reponse, 0, wx.ALIGN_CENTER_VERTICAL, 0)
        self.grid_sizer_etat.AddGrowableCol(3)
        grid_sizer_traitement.Add(self.grid_sizer_etat, 1, wx.EXPAND, 0)

        # Réponse
        grid_sizer_traitement.Add(self.label_reponse, 0, wx.ALIGN_RIGHT, 0)
        grid_sizer_traitement.Add(self.ctrl_reponse, 0, wx.EXPAND, 0)

        # Email
        grid_sizer_traitement.Add( self.label_email, 0, wx.ALIGN_RIGHT|wx.ALIGN_CENTER_VERTICAL, 0)

        grid_sizer_email = wx.FlexGridSizer(rows=1, cols=6, vgap=5, hgap=5)
        grid_sizer_email.Add(self.bouton_envoyer, 0, wx.EXPAND, 0)
        grid_sizer_email.Add(self.bouton_editeur, 0, wx.EXPAND, 0)
        grid_sizer_email.Add( (5, 5), 0, 0, 0)
        grid_sizer_email.Add(self.label_modele, 0, wx.ALIGN_RIGHT|wx.ALIGN_CENTER_VERTICAL, 0)
        grid_sizer_email.Add(self.ctrl_modele_email, 0, wx.ALIGN_CENTER_VERTICAL, 0)
        grid_sizer_email.Add(self.bouton_gestion_modeles, 0, wx.ALIGN_CENTER_VERTICAL, 0)
        #grid_sizer_email.AddGrowableCol(2)
        grid_sizer_traitement.Add(grid_sizer_email, 1, wx.EXPAND, 0)

        grid_sizer_traitement.AddGrowableRow(1)
        grid_sizer_traitement.AddGrowableCol(1)

        box_traitement.Add(grid_sizer_traitement, 1, wx.ALL | wx.EXPAND, 10)
        # RC12.1 (ergonomie) : le bloc « Traitement » (dont Envoyer / Éditeur)
        # n'est plus dans le panneau défilant : toujours visible sans
        # défilement. Ses contrôles ont la fenêtre pour parent ; placés dans le
        # panneau défilant, ils se décalaient lors du défilement.

        grid_sizer_contenu.AddGrowableRow(0)
        grid_sizer_contenu.AddGrowableCol(0)
        self.scroll_contenu.SetMinSize((-1, 230))
        self.scroll_contenu.SetScrollRate(8, 14)
        self.scroll_contenu.SetSizer(grid_sizer_contenu)
        self.scroll_contenu.FitInside()
        grid_sizer_base.Add(self.scroll_contenu, 1,
                            wx.LEFT | wx.RIGHT | wx.EXPAND, 10)
        grid_sizer_base.Add(box_traitement, 0, wx.LEFT | wx.RIGHT | wx.EXPAND, 10)

        grid_sizer_base.Add(self.ctrl_grille, 1, wx.ALL | wx.EXPAND, 10)

        # Commandes
        grid_sizer_commandes = wx.FlexGridSizer(rows=1, cols=5, vgap=10, hgap=10)
        grid_sizer_commandes.Add(self.bouton_aide, 0, 0, 0)
        grid_sizer_commandes.Add((20, 20), 0, wx.EXPAND, 0)
        grid_sizer_commandes.Add(self.bouton_automatique, 0, 0, 0)
        grid_sizer_commandes.Add(self.bouton_manuel, 0, 0, 0)
        grid_sizer_commandes.Add(self.bouton_fermer, 0, 0, 0)
        grid_sizer_commandes.AddGrowableCol(1)
        grid_sizer_base.Add(grid_sizer_commandes, 1, wx.LEFT|wx.RIGHT|wx.BOTTOM|wx.EXPAND, 10)

        self.SetSizer(grid_sizer_base)
        grid_sizer_base.Fit(self)
        grid_sizer_base.AddGrowableRow(1)
        grid_sizer_base.AddGrowableCol(0)
        self.Layout()
        UTILS_Dialogs.AjusteSizePerso(self, __file__)
        UTILS_Dialogs.AjusterAZoneUtile(self)   # RC12.1 (ergonomie)
        self.CenterOnScreen()

    def Importation(self):
        DB = GestionDB.DB()

        # Récupération des unités de réservations
        req = """SELECT IDunite, IDactivite, nom, unites_principales, unites_secondaires, ordre
        FROM portail_unites;"""
        DB.ExecuterReq(req)
        listeDonnees = DB.ResultatReq()
        self.dictUnites = {}
        for IDunite, IDactivite, nom, unites_principales, unites_secondaires, ordre in listeDonnees :
            unites_principales = UTILS_Texte.ConvertStrToListe(unites_principales)
            unites_secondaires = UTILS_Texte.ConvertStrToListe(unites_secondaires)
            self.dictUnites[IDunite] = {
                "IDactivite" : IDactivite, "nom" : nom, "unites_principales" : unites_principales,
                "unites_secondaires" : unites_secondaires, "ordre" : ordre,
                }

        # Récupération des activités
        req = """SELECT IDactivite, nom, portail_reservations_limite, portail_reservations_absenti
        FROM activites;"""
        DB.ExecuterReq(req)
        listeDonnees = DB.ResultatReq()
        self.dictActivites = {}
        for IDactivite, nom, portail_reservations_limite, portail_reservations_absenti in listeDonnees :
            self.dictActivites[IDactivite] = {
                "nom" : nom, "portail_reservations_limite" : portail_reservations_limite,
                "portail_reservations_absenti" : portail_reservations_absenti,
                }

        DB.Close()

    def OnClose(self, event):
        if getattr(self, "_traitement_en_cours", False):
            if event.CanVeto():
                event.Veto()
            return
        sauve = self.Sauvegarde()
        if not sauve and getattr(self, "_finalisation_en_attente", None) is not None:
            # Panne SQL : la trace permet la reprise, sans interdire de fermer.
            self._finalisation_en_attente = None
            self._RestaurerEtatDurable()
        # Une simple edition refusee a deja retrouve l'etat SQL connu :
        # l'utilisateur peut alors fermer sans persister cette saisie.
        UTILS_Dialogs.SaveSizePerso(self, __file__)
        event.Skip()

    def OnBoutonAide(self, event):
        from Utils import UTILS_Aide
        UTILS_Aide.Aide("Traiterlesdemandesduportail")

    def OnBoutonFermer(self, event):
        if getattr(self, "_traitement_en_cours", False):
            return
        sauve = self.Sauvegarde()
        if not sauve and getattr(self, "_finalisation_en_attente", None) is not None:
            self._finalisation_en_attente = None
            self._RestaurerEtatDurable()
        UTILS_Dialogs.SaveSizePerso(self, __file__)
        self.EndModal(wx.ID_CANCEL)

    def OnRadioEtat(self, event=None):
        self.ctrl_date_validation.Enable(self.radio_validation.GetValue())
        self.ctrl_reponse.Enable(self.radio_validation.GetValue())
        self.bouton_envoyer.Enable(self.radio_validation.GetValue())
        self.bouton_editeur.Enable(self.radio_validation.GetValue())
        self.label_modele.Enable(self.radio_validation.GetValue())
        self.ctrl_modele_email.Enable(self.radio_validation.GetValue())
        self.bouton_gestion_modeles.Enable(self.radio_validation.GetValue())
        if self.track.action != "paiement_en_ligne" :
            self.bouton_automatique.Enable(not self.radio_validation.GetValue())
        else :
            self.bouton_automatique.Enable(False)
        ##self.bouton_automatique.Enable(not self.radio_validation.GetValue())
        self.bouton_manuel.Enable(
            not self.radio_validation.GetValue() or
            getattr(self.track, "categorie", None) == "reservations")

        if self.radio_validation.GetValue() == True :
            self.panel_bandeau.SetBackgroundColour(wx.Colour(220, 255, 220))
        else :
            self.panel_bandeau.SetBackgroundColour(wx.Colour(255, 255, 255))
        self.panel_bandeau.Refresh()

    def OnBoutonModeles(self, event):
        from Dlg import DLG_Modeles_emails
        dlg = DLG_Modeles_emails.Dialog(self, categorie=self.categorie_email)
        dlg.ShowModal()
        dlg.Destroy()
        ID = self.ctrl_modele_email.GetID()
        self.ctrl_modele_email.MAJ()
        self.ctrl_modele_email.SetID(ID)

    def _AfficherEtatEnregistre(self, etat, reponse, traitement_date):
        """Aligne widgets, boutons et bandeau sur un etat SQL deja commite."""
        self.SetEtat(etat=etat, traitement_date=traitement_date)
        self.ctrl_date_validation.SetDate(traitement_date or datetime.date.today())
        self.ctrl_reponse.ChangeValue(reponse if reponse is not None else "")
        self.panel_bandeau.Refresh()

    def _RestaurerEtatDurable(self):
        """Le track ne change qu'apres commit : l'ancienne valeur reste fiable.

        Cette garantie suppose qu'aucun autre poste n'a modifie simultanement
        la meme demande ; aucune relecture SQL supplementaire n'est supposee.
        """
        self._AfficherEtatEnregistre(
            self.track.etat, self.track.reponse, self.track.traitement_date,
        )

    def _ConfirmerEtatDurable(self, etat, reponse, traitement_date):
        self.track.etat = etat
        self.track.reponse = reponse
        self.track.traitement_date = traitement_date
        self._AfficherEtatEnregistre(etat, reponse, traitement_date)
        self.track.Refresh()

    def _ReservationsBloquees(self, afficher=True):
        """Compatibilite ancienne UI : aucune interdiction persistante."""
        return False

    def _SignalerReconciliation(self):
        """Journal uniquement : jamais de modale bloquante."""
        journal = getattr(self.track, "EcritLog", None)
        if callable(journal):
            journal(_(u"[AVERTISSEMENT] Tentative de réservations interrompue : "
                      u"vérifiez la grille avant confirmation. Le traitement "
                      u"manuel et le traitement automatique restent accessibles."))

    def _FinaliserTraitementEnAttente(self):
        """Retente UNIQUEMENT portail_actions, jamais Save_grille ou Traiter."""
        finalisation = getattr(self, "_finalisation_en_attente", None)
        if finalisation is None or getattr(self, "_finalisation_en_cours", False):
            return False
        if finalisation["IDaction"] != self.track.IDaction:
            return False
        self._finalisation_en_cours = True
        try:
            etat = finalisation["etat"]
            reponse = finalisation["reponse"]
            traitement_date = finalisation["traitement_date"]
            try:
                succes = self.EnregistrerDemande(etat, reponse, traitement_date)
            except Exception:
                self._RestaurerEtatDurable()
                raise
            if not succes:
                self._RestaurerEtatDurable()
                return False
            jeton = finalisation.get("jeton_reservations")
            try:
                self._ConfirmerEtatDurable(etat, reponse, traitement_date)
                if jeton is not None:
                    # Apres le commit portail_actions, jamais avant : une panne
                    # de nettoyage laisse une barriere au redemarrage.
                    UTILS_Portail_reconciliation.Terminer(self.track.IDaction, jeton)
            except Exception:
                if jeton is None:
                    raise
                self._SignalerReconciliation()
                return False
            self._finalisation_en_attente = None
            return True
        finally:
            self._finalisation_en_cours = False

    def _ReprendreReservationsManuellement(self):
        """Compatibilite : traitement manuel normal, sans quarantaine."""
        return self.Traitement(mode="manuel")

    def Sauvegarde(self):
        if getattr(self, "_traitement_en_cours", False) and getattr(self, "_finalisation_en_attente", None) is None:
            return False
        # Apres un traitement metier applique, ne jamais enregistrer la
        # selection UI a la place de sa finalisation en attente.
        if getattr(self, "_finalisation_en_attente", None) is not None:
            return self._FinaliserTraitementEnAttente()
        if self._ReservationsBloquees():
            return False

        if self.radio_validation.GetValue() == True :
            etat = "validation"
            reponse = self.ctrl_reponse.GetValue() or None
            traitement_date = self.ctrl_date_validation.GetDate()
        else :
            etat = "attente"
            traitement_date = None
            reponse = None

        # AVANT : track.Refresh() annoncait l'etat avant commit SQL, alors
        # qu'une panne UPDATE conservait "attente" en base. Le track reste
        # maintenant inchange jusqu'au commit confirme.
        try:
            succes = self.EnregistrerDemande(etat, reponse, traitement_date)
        except Exception:
            self._RestaurerEtatDurable()
            raise
        if not succes:
            self._RestaurerEtatDurable()
            return False
        self._ConfirmerEtatDurable(etat, reponse, traitement_date)
        return True

    def EnregistrerDemande(self, etat, reponse, traitement_date):
        from Utils import UTILS_Emails_acceptes
        DB = GestionDB.DB()
        try:
            try:
                if getattr(DB, "echec", 0) == 1 :
                    raise RuntimeError(_(u"Base inaccessible : %s") % getattr(DB, "erreur", u""))
                req = "UPDATE portail_actions SET etat=?, reponse=?, traitement_date=?, email_date=? WHERE IDaction=?"
                if DB.isNetwork == True :
                    req = req.replace("?", "%s")
                DB.cursor.execute(req, (etat, reponse, traitement_date, self.track.email_date, self.track.IDaction))
                # RC12.1 : le suivi des notifications est CONSERVÉ après
                # l'enregistrement (plus d'EffacerConfirmationsCompletes) : un
                # message identique déjà accepté n'est jamais renvoyé sans
                # confirmation explicite de l'opérateur.
                DB.connexion.commit()
            except Exception as err:
                try:
                    DB.connexion.rollback()
                except Exception:
                    pass
                print(u"Enregistrement de la demande %s impossible : %s" % (self.track.IDaction, err))
                detail = _(u"L'état de cette demande n'a pas pu être enregistré :\n%s\n\n"
                           u"Le suivi des emails déjà acceptés est conservé : un nouveau "
                           u"traitement ne les renverra pas.") % err
                if getattr(self, "_finalisation_en_attente", None) is not None:
                    detail += _(u"\n\nLes opérations métier ont pu être enregistrées. "
                                u"Une nouvelle tentative Automatique/Manuel dans cette "
                                u"fenêtre ne retentera que l'enregistrement de la demande, "
                                u"pas les réservations.")
                dlg = wx.MessageDialog(self, detail,
                                       _(u"Enregistrement de la demande"), wx.OK | wx.ICON_ERROR)
                dlg.ShowModal()
                dlg.Destroy()
                return False
        finally:
            DB.Close()
        return True

    def GetEtat(self):
        if self.radio_attente.GetValue() == True:
            return "attente"
        else:
            return "validation"

    def SetEtat(self, etat="attente", traitement_date=None):
        if etat == "attente" :
            self.radio_attente.SetValue(True)
        else :
            self.radio_validation.SetValue(True)
            if traitement_date != None :
                self.ctrl_date_validation.SetDate(traitement_date)
        self.OnRadioEtat()

    def MAJ(self):
        if self.track == None :
            return

        # Catégorie de l'action
        self.label_action.SetLabel(self.track.categorie_label)

        # Image de la catégorie
        dict_images = {
            "reglements" : "Reglement.png",
            "factures" : "Facture.png",
            "inscriptions" : "Activite.png",
            "reservations" : "Calendrier_modifier.png",
            "renseignements": "Cotisation.png",
            "locations": "Location.png",
            "pieces": "Piece.png",
            "compte": "Mecanisme.png",
            }
        self.ctrl_image.SetBitmap(wx.Bitmap(Chemins.GetStaticPath("Images/32x32/%s" % dict_images[self.track.categorie]), wx.BITMAP_TYPE_PNG))

        # Horodatage
        dt = UTILS_Dates.DateEngEnDateDDT(self.track.horodatage)
        self.label_horodatage.SetLabel(dt.strftime("%d/%m/%Y  %H:%M:%S"))

        # Famille
        self.ctrl_famille.SetValue(self.track.nom)
        self.ctrl_solde.MAJ(IDfamille=self.track.IDfamille)
        self.ctrl_solde.Enable(self.track.IDfamille != None)

        # Description
        description = self.track.description

        if self.track.categorie == "reservations" :

            # Recherche si d'autres réservations existent pour le même individu et la même période
            liste_demandes_avant = []
            liste_demandes_apres = []
            for track in self.tracks :
                if track.IDfamille == self.track.IDfamille and track.IDindividu == self.track.IDindividu and track.IDperiode == self.track.IDperiode :
                    if track.horodatage < self.track.horodatage :
                        liste_demandes_avant.append(track)
                    if track.horodatage > self.track.horodatage :
                        liste_demandes_apres.append(track)


            if len(liste_demandes_avant) > 1 :
                affiche_s_avant = "s"
            else :
                affiche_s_avant = ""
            if len(liste_demandes_apres) > 1:
                affiche_s_apres = "s"
            else :
                affiche_s_apres = ""

            if len(liste_demandes_avant) > 0 and len(liste_demandes_apres) == 0 :
                texte_autres_demandes = _(u"\n(Remarque : Il existe pour la même période %d réservation%s plus ancienne%s)") % (len(liste_demandes_avant), affiche_s_avant, affiche_s_avant)
            elif len(liste_demandes_avant) == 0 and len(liste_demandes_apres) > 0 :
                texte_autres_demandes = _(u"\n(Remarque : Il existe pour la même période %d réservation%s plus récente%s)") % (len(liste_demandes_apres), affiche_s_apres, affiche_s_apres)
            elif len(liste_demandes_avant) > 0 and len(liste_demandes_apres) > 0 :
                texte_autres_demandes = _(u"\n(Remarque : Il existe pour la même période %d réservation%s plus ancienne%s et %d plus récente%s)") % (len(liste_demandes_avant), affiche_s_avant, affiche_s_avant, len(liste_demandes_apres), affiche_s_apres)
            else :
                texte_autres_demandes = ""

            # Presentation uniquement : les inscriptions des lignes de
            # reservation identifient les enfants et accueils, jamais le
            # nom des auteurs de la demande ni une deduction sur son texte.
            DB = GestionDB.DB()
            try:
                lignes = UTILS_Portail_affichage.LireReservations(DB, self.track.IDaction)
                entete, liste_lignes = UTILS_Portail_affichage.FormaterReservations(
                    lignes, lambda date: UTILS_Dates.DateComplete(
                        UTILS_Dates.DateEngEnDateDD(date)), _)
            except Exception:
                entete, liste_lignes = "", [
                    _(u"<li>Détail des réservations indisponible.</li>")]
            finally:
                DB.Close()
            if entete:
                description = entete + description

            description += u" :"

            # Rajout du texte autres demandes
            if len(texte_autres_demandes) > 0 :
                description += u"<br><FONT SIZE=2 COLOR='red'>%s</FONT>" % texte_autres_demandes

            # Rajout du détail des réservations
            description += u"<p><ul>%s</ul></p>" % "".join(liste_lignes)


        if self.track.categorie == "renseignements" :

            # Recherche le détail des renseignements associés
            DB = GestionDB.DB()
            req = """SELECT champ, valeur
            FROM portail_renseignements
            WHERE IDaction=%d;""" % self.track.IDaction
            DB.ExecuterReq(req)
            listeDonnees = DB.ResultatReq()
            DB.Close()
            liste_lignes = []
            for champ, valeur in listeDonnees :

                label = None
                if champ in DICT_RENSEIGNEMENTS:
                    label = _(u"<li>%s : %s</li>") % (DICT_RENSEIGNEMENTS[champ], valeur)

                if champ == "adresse_auto" and valeur != None:
                    IDindividuTemp = int(valeur)
                    DB = GestionDB.DB()
                    req = """SELECT nom, prenom FROM individus WHERE IDindividu=%d;""" % IDindividuTemp
                    DB.ExecuterReq(req)
                    listeIndividus = DB.ResultatReq()
                    DB.Close()
                    if len(listeIndividus) > 0 :
                        prenom = listeIndividus[0][1]
                    else :
                        prenom = "?"
                    label = _(u"<li>Adresse associée à celle de %s</li>") % prenom

                if label != None:
                    liste_lignes.append(label)

            description += u" :"

            # Rajout du détail des renseignements
            description += u"<p><ul>%s</ul></p>" % "".join(liste_lignes)

        if self.track.categorie == "locations" :

            # Recherche le détail des réservations associées
            DB = GestionDB.DB()
            req = """SELECT IDreservation, date_debut, date_fin, partage, IDlocation, portail_reservations_locations.IDproduit, etat, produits.nom
            FROM portail_reservations_locations
            LEFT JOIN produits ON produits.IDproduit = portail_reservations_locations.IDproduit
            WHERE IDaction=%d ORDER BY date_debut;""" % self.track.IDaction
            DB.ExecuterReq(req)
            listeDonnees = DB.ResultatReq()
            DB.Close()
            liste_lignes = []
            for IDreservation, date_debut, date_fin, partage, IDlocation, IDproduit, etat, nom_produit in listeDonnees :
                date_debut = UTILS_Dates.DateEngEnDateDDT(date_debut)
                date_fin = UTILS_Dates.DateEngEnDateDDT(date_fin)
                if etat == "ajouter":
                    action = _(u"Ajout")
                elif etat == "modifier":
                    action = _(u"Modification")
                else :
                    action = _(u"Suppression")
                if partage:
                    nom_produit += u" - Partage autorisé"
                ligne = _(u"<li>%s du %s au %s (%s)</li>") % (action, date_debut.strftime("%d/%m/%Y %H:%M"), date_fin.strftime("%d/%m/%Y %H:%M"), nom_produit)
                liste_lignes.append(ligne)

            description += u" :"

            # Rajout du détail des réservations
            description += u"<p><ul>%s</ul></p>" % "".join(liste_lignes)

        self.ctrl_description.SetTexte(description)

        # Commentaire
        if self.track.commentaire != None :
            self.ctrl_commentaire.SetTexte(self.track.commentaire)

        # Informations
        self.MAJ_informations()

        # Etat
        self.SetEtat(self.track.etat, self.track.traitement_date)

        # Réponse
        if self.track.reponse != None :
            reponse = self.track.reponse
        else :
            reponse = ""
        self.ctrl_reponse.SetValue(reponse)

        # Email
        if self.track.categorie == "reservations" : self.categorie_email = "portail_demande_reservation"
        elif self.track.categorie == "reglements" : self.categorie_email = "portail_demande_recu_reglement"
        elif self.track.categorie == "factures" : self.categorie_email = "portail_demande_facture"
        elif self.track.categorie == "inscriptions" : self.categorie_email = "portail_demande_inscription"
        elif self.track.categorie == "renseignements": self.categorie_email = "portail_demande_renseignement"
        elif self.track.categorie == "locations": self.categorie_email = "portail_demande_location"
        elif self.track.categorie == "pieces": self.categorie_email = "portail_demande_piece"
        else : self.categorie_email = None
        self.ctrl_modele_email.SetCategorie(self.categorie_email)

        self.MAJ_email_date()

        # Sélection du modèle attribué à la période
        if self.track.categorie == "reservations" and self.track.periode_IDmodele != None :
            self.ctrl_modele_email.SetID(self.track.periode_IDmodele)

        # Navigation
        index = self.tracks.index(self.track)
        self.bouton_premier.Enable(index > 0)
        self.bouton_precedent.Enable(index > 0)
        self.bouton_suivant.Enable(index < len(self.tracks)-1)
        self.bouton_dernier.Enable(index < len(self.tracks)-1)

        # Titre de la fenêtre
        self.SetTitle(_(u"Traitement des demandes [%d/%d]") % (index+1, len(self.tracks)))

        # Sélection du track dans le listview
        self.Freeze()
        self.track.Select()
        self.Thaw()

    def MAJ_email_date(self):
        # Notifications de réservation : statut des notifications distinct de
        # l'état de la demande ; « acceptée » n'est jamais présenté comme « remise ».
        etat = _EtatNotificationDemande(self.track)
        texte = UTILS_Emails_acceptes.TexteNotification(etat, self.track.email_date) if etat is not None else u""
        self.label_email_reponse.SetToolTip(texte)
        if texte :
            self.image_email_reponse.Show(True)
            self.label_email_reponse.Show(True)
            self.label_email_reponse.SetLabel(texte if len(texte) <= 110 else texte[:107] + u"...")
        elif self.track.email_date != None :
            self.image_email_reponse.Show(True)
            self.label_email_reponse.Show(True)
            self.label_email_reponse.SetLabel(_(u"Email de réponse envoyé le %s") % UTILS_Dates.DateDDEnFr(self.track.email_date))
        else :
            self.image_email_reponse.Show(False)
            self.label_email_reponse.Show(False)
        self.grid_sizer_etat.Layout()

    def MAJ_informations(self):
        texte = ""

        # Affiche le solde pour la période de la réservation
        if self.track.categorie == "reservations":
            # Calcule le solde actuel de la période de réservations
            traitement = Traitement(parent=self, track=self.track)
            montants = traitement.Get_montants_reservations()
            texte_solde = u"%.2f %s" % (montants["solde"], SYMBOLE)
            if montants["solde"] > FloatToDecimal(0.0):
                texte_solde = u"<FONT COLOR='red'>%s</FONT>" % texte_solde
            texte = _(u"Total pour la période : %.2f %s | Réglé : %.2f %s | Solde à régler : %s") % (montants["total"], SYMBOLE, montants["regle"], SYMBOLE, texte_solde)

        # Affiche la ventilation du paiement en ligne
        if self.track.categorie == "reglements" and self.track.action == "paiement_en_ligne":
            # Analyse de la ventilation
            try:
                dict_paiements = ParseVentilationPaiement(self.track.ventilation)
            except ValueError:
                self.ctrl_informations.SetTexte(_(u"Ventilation du paiement en ligne invalide."))
                self.MAJ_situation()
                return

            DB = GestionDB.DB()

            # Importation des périodes
            if len(dict_paiements["periode"]) > 0:
                req = """SELECT IDperiode, portail_periodes.nom, activites.nom
                FROM portail_periodes
                LEFT JOIN activites ON activites.IDactivite = portail_periodes.IDactivite
                WHERE IDperiode IN %s;""" % GestionDB.ConvertConditionChaine(list(dict_paiements["periode"].keys()))
                DB.ExecuterReq(req)
                listePeriodes = DB.ResultatReq()
                dict_periodes = {}
                for IDperiode, nom_periode, nom_activite in listePeriodes :
                    dict_periodes[IDperiode] = u"%s - %s" % (nom_periode, nom_activite)

            if len(dict_paiements["facture"]) > 0:
                req = """SELECT IDfacture, numero, date_debut, date_fin
                FROM factures
                WHERE IDfacture IN %s;""" % GestionDB.ConvertConditionChaine(list(dict_paiements["facture"].keys()))
                DB.ExecuterReq(req)
                listeFactures = DB.ResultatReq()
                dict_factures = {}
                for IDfacture, numero, date_debut, date_fin in listeFactures :
                    dict_factures[IDfacture] = _(u"Facture n°%s du %s au %s") % (numero, UTILS_Dates.DateEngFr(date_debut), UTILS_Dates.DateEngFr(date_fin))

            DB.Close()

            liste_textes = []
            for type_impaye in ("facture", "periode"):
                for ID, montant in dict_paiements[type_impaye].items():
                    texte = u""
                    if type_impaye == "periode":
                        if ID in dict_periodes:
                            texte = dict_periodes[ID]
                        else:
                            texte = _(u"Période inconnue")
                    if type_impaye == "facture":
                        if ID in dict_factures:
                            texte = dict_factures[ID]
                        else:
                            texte = _(u"Facture inconnue")
                    texte += u" (%.2f %s)" % (montant, SYMBOLE)
                    liste_textes.append(texte)
            texte = _(u"En règlement de : %s") % u", ".join(liste_textes)


        self.ctrl_informations.SetTexte(texte)
        self.MAJ_situation()

    @staticmethod
    def _MontantSituation(valeur):
        return (u"%.2f" % valeur).replace(".", ",") + u" " + SYMBOLE

    @staticmethod
    def _PeriodeSituation(facture):
        debut = facture.get("date_debut")
        fin = facture.get("date_fin")
        if debut and fin:
            if (debut.month, debut.year) == (fin.month, fin.year):
                return debut.strftime("%m/%Y")
            return debut.strftime("%m/%y") + "-" + fin.strftime("%m/%y")
        return u"—"

    def _RelayoutSituation(self):
        """Maintenir le contenu et les commandes a leur place apres MAJ."""
        if hasattr(self, "scroll_contenu"):
            self.scroll_contenu.Layout()
            self.scroll_contenu.FitInside()
        self.Layout()

    def MAJ_situation(self):
        """Lecture seule et mise en forme ; jamais de verrou de traitement."""
        if not hasattr(self, "panel_situation"):
            return  # doublures wx de recette historiques
        if getattr(self.track, "categorie", None) != "reservations":
            self.panel_situation.Show(False)
            self._RelayoutSituation()
            return
        self.panel_situation.Show(True)
        self.situation_factures_table.DeleteAllItems()
        self.situation_solde_global.SetLabel(
            _(u"Solde global : %s") % self.ctrl_solde.GetSolde())
        try:
            situation = UTILS_Portail_situation.LireSituation(
                self.track.IDfamille, getattr(self.track, "IDindividu", None),
                IDaction=getattr(self.track, "IDaction", None))
        except Exception:
            # Les comptes indisponibles ne sont pas des comptes a zero.
            # Aucun refus ni nouvelle boite de dialogue.
            self.situation_solde_jour.SetLabel(_(u"Solde du jour : indisponible"))
            self.situation_solde_annulations.SetLabel(
                _(u"Taux d'annulation : indisponible"))
            self.situation_solde_historique.SetLabel("")
            self.situation_factures_titre.SetLabel(_(u"Factures impayées"))
            self.situation_factures_total.SetLabel(_(u"Données indisponibles"))
            self.situation_adhesion_statut.SetLabel(_(u"À vérifier"))
            self.situation_adhesion_dates.SetLabel(_(u"Situation indisponible"))
            self.situation_adhesion_type.SetLabel("")
            self._RelayoutSituation()
            return

        montant = situation["solde_du_jour"]
        jour = situation["date"]
        self.situation_solde_jour.SetLabel(
            _(u"Solde au %s : %s") %
            (jour.strftime("%d/%m/%Y"), self._MontantSituation(montant)))
        self.situation_solde_jour.SetForegroundColour(
            wx.Colour(189, 22, 31) if montant < 0 else wx.Colour(25, 122, 53))

        historique = situation.get("historique_annulations") or {}
        taux = historique.get("taux")
        if taux is None:
            self.situation_solde_annulations.SetLabel(
                _(u"Taux d'annulation : non calculable"))
            if historique.get("perimetre") == "indisponible":
                self.situation_solde_historique.SetLabel(
                    _(u"Historique indisponible"))
            else:
                self.situation_solde_historique.SetLabel(
                    _(u"Aucune réservation de référence conservée"))
        else:
            self.situation_solde_annulations.SetLabel(
                _(u"Taux d'annulation : %s %%") %
                (u"%.1f" % taux).replace(".", ","))
            ligne = _(u"%d annulation(s) / %d réservation(s)") % (
                historique["annulations"], historique["reservations"])
            if (historique.get("annulations_non_appariees", 0) or
                    historique.get("lignes_inexploitables", 0)):
                ligne += _(u" (historique partiel)")
            self.situation_solde_historique.SetLabel(ligne)
        origine = historique.get("premiere_demande")
        details = _(
            u"Historique des demandes de réservation passées par le portail, "
            u"traitées en mode automatique ou manuel, pour tous les enfants "
            u"de la famille. Le taux porte sur les demandes conservées.")
        if origine is not None:
            details += _(u" Historique depuis le %s.") % origine.strftime("%d/%m/%Y")
        if historique.get("annulations_non_appariees", 0):
            details += _(u" %d suppression(s) sans réservation initiale retrouvée.") % (
                historique["annulations_non_appariees"],)
        self.situation_solde_annulations.SetToolTip(details)
        self.situation_solde_historique.SetToolTip(details)

        factures = situation["factures_impayees"]
        self.situation_factures_titre.SetLabel(
            _(u"Factures impayées (%d)") % len(factures))
        for facture in factures:
            numero = u"%s%s" % (
                facture.get("prefixe") or "",
                facture["numero"] if facture.get("numero") is not None
                else facture["IDfacture"])
            index = self.situation_factures_table.InsertItem(
                self.situation_factures_table.GetItemCount(), numero)
            self.situation_factures_table.SetItem(
                index, 1, self._PeriodeSituation(facture))
            self.situation_factures_table.SetItem(
                index, 2, self._MontantSituation(facture.get("montant", 0)))
            self.situation_factures_table.SetItem(
                index, 3, self._MontantSituation(facture["reste"]))
            self.situation_factures_table.SetItemTextColour(
                index, wx.Colour(174, 24, 24))
        self.situation_factures_total.SetLabel(
            _(u"Total restant dû : %s") %
            self._MontantSituation(situation["total_factures"])
            if factures else _(u"Aucune facture impayée"))

        demande = situation.get("adhesions_demande")
        if demande is not None:
            # L4 : couverture aux dates DEMANDÉES, par enfant (encadré existant).
            self._AfficherAdhesionsDemande(demande)
            self._RelayoutSituation()
            return
        adhesion = situation["adhesion"]
        statut = adhesion["statut"]
        libelles = {
            "en_cours": _(u"Adhésion en cours"),
            "expiree": _(u"Adhésion expirée"),
            "a_venir": _(u"Adhésion à venir"),
            "absente": _(u"Aucune adhésion identifiée"),
            "a_verifier": _(u"Adhésion à vérifier"),
        }
        self.situation_adhesion_statut.SetLabel(
            libelles.get(statut, _(u"Adhésion à vérifier")))
        couleur = (wx.Colour(20, 125, 49) if statut == "en_cours"
                   else wx.Colour(180, 34, 34) if statut in ("absente", "expiree")
                   else wx.Colour(164, 101, 0))
        self.situation_adhesion_statut.SetForegroundColour(couleur)
        debut, fin = adhesion.get("debut"), adhesion.get("fin")
        self.situation_adhesion_dates.SetLabel(
            _(u"Période : %s au %s") %
            (debut.strftime("%d/%m/%Y"), fin.strftime("%d/%m/%Y"))
            if debut and fin else "")
        nom = adhesion.get("nom") or adhesion.get("motif", "")
        montant_adhesion = adhesion.get("montant")
        if montant_adhesion is not None:
            nom = u"%s (%s)" % (
                nom, self._MontantSituation(montant_adhesion))
        self.situation_adhesion_type.SetLabel(
            _(u"Type : %s") % nom if nom else "")
        self.situation_adhesion_type.SetToolTip(nom)
        self._RelayoutSituation()

    def _AfficherAdhesionsDemande(self, demande):
        """L4 : trois libellés existants, aucune nouvelle commande."""
        statut = demande["statut"]
        libelles = {
            "conforme": _(u"Adhésion valable pour les dates demandées"),
            "manquante": _(u"Adhésion manquante pour des dates demandées"),
            "a_verifier": _(u"Adhésion à vérifier pour des dates demandées"),
            # Ne pas confondre l'absence de contrôle avec une dispense d'adhésion.
            "aucun_controle": _(u"Aucun contrôle nécessaire pour cette demande"),
            "non_requise": _(u"Adhésion non requise pour les activités demandées"),
            "indisponible": _(u"Adhésion : vérification indisponible"),
        }
        self.situation_adhesion_statut.SetLabel(libelles.get(statut, libelles["a_verifier"]))
        self.situation_adhesion_statut.SetForegroundColour(
            wx.Colour(20, 125, 49) if statut in ("conforme", "non_requise")
            else wx.Colour(90, 90, 90) if statut == "aucun_controle"
            else wx.Colour(180, 34, 34) if statut == "manquante" else wx.Colour(164, 101, 0))
        lignes = [enfant["texte"] for enfant in demande.get("enfants", [])]
        if statut == "aucun_controle":
            lignes = [_(u"La demande ne contient que des suppressions de réservation.")]
        elif statut == "non_requise":
            lignes = [_(u"Les activités demandées n'exigent pas d'adhésion.")]
        elif not lignes and demande.get("inexploitables"):
            lignes = [_(u"%d ligne(s) de réservation illisible(s) : vérification manuelle nécessaire.")
                      % demande["inexploitables"]]
        self.situation_adhesion_dates.SetLabel(u"\n".join(lignes))
        activites = sorted({a for enfant in demande.get("enfants", []) for a in enfant["activites"]})
        self.situation_adhesion_type.SetLabel(
            _(u"Activités : %s") % u", ".join(activites) if activites else "")
        details = u"\n".join(lignes)
        if demande.get("suppressions"):
            details += _(u"\n%d suppression(s) : aucun contrôle nécessaire.") % demande["suppressions"]
        self.situation_adhesion_dates.SetToolTip(details)
        self.situation_adhesion_statut.SetToolTip(details)

    def OnNavigation(self, event):
        if getattr(self, "_traitement_en_cours", False):
            return False
        # Les autres demandes restent accessibles apres une panne de finalisation.
        if not self.Sauvegarde():
            # Apres fermeture d'une fenetre precedente, la finalisation peut
            # ne plus etre en memoire ; une trace durable suffit pour naviguer
            # sans rejouer ni valider les reservations.
            autoriser = getattr(self, "_finalisation_en_attente", None) is not None
            if not autoriser and getattr(self.track, "categorie", None) == "reservations":
                try:
                    autoriser = UTILS_Portail_reconciliation.EnAttente(self.track.IDaction)
                except Exception:
                    autoriser = False
            if not autoriser:
                return False
            self._finalisation_en_attente = None
            self._RestaurerEtatDurable()

        ID = event.GetId()
        index = self.tracks.index(self.track)
        if ID == 10 :
            # Premier
            self.track = self.tracks[0]
        elif ID == 20 :
            # Précédent
            self.track = self.tracks[index-1]
        elif ID == 30 :
            # Suivant
            self.track = self.tracks[index+1]
        elif ID == 40 :
            # Dernier
            self.track = self.tracks[len(self.tracks)-1]

        self.MAJ()

    def OnBoutonFamille(self, event):
        from Dlg import DLG_Famille
        dlg = DLG_Famille.Dialog(self, self.track.IDfamille)
        dlg.ShowModal()
        dlg.Destroy()
        self.ctrl_solde.MAJ(IDfamille=self.track.IDfamille)
        self.MAJ_informations()

    def OnBoutonAutomatique(self, event):
        self.Traitement(mode="automatique")

    def OnBoutonManuel(self, event):
        self.Traitement(mode="manuel")

    def AfficherProgressionReservations(self, reponse="", etape=None):
        """Rend immédiatement visible l'étape courante sans réentrer dans la boucle wx."""
        texte = reponse or ""
        if etape:
            texte = (texte + u"\n\n" if texte else u"") + etape
        self.ctrl_reponse.ChangeValue(texte)
        # Update force uniquement le repaint des contrôles concernés. Ne pas utiliser
        # Yield/SafeYield ici : le traitement reste synchrone et ne doit pas accepter
        # d'autres actions utilisateur pendant une sauvegarde de grille.
        self.ctrl_reponse.Refresh()
        self.ctrl_reponse.Update()
        self.panel_bandeau.Refresh()
        self.panel_bandeau.Update()
        self.Update()

    @_RefuserTraitementReentrant
    def Traitement(self, mode="automatique"):
        if getattr(self, "_finalisation_en_attente", None) is not None:
            # Ne pas reexecuter la sauvegarde des consommations deja tentee.
            with UTILS_Diagnostic_ui.mesurer(self, "demande.enregistrement"):
                return self._FinaliserTraitementEnAttente()
        if getattr(self.track, "etat", None) in ("validation", "valide"):
            if getattr(self.track, "categorie", None) == "reservations":
                try:
                    UTILS_Portail_reconciliation.NettoyerSiValidee(self.track.IDaction)
                except Exception:
                    pass  # Nettoyage facultatif ; validation durable conservee.
                if mode == "manuel":
                    # Demande deja traitee : seule la grille est modifiable.
                    # Ne jamais rejouer les actions du portail ni Commencer().
                    with UTILS_Diagnostic_ui.mesurer(self, "reservations.correction_manuelle"):
                        traitement = Traitement(parent=self, track=self.track, mode="manuel")
                        resultat = traitement.Traiter()
                    if resultat and resultat.get("etat") is True:
                        self.track.EcritLog(_(u"Correction manuelle de la grille pour une demande déjà traitée."))
                        # RC12.1 (A4) : la réponse suit les réservations
                        # effectivement enregistrées (forçage compris).
                        try:
                            nouvelle = ReponseReservationsEnregistrees(self.track.IDaction)
                        except Exception as err:
                            nouvelle = None
                            self.track.EcritLog(_(u"[ERREUR] Réponse non recalculée après la correction (%s) : vérifiez-la avant tout envoi.") % err)
                        if nouvelle and nouvelle != self.ctrl_reponse.GetValue():
                            self.ctrl_reponse.ChangeValue(nouvelle)
                            self.track.EcritLog(_(u"Réponse mise à jour d'après la grille enregistrée : %s") % nouvelle)
                        self.ctrl_solde.MAJ(IDfamille=self.track.IDfamille)
                        self.MAJ_informations()
                        return True
            return False

        jeton = None
        reprise = False
        reservations = getattr(self.track, "categorie", None) == "reservations"
        try:
            if reservations:
                jeton, reprise = UTILS_Portail_reconciliation.Commencer(
                    self.track.IDaction, avec_origine=True)
                if reprise:
                    self.track.EcritLog(_(u"Reprise d'une tentative antérieure : "
                                          u"la grille durable est relue."))
            with UTILS_Diagnostic_ui.mesurer(self, "demande.traitement"):
                traitement = Traitement(parent=self, track=self.track, mode=mode)
                resultat = traitement.Traiter()
        except Exception:
            if not reservations:
                raise
            self._SignalerReconciliation()
            return False

        if reservations and not (resultat and resultat.get("etat") is True):
            if resultat and resultat.get("annule_avant_sauvegarde"):
                # Une annulation ne doit pas effacer la trace d'une ancienne
                # sauvegarde incertaine.
                if not reprise and jeton is not None:
                    UTILS_Portail_reconciliation.Terminer(self.track.IDaction, jeton)
            else:
                self._SignalerReconciliation()
            return False

        # La grille est eventuellement deja sauvegardee ici : sa reprise
        # ne doit jamais repasser par Traiter apres un echec portail_actions.
        if resultat != False and resultat["etat"] == True:
            reponse = (resultat.get("reponse") if resultat.get("reponse") not in (None, "")
                       else self.ctrl_reponse.GetValue()) or None
            traitement_date = datetime.date.today()
            self._finalisation_en_attente = {
                "IDaction": self.track.IDaction,
                "etat": "validation",
                "reponse": reponse,
                "traitement_date": traitement_date,
                "jeton_reservations": jeton,
            }
            # Progres deja affiche par Traitement_reservations avant Save_grille.
            # Ne pas marquer visuellement "Traite" avant commit confirme.
            with UTILS_Diagnostic_ui.mesurer(self, "demande.enregistrement"):
                if not self._FinaliserTraitementEnAttente():
                    return False

        # Réactualise le solde
        with UTILS_Diagnostic_ui.mesurer(self, "demande.actualisation"):
            self.ctrl_solde.MAJ(IDfamille=self.track.IDfamille)
            self.MAJ_informations()

        # Automatique : Tout traiter
        # index = self.tracks.index(self.track)
        # if index < len(self.tracks) - 1:
        #     # Passage à la demande suivante
        #     self.track = self.tracks[index + 1]
        #     self.MAJ()
        #     # Traitement automatique de la demande
        #     self.Traitement(mode="automatique")
        #     # Envoi par email
        #     self.Envoyer(visible=False)



    def OnBoutonEnvoyer(self, event=None):
        self.Envoyer(visible=False)

    def OnBoutonEditeur(self, event=None):
        self.Envoyer(visible=True)

    def Envoyer(self, visible=True):
        """ Envoyer la réponse par email """
        if getattr(self, "_traitement_en_cours", False):
            return False
        if self.ctrl_reponse.GetValue() == "" :
            dlg = wx.MessageDialog(self, _(u"Vous n'avez saisi aucune réponse.\n\nSouhaitez-vous tout de même envoyer l'email ?"), _(u"Avertissement"), wx.YES_NO|wx.NO_DEFAULT|wx.CANCEL|wx.ICON_QUESTION)
            reponse = dlg.ShowModal()
            dlg.Destroy()
            if reponse != wx.ID_YES :
                return False

        IDmodele = self.ctrl_modele_email.GetID()
        if IDmodele == None :
            dlg = wx.MessageDialog(self, _(u"Vous devez sélectionner un modèle d'Email dans la liste proposée !"), _(u"Erreur"), wx.OK | wx.ICON_EXCLAMATION)
            dlg.ShowModal()
            dlg.Destroy()
            return False

        # Destinataires des notifications de réservation : toutes les adresses
        # retenues, sans boîte de choix (CONNECTHYS-MAIL-MULTI-01). L'éditeur
        # d'emails les présente préremplies : l'opérateur garde la main.
        listeAdresses = []
        if _NotificationMulti(self.track):
            try:
                selection = UTILS_Envoi_email.AdressesNotificationFamille(self.track.IDfamille)
            except Exception as err:
                dlg = wx.MessageDialog(self, _(u"Les adresses de la famille n'ont pas pu être lues :\n%s\n\nAucun email n'a été envoyé.") % err,
                                       _(u"Envoi de l'Email"), wx.OK | wx.ICON_ERROR)
                dlg.ShowModal()
                dlg.Destroy()
                return False
            exclusions = UTILS_Envoi_email.TexteExclusionsNotification(selection["exclues"])
            for texte in exclusions:
                self.track.EcritLog(_(u"Adresse non retenue pour la notification : %s") % texte)
            listeAdresses = [element["adresse"] for element in selection["adresses"]]
            if len(listeAdresses) == 0:
                detail = (u"\n\n" + u"\n".join(exclusions)) if exclusions else u""
                dlg = wx.MessageDialog(self, _(u"Aucune adresse email valide n'est disponible pour notifier cette famille.%s\n\n"
                                               u"Aucun email n'a été envoyé ; l'état de la demande n'est pas modifié.") % detail,
                                       _(u"Envoi de l'Email"), wx.OK | wx.ICON_EXCLAMATION)
                dlg.ShowModal()
                dlg.Destroy()
                return False

        # Envoi par Email
        if self.track.categorie == "reservations" :
            nomDoc = FonctionsPerso.GenerationNomDoc("RESERVATIONS", "pdf")
        else :
            nomDoc = False

        cle_suivi = UTILS_Envoi_email.CleSuiviDemande(getattr(self.track, "IDaction", None), "reponse")
        empreinte = UTILS_Emails_acceptes.EmpreinteDocument("reponse", IDmodele, self.ctrl_reponse.GetValue(), nomDoc != False)
        renvoi_volontaire = False
        if cle_suivi is not None and visible == False:
            # RC12.1 : un message strictement identique déjà accepté pour toutes
            # les adresses n'est renvoyé qu'après confirmation explicite.
            # Une réponse modifiée (empreinte différente) reste un nouvel envoi.
            try:
                suivi = UTILS_Emails_acceptes.LireSuivi(cle_suivi)
            except Exception:
                suivi = None   # suivi illisible : EnvoiEmailFamille bloque l'envoi et le journalise
            if (suivi is not None and suivi.complet and suivi.empreinte == empreinte
                    and suivi.acceptees and not suivi.Bloquees()):
                date_envoi = getattr(self.track, "email_date", None)
                try:
                    quand = (_(u" le %s") % (UTILS_Dates.DateDDEnFr(date_envoi) if hasattr(date_envoi, "strftime")
                                              else UTILS_Dates.DateEngFr(str(date_envoi)))) if date_envoi else u""
                except Exception:
                    quand = u""
                dlg = wx.MessageDialog(self, _(u"Ce message, identique, a déjà été accepté par le serveur d'envoi%s pour :\n%s\n\n"
                                               u"Souhaitez-vous vraiment le renvoyer à ces adresses ?")
                                       % (quand, u"\n".join(u"- " + a for a in sorted(suivi.acceptees))),
                                       _(u"Message déjà envoyé"), wx.YES_NO | wx.NO_DEFAULT | wx.ICON_QUESTION)
                choix = dlg.ShowModal()
                dlg.Destroy()
                if choix != wx.ID_YES:
                    self.track.EcritLog(_(u"Message identique déjà accepté : renvoi non confirmé, aucun email envoyé."))
                    return None
                renvoi_volontaire = True
        resultat = UTILS_Envoi_email.EnvoiEmailFamille(parent=self, IDfamille=self.track.IDfamille, nomDoc=nomDoc, categorie=self.categorie_email, listeAdresses=listeAdresses, visible=visible, log=self.track, CreationPDF=self.CreationPDF, IDmodele=IDmodele,
                                                       cle_suivi=cle_suivi, empreinte=empreinte, renvoi_volontaire=renvoi_volontaire)

        if resultat is None:
            # RC12.1 (C7) : annulation volontaire du choix des destinataires,
            # qui n'est pas présentée comme un échec d'envoi.
            self.track.EcritLog(_(u"Envoi annulé par l'opérateur : aucun email envoyé."))
            return None

        # Mémorise la date de l'envoi de l'email -- uniquement en cas de succès réel
        if resultat == True :
            self.track.email_date = datetime.date.today()
            self.MAJ_email_date()

        # Confirmation explicite pour le bouton "Envoyer" (visible=False) :
        # l'éditeur n'étant pas affiché, DLG_Mailer ne montre alors aucune
        # confirmation (afficher_confirmation_envoi suit le même paramètre
        # que la visibilité de l'éditeur -- voir EnvoiEmailFamille -- ce qui
        # masquait aussi la confirmation de succès/échec). Quand l'éditeur
        # est affiché (visible=True, bouton "Editeur d'Emails"), DLG_Mailer
        # affiche déjà sa propre confirmation : on ne la double pas ici.
        if visible == False :
            # Compte rendu par destinataire (notifications de réservation).
            etat = _EtatNotificationDemande(self.track)
            detail = _DetailNotification(etat)
            if etat is not None:
                self.MAJ_email_date()
            # RC12.1 (décision du 17/12/2026) : succès silencieux (trace dans le journal d'évènements
            # par EnvoiEmailFamille) ; seul un envoi non abouti est signalé.
            if resultat != True :
                dlg = wx.MessageDialog(self, _(u"L'envoi de l'Email a échoué.") + detail, _(u"Envoi de l'Email"), wx.OK | wx.ICON_ERROR)
                dlg.ShowModal()
                dlg.Destroy()

        return resultat

    def CreationPDF(self, nomDoc="", afficherDoc=True):
        """ Création du PDF pour Email """

        # Génération des champs de fusion de la demande
        dict_champs = {}
        dict_champs["{DEMANDE_HORODATAGE}"] = UTILS_Dates.DateEngEnDateDDT(self.track.horodatage).strftime("%d/%m/%Y %Hh%M")
        dict_champs["{DEMANDE_DESCRIPTION}"] = self.track.description
        dict_champs["{DEMANDE_COMMENTAIRE}"] = self.track.commentaire
        dict_champs["{DEMANDE_TRAITEMENT_DATE}"] = UTILS_Dates.DateDDEnFr(self.ctrl_date_validation.GetDate())
        dict_champs["{DEMANDE_REPONSE}"] = self.ctrl_reponse.GetValue()

        # Génération des autres champs de fusion
        if self.track.categorie == "reservations" :
            dict_champs["{PERIODE_NOM}"] = self.track.periode_nom
            dict_champs["{PERIODE_DATE_DEBUT}"] = UTILS_Dates.DateDDEnFr(self.track.periode_date_debut)
            dict_champs["{PERIODE_DATE_FIN}"] = UTILS_Dates.DateDDEnFr(self.track.periode_date_fin)

            # Génération du PDF des réservations
            traitement = Traitement(parent=self, track=self.track)
            traitement.Init_grille(ctrl_grille=self.ctrl_grille)
            dict_champs_reservations = self.ctrl_grille.grille.CreationPDF(nomDoc=nomDoc, afficherDoc=afficherDoc)
            dict_champs.update(dict_champs_reservations)

            # Calcule le solde actuel de la période de réservations
            traitement = Traitement(parent=self, track=self.track)
            montants = traitement.Get_montants_reservations()
            dict_champs["{TOTAL}"] = u"%.2f %s" % (montants["total"], SYMBOLE)
            dict_champs["{REGLE}"] = u"%.2f %s" % (montants["regle"], SYMBOLE)
            dict_champs["{SOLDE}"] = u"%.2f %s" % (montants["solde"], SYMBOLE)
            dict_champs["{SOLDE_FAMILLE}"] = self.ctrl_solde.GetSolde()

        return dict_champs


# ----------------------------------------------------------------------------------------------

def FormaterReponseReservations(nbre_reservations, nbre_attentes, nbre_refus=0):
    """Même formulation que le traitement de la demande (« 1 réservation validée. »)."""
    morceaux = []
    if nbre_reservations == 1:
        morceaux.append(_(u"1 réservation validée"))
    elif nbre_reservations > 1:
        morceaux.append(_(u"%d réservations validées") % nbre_reservations)
    if nbre_attentes == 1:
        morceaux.append(_(u"1 réservation en attente"))
    elif nbre_attentes > 1:
        morceaux.append(_(u"%d réservations en attente") % nbre_attentes)
    if nbre_refus == 1:
        morceaux.append(_(u"1 réservation refusée"))
    elif nbre_refus > 1:
        morceaux.append(_(u"%d réservations refusées") % nbre_refus)
    if not morceaux:
        return _(u"Aucune modification.")
    if len(morceaux) == 1:
        return morceaux[0] + u"."
    return _(u"%s et %s.") % (u", ".join(morceaux[:-1]), morceaux[-1])


def ReponseReservationsEnregistrees(IDaction):
    """RC12.1 (A4) : réponse calculée sur l'état DURABLE des consommations
    correspondant aux ajouts demandés (portail_reservations etat=1), après une
    correction manuelle de la grille (forçage hors capacité compris)."""
    if IDaction in (None, ""):
        return None
    DB = GestionDB.DB()
    try:
        req = """SELECT consommations.etat, COUNT(DISTINCT consommations.IDconso)
        FROM portail_reservations
        INNER JOIN inscriptions ON inscriptions.IDinscription = portail_reservations.IDinscription
        INNER JOIN consommations ON consommations.IDindividu = inscriptions.IDindividu
            AND consommations.IDactivite = inscriptions.IDactivite
            AND consommations.date = portail_reservations.date
        WHERE portail_reservations.IDaction = %d AND portail_reservations.etat = 1
        GROUP BY consommations.etat;""" % int(IDaction)
        DB.ExecuterReq(req)
        etats = dict((etat, nbre) for etat, nbre in DB.ResultatReq())
    finally:
        DB.Close()
    return FormaterReponseReservations(etats.get("reservation", 0) + etats.get("present", 0),
                                       etats.get("attente", 0), etats.get("refus", 0))


class Traitement():
    def __init__(self, parent=None, track=None, mode="automatique"):
        """ Mode = automatique ou manuel """
        self.parent = parent
        self.track = track
        self.mode = mode

        # Récupération des paramètres de l'action
        self.dict_parametres = self.GetParametres()

    def EcritLog(self, message="", log_jumeau=None):
        self.track.EcritLog(message)
        if log_jumeau != None :
            log_jumeau.EcritLog(message)

    def GetParametres(self):
        """ Récupération des paramètres de l'action """
        dict_parametres = {}
        if self.track.parametres and len(self.track.parametres) > 0 :
            for donnee in self.track.parametres.split("#") :
                donnees = donnee.split("=")
                if len(donnees) > 1 :
                    key, valeur = donnees
                    dict_parametres[key] = valeur
        return dict_parametres

    def Traiter(self):
        """ Traitement des actions en fonction de la catégorie """
        self.EcritLog(_(u"Lancement du traitement de la demande..."))
        resultat = False

        # Traitement des reçus de règlements
        if self.track.categorie == "reglements" and self.track.action == "recevoir":
            resultat = self.Traitement_recus()

        # Traitement des paiements en ligne
        if self.track.categorie == "reglements" and self.track.action == "paiement_en_ligne":
            resultat = self.Traitement_paiement_en_ligne()

        # Traitement des factures
        if self.track.categorie == "factures" :
            resultat = self.Traitement_factures()

        # Traitement des inscriptions
        if self.track.categorie == "inscriptions" :
            resultat = self.Traitement_inscriptions()
            self.Verifier_ventilation()

        # Traitement des réservations
        if self.track.categorie == "reservations" :
            resultat = self.Traitement_reservations()
            if resultat and resultat.get("etat"):
                try:
                    self.Verifier_ventilation()
                except Exception as erreur:
                    # Une panne auxiliaire apres Save_grille ne bloque pas la demande.
                    self.EcritLog(_(u"[AVERTISSEMENT] Ventilation à vérifier "
                                     u"séparément : %s") % erreur)

        # Traitement des renseignements
        if self.track.categorie == "renseignements" :
            resultat = self.Traitement_renseignements()

        # Traitement des locations
        if self.track.categorie == "locations" :
            resultat = self.Traitement_locations()

        # Traitement des pièces
        if self.track.categorie == "pieces" :
            resultat = self.Traitement_pieces()

        # Traitement du compte
        if self.track.categorie == "compte" :
            resultat = self.Traitement_compte()

        self.EcritLog(_(u"Fin du traitement."))

        # Sélection de l'état 'Traité'
        return resultat

    def Traitement_recus(self):
        # Récupération des paramètres
        IDreglement = int(self.dict_parametres["IDreglement"])

        # Ouverture de la fenêtre d'édition d'un reçu
        from Dlg import DLG_Impression_recu
        dlg_impression = DLG_Impression_recu.Dialog(self.parent, IDreglement=IDreglement)

        # Traitement manuel
        if self.mode == "manuel" :
            self.EcritLog(_(u"Ouverture de la fenêtre d'édition d'un reçu."))
            if self.dict_parametres["methode_envoi"] == "email" :
                self.EcritLog(_(u"Veuillez envoyer ce reçu de règlement par Email."))
                reponse = _(u"Reçu de règlement envoyé par Email.")
            elif self.dict_parametres["methode_envoi"] == "courrier" :
                self.EcritLog(_(u"Veuillez imprimer le reçu de règlement pour un envoi par courrier."))
                reponse = _(u"Reçu de règlement envoyé par courrier.")
            else :
                self.EcritLog(_(u"Veuillez imprimer le reçu de règlement pour un retrait sur site."))
                reponse = _(u"Reçu de règlement disponible au retrait.")
            dlg_impression.ShowModal()
            email_envoye = dlg_impression.email_envoye
            dlg_impression.Destroy()

            # Seul un envoi accepté par le serveur valide une demande par Email ;
            # sinon elle reste en attente (même contrat que le mode automatique).
            if self.dict_parametres["methode_envoi"] == "email" and email_envoye != True :
                self.EcritLog(_(u"Le reçu de règlement n'a pas été envoyé par Email."))
                return False

            return {"etat" : True, "reponse" : reponse}

        # Traitement automatique
        if self.mode == "automatique" :
            nomDoc = FonctionsPerso.GenerationNomDoc("RECU", "pdf")
            categorie = "recu_reglement"

            # Affichage du PDF pour envoi par courrier ou retrait sur site
            if self.dict_parametres["methode_envoi"] != "email" :
                message = _(u"Le reçu de règlement va être généré au format PDF et ouvert dans votre lecteur de PDF.\n\n")
                if self.dict_parametres["methode_envoi"] == "courrier" :
                    message += _(u"Veuillez l'imprimer et l'envoyer par courrier.")
                else :
                    message += _(u"Veuillez l'imprimer et le conserver pour un retrait sur site.")
                dlg = wx.MessageDialog(self.parent, message, _(u"Impression d'un reçu"), wx.OK|wx.OK_DEFAULT|wx.CANCEL|wx.ICON_QUESTION)
                reponse = dlg.ShowModal()
                dlg.Destroy()
                if reponse == wx.ID_CANCEL :
                    self.EcritLog(_(u"Interruption du traitement par l'utilisateur."))
                    return False

                dictChamps = dlg_impression.CreationPDF(nomDoc=nomDoc, afficherDoc=True)
                if dictChamps == False :
                    dlg_impression.Destroy()
                    self.EcritLog(_(u"[ERREUR] La génération du reçu au format PDF a rencontré une erreur."))
                    return False

                self.EcritLog(_(u"La génération du reçu est terminée."))
                if self.dict_parametres["methode_envoi"] == "courrier" :
                    self.EcritLog(_(u"Veuillez imprimer le reçu de règlement pour un envoi par courrier."))
                    reponse = _(u"Reçu de règlement envoyé par courrier.")
                else :
                    self.EcritLog(_(u"Veuillez imprimer le reçu de règlement pour un retrait sur site."))
                    reponse = _(u"Reçu de règlement disponible au retrait.")

            # Envoi par Email
            if self.dict_parametres["methode_envoi"] == "email" :
                resultat = UTILS_Envoi_email.EnvoiEmailFamille(parent=dlg_impression, IDfamille=self.track.IDfamille, nomDoc=nomDoc, categorie=categorie, visible=False, log=self.track,
                                                               cle_suivi=UTILS_Envoi_email.CleSuiviDemande(getattr(self.track, "IDaction", None), "recu"),
                                                               empreinte=UTILS_Emails_acceptes.EmpreinteLigne("reglements", "IDreglement", IDreglement, ["date", "IDmode", "numero_piece", "montant", "IDpayeur"]))
                # Même contrat que Traitement_factures : si l'email n'a pas
                # été accepté, la demande reste "attente" (aucun nouvel état,
                # aucun changement de protocole Connecthys) au lieu d'annoncer
                # à la famille un reçu envoyé.
                if resultat == False :
                    self.EcritLog(_(u"Le reçu de règlement n'a pas été envoyé par Email."))
                    dlg_impression.Destroy()
                    return False
                reponse = _(u"Reçu de règlement envoyé par Email.")

            # Mémorisation de l'édition du reçu
            dlg_impression.Sauvegarder(demander=False)
            dlg_impression.Destroy()

            return {"etat" : True, "reponse" : reponse}


    def Traitement_paiement_en_ligne(self):
        # Récupération des paramètres
        IDmode_reglement = int(UTILS_Parametres.Parametres(mode="get", categorie="portail", nom="paiement_ligne_mode_reglement", valeur=None))
        if IDmode_reglement in (None, 0):
            dlg = wx.MessageDialog(self.parent, _(u"Vous devez obligatoirement commencer par renseigner un mode de règlement dans la configuration de Connecthys (Menu Outils > Connecthys > Rubrique Paiement en ligne) !"), _(u"Erreur"), wx.OK | wx.ICON_EXCLAMATION)
            dlg.ShowModal()
            dlg.Destroy()
            return False

        IDfamille = self.track.IDfamille
        IDcompte_payeur = self.track.IDcompte_payeur
        IDpaiement = self.track.IDpaiement
        #factures_ID = self.dict_parametres["factures_ID"]
        systeme_paiement = self.dict_parametres.get("systeme_paiement", u"Système inconnu")
        IDtransaction = self.dict_parametres["IDtransaction"].split("_")[1] if "_" in self.dict_parametres["IDtransaction"] else self.dict_parametres["IDtransaction"]
        montant_reglement = float(self.dict_parametres["montant"])
        ventilation = self.track.ventilation

        # Analyse de la ventilation
        try:
            dict_paiements = ParseVentilationPaiement(ventilation)
        except ValueError as err:
            self.EcritLog(_(u"[ERREUR] Ventilation du paiement en ligne invalide : %s") % err)
            return False

        DB = GestionDB.DB()

        # Importation des périodes
        req = """SELECT IDperiode, IDactivite, date_debut, date_fin
        FROM portail_periodes
        WHERE IDperiode IN %s;""" % GestionDB.ConvertConditionChaine(list(dict_paiements["periode"].keys()))
        DB.ExecuterReq(req)
        listePeriodes = DB.ResultatReq()
        dict_periodes = {}
        for IDperiode, IDactivite, date_debut, date_fin in listePeriodes :
            date_debut = UTILS_Dates.DateEngEnDateDD(date_debut)
            date_fin = UTILS_Dates.DateEngEnDateDD(date_fin)
            dict_periodes[IDperiode] = {"IDactivite": IDactivite, "date_debut": date_debut, "date_fin":date_fin}

        # On récupère l'ID du compte bancaire de la régie si la facture est liée a une régie
        IDcompte_bancaire = None
        num_piece = ""
        liste_paiements = [(montant_reglement, datetime.date.today())]

        if "payzen" in systeme_paiement :
            num_piece = IDtransaction
            vads_payment_config = self.dict_parametres.get("config", u"SINGLE")
            if vads_payment_config.startswith("MULTI"):
                # Paiement en plusieurs fois
                liste_paiements = [(float(montant)/100, datetime.datetime.strptime(date, "%Y%m%d")) for date, montant in re.findall(r"([0-9]+)>([0-9]+)", vads_payment_config)]

        if "tipi" in systeme_paiement :
            IDfacture = list(dict_paiements["facture"].keys())[0]
            req = """SELECT factures_regies.IDcompte_bancaire
            FROM factures
            LEFT JOIN factures_regies ON factures_regies.IDregie = factures.IDregie
            WHERE IDfacture=%s;""" % IDfacture
            DB.ExecuterReq(req)
            resultat_compte = DB.ResultatReq()
            if resultat_compte:
                IDcompte_bancaire = resultat_compte[0][0]
            num_piece = "auth_num-" + self.dict_parametres["numauto"]

        DB.Close()

        if len(liste_paiements) > 1:
            dlg = wx.MessageDialog(None, _(u"Il s'agit d'un paiement en %d fois. Noethys va donc vous demander de saisir successivement %d règlements.") % (len(liste_paiements), len(liste_paiements)), _(u"Information"), wx.OK | wx.ICON_INFORMATION)
            dlg.ShowModal()
            dlg.Destroy()

        if self.mode == "manuel" :
            from Dlg import DLG_Saisie_reglement
            for index, (montant_paiement, date_paiement) in enumerate(liste_paiements, start=1):
                dlg = DLG_Saisie_reglement.Dialog(None, IDcompte_payeur=IDcompte_payeur, IDreglement=None)
                # dlg.SelectionneFacture(liste_IDfacture=list(dict_paiements["facture"].keys()))
                dlg.ctrl_date.SetDate(str(date_paiement))
                dlg.ctrl_montant.SetMontant(montant_paiement)
                dlg.ctrl_numero.SetValue(num_piece)
                dlg.ctrl_mode.SetID(IDmode_reglement)
                dlg.OnChoixMode(None)
                observations = _(u"Transaction n°%s sur %s (IDpaiement %d).") % (IDtransaction, systeme_paiement, IDpaiement)
                if len(liste_paiements) > 1:
                    observations += _(u" Paiement en %d fois du %s (%d/%d).") % (len(liste_paiements), UTILS_Dates.DateDDEnFr(datetime.date.today()), index, len(liste_paiements))
                dlg.ctrl_observations.SetValue(observations)
                if IDcompte_bancaire not in (0, None):
                    dlg.ctrl_compte.SetID(IDcompte_bancaire)

                # Coche les prestations à ventiler
                resteVentilation = FloatToDecimal(montant_paiement)
                for ligne_prestation in dlg.ctrl_ventilation.ctrl_ventilation.listeLignesPrestations:
                    valide = False
                    if ligne_prestation.IDfacture in list(dict_paiements["facture"].keys()):
                        valide = True
                    else:
                        for IDperiode, dict_periode in dict_periodes.items():
                            if ligne_prestation.IDactivite == dict_periode["IDactivite"] and ligne_prestation.date >= dict_periode["date_debut"] and ligne_prestation.date <= dict_periode["date_fin"]:
                                valide = True
                    if valide:
                        aVentiler = resteVentilation
                        if aVentiler > FloatToDecimal(ligne_prestation.resteAVentiler):
                            aVentiler = FloatToDecimal(ligne_prestation.resteAVentiler)
                        if aVentiler > FloatToDecimal(0.0):
                            montant = aVentiler + ligne_prestation.ventilationActuelle
                            ligne_prestation.SetEtat(etat=True, montant=montant, majTotaux=False)
                            resteVentilation -= FloatToDecimal(aVentiler)

                # MAJ des totaux de ventilation
                dlg.ctrl_ventilation.ctrl_ventilation.MAJtotaux()

                reponse = dlg.ShowModal()
                dlg.Destroy()
                if reponse != wx.ID_OK:
                    return False

            reponse = ""
            return {"etat" : True, "reponse" : reponse}

        # Traitement automatique (desactivé par choix dans Dialog.OnRadioEtat)
        if self.mode == "automatique" :
            reponse = ""
            return {"etat" : False, "reponse" : reponse}


    def Traitement_factures(self):
        # Récupération des paramètres
        IDfacture = int(self.dict_parametres["IDfacture"])
        edition = Edition_facture(parent=self.parent, IDfacture=IDfacture, IDfamille=self.track.IDfamille,
                                  cle_suivi=UTILS_Envoi_email.CleSuiviDemande(getattr(self.track, "IDaction", None), "facture"),
                                  empreinte=UTILS_Emails_acceptes.EmpreinteLigne("factures", "IDfacture", IDfacture, ["numero", "date_edition", "date_debut", "date_fin", "total"]))

        # Traitement manuel
        if self.mode == "manuel" :
            if self.dict_parametres["methode_envoi"] == "email" :
                self.EcritLog(_(u"Veuillez envoyer cette facture par Email."))

                resultat = edition.EnvoyerEmail(visible=True)
                if resultat == False :
                    self.EcritLog(_(u"La facture n'a pas été envoyée par Email."))
                    return False

                reponse = _(u"Facture envoyée par Email.")

            elif self.dict_parametres["methode_envoi"] == "courrier" :
                self.EcritLog(_(u"Veuillez imprimer la facture pour un envoi par courrier."))
                reponse = _(u"Facture envoyée par courrier.")
                edition.Reedition()
            else :
                self.EcritLog(_(u"Veuillez imprimer la facture pour un retrait sur site."))
                reponse = _(u"Facture disponible au retrait.")
                edition.Reedition()

            return {"etat" : True, "reponse" : reponse}

        # Traitement automatique
        if self.mode == "automatique" :

            # Affichage du PDF pour envoi par courrier ou retrait sur site
            if self.dict_parametres["methode_envoi"] != "email" :
                message = _(u"La facture va être générée au format PDF et ouverte dans votre lecteur de PDF.\n\n")
                if self.dict_parametres["methode_envoi"] == "courrier" :
                    message += _(u"Veuillez l'imprimer et l'envoyer par courrier.")
                else :
                    message += _(u"Veuillez l'imprimer et le conserver pour un retrait sur site.")
                dlg = wx.MessageDialog(self.parent, message, _(u"Impression d'une facture"), wx.OK|wx.OK_DEFAULT|wx.CANCEL|wx.ICON_QUESTION)
                reponse = dlg.ShowModal()
                dlg.Destroy()
                if reponse == wx.ID_CANCEL :
                    self.EcritLog(_(u"Interruption du traitement par l'utilisateur."))
                    return False

                edition.Reedition(afficherOptions=False)

                self.EcritLog(_(u"La génération de la facture est terminée."))
                if self.dict_parametres["methode_envoi"] == "courrier" :
                    self.EcritLog(_(u"Veuillez imprimer la facture pour un envoi par courrier."))
                    reponse = _(u"Facture envoyée par courrier.")
                else :
                    self.EcritLog(_(u"Veuillez imprimer la facture pour un retrait sur site."))
                    reponse = _(u"Facture disponible au retrait.")

            # Envoi par Email
            if self.dict_parametres["methode_envoi"] == "email" :
                # if len(listeAdresses) == 0 :
                #     self.EcritLog(_(u"Aucune adresse Email n'a été sélectionnée."))
                #     return False

                resultat = edition.EnvoyerEmail(visible=False)
                if resultat == False :
                    self.EcritLog(_(u"La facture n'a pas été envoyée par Email."))
                    return False

                reponse = _(u"Facture envoyée par Email.")

            return {"etat" : True, "reponse" : reponse}


    def Traitement_inscriptions(self):
        # Récupération des paramètres
        IDactivite = int(self.dict_parametres["IDactivite"])
        IDgroupe = int(self.dict_parametres["IDgroupe"])

        # Traitement manuel ou automatique
        if self.mode == "manuel" or self.mode == "automatique" :

            # Création du texte d'intro
            DB = GestionDB.DB()
            req = """SELECT nom, prenom, date_naiss FROM individus WHERE IDindividu=%d;""" % self.track.IDindividu
            DB.ExecuterReq(req)
            listeDonnees = DB.ResultatReq()
            DB.Close()
            if len(listeDonnees) > 0 :
                nom, prenom, date_naiss = listeDonnees[0]
                if date_naiss != None :
                    date_naiss = UTILS_Dates.DateEngEnDateDD(date_naiss)
                    today = datetime.date.today()
                    age = _(u"%d ans") % ((today.year - date_naiss.year) - int((today.month, today.day) < (date_naiss.month, date_naiss.day)))
                else :
                    age = _(u"Âge inconnu")
            else:
                self.EcritLog(_(u"L'individu ID%s n'existe pas dans la base de données.") % self.track.IDindividu)
                return False

            intro = _(u"Confirmez l'inscription de %s (%s) à l'activité sélectionnée et sur le groupe demandé par la famille." % (prenom, age))

            from Dlg import DLG_Inscription
            dlg = DLG_Inscription.Dialog(self.parent, mode="saisie", IDindividu=self.track.IDindividu, IDfamille=self.track.IDfamille, intro=intro)
            dlg.ctrl_famille.Enable(False)
            dlg.GetPageActivite().CacheBoutonActivite()
            dlg.GetPageActivite().SetIDactivite(IDactivite)
            dlg.GetPageActivite().SetIDgroupe(IDgroupe)
            reponse = dlg.ShowModal()
            statut = dlg.GetStatut()
            dlg.Destroy()
            if reponse == wx.ID_OK :
                self.EcritLog(_(u"Inscription de %s enregistrée.") % prenom)
                if statut == "attente" :
                    reponse = _(u"Inscription de %s mise en attente.") % prenom
                elif statut == "refus" :
                    reponse = _(u"Inscription de %s refusée.") % prenom
                else :
                    reponse = _(u"Inscription de %s validée.") % prenom
                return {"etat" : True, "reponse" : reponse}
            else :
                self.EcritLog(_(u"Inscription de %s annulée.") % prenom)
                return False

    def Traitement_reservations(self):
        if self.mode == "manuel" :
            from Dlg import DLG_Portail_reservations
            dlg = DLG_Portail_reservations.Dialog(self, track=self.track)
            reponse_modal = dlg.ShowModal()
            reponse = dlg.GetReponse()
            try:
                if reponse_modal == wx.ID_OK :
                    if self.Save_grille(dlg.ctrl_grille) is False:
                        raise RuntimeError("Save_grille refuse")
            finally:
                dlg.Destroy()
            if reponse_modal == wx.ID_OK :
                self.EcritLog(_(u"Enregistrement des consommations"))
                if reponse == "" :
                    # Le bouton OK confirme la grille meme sans reapplication.
                    reponse = _(u"Réservations vérifiées manuellement.")
                return {"etat": True, "reponse": reponse}
            else :
                self.EcritLog(_(u"Traitement annulé par l'utilisateur"))
                return {"etat" : False, "annule_avant_sauvegarde": True}

        if self.mode == "automatique" :
            ctrl_grille = self.parent.ctrl_grille
            with UTILS_Diagnostic_ui.mesurer(self.parent, "reservations.initialisation_grille"):
                self.Init_grille(ctrl_grille=ctrl_grille)
            with UTILS_Diagnostic_ui.mesurer(self.parent, "reservations.calcul"):
                reponse = self.Appliquer_reservations(ctrl_grille=ctrl_grille)
            if reponse in (None, ""):
                # Erreur de calcul : modifications possiblement partielles en
                # memoire. Ne jamais sauvegarder cette grille incomplete.
                if getattr(self, "_remplacement_en_echec", False):
                    self.Init_grille(ctrl_grille=ctrl_grille)
                    self._remplacement_en_echec = False
                self.EcritLog(_(u"Traitement automatique incomplet : aucune "
                                 u"modification enregistrée. Le traitement "
                                 u"manuel reste disponible."))
                return {"etat": False, "annule_avant_sauvegarde": True}

            # Le calcul des réservations est terminé à ce stade, mais Sauvegarde()
            # peut encore prendre quelques secondes. Afficher donc immédiatement
            # le résultat calculé dans la fenêtre au premier plan, avec l'étape
            # réelle restante, au lieu de laisser seulement le journal parent
            # annoncer la réponse en arrière-plan.
            if reponse not in (None, "") :
                self.parent.AfficherProgressionReservations(
                    reponse, _(u"Enregistrement des modifications en cours…"))
            self.EcritLog(_(u"Enregistrement des consommations en cours..."))
            with UTILS_Diagnostic_ui.mesurer(self.parent, "reservations.sauvegarde"):
                if self.Save_grille(ctrl_grille) is False:
                    raise RuntimeError("Save_grille refuse")
            self.EcritLog(_(u"Enregistrement des consommations terminé."))
            if reponse == "":
                return {"etat" : False, "reponse" : reponse}
            else :
                return {"etat" : True, "reponse" : reponse}

    def Traitement_renseignements(self):
        if self.mode == "manuel" :
            from Dlg import DLG_Portail_renseignements
            dlg = DLG_Portail_renseignements.Dialog(self, track=self.track)
            reponse_modal = dlg.ShowModal()
            reponse = dlg.GetReponse()
            dlg.Destroy()
            if reponse_modal == wx.ID_OK :
                self.EcritLog(_(u"Enregistrement des renseignements"))
                if reponse == "" :
                    return {"etat" : False, "reponse" : reponse}
                else :
                    return {"etat" : True, "reponse" : reponse}
            else :
                self.EcritLog(_(u"Traitement annulé par l'utilisateur"))
                return {"etat" : False}

        if self.mode == "automatique" :
            from Dlg import DLG_Portail_renseignements
            dlg = DLG_Portail_renseignements.Dialog(self, track=self.track)
            dlg.OnBoutonTraiter()
            dlg.OnBoutonOk()
            reponse = dlg.GetReponse()
            if reponse == "" :
                if dlg.ShowModal() == wx.ID_OK :
                    dlg.Destroy()
                    self.EcritLog(_(u"Enregistrement des renseignements"))
                    if reponse == "" :
                        return {"etat" : False, "reponse" : reponse}
                    else :
                        return {"etat" : True, "reponse" : reponse}
                else :
                    self.EcritLog(_(u"Traitement annulé par l'utilisateur"))
                    return {"etat" : False}

            else :
                dlg.Destroy()
                return {"etat": True, "reponse": reponse}

    def Traitement_locations(self):
        if self.mode == "manuel":
            from Dlg import DLG_Portail_locations
            dlg = DLG_Portail_locations.Dialog(self, track=self.track)
            reponse_modal = dlg.ShowModal()
            reponse = dlg.GetReponse()
            dlg.Destroy()
            if reponse_modal == wx.ID_OK :
                self.EcritLog(_(u"Enregistrement des locations"))
                if reponse == "":
                    return {"etat": False, "reponse": reponse}
                else :
                    return {"etat": True, "reponse": reponse}
            else :
                self.EcritLog(_(u"Traitement annulé par l'utilisateur"))
                return {"etat": False}

        if self.mode == "automatique":
            from Dlg import DLG_Portail_locations
            dlg = DLG_Portail_locations.Dialog(self, track=self.track)
            dlg.OnBoutonTraiter()
            reponse = dlg.GetReponse()
            dlg.OnBoutonFermer()
            self.EcritLog(_(u"Enregistrement des locations"))
            if reponse == "":
                return {"etat": False, "reponse": reponse}
            else :
                return {"etat": True, "reponse": reponse}

    def Traitement_pieces(self):
        chemin = self.dict_parametres.get("chemin", "")
        IDtype_piece = int(self.dict_parametres.get("IDtype_piece", 0))
        titre_piece = self.track.description.replace(u"Envoi de la pièce ", u"")

        # Téléchargement du fichier
        from Utils import UTILS_Portail_synchro
        dlgAttente = UTILS_Attente.BusyInfo(_(u"Téléchargement de la pièce en cours..."), None)
        if 'phoenix' not in wx.PlatformInfo:
            wx.Yield()
        else:
            parent_window = self.parent if isinstance(self.parent, wx.Window) else None
            wx.SafeYield(parent_window, True)
        synchro = UTILS_Portail_synchro.Synchro(log=self.track)
        chemin_fichier = synchro.ConnectEtTelechargeFichier(nomFichier=os.path.basename(chemin), repFichier="pieces/", lecture=False)
        del dlgAttente

        if chemin_fichier == False:
            dlg = wx.MessageDialog(self.parent, _(u"Le fichier ne peut pas être téléchargé !\n\nIl n'est pas accessible ou a été supprimé du serveur."), "Erreur", wx.OK | wx.ICON_ERROR)
            dlg.ShowModal()
            dlg.Destroy()
            return {"etat": False}

        # Décryptage du fichier
        from Utils import UTILS_Cryptage_fichier
        cryptage_mdp = synchro.dict_parametres["secret_key"][:10]
        try :
            UTILS_Cryptage_fichier.DecrypterFichier(chemin_fichier, chemin_fichier, cryptage_mdp, autoriser_ancien_format=False)
        except Exception as err :
            # Même issue qu'un téléchargement impossible : la demande reste
            # en attente. Aucun contenu reçu n'est jamais désérialisé.
            self.EcritLog(_(u"La pièce reçue ne peut pas être déchiffrée : %s") % err)
            dlg = wx.MessageDialog(self.parent, _(u"La pièce reçue ne peut pas être déchiffrée !\n\n%s") % err, "Erreur", wx.OK | wx.ICON_ERROR)
            dlg.ShowModal()
            dlg.Destroy()
            return {"etat": False}

        # Ouverture de la DLG
        from Dlg import DLG_Saisie_piece
        dlg = DLG_Saisie_piece.Dialog(self.parent, IDpiece=None, IDfamille=self.track.IDfamille)
        dlg.SetValeurs(IDfamille=self.track.IDfamille, IDtype_piece=IDtype_piece, IDindividu=self.track.IDindividu, titre=titre_piece)
        dlg.CalcValiditeDefaut()
        dlg.ctrl_pages.AjouterPageManuellement(fichier=chemin_fichier, titre=titre_piece)

        if self.mode == "manuel":
            if dlg.ShowModal() == wx.ID_OK:
                IDpiece = dlg.GetIDpiece()
                dlg.Destroy()
                self.EcritLog(_(u"Enregistrement manuel de la pièce ID%d") % IDpiece)
                return {"etat": True, "reponse": _(u"La pièce %s a bien été enregistrée") % titre_piece}

        if self.mode == "automatique":
            if dlg.Sauvegarde() == True:
                IDpiece = dlg.GetIDpiece()
                dlg.Destroy()
                self.EcritLog(_(u"Enregistrement automatique de la pièce ID%d") % IDpiece)
                return {"etat": True, "reponse": _(u"La pièce %s a bien été enregistrée") % titre_piece}
            else:
                if dlg.ShowModal() == wx.ID_OK:
                    IDpiece = dlg.GetIDpiece()
                    self.EcritLog(_(u"Enregistrement manuel de la pièce ID%d") % IDpiece)
                    return {"etat": True, "reponse": _(u"La pièce %s a bien été enregistrée") % titre_piece}
                dlg.Destroy()

        return {"etat": False}

    def Traitement_compte(self):
        # Traitement manuel ou automatique
        if self.mode == "manuel" or self.mode == "automatique" :

            if self.mode == "manuel" :
                dlg = wx.MessageDialog(None, _(u"Confirmez-vous l'enregistrement du nouveau mot de passe personnalisé de %s ?") % self.track.nom, _(u"Mise à jour du mot de passe"), wx.YES_NO|wx.NO_DEFAULT|wx.CANCEL|wx.ICON_QUESTION)
                reponse = dlg.ShowModal()
                dlg.Destroy()
                if reponse != wx.ID_YES :
                    return False

            # Mise à jour de mot de passe
            if self.track.action == "maj_password" :
                DB = GestionDB.DB()

                # Famille
                if self.track.IDfamille != None :
                    DB.ReqMAJ("familles", [("internet_mdp", self.track.parametres)], "IDfamille", self.track.IDfamille)

                # Utilisateur
                if self.track.IDutilisateur != None :
                    DB.ReqMAJ("utilisateurs", [("internet_mdp", self.track.parametres)], "IDutilisateur", self.track.IDutilisateur)

                DB.Close()

                self.EcritLog(_(u"Mise à jour du mot de passe de %s") % self.track.nom)
                return {"etat" : True, "reponse" : ""}

        return False

    def Init_grille(self, ctrl_grille=None):
        # Récupération des paramètres
        IDactivite = int(self.dict_parametres["IDactivite"])
        date_debut_periode = UTILS_Dates.DateEngEnDateDD(self.dict_parametres["date_debut_periode"])
        date_fin_periode = UTILS_Dates.DateEngEnDateDD(self.dict_parametres["date_fin_periode"])

        # Init de la grille des conso
        arguments = dict(IDindividu=self.track.IDindividu, IDfamille=self.track.IDfamille,
                         IDactivite=IDactivite, periode=(date_debut_periode, date_fin_periode))
        if self.mode == "automatique" and isinstance(ctrl_grille, DLG_Badgeage_grille.CTRL):
            UTILS_Etapes_ui.Executer(self.parent, ctrl_grille.InitGrilleEtapes(**arguments))
        else:
            ctrl_grille.InitGrille(**arguments)

    def Save_grille(self, ctrl_grille=None):
        """ Sauvegarde de la grille des conso """
        return ctrl_grille.Sauvegarde()

    def Appliquer_reservations(self, ctrl_grille=None, log_jumeau=None, forcer_capacite=False):
        """ Appliquer la saisie ou suppression des réservations """
        # Récupération des paramètres
        IDactivite = int(self.dict_parametres["IDactivite"])
        date_debut_periode = UTILS_Dates.DateEngEnDateDD(self.dict_parametres["date_debut_periode"])
        date_fin_periode = UTILS_Dates.DateEngEnDateDD(self.dict_parametres["date_fin_periode"])

        self.EcritLog(_(u"Traitement des réservations de %s sur la période du %s au %s") % (ctrl_grille.ctrl_titre.GetNom(), UTILS_Dates.DateDDEnFr(date_debut_periode), UTILS_Dates.DateDDEnFr(date_fin_periode)), log_jumeau)

        # Lecture des réservations
        DB = GestionDB.DB()
        req = """SELECT IDreservation, date, IDinscription, portail_reservations.IDunite, etat, portail_unites.nom
        FROM portail_reservations
        LEFT JOIN portail_unites ON portail_unites.IDunite = portail_reservations.IDunite
        WHERE IDaction=%d
        ORDER BY date, etat;""" % self.track.IDaction
        DB.ExecuterReq(req)
        listeDonnees = DB.ResultatReq()
        unites_reservations = {ID: dict(unit) for ID, unit in self.parent.dictUnites.items()}
        try:
            if not DB.ExecuterReq("SELECT nom, parametre FROM parametres WHERE categorie='%s';" % regles_reservations.CATEGORY):
                self.EcritLog(_(u"Impossible de lire les rôles des choix Connecthys : traitement interrompu."), log_jumeau)
                return ""
            for nom, role in DB.ResultatReq():
                if str(nom).isdigit() and int(nom) in unites_reservations and role in regles_reservations.ROLES:
                    unites_reservations[int(nom)]['role_portail'] = role
        finally:
            DB.Close()
        listeReservations = []
        dictUnitesResaParDate = {}
        for IDreservation, date, IDinscription, IDunite, etat, nom_unite_reservation in listeDonnees :
            date = UTILS_Dates.DateEngEnDateDD(date)
            listeReservations.append({"IDreservation" : IDreservation, "date" : date, "IDinscription" : IDinscription, "IDunite" : IDunite, "etat" : etat, "nom_unite_reservation" : nom_unite_reservation})

        demandes_initiales = listeReservations
        self._remplacement_en_echec = False
        remplacements = regles_reservations.contextes_remplacements(
            demandes_initiales, unites_reservations)
        annulees_remplacement = {}
        def annulation_tardive(date):
            regle = self.parent.dictActivites[IDactivite]["portail_reservations_absenti"]
            if regle is None:
                return False
            nbre_jours, heure = regle.split("#")
            limite = datetime.datetime(year=date.year, month=date.month, day=date.day,
                                       hour=int(heure[:2]), minute=int(heure[3:])) - datetime.timedelta(days=int(nbre_jours))
            return self.track.horodatage > limite

        for demande in demandes_initiales:
            cle = regles_reservations.context(demande)
            if demande['etat'] == 0 and cle in remplacements:
                if annulation_tardive(demande['date']):
                    self.EcritLog(_(u"Modification hors délai : réservation initiale conservée."), log_jumeau)
                    return ""
                annulees_remplacement.setdefault(cle, set()).update(
                    regles_reservations.unites_physiques(unites_reservations[demande['IDunite']]))

        try:
            # Prévol strictement en lecture : aucune modification de grille
            # avant la détection des doublons et conflits entre actions.
            listeReservations, decisions_priorites = regles_reservations.planifier_sur_grille(
                listeReservations, unites_reservations, ctrl_grille, IDactivite,
                forcer_capacite=forcer_capacite)
            listeReservations, choix_redondants = regles_reservations.prepare(
                listeReservations, unites_reservations)
            choix_redondants.extend(
                contexte[0] for motif, contexte in decisions_priorites
                if motif == 'journee_prioritaire')
        except ValueError as error:
            self.EcritLog(str(error), log_jumeau)
            return ""

        # Contrôler l'ouverture des nouvelles unités avant de toucher à
        # l'ancienne réservation. La capacité est revérifiée après retrait.
        for demande in listeReservations:
            if demande['etat'] == 1 and regles_reservations.context(demande) in remplacements:
                physiques = regles_reservations.unites_physiques(unites_reservations[demande['IDunite']])
                if not physiques or any(ctrl_grille.GetCase(ID, demande['date']) is None
                                         or not ctrl_grille.IsOuvert(IDunite=ID, date=demande['date'])
                                         for ID in physiques):
                    self.EcritLog(_(u"Modification impossible : unité de réservation fermée ou inexistante."), log_jumeau)
                    return ""

        # La priorité Journée normalise les nouveaux choix, sans convertir
        # silencieusement des consommations déjà enregistrées sur les demi-journées.
        retenues = {r['IDreservation'] for r in listeReservations}
        contextes_conversion = {
            contexte for motif, contexte in decisions_priorites
            if motif == 'journee_prioritaire'
        }
        for demande in demandes_initiales:
            if demande['IDreservation'] in retenues:
                continue
            # Un doublon déjà conforme ou le repli Journée complète ne
            # constitue pas une conversion de demi-journée en Journée.
            if (demande['date'], demande['IDinscription']) not in contextes_conversion:
                continue
            unite = self.parent.dictUnites[demande['IDunite']]
            for IDunite in unite['unites_principales'] + unite['unites_secondaires']:
                if IDunite in annulees_remplacement.get(regles_reservations.context(demande), ()):
                    continue
                case = ctrl_grille.GetCase(IDunite, demande['date'])
                if case is not None and any(c.etat is not None for c in case.GetListeConso()):
                    self.EcritLog(_(u"Une demi-journée est déjà enregistrée : la conversion vers Journée nécessite un traitement manuel."), log_jumeau)
                    return ""

        # Inclut les accueils déjà demandés lors d'une action antérieure.
        repas_deja_lies = set()
        try:
            for reservation in listeReservations:
                if reservation['etat'] == 1 and reservation['role_portail'] == 'repas':
                    states = regles_reservations.current_period_states(unites_reservations, ctrl_grille, reservation, IDactivite)
                    if any(state in ('reservation', 'attente', 'present') for state in states):
                        repas_deja_lies.add(regles_reservations.context(reservation))
        except ValueError as error:
            self.EcritLog(str(error), log_jumeau)
            return ""

        # Précontrôle avant toute saisie : ne jamais réviser un repas protégé.
        for reservation in listeReservations:
            if reservation['etat'] != 1 or reservation['role_portail'] != 'repas' or not (regles_reservations.linked_meal(reservation, listeReservations) or regles_reservations.context(reservation) in repas_deja_lies):
                continue
            for accueil in listeReservations:
                if accueil['etat'] != 1 or accueil['role_portail'] not in regles_reservations.PERIODS or regles_reservations.context(accueil) != regles_reservations.context(reservation):
                    continue
                unite_accueil = self.parent.dictUnites[accueil['IDunite']]
                for IDunite in unite_accueil['unites_principales'] + unite_accueil['unites_secondaires']:
                    if ctrl_grille.GetCase(IDunite, accueil['date']) is None or not ctrl_grille.IsOuvert(IDunite=IDunite, date=accueil['date']):
                        self.EcritLog(_(u"Une période d'accueil demandée est fermée ou inexistante : traitement manuel nécessaire."), log_jumeau)
                        return ""
            unite = self.parent.dictUnites[reservation['IDunite']]
            for IDunite in unite['unites_principales'] + unite['unites_secondaires']:
                if ctrl_grille.grille.dictUnites.get(IDunite, {}).get('type') not in ('Unitaire', 'Horaire'):
                    self.EcritLog(_(u"Ce type d'unité de repas nécessite un traitement manuel."), log_jumeau)
                    return ""
                if regles_reservations.protected(ctrl_grille.GetCase(IDunite, reservation['date'])):
                    self.EcritLog(_(u"Le repas est déjà facturé, pointé ou verrouillé : traitement manuel nécessaire."), log_jumeau)
                    return ""

        # Traitement des réservations
        accueils_en_attente = set()
        liste_resultats = []
        dict_reponses = {"suppression" : 0, "reservation" : 0, "attente" : 0}

        liste_erreurs = []
        for reservation in listeReservations :
            date = reservation["date"]
            IDunite_resa = reservation["IDunite"]
            dict_unite_resa = self.parent.dictUnites[IDunite_resa]
            liste_unites_conso = dict_unite_resa["unites_principales"] + dict_unite_resa["unites_secondaires"]
            nom_unite_reservation = reservation["nom_unite_reservation"]
            remplacement = regles_reservations.context(reservation) in remplacements

            # Suppression de la réservation
            if reservation["etat"] == 0 :

                for IDunite in liste_unites_conso :

                    # Ecrit suppression dans log
                    nomUnite = ctrl_grille.grille.dictUnites[IDunite]["nom"]
                    self.EcritLog(_(u"Suppression de l'unité %s du %s") % (nomUnite, UTILS_Dates.DateDDEnFr(date)), log_jumeau)

                    # Vérifie s'il faut appliquer l'état Absence Injustifiée
                    portail_reservations_absenti = self.parent.dictActivites[IDactivite]["portail_reservations_absenti"]
                    absenti = False
                    if portail_reservations_absenti != None :
                        nbre_jours, heure = portail_reservations_absenti.split("#")
                        dt_limite = datetime.datetime(year=date.year, month=date.month, day=date.day, hour=int(heure[:2]), minute=int(heure[3:])) - datetime.timedelta(days=int(nbre_jours))
                        if self.track.horodatage > dt_limite :
                            absenti = True

                    if remplacement:
                        # Reprise idempotente : une unité déjà retirée n'est
                        # pas une seconde annulation. Contrôle de provenance.
                        if not regles_reservations.lire_etats_remplacement(ctrl_grille, reservation, IDunite):
                            continue
                        self._remplacement_en_echec = True
                    if absenti == True :
                        resultat = ctrl_grille.ModifieEtat(IDunite=IDunite, etat="absenti", date=date)
                    else :
                        resultat = ctrl_grille.SupprimeConso(IDunite=IDunite, date=date)
                    if remplacement and (resultat is not True or
                            regles_reservations.lire_etats_remplacement(ctrl_grille, reservation, IDunite)):
                        self.EcritLog(_(u"Modification incomplète : suppression refusée ; aucune sauvegarde."), log_jumeau)
                        return ""

                liste_resultats.append(("suppression", date, nom_unite_reservation))
                dict_reponses["suppression"] += 1


            # Ajout de la réservation
            if reservation["etat"] == 1 :

                # Vérifie s'il y a de la place sur chaque unité de conso associée à l'unité de réservation
                hasPlaces = True
                for IDunite in liste_unites_conso :
                    if ctrl_grille.IsOuvert(IDunite=IDunite, date=date) :
                        case_existante = ctrl_grille.GetCase(IDunite, date)
                        if case_existante is not None and not ctrl_grille.HasPlacesDisponibles(IDunite=IDunite, date=date):
                            # Une reservation de cet enfant est deja comprise
                            # dans le remplissage. Une reprise partielle ne
                            # doit pas transformer l'autre unite en attente.
                            appartenant = any(
                                getattr(c, "IDinscription", None) == reservation["IDinscription"]
                                and getattr(c, "etat", None) in ("reservation", "present")
                                for c in case_existante.GetListeConso()
                            )
                            if not appartenant:
                                if forcer_capacite:
                                    trace = _(u"Dérogation manuelle à la capacité Connecthys (unité %d, %s).") % (IDunite, UTILS_Dates.DateDDEnFr(date))
                                    self.EcritLog(_(u"[AVERTISSEMENT] %s") % trace, log_jumeau)
                                    ctrl_grille.grille.listeHistorique.append((self.track.IDindividu, date, IDunite, trace))
                                else:
                                    hasPlaces = False

                repas_lie = regles_reservations.linked_meal(reservation, listeReservations) or (
                    reservation['role_portail'] == 'repas' and regles_reservations.context(reservation) in repas_deja_lies)
                if repas_lie and 'attente' in regles_reservations.current_period_states(unites_reservations, ctrl_grille, reservation, IDactivite):
                    hasPlaces = False
                if repas_lie and regles_reservations.context(reservation) in accueils_en_attente:
                    hasPlaces = False
                    self.EcritLog(_(u"Repas en attente : toutes les périodes d'accueil demandées ne sont pas confirmées."), log_jumeau)

                # Une nouvelle demande peut attendre, mais un remplacement
                # impossible ne doit pas faire perdre la réservation initiale.
                if remplacement and not hasPlaces:
                    self.EcritLog(_(u"Modification impossible : capacité insuffisante ; aucune sauvegarde."), log_jumeau)
                    return ""

                # Si plus de places, met les unités de conso en mode "attente"
                if hasPlaces == True :
                    mode = "reservation"
                    mode_label = _(u"réservation")
                else :
                    mode = "attente"
                    mode_label = _(u"attente")

                # Le forcage est exclusif au traitement manuel explicite.
                options_capacite = {"forcer_capacite": True} if forcer_capacite else {}

                # Saisie les conso
                if remplacement:
                    self._remplacement_en_echec = True
                for IDunite in liste_unites_conso :
                    if remplacement and (ctrl_grille.GetCase(IDunite, date) is None
                            or not ctrl_grille.IsOuvert(IDunite=IDunite, date=date)):
                        self.EcritLog(_(u"Modification incomplète : unité fermée ou inexistante."), log_jumeau)
                        return ""
                    if ctrl_grille.IsOuvert(IDunite=IDunite, date=date) :

                        if IDunite in ctrl_grille.grille.dictUnites:
                            nomUnite = ctrl_grille.grille.dictUnites[IDunite]["nom"]
                            texte = _(u"Saisie de l'unité %s du %s en mode %s") % (nomUnite, UTILS_Dates.DateDDEnFr(date), mode_label)
                            self.EcritLog(texte, log_jumeau)
                            if ctrl_grille.grille.dictUnites[IDunite].get('type') == 'Quantite':
                                # Ne jamais faire le « +1 » historique sur une
                                # demande portail deja appliquee. La decision
                                # protege la quantite existante et l'inscription.
                                case = ctrl_grille.GetCase(IDunite, date)
                                try:
                                    etat_cible = mode
                                    if getattr(case, 'etat', None) == 'reservation':
                                        # Une place deja accordee au meme enfant
                                        # ne devient pas une attente au rejeu.
                                        etat_cible = 'reservation'
                                    decision = regles_reservations.decision_quantite(
                                        case, reservation['IDinscription'], etat_cible)
                                    if decision == 'existant':
                                        self.EcritLog(_(u"Déjà enregistré pour cette inscription : aucune nouvelle consommation."), log_jumeau)
                                        resultat = True
                                    else:
                                        resultat = ctrl_grille.SaisieConso(
                                            IDunite=IDunite, date=date, mode=mode,
                                            etat=etat_cible, quantite=1,
                                            **options_capacite)
                                except regles_reservations.ArbitrageManuelRequis as erreur:
                                    resultat = str(erreur)
                            elif repas_lie:
                                # L'état explicite évite de reconfirmer un repas déjà saisi
                                # quand SaisieConso modifie une consommation existante.
                                resultat = ctrl_grille.SaisieConso(IDunite=IDunite, date=date, mode=mode, etat=mode, **options_capacite)
                            else:
                                resultat = ctrl_grille.SaisieConso(IDunite=IDunite, date=date, mode=mode, **options_capacite)
                        else :
                            texte = _(u"Saisie de l'unité ID%d du %s en mode %s") % (IDunite, UTILS_Dates.DateDDEnFr(date), mode_label)
                            resultat = _(u"L'unité ID%d est inconnue. Vérifiez le paramétrage des unités de réservation." % IDunite)

                        if remplacement and (resultat is not True or
                                regles_reservations.lire_etats_remplacement(ctrl_grille, reservation, IDunite) != ['reservation']):
                            self.EcritLog(_(u"Modification incomplète : ajout non confirmé ; aucune sauvegarde."), log_jumeau)
                            return ""
                        if resultat != True :
                            if reservation['role_portail'] in regles_reservations.PERIODS:
                                accueils_en_attente.add(regles_reservations.context(reservation))
                            self.EcritLog(_(u"[ERREUR] %s") % resultat, log_jumeau)
                            liste_erreurs.append(u"> %s :\n    %s" % (texte, resultat))

                liste_resultats.append(("saisie", date, nom_unite_reservation, mode))
                if mode == "reservation" :
                    dict_reponses["reservation"] += 1
                if mode == "attente" :
                    dict_reponses["attente"] += 1
                    if reservation['role_portail'] in regles_reservations.PERIODS:
                        accueils_en_attente.add(regles_reservations.context(reservation))


        # Vérifier la cible finale après les autogénérations de la grille.
        cibles = {}
        for demande in listeReservations:
            cle = regles_reservations.context(demande)
            if demande['etat'] == 1 and cle in remplacements:
                for ID in regles_reservations.unites_physiques(unites_reservations[demande['IDunite']]):
                    cibles.setdefault(cle, set()).add(ID)
                    if regles_reservations.lire_etats_remplacement(ctrl_grille, demande, ID) != ['reservation']:
                        self.EcritLog(_(u"Modification incomplète : réservation finale absente."), log_jumeau)
                        return ""
        for demande in demandes_initiales:
            cle = regles_reservations.context(demande)
            if demande['etat'] == 0 and cle in remplacements:
                for ID in regles_reservations.unites_physiques(unites_reservations[demande['IDunite']]) - cibles.get(cle, set()):
                    if regles_reservations.lire_etats_remplacement(ctrl_grille, demande, ID):
                        self.EcritLog(_(u"Modification incomplète : ancienne réservation encore présente."), log_jumeau)
                        return ""

        # Création de la réponse
        if len(liste_erreurs) > 0 :

            # Si erreurs
            from Dlg import DLG_Messagebox
            if len(liste_erreurs) == 1 :
                introduction = _(u"Une anomalie a été détectée durant l'application de la demande :")
            else :
                introduction = _(u"%s anomalies ont été détectées durant l'application de la demande :") % len(liste_erreurs)
            detail = "\n".join(liste_erreurs)
            dlg = DLG_Messagebox.Dialog(self.parent, titre=_(u"Avertissement"), introduction=introduction, detail=detail, icone=wx.ICON_EXCLAMATION, boutons=[_(u"Ok"), ])
            dlg.ShowModal()
            dlg.Destroy()
            return ""
        else :

            # Si aucune erreur
            reponse_temp = []

            nbre_suppressions = dict_reponses["suppression"]
            if nbre_suppressions == 1 :
                reponse_temp.append(_(u"1 suppression effectuée"))
            if nbre_suppressions > 1 :
                reponse_temp.append(_(u"%d suppressions effectuées") % nbre_suppressions)

            nbre_reservations = dict_reponses["reservation"]
            if nbre_reservations == 1 :
                reponse_temp.append(_(u"1 réservation validée"))
            if nbre_reservations > 1 :
                reponse_temp.append(_(u"%d réservations validées") % nbre_reservations)

            nbre_attentes = dict_reponses["attente"]
            if nbre_attentes == 1 :
                reponse_temp.append(_(u"1 réservation en attente"))
            if nbre_attentes > 1 :
                reponse_temp.append(_(u"%d réservations en attente") % nbre_attentes)

            # Formatage de la réponse
            if len(reponse_temp) == 0 :
                reponse = _(u"Aucune modification.")
            elif len(reponse_temp) == 1 :
                reponse = reponse_temp[0] + "."
            elif len(reponse_temp) == 2 :
                reponse = _(u" et ").join(reponse_temp) + "."
            else :
                reponse = _(u"%s et %s.") % (u", ".join(reponse_temp[:-1]), reponse_temp[-1])

            for date_redondante in sorted(set(choix_redondants)):
                reponse += _(u" Pour le %s, Journée ne peut pas être cumulée avec Matin et Après-midi. La formule Journée a été retenue ; les deux demi-journées ont été écartées car elles sont déjà incluses.") % UTILS_Dates.DateDDEnFr(date_redondante)
            for motif, contexte in decisions_priorites:
                if motif == 'journee_complete_repli_demi':
                    reponse += _(u" Journée complète le %s : seules les demi-journées encore disponibles sont retenues.") % UTILS_Dates.DateDDEnFr(contexte[0])
                if motif == 'demi_journee_complete':
                    reponse += _(u" Une demi-journée est complète le %s et n'a pas été ajoutée.") % UTILS_Dates.DateDDEnFr(contexte[0])
            self.EcritLog(_(u"Réponse : %s") % reponse, log_jumeau)
            self._remplacement_en_echec = False
            return reponse

    def Verifier_ventilation(self):
        from Dlg import DLG_Verification_ventilation
        tracks = DLG_Verification_ventilation.Verification(self.track.IDcompte_payeur)
        if len(tracks) > 0 :
            dlg = wx.MessageDialog(None, _(u"Un ou plusieurs règlements peuvent être ventilés.\n\nSouhaitez-vous le faire maintenant (conseillé) ?"), _(u"Ventilation"), wx.YES_NO|wx.YES_DEFAULT|wx.CANCEL|wx.ICON_EXCLAMATION)
            reponse = dlg.ShowModal()
            dlg.Destroy()
            if reponse == wx.ID_YES :
                dlg = DLG_Verification_ventilation.Dialog(None, tracks=tracks, IDcompte_payeur=self.track.IDcompte_payeur)
                dlg.ShowModal()
                dlg.Destroy()
            if reponse == wx.ID_CANCEL :
                return False
        return True

    def Get_montants_reservations(self):
        # Récupération des variables
        IDactivite = int(self.dict_parametres["IDactivite"])
        date_debut = UTILS_Dates.DateEngEnDateDD(self.dict_parametres["date_debut_periode"])
        date_fin = UTILS_Dates.DateEngEnDateDD(self.dict_parametres["date_fin_periode"])
        IDindividu = self.track.IDindividu
        IDfamille = self.track.IDfamille

        # Récupère les prestations
        DB = GestionDB.DB()
        req = """SELECT IDprestation, montant
        FROM prestations
        WHERE IDactivite=%d AND IDfamille=%d AND IDindividu=%d AND date>='%s' AND date<='%s'
        ;""" % (IDactivite, IDfamille, IDindividu, date_debut, date_fin)
        DB.ExecuterReq(req)
        listePrestations = DB.ResultatReq()
        total_prestations = FloatToDecimal(0.0)
        liste_IDprestation = []
        for IDprestation, montant in listePrestations:
            liste_IDprestation.append(IDprestation)
            total_prestations += FloatToDecimal(montant)

        # Récupère la ventilation
        req = """SELECT SUM(ventilation.montant)
        FROM ventilation
        LEFT JOIN prestations ON prestations.IDprestation = ventilation.IDprestation
        WHERE prestations.IDprestation IN %s
        ;""" % GestionDB.ConvertConditionChaine(liste_IDprestation)
        DB.ExecuterReq(req)
        listeVentilations = DB.ResultatReq()
        DB.Close()
        total_ventilation = FloatToDecimal(0.0)
        if len(listeVentilations) > 0 :
            total_ventilation = FloatToDecimal(listeVentilations[0][0])

        # Calcul du solde
        solde = total_prestations - total_ventilation
        return {"total": total_prestations, "regle": total_ventilation, "solde": solde}



class Edition_facture():
    """ Classe spéciale pour l'édition des factures """
    def __init__(self, parent=None, IDfacture=None, IDfamille=None, cle_suivi=None, empreinte=None):
        self.parent = parent
        self.IDfacture = IDfacture
        self.IDfamille = IDfamille
        self.cle_suivi = cle_suivi
        self.empreinte = empreinte

    def Reedition(self, afficherOptions=True):
        self.afficherOptions = afficherOptions
        facturation = UTILS_Facturation.Facturation()
        facturation.Impression(listeFactures=[self.IDfacture,], afficherOptions=afficherOptions)

    def EnvoyerEmail(self, visible=True):
        self.afficherOptions = visible
        resultat = UTILS_Envoi_email.EnvoiEmailFamille(parent=self.parent, IDfamille=self.IDfamille, nomDoc=FonctionsPerso.GenerationNomDoc("FACTURE", "pdf"), categorie="facture", visible=visible, CreationPDF=self.CreationPDF,
                                                       cle_suivi=self.cle_suivi, empreinte=self.empreinte)
        return resultat

    def CreationPDF(self, nomDoc="", afficherDoc=True):
        """ Création du PDF pour Email """
        facturation = UTILS_Facturation.Facturation()
        resultat = facturation.Impression(listeFactures=[self.IDfacture,], nomDoc=nomDoc, afficherDoc=afficherDoc, afficherOptions=self.afficherOptions)
        if resultat == False :
            return False
        dictChampsFusion, dictPieces = resultat
        return dictChampsFusion[self.IDfacture]






if __name__ == u"__main__":
    app = wx.App(0)
    dialog_1 = Dialog(None)
    app.SetTopWindow(dialog_1)
    dialog_1.ShowModal()
    app.MainLoop()
