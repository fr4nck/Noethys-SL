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
from Utils import UTILS_Adaptations
from Utils.UTILS_Traduction import _
import wx
from Ctrl import CTRL_Bouton_image
import six
import inspect
import re
import traceback
import copy
import datetime
import threading
import time
import smtplib
import GestionDB
from Ctrl import CTRL_Bandeau
import  wx.lib.dialogs
from Dlg import DLG_Messagebox
from Utils import UTILS_Envoi_email
from Utils import UTILS_Parametres
from Utils import UTILS_Historique
from Utils import UTILS_Dates
from Ctrl import CTRL_Editeur_email
from Ol import OL_Destinataires_emails
from Ol import OL_Pieces_jointes_emails


def _ValeurFusion(valeur):
    """RC12.1 (A5) : valeur de fusion en texte, identique pour la vérification
    et l'envoi ; un champ sans valeur devient une chaîne vide."""
    if valeur is None:
        return u""
    if isinstance(valeur, datetime.date) and not isinstance(valeur, datetime.datetime):
        return UTILS_Dates.DateDDEnFr(valeur)
    if isinstance(valeur, six.binary_type):
        return valeur.decode("utf-8", "replace")
    if not isinstance(valeur, six.string_types):
        return six.text_type(valeur)
    return valeur


def _FormateErreurMessagerie(err):
    """Retourne un détail d'erreur affichable sous Python 3.

    Certaines exceptions SMTP exposent encore un message en bytes via
    smtp_error ; les autres sont déjà convertibles directement en str.
    """
    smtp_error = getattr(err, "smtp_error", None)
    if isinstance(smtp_error, bytes):
        return smtp_error.decode("utf-8", errors="replace")
    if smtp_error not in (None, ""):
        return six.text_type(smtp_error)
    return six.text_type(err)


class _DialogAttenteEnvoi(wx.Dialog):
    """Petite fenêtre modale animée pendant un appel réseau exécuté hors UI."""

    def __init__(self, parent, message):
        style = wx.DEFAULT_DIALOG_STYLE & ~wx.CLOSE_BOX
        wx.Dialog.__init__(self, parent, -1, title=_(u"Envoi de l'Email"), style=style)
        self._termine = False
        self.label = wx.StaticText(self, -1, message)
        self.gauge = wx.Gauge(self, -1, range=100)
        self.timer = wx.Timer(self)

        sizer = wx.BoxSizer(wx.VERTICAL)
        sizer.Add(self.label, 0, wx.EXPAND | wx.ALL, 12)
        sizer.Add(self.gauge, 0, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.BOTTOM, 12)
        self.SetSizerAndFit(sizer)
        self.SetMinSize((440, 120))
        self.SetSize((440, 120))
        self.CenterOnParent()

        self.Bind(wx.EVT_TIMER, self._OnTimer, self.timer)
        self.Bind(wx.EVT_CLOSE, self._OnClose)
        self.timer.Start(90)

    def _OnTimer(self, event):
        if not self._termine:
            self.gauge.Pulse()

    def _OnClose(self, event):
        # On ne laisse pas fermer la fenêtre pendant que la socket SMTP/API
        # travaille : l'opération réseau n'est pas annulable proprement ici.
        if not self._termine and event.CanVeto():
            event.Veto()
            return
        event.Skip()

    def SetEtape(self, message):
        if self._termine:
            return
        self.label.SetLabel(message)
        self.Layout()
        self.Update()

    def Terminer(self):
        self._termine = True
        self.timer.Stop()
        if self.IsModal():
            self.EndModal(wx.ID_OK)


class Dialog(wx.Dialog):
    def __init__(self, parent, categorie="saisie_libre", afficher_confirmation_envoi=True):
        wx.Dialog.__init__(self, parent, -1, style=wx.DEFAULT_DIALOG_STYLE|wx.RESIZE_BORDER|wx.MAXIMIZE_BOX|wx.MINIMIZE_BOX)
        self.parent = parent   
        self.categorie = categorie
        self.afficher_confirmation_envoi = afficher_confirmation_envoi
        self.listePiecesJointes = []
        self.listeAnomalies = []
        self.listeSucces = []
        self.listeIncertains = []
        # Vrai seulement si le dernier envoi réel (hors message de test) a été
        # accepté pour TOUS ses destinataires, quel que soit le moteur.
        self.envoi_complet = False
        self._envoi_en_cours = False

        # Bandeau
        intro = _(u"Vous pouvez ici expédier des Emails par lot. Sélectionnez une adresse d'expéditeur, un objet, un ou plusieurs destinataires avant de rédiger votre texte. Les Emails sont envoyés par lots afin de contourner les protections anti-spam des opérateurs.")
        titre = _(u"Editeur d'Emails")
        self.SetTitle(titre)
        self.ctrl_bandeau = CTRL_Bandeau.Bandeau(self, titre=titre, texte=intro, hauteurHtml=30, nomImage="Images/32x32/Editeur_email.png")
        
        # Destinataires
        self.box_destinataires_staticbox = wx.StaticBox(self, -1, _(u"Destinataires"))
        self.ctrl_destinataires = OL_Destinataires_emails.ListView(self, id=-1, style=wx.LC_REPORT|wx.SUNKEN_BORDER|wx.LC_SINGLE_SEL|wx.LC_HRULES|wx.LC_VRULES)
        self.ctrl_destinataires.MAJ() 
        self.bouton_modifier_dest = wx.BitmapButton(self, -1, wx.Bitmap(Chemins.GetStaticPath("Images/16x16/Email_destinataires.png"), wx.BITMAP_TYPE_ANY))
        self.bouton_ajouter_piece_spec = wx.BitmapButton(self, -1, wx.Bitmap(Chemins.GetStaticPath("Images/16x16/Ajouter.png"), wx.BITMAP_TYPE_ANY))
        self.bouton_retirer_piece_spec = wx.BitmapButton(self, -1, wx.Bitmap(Chemins.GetStaticPath("Images/16x16/Supprimer.png"), wx.BITMAP_TYPE_ANY))
        
        # Paramètres
        self.box_param_staticbox = wx.StaticBox(self, -1, _(u"Paramètres"))
        self.label_exp = wx.StaticText(self, -1, _(u"Exp. :"))
        self.ctrl_exp = CTRL_Editeur_email.Panel_Expediteur(self)

        # Pièces jointes
        self.box_pieces_staticbox = wx.StaticBox(self, -1, _(u"Pièces jointes communes"))
        self.ctrl_pieces = OL_Pieces_jointes_emails.ListView(self, id=-1, style=wx.LC_NO_HEADER|wx.LC_REPORT|wx.SUNKEN_BORDER|wx.LC_SINGLE_SEL|wx.LC_HRULES|wx.LC_VRULES)
        self.ctrl_pieces.SetMinSize((250, 70))
        self.ctrl_pieces.MAJ() 
        
        self.bouton_ajouter_piece = wx.BitmapButton(self, -1, wx.Bitmap(Chemins.GetStaticPath("Images/16x16/Ajouter.png"), wx.BITMAP_TYPE_ANY))
        self.bouton_suppr_piece = wx.BitmapButton(self, -1, wx.Bitmap(Chemins.GetStaticPath("Images/16x16/Supprimer.png"), wx.BITMAP_TYPE_ANY))

        # Texte
        self.box_texte_staticbox = wx.StaticBox(self, -1, _(u"Message"))
        self.label_objet = wx.StaticText(self, -1, _(u"Objet :"))
        self.ctrl_objet = wx.TextCtrl(self, -1, u"")
        self.ctrl_objet.SetMinSize((200, -1))

        self.ctrl_editeur = CTRL_Editeur_email.CTRL(self)
        
        # Commandes
        self.bouton_aide = CTRL_Bouton_image.CTRL(self, texte=_(u"Aide"), cheminImage="Images/32x32/Aide.png")
        self.bouton_outils = CTRL_Bouton_image.CTRL(self, texte=_(u"Outils"), cheminImage="Images/32x32/Configuration.png")
        self.bouton_envoyer = CTRL_Bouton_image.CTRL(self, texte=_(u"Envoyer l'Email"), cheminImage="Images/32x32/Emails_exp.png")
        self.bouton_annuler = CTRL_Bouton_image.CTRL(self, id=wx.ID_CANCEL, texte=_(u"Fermer"), cheminImage="Images/32x32/Fermer.png")

        self.__set_properties()
        self.__do_layout()
        
        self.Bind(wx.EVT_BUTTON, self.OnBoutonOutils, self.bouton_outils)
        self.Bind(wx.EVT_BUTTON, self.ctrl_destinataires.Modifier, self.bouton_modifier_dest)
        self.Bind(wx.EVT_BUTTON, self.ctrl_destinataires.AjouterPiece, self.bouton_ajouter_piece_spec)
        self.Bind(wx.EVT_BUTTON, self.ctrl_destinataires.RetirerPiece, self.bouton_retirer_piece_spec)
        self.Bind(wx.EVT_BUTTON, self.ctrl_pieces.Ajouter, self.bouton_ajouter_piece)
        self.Bind(wx.EVT_BUTTON, self.ctrl_pieces.Retirer, self.bouton_suppr_piece)
        self.Bind(wx.EVT_BUTTON, self.OnBoutonAide, self.bouton_aide)
        self.Bind(wx.EVT_BUTTON, self.OnBoutonEnvoyer, self.bouton_envoyer)
        
        # Init contrôles
        self.ctrl_objet.SetFocus()
        
    def __set_properties(self):
        self.ctrl_exp.SetToolTip(wx.ToolTip(_(u"Sélectionnez l'adresse d'expéditeur")))
        self.ctrl_objet.SetToolTip(wx.ToolTip(_(u"Saisissez l'objet du message")))
        self.bouton_modifier_dest.SetToolTip(wx.ToolTip(_(u"Cliquez pour ajouter ou supprimer des destinataires")))
        self.bouton_ajouter_piece_spec.SetToolTip(wx.ToolTip(_(u"Cliquez pour ajouter une pièce jointe personnelle au destinataire sélectionné dans la liste")))
        self.bouton_retirer_piece_spec.SetToolTip(wx.ToolTip(_(u"Cliquez pour retirer une pièce jointe personnelle au destinataire sélectionné dans la liste")))
        self.bouton_ajouter_piece.SetToolTip(wx.ToolTip(_(u"Cliquez ici pour ajouter une pièce jointe")))
        self.bouton_suppr_piece.SetToolTip(wx.ToolTip(_(u"Cliquez ici pour retirer la pièce jointe sélectionnée dans la liste")))
        self.bouton_aide.SetToolTip(wx.ToolTip(_(u"Cliquez pour obtenir de l'aide")))
        self.bouton_outils.SetToolTip(wx.ToolTip(_(u"Cliquez ici pour accéder aux outils")))
        self.bouton_envoyer.SetToolTip(wx.ToolTip(_(u"Cliquez ici pour envoyer le mail")))
        self.bouton_annuler.SetToolTip(wx.ToolTip(_(u"Cliquez ici pour annuler")))
        self.SetMinSize((800, 680))

    def __do_layout(self):
        grid_sizer_base = wx.FlexGridSizer(rows=4, cols=1, vgap=10, hgap=10)

        grid_sizer_haut = wx.FlexGridSizer(rows=1, cols=2, vgap=10, hgap=10)
        grid_sizer_haut_droit = wx.FlexGridSizer(rows=2, cols=1, vgap=10, hgap=10)
        
        # Destinataires
        box_destinataires = wx.StaticBoxSizer(self.box_destinataires_staticbox, wx.VERTICAL)
        grid_sizer_destinataires = wx.FlexGridSizer(rows=2, cols=2, vgap=5, hgap=5)
        grid_sizer_boutons_dest = wx.FlexGridSizer(rows=4, cols=1, vgap=5, hgap=5)
        grid_sizer_base.Add(self.ctrl_bandeau, 0, wx.EXPAND, 0)
        grid_sizer_destinataires.Add(self.ctrl_destinataires, 1, wx.EXPAND, 0)
        grid_sizer_boutons_dest.Add(self.bouton_modifier_dest, 0, 0, 0)
        grid_sizer_boutons_dest.Add( (10, 10), 0, 0, 0)
        grid_sizer_boutons_dest.Add(self.bouton_ajouter_piece_spec, 0, 0, 0)
        grid_sizer_boutons_dest.Add(self.bouton_retirer_piece_spec, 0, 0, 0)
        grid_sizer_destinataires.Add(grid_sizer_boutons_dest, 1, wx.EXPAND, 0) 
        grid_sizer_destinataires.AddGrowableRow(0)
        grid_sizer_destinataires.AddGrowableCol(0)

        box_destinataires.Add(grid_sizer_destinataires, 1, wx.ALL|wx.EXPAND, 5)
        grid_sizer_haut.Add(box_destinataires, 1, wx.EXPAND, 0)
        
        # Paramètres
        box_param = wx.StaticBoxSizer(self.box_param_staticbox, wx.VERTICAL)
        grid_sizer_param = wx.FlexGridSizer(rows=2, cols=2, vgap=5, hgap=5)
        grid_sizer_param.Add(self.label_exp, 0, wx.ALIGN_RIGHT|wx.ALIGN_CENTER_VERTICAL, 0)
        grid_sizer_param.Add(self.ctrl_exp, 1, wx.EXPAND, 0)
        grid_sizer_param.AddGrowableCol(1)
        box_param.Add(grid_sizer_param, 1, wx.ALL|wx.EXPAND, 5)
        grid_sizer_haut_droit.Add(box_param, 1, wx.EXPAND, 0)        
        
        # Pièces jointes
        box_pieces = wx.StaticBoxSizer(self.box_pieces_staticbox, wx.VERTICAL)
        grid_sizer_pieces = wx.FlexGridSizer(rows=1, cols=2, vgap=5, hgap=5)
        grid_sizer_boutons_pieces = wx.FlexGridSizer(rows=3, cols=1, vgap=5, hgap=5)
        grid_sizer_pieces.Add(self.ctrl_pieces, 0, wx.EXPAND, 0)
        grid_sizer_boutons_pieces.Add(self.bouton_ajouter_piece, 0, 0, 0)
        grid_sizer_boutons_pieces.Add(self.bouton_suppr_piece, 0, 0, 0)
        grid_sizer_pieces.Add(grid_sizer_boutons_pieces, 1, wx.EXPAND, 0)
        grid_sizer_pieces.AddGrowableRow(0)
        grid_sizer_pieces.AddGrowableCol(0)
        box_pieces.Add(grid_sizer_pieces, 1, wx.ALL|wx.EXPAND, 5)
        grid_sizer_haut_droit.Add(box_pieces, 1, wx.EXPAND, 0)

        grid_sizer_haut_droit.AddGrowableRow(1)
        grid_sizer_haut_droit.AddGrowableCol(0)
        grid_sizer_haut.Add(grid_sizer_haut_droit, 1, wx.EXPAND, 0)
        grid_sizer_haut.AddGrowableRow(0)
        grid_sizer_haut.AddGrowableCol(0)
        
        grid_sizer_base.Add(grid_sizer_haut, 1, wx.LEFT|wx.RIGHT|wx.EXPAND, 10)
        
        # Texte
        box_texte = wx.StaticBoxSizer(self.box_texte_staticbox, wx.VERTICAL)

        grid_sizer_objet = wx.FlexGridSizer(rows=1, cols=2, vgap=5, hgap=5)
        grid_sizer_objet.Add(self.label_objet, 0, wx.ALIGN_RIGHT|wx.ALIGN_CENTER_VERTICAL, 0)
        grid_sizer_objet.Add(self.ctrl_objet, 0, wx.EXPAND, 0)
        grid_sizer_objet.AddGrowableCol(1)
        box_texte.Add(grid_sizer_objet, 0, wx.ALL|wx.EXPAND, 5)

        box_texte.Add(self.ctrl_editeur, 1, wx.ALL|wx.EXPAND, 5)
        grid_sizer_base.Add(box_texte, 1, wx.LEFT|wx.RIGHT|wx.EXPAND, 10)
        
        # Commandes
        grid_sizer_commandes = wx.FlexGridSizer(rows=1, cols=5, vgap=10, hgap=10)
        grid_sizer_commandes.Add(self.bouton_aide, 0, 0, 0)
        grid_sizer_commandes.Add(self.bouton_outils, 0, 0, 0)
        grid_sizer_commandes.Add((20, 20), 0, wx.EXPAND, 0)
        grid_sizer_commandes.Add(self.bouton_envoyer, 0, 0, 0)
        grid_sizer_commandes.Add(self.bouton_annuler, 0, 0, 0)
        grid_sizer_commandes.AddGrowableCol(2)
        grid_sizer_base.Add(grid_sizer_commandes, 1, wx.LEFT|wx.RIGHT|wx.BOTTOM|wx.EXPAND, 10)
        
        self.SetSizer(grid_sizer_base)
        grid_sizer_base.Fit(self)
        grid_sizer_base.AddGrowableRow(2)
        grid_sizer_base.AddGrowableCol(0)
        self.Layout()
        self.CenterOnScreen()

    def OnBoutonAide(self, event): 
        from Utils import UTILS_Aide
        UTILS_Aide.Aide("EditeurdEmails")

    def OnBoutonOutils(self, event):
        # Création du menu contextuel
        menuPop = UTILS_Adaptations.Menu()

        # Insérer un mot-clé
        listeMotscles = CTRL_Editeur_email.GetMotscles(self.categorie)
        sousMenuMotscles = UTILS_Adaptations.Menu()
        index = 0
        for motcle, label in listeMotscles :
            id = 10000 + index
            sousMenuMotscles.AppendItem(wx.MenuItem(menuPop, id, motcle))
            self.Bind(wx.EVT_MENU, self.InsererMotcle, id=id)
            index += 1
        menuPop.AppendMenu(10, _(u"Insérer un mot-clé"), sousMenuMotscles)

        # Aperçu de la fusion
        item = wx.MenuItem(menuPop, 60, _(u"Aperçu de la fusion"))
        item.SetBitmap(wx.Bitmap(Chemins.GetStaticPath("Images/16x16/Apercu_fusion_emails.png"), wx.BITMAP_TYPE_PNG))
        menuPop.AppendItem(item)
        self.Bind(wx.EVT_MENU, self.ApercuFusion, id=60)
        
        menuPop.AppendSeparator()
        
        # Effacer le texte
        item = wx.MenuItem(menuPop, 50, _(u"Effacer le texte"))
        item.SetBitmap(wx.Bitmap(Chemins.GetStaticPath("Images/16x16/Gomme.png"), wx.BITMAP_TYPE_PNG))
        menuPop.AppendItem(item)
        self.Bind(wx.EVT_MENU, self.EffacerTexte, id=50)

        menuPop.AppendSeparator()
        
        # Modèles d'Emails
        sousMenuModeles = UTILS_Adaptations.Menu()
        DB = GestionDB.DB()
        req = """SELECT IDmodele, nom, description
        FROM modeles_emails
        WHERE categorie='%s'
        ORDER BY nom;""" % self.categorie
        DB.ExecuterReq(req)
        listeDonnees = DB.ResultatReq()
        DB.Close()
        for IDmodele, nom, description in listeDonnees :
            id = 20000 + IDmodele
            item = wx.MenuItem(menuPop, id, nom)
            item.SetBitmap(wx.Bitmap(Chemins.GetStaticPath("Images/16x16/Emails_modele.png"), wx.BITMAP_TYPE_PNG))
            sousMenuModeles.AppendItem(item)
            self.Bind(wx.EVT_MENU, self.ChargerModeleMenu, id=id)
                        
        item = menuPop.AppendMenu(20, _(u"Charger un modèle d'Email"), sousMenuModeles)
        if len(listeDonnees) == 0 :
            if item != None :
                item.Enable(False)
            
        # Gestion des modèles d'Email
        item = wx.MenuItem(menuPop, 30, _(u"Gestion des modèles"))
        item.SetBitmap(wx.Bitmap(Chemins.GetStaticPath("Images/16x16/Emails_modele.png"), wx.BITMAP_TYPE_PNG))
        menuPop.AppendItem(item)
        self.Bind(wx.EVT_MENU, self.GestionModeles, id=30)

        menuPop.AppendSeparator()
        
        # Envoyer un email de test
        item = wx.MenuItem(menuPop, 40, _(u"Envoyer un Email de test"))
        item.SetBitmap(wx.Bitmap(Chemins.GetStaticPath("Images/16x16/Mail.png"), wx.BITMAP_TYPE_PNG))
        menuPop.AppendItem(item)
        self.Bind(wx.EVT_MENU, self.EnvoyerTest, id=40)
        menuPop.AppendSeparator()
        menuPop.AppendItem(wx.MenuItem(menuPop, 70, _(u"Suivi Mailjet")))
        self.Bind(wx.EVT_MENU, self.SuiviMailjet, id=70)
        
        self.PopupMenu(menuPop)
        menuPop.Destroy()

    def SuiviMailjet(self, event):
        from Dlg import DLG_Suivi_mailjet
        DLG_Suivi_mailjet.Ouvrir(self)

    def InsererMotcle(self, event):
        motcle, label = CTRL_Editeur_email.GetMotscles(self.categorie)[event.GetId() - 10000]
        self.ctrl_editeur.EcritTexte(motcle)

    def ApercuFusion(self, event):
        """ Aperçu de la fusion """
        # Préparation des données de fusion
        donnees = self.ctrl_destinataires.GetDonneesDict()  
        if len(donnees) == 0 :
            dlg = wx.MessageDialog(self, _(u"Vous devez sélectionner au moins un destinataire !"), _(u"Erreur"), wx.OK | wx.ICON_EXCLAMATION)
            dlg.ShowModal()
            dlg.Destroy()
            return
        if len(self.ctrl_editeur.GetValue()) == 0 :
            dlg = wx.MessageDialog(self, _(u"Vous devez obligatoirement saisir un texte !"), _(u"Erreur de saisie"), wx.OK | wx.ICON_EXCLAMATION)
            dlg.ShowModal()
            dlg.Destroy()
            self.ctrl_editeur.SetFocus()
            return
        # Aperçu de la fusion
        texte_xml = self.ctrl_editeur.GetXML() 
        from Dlg import DLG_Apercu_fusion_emails
        dlg = DLG_Apercu_fusion_emails.Dialog(self, donnees=donnees, texte_xml=texte_xml)
        dlg.ShowModal() 
        dlg.Destroy()
        
    def SetDonnees(self, donnees=[], modificationAutorisee=True):
        # MAJ contrôles Adresses
        self.ctrl_destinataires.SetDonneesManuelles(listeDonnees=donnees, modificationAutorisee=modificationAutorisee)
        self.bouton_modifier_dest.Enable(modificationAutorisee)
        
    def EffacerTexte(self, event):
        self.ctrl_editeur.ctrl_editeur.Clear()
        self.ctrl_editeur.SetFocus()
        
    def ChargerModeleMenu(self, event):
        """ Charger un modèle d'Email """
        IDmodele = event.GetId() - 20000
        self.ChargerModele(IDmodele)

    def ChargerModele(self, IDmodele=None):
        DB = GestionDB.DB()
        req = """SELECT objet, texte_xml, IDadresse
        FROM modeles_emails
        WHERE IDmodele=%d;""" % IDmodele
        DB.ExecuterReq(req)
        listeDonnees = DB.ResultatReq()
        DB.Close()
        if listeDonnees:
            objet, texte_xml, IDadresse = listeDonnees[0]
            self.ctrl_objet.SetValue(objet)
            if texte_xml != None :
                self.ctrl_editeur.SetXML(texte_xml)
            self.ctrl_exp.SetID(IDadresse)
    
    def ChargerModeleDefaut(self):
        DB = GestionDB.DB()
        req = """SELECT IDmodele, objet, texte_xml, IDadresse
        FROM modeles_emails
        WHERE categorie='%s' AND defaut=1;""" % self.categorie
        DB.ExecuterReq(req)
        listeDonnees = DB.ResultatReq()
        DB.Close()
        if len(listeDonnees) == 0 :
            return
        IDmodele, objet, texte_xml, IDadresse = listeDonnees[0]
        self.ctrl_objet.SetValue(objet)
        if texte_xml != None :
            self.ctrl_editeur.SetXML(texte_xml)
        self.ctrl_exp.SetID(IDadresse)
    
    def GestionModeles(self, event):
        from Dlg import DLG_Modeles_emails
        dlg = DLG_Modeles_emails.Dialog(self, categorie=self.categorie)
        dlg.ShowModal() 
        dlg.Destroy()

    def EnvoyerTest(self, event):
        """ Envoi d'un Email de test """
        adresse = UTILS_Parametres.Parametres(mode="get", categorie="emails", nom="adresse_test", valeur=u"")      
        dlg = wx.TextEntryDialog(self, _(u"Saisissez une adresse Email et cliquez sur Ok :"), _(u"Envoi d'un Email de test"), adresse)
        if dlg.ShowModal() != wx.ID_OK:
            dlg.Destroy()
            return
        adresse = dlg.GetValue()
        dlg.Destroy()
        # Mémorise l'adresse saisie
        if UTILS_Envoi_email.ValidationEmail(adresse) == False :
            dlg = wx.MessageDialog(self, _(u"L'adresse saisie n'est pas valide !"), _(u"Erreur de saisie"), wx.OK | wx.ICON_EXCLAMATION)
            dlg.ShowModal()
            dlg.Destroy()
            return
        UTILS_Parametres.Parametres(mode="set", categorie="emails", nom="adresse_test", valeur=adresse)
        # Vérifie si au moins un destintaire saisi
        listeDestinataires=self.ctrl_destinataires.GetDonnees()
        if len(listeDestinataires) == 0 :
            dlg = wx.MessageDialog(self, _(u"Vous devez sélectionner au moins un destinataire !\n\n(En cas de fusion, les données du premier destinataire seront utilisés)"), _(u"Erreur de saisie"), wx.OK | wx.ICON_EXCLAMATION)
            dlg.ShowModal()
            dlg.Destroy()
            return
        # Envoi du mail test
        self.Envoyer(listeDestinataires=[listeDestinataires[0],], adresseTest=adresse)    
        

    def OnBoutonEnvoyer(self, event):
        self.Envoyer(listeDestinataires=self.ctrl_destinataires.GetDonnees())

    def _ExecuterEnvoiUniqueHorsUI(self, messagerie, message, parent_progress, index=1, total=1, pause_avant=0, relancer_deconnexion=True):
        """Connexion + envoi d'un message sans bloquer le thread wx.

        Le worker ne touche jamais à wx. Les seuls changements visuels sont
        postés avec CallAfter vers la boucle UI de la boîte modale.
        """
        etat = {"succes": False, "erreur": None, "phase": "connexion"}
        if isinstance(messagerie, UTILS_Envoi_email.Mailjet):
            messagerie.PreparerSuivi()
        libelle = _(u"Message %d/%d : %s") % (index, total, message.GetLabelDestinataires())
        dlg_attente = _DialogAttenteEnvoi(
            parent_progress,
            _(u"%s — connexion au serveur de messagerie…") % libelle,
        )

        def _etape(phase, libelle):
            etat["phase"] = phase
            try:
                wx.CallAfter(dlg_attente.SetEtape, libelle)
            except RuntimeError:
                pass

        def _worker():
            try:
                if pause_avant:
                    time.sleep(pause_avant)
                messagerie.Connecter()
                _etape("envoi", _(u"%s — envoi en cours…") % libelle)
                try:
                    resultat = messagerie.Envoyer(message)
                except smtplib.SMTPServerDisconnected:
                    if not relancer_deconnexion:
                        # Apres une emission SMTP sans acquittement, renvoyer
                        # automatiquement exposerait a un doublon.
                        raise
                    _etape("reconnexion", _(u"Connexion interrompue — reconnexion…"))
                    messagerie.Connecter()
                    _etape("envoi", _(u"%s — nouvel essai d'envoi…") % libelle)
                    resultat = messagerie.Envoyer(message)

                if resultat in (False, 0, None):
                    raise RuntimeError(_(u"Le serveur de messagerie n'a pas confirmé l'envoi."))
                etat["succes"] = True
            except Exception as err:
                etat["erreur"] = err
            finally:
                try:
                    messagerie.Fermer()
                except Exception:
                    # Comme historiquement, un échec de QUIT/fermeture ne
                    # transforme pas un envoi confirmé en échec.
                    pass
                try:
                    wx.CallAfter(dlg_attente.Terminer)
                except RuntimeError:
                    pass

        worker = threading.Thread(target=_worker, name="Noethys-Mailer-Unique", daemon=True)
        worker.start()
        dlg_attente.ShowModal()
        dlg_attente.Destroy()
        return etat

    def _EnvoyerMessageUnique(self, messagerie, message, parent_progress):
        """Chemin unitaire : jamais de renvoi sans refus explicite du serveur."""
        self.listeIncertains = []
        self.listeAnomalies = []
        while True:
            try:
                etat = self._ExecuterEnvoiUniqueHorsUI(
                    messagerie, message, parent_progress,
                    relancer_deconnexion=False,
                )
            except Exception as err:
                # Impossible de savoir si une interruption UI survient apres
                # l'acceptation : ne pas autoriser de nouvelle emission.
                etat = {"succes": False, "erreur": err, "phase": "envoi"}
            if etat["succes"]:
                self.listeSucces = [message]
                self.listeAnomalies = []
                if hasattr(messagerie, "LIBELLE_SERVICE"):
                    UTILS_Envoi_email._AfficherCompteRendu(
                        messagerie, [message], [message], [], [],
                        self.afficher_confirmation_envoi, parent=parent_progress,
                    )
                elif self.afficher_confirmation_envoi:
                    dlg = wx.MessageDialog(
                        self,
                        _(u"L'Email a été accepté par %s pour envoi.\n\nNoethys ne vérifie pas sa remise effective au destinataire.")
                        % getattr(messagerie, "LIBELLE_SERVICE", _(u"le serveur de messagerie")),
                        _(u"Fin de l'envoi"),
                        wx.OK | wx.ICON_INFORMATION,
                    )
                    dlg.ShowModal()
                    dlg.Destroy()
                return True

            erreur = etat["erreur"] or RuntimeError(_(u"Envoi interrompu."))
            detail = _FormateErreurMessagerie(erreur)
            # RC12.1 (A1) : règle commune aux envois unique, SMTP et Mailjet.
            refus_explicit = (UTILS_Envoi_email.ClasserEchecEnvoi(erreur, etat["phase"], detail)
                              == UTILS_Envoi_email.ECHEC_REFUS)
            if etat["phase"] == "connexion":
                intro = _(u"La connexion au serveur de messagerie est impossible :")
                conclusion = _(u"Vérifiez votre connexion internet ou les paramètres de votre adresse d'expédition.")
                boutons = [_(u"Ok")]
            elif refus_explicit:
                intro = _(u"Le serveur de messagerie a refusé ce message :")
                conclusion = _(u"Souhaitez-vous réessayer ce message refusé ?")
                boutons = [_(u"Réessayer"), _(u"Arrêter")]
            else:
                self.listeIncertains = [message]
                detail = _(u"État incertain : le serveur a peut-être accepté ce message. "
                           u"Consultez le suivi avant tout renvoi manuel.\n") + detail
                intro = _(u"L'acceptation de l'Email n'a pas pu être confirmée :")
                conclusion = _(u"Ne relancez pas automatiquement cet envoi.")
                boutons = [_(u"Terminer")]
            self.listeAnomalies = [(message, detail)]
            dlg_erreur = DLG_Messagebox.Dialog(
                self, titre=_(u"Erreur"), introduction=intro, detail=detail,
                conclusion=conclusion, icone=wx.ICON_ERROR, boutons=boutons,
            )
            reponse = dlg_erreur.ShowModal()
            dlg_erreur.Destroy()

            if not refus_explicit or reponse != 0:
                self.listeSucces = []
                return False


    def _SignalerAcceptation(self, message):
        """ Confirmations Connecthys (CONNECTHYS-MAIL-MULTI-01) : signale à
        l'appelant, sur le fil wx, chaque message accepté par le serveur
        d'envoi, AVANT le message suivant. Le suivi des adresses acceptées est
        ainsi durable message par message : un arrêt du logiciel au milieu
        d'un envoi à plusieurs destinataires ne provoque aucun renvoi. Une
        erreur du rappel n'interrompt jamais l'envoi. """
        rappel = getattr(self, "rappel_acceptation", None)
        if rappel is None:
            return
        try:
            rappel(message)
        except Exception as err:
            print("Suivi d'une acceptation indisponible : %s" % err)

    def _EnvoyerLotSmtpHorsUI(self, dictExp, messages, parent_progress):
        """Connecthys: SMTP hors wx, historique et dialogues exclusivement sur wx.

        Chaque tentative utilise une connexion distincte. Un echec APRES le
        debut de l'envoi reste incertain: aucun nouvel envoi automatique,
        meme en cas de deconnexion SMTP apres la commande DATA.
        """
        self.listeSucces = []
        self.listeAnomalies = []
        self.listeIncertains = []
        self.envoi_complet = False

        options = dict(
            backend=dictExp["moteur"], hote=dictExp["smtp"], port=dictExp["port"],
            utilisateur=dictExp["utilisateur"], motdepasse=dictExp["motdepasse"],
            email_exp=dictExp["adresse"], nom_exp=dictExp["nom_adresse"],
            timeout=20, use_tls=dictExp["startTLS"], parametres=dictExp["parametres"],
        )
        try:
            transport_initial = UTILS_Envoi_email.Messagerie(**options)
        except Exception as err:
            dlg = DLG_Messagebox.Dialog(
                parent_progress, titre=_(u"Erreur"),
                introduction=_(u"La messagerie ne peut pas etre initialisee :"),
                detail=_FormateErreurMessagerie(err), icone=wx.ICON_ERROR,
                boutons=[_(u"Ok")],
            )
            dlg.ShowModal()
            dlg.Destroy()
            return False

        def _entier_positif(valeur):
            try:
                return max(0, int(valeur or 0))
            except (ValueError, TypeError):
                return 0

        parametrage = getattr(transport_initial, "dict_parametres", {})
        quota = _entier_positif(parametrage.get("nbre_mails"))
        pause_lot = _entier_positif(parametrage.get("duree_pause"))
        anomalies, non_tentes, historique_incomplet = [], [], []
        ne_pas_signaler_erreurs = False
        total = len(messages)

        for index, message in enumerate(messages, 1):
            premiere_tentative = True
            while True:
                try:
                    # Un SMTP Fermer() ferme la socket: ne jamais la reutiliser.
                    transport = (transport_initial if index == 1 and premiere_tentative
                                 else UTILS_Envoi_email.Messagerie(**options))
                except Exception as err:
                    # La creation du transport ne lance aucune operation reseau.
                    etat = {"succes": False, "erreur": err, "phase": "connexion"}
                else:
                    delai = 0
                    if premiere_tentative and index > 1 and total > 1:
                        delai = 1
                        if quota and (index - 1) % quota == 0:
                            delai += pause_lot
                    try:
                        etat = self._ExecuterEnvoiUniqueHorsUI(
                            transport, message, parent_progress, index=index, total=total,
                            pause_avant=delai, relancer_deconnexion=False,
                        )
                    except Exception as err:
                        # L'etat de la connexion est inconnu si la boite ou
                        # le worker leve pendant/apres l'envoi. Ne pas retenter.
                        etat = {"succes": False, "erreur": err, "phase": "envoi"}
                premiere_tentative = False

                if etat["succes"]:
                    self.listeSucces.append(message)
                    self._SignalerAcceptation(message)
                    UTILS_Envoi_email._RetirerAnomalies(anomalies, message)
                    try:
                        self.MemorisationHistorique(
                            message.GetLabelDestinataires(), message.sujet, message=message,
                        )
                    except Exception:
                        # Ne jamais reenclencher l'envoi apres acceptation.
                        historique_incomplet.append(message)
                    break

                erreur = etat["erreur"] or RuntimeError(_(u"Envoi SMTP non confirme."))
                detail = _FormateErreurMessagerie(erreur)
                # RC12.1 (A1) : un refus explicite du serveur (4xx/5xx) est un
                # échec certain, retentable ; seule une vraie incertitude de
                # transmission est « incertaine » (jamais relancée).
                classe = UTILS_Envoi_email.ClasserEchecEnvoi(erreur, etat["phase"], detail)
                retry_sur = classe != UTILS_Envoi_email.ECHEC_INCERTAIN
                if classe == UTILS_Envoi_email.ECHEC_REFUS:
                    detail = _(u"Refusé par le serveur de messagerie : le message n'a pas été accepté.\n") + detail
                if not retry_sur:
                    self.listeIncertains.append(message)
                    detail = (_(u"Etat incertain : le serveur SMTP a peut-etre accepte le message. "
                                u"Verifiez l'historique avant tout renvoi.\n") + detail)
                UTILS_Envoi_email._RetirerAnomalies(anomalies, message)
                anomalies.append((message, detail))

                if ne_pas_signaler_erreurs:
                    break

                suivants = index < total
                if retry_sur:
                    boutons = ([_(u"Reessayer"), _(u"Continuer"),
                                _(u"Continuer et ne plus signaler les erreurs"), _(u"Arreter")]
                               if suivants else [_(u"Reessayer"), _(u"Arreter")])
                else:
                    boutons = ([_(u"Continuer"), _(u"Continuer et ne plus signaler les erreurs"),
                                _(u"Arreter")] if suivants else [_(u"Terminer")])
                dlg = DLG_Messagebox.Dialog(
                    parent_progress, titre=_(u"Envoi de l'Email"),
                    introduction=_(u"Le message %d/%d n'est pas confirme :") % (index, total),
                    detail=detail,
                    conclusion=_(u"Les emails deja acceptes ne seront pas renvoyes."),
                    icone=wx.ICON_EXCLAMATION, boutons=boutons,
                )
                choix = dlg.ShowModal()
                dlg.Destroy()

                if retry_sur and choix == 0:
                    continue
                if suivants and choix == (2 if retry_sur else 1):
                    ne_pas_signaler_erreurs = True
                if choix < 0 or (suivants and choix == (3 if retry_sur else 2)) or (
                        not suivants and retry_sur and choix == 1):
                    non_tentes = messages[index:]
                break
            if non_tentes:
                break

        self.listeAnomalies = anomalies
        self.envoi_complet = len(self.listeSucces) == total
        UTILS_Envoi_email._AfficherCompteRendu(
            transport_initial, messages, self.listeSucces, anomalies,
            non_tentes, self.afficher_confirmation_envoi, parent=parent_progress,
        )
        if historique_incomplet:
            dlg = wx.MessageDialog(
                parent_progress,
                _(u"%d email(s) acceptes n'ont pas pu etre ajoutes a l'historique. "
                  u"Ne les renvoyez pas pour cette raison.") % len(historique_incomplet),
                _(u"Historique des emails"), wx.OK | wx.ICON_EXCLAMATION,
            )
            dlg.ShowModal()
            dlg.Destroy()
        return self.envoi_complet

    def _EnvoyerLotMailjetHorsUI(self, dictExp, messages, parent_progress, options_lot=False):
        """Traite un à un les destinataires Mailjet sans appel réseau sur wx.

        Chaque acceptation est historisée sur le thread UI, AVANT le message
        suivant. Un timeout après émission ne permet pas de présumer l'échec :
        aucun renvoi automatique, ni bouton "Réessayer" dans ce cas.
        """
        self.listeSucces = []
        self.envoi_complet = False
        self.listeAnomalies = []
        # Messages peut-être acceptés (réponse perdue après émission) : le
        # suivi des confirmations Connecthys ne les relance pas automatiquement.
        self.listeIncertains = []
        try:
            messagerie = UTILS_Envoi_email.Messagerie(
                backend=dictExp["moteur"], hote=dictExp["smtp"], port=dictExp["port"],
                utilisateur=dictExp["utilisateur"], motdepasse=dictExp["motdepasse"],
                email_exp=dictExp["adresse"], nom_exp=dictExp["nom_adresse"],
                timeout=20, use_tls=dictExp["startTLS"], parametres=dictExp["parametres"],
            )
        except Exception as err:
            dlg = DLG_Messagebox.Dialog(
                parent_progress, titre=_(u"Erreur"),
                introduction=_(u"La messagerie ne peut pas être initialisée :"),
                detail=_FormateErreurMessagerie(err), icone=wx.ICON_ERROR,
                boutons=[_(u"Ok")],
            )
            dlg.ShowModal()
            dlg.Destroy()
            return False

        anomalies, non_tentes, historique_incomplet = [], [], []
        ne_pas_signaler_erreurs = False
        total = len(messages)
        for index, message in enumerate(messages, 1):
            premiere_tentative = True
            while True:
                try:
                    etat = self._ExecuterEnvoiUniqueHorsUI(
                        messagerie, message, parent_progress, index=index, total=total,
                        pause_avant=1 if index > 1 and premiere_tentative else 0,
                        relancer_deconnexion=False,
                    )
                except Exception as err:
                    # Si la boucle modale ou le worker est interrompu, aucun
                    # acquittement ne permet de prouver que Mailjet a refuse.
                    # Cette adresse reste incertaine et n'est jamais retentee.
                    etat = {"succes": False, "erreur": err, "phase": "envoi"}
                premiere_tentative = False
                if etat["succes"]:
                    self.listeSucces.append(message)
                    self._SignalerAcceptation(message)
                    UTILS_Envoi_email._RetirerAnomalies(anomalies, message)
                    try:
                        # Jamais de DB ou de widgets wx depuis le worker réseau.
                        self.MemorisationHistorique(
                            message.GetLabelDestinataires(), message.sujet, message=message,
                        )
                    except Exception as err:
                        # L'API a déjà accepté le mail : NE JAMAIS le réémettre
                        # à cause d'une erreur d'historique local.
                        historique_incomplet.append(message.GetLabelDestinataires())
                        print("Historique d'un email accepté indisponible : %s" % _FormateErreurMessagerie(err))
                    break

                erreur = etat["erreur"] or RuntimeError(_(u"Envoi non confirmé."))
                detail = _FormateErreurMessagerie(erreur)
                # Seules une connexion non établie et une réponse 4xx explicite
                # prouvent ici que l'API n'a pas accepté le message.
                # RC12.1 (A1) : même classement que l'envoi SMTP.
                retry_sur = (UTILS_Envoi_email.ClasserEchecEnvoi(erreur, etat["phase"], detail)
                             != UTILS_Envoi_email.ECHEC_INCERTAIN)
                if not retry_sur:
                    self.listeIncertains.append(message)
                    detail = _(u"État incertain : Mailjet a peut-être accepté ce message. "
                               u"Vérifiez le suivi Mailjet avant tout nouvel envoi.\n") + detail
                UTILS_Envoi_email._RetirerAnomalies(anomalies, message)
                anomalies.append((message, detail))
                if ne_pas_signaler_erreurs:
                    # Sur un lot visible, l'option explicite "ne plus
                    # signaler" saute les alertes suivantes, jamais le suivi
                    # des echecs/incertitudes ni les destinataires suivants.
                    break
                suivants = index < total
                if not suivants:
                    boutons = ([_(u"Réessayer"), _(u"Arrêter")]
                               if retry_sur else [_(u"Terminer")])
                else:
                    boutons = ([_(u"Réessayer"), _(u"Continuer")]
                               if retry_sur else [_(u"Continuer")])
                    if options_lot:
                        boutons.append(_(u"Continuer et ne plus signaler les erreurs"))
                    boutons.append(_(u"Arrêter"))
                dlg = DLG_Messagebox.Dialog(
                    parent_progress, titre=_(u"Envoi de l'Email"),
                    introduction=_(u"Le message %d/%d n'est pas confirmé :") % (index, total),
                    detail=detail,
                    conclusion=_(u"Les emails déjà acceptés ne seront pas renvoyés."),
                    icone=wx.ICON_EXCLAMATION, boutons=boutons,
                )
                choix = dlg.ShowModal()
                dlg.Destroy()
                if retry_sur and choix == 0:
                    continue  # Uniquement CE message, jamais les précédents.
                if suivants and options_lot and choix == (2 if retry_sur else 1):
                    ne_pas_signaler_erreurs = True
                index_arret = (3 if retry_sur else 2) if options_lot else (2 if retry_sur else 1)
                if suivants and (choix < 0 or choix == index_arret):
                    non_tentes = messages[index:]
                break
            if non_tentes:
                break

        self.listeAnomalies = anomalies
        self.envoi_complet = len(self.listeSucces) == total
        UTILS_Envoi_email._AfficherCompteRendu(
            messagerie, messages, self.listeSucces, anomalies,
            non_tentes, self.afficher_confirmation_envoi, parent=parent_progress,
        )
        if historique_incomplet:
            dlg = wx.MessageDialog(
                parent_progress,
                _(u"%d email(s) accepté(s) par Mailjet n'ont pas pu être ajoutés "
                  u"à l'historique local. Ne les renvoyez pas pour cette raison.")
                % len(historique_incomplet),
                _(u"Historique des emails"), wx.OK | wx.ICON_EXCLAMATION,
            )
            dlg.ShowModal()
            dlg.Destroy()
        return self.envoi_complet

    def _ParentVisiblePourDialogue(self):
        """Selectionne une fenetre visible, jamais le Mailer cache."""
        fenetre = self
        while fenetre is not None:
            if fenetre.IsShownOnScreen():
                return fenetre
            fenetre = fenetre.GetParent()
        app = wx.GetApp()
        principale = app.GetTopWindow() if app is not None else None
        if principale is not None and principale.IsShownOnScreen():
            return principale
        raise RuntimeError("Aucune fenetre proprietaire visible pour le dialogue d'envoi")

    def Envoyer(self, listeDestinataires=[], adresseTest=None):
        if getattr(self, '_envoi_en_cours', False):
            return False
        self.envoi_complet = False
        parent_dialogue = self._ParentVisiblePourDialogue()
        # Expéditeur
        dictExp = self.ctrl_exp.GetDonnees()
        if dictExp == None :
            dlg = wx.MessageDialog(parent_dialogue, _(u"Vous n'avez sélectionné aucune adresse d'expéditeur !"), _(u"Erreur de saisie"), wx.OK | wx.ICON_EXCLAMATION)
            dlg.ShowModal()
            dlg.Destroy()
            return

        # Objet
        sujet = self.ctrl_objet.GetValue()
        if len(sujet) == 0 :
            dlg = wx.MessageDialog(parent_dialogue, _(u"Vous devez obligatoirement saisir un objet pour ce message !"), _(u"Erreur de saisie"), wx.OK | wx.ICON_EXCLAMATION)
            dlg.ShowModal()
            dlg.Destroy()
            if self.IsShownOnScreen():
                self.ctrl_objet.SetFocus()
            return
        
        # Destinataires
        if len(listeDestinataires) == 0 :
            dlg = wx.MessageDialog(parent_dialogue, _(u"Vous devez sélectionner au moins un destinataire !"), _(u"Erreur de saisie"), wx.OK | wx.ICON_EXCLAMATION)
            dlg.ShowModal()
            dlg.Destroy()
            return
        
        nbreAnomalies = 0
        for dest in listeDestinataires :
            if dest.adresse == None :
                nbreAnomalies += 1
        if nbreAnomalies > 0 :
            dlg = wx.MessageDialog(parent_dialogue, _(u"%d adresse(s) Email ne sont pas renseignées !") % nbreAnomalies, _(u"Erreur"), wx.OK | wx.ICON_EXCLAMATION)
            dlg.ShowModal()
            dlg.Destroy()
            return
            
        # Texte
        if len(self.ctrl_editeur.GetValue()) == 0 :
            dlg = wx.MessageDialog(parent_dialogue, _(u"Vous devez obligatoirement saisir un texte !"), _(u"Erreur de saisie"), wx.OK | wx.ICON_EXCLAMATION)
            dlg.ShowModal()
            dlg.Destroy()
            if self.IsShownOnScreen():
                self.ctrl_editeur.SetFocus()
            return
        texteHTML, listeImages, handler = self.ctrl_editeur.GetHTML(imagesIncluses=True)

        # Vérifie la fusion des mots-clés
        if self.VerifieFusion(texteHTML, listeDestinataires) == False :
            return
    
        # Pièces jointes
        listePiecesCommunes = self.ctrl_pieces.GetDonnees() 

        # Demande de confirmation
        if adresseTest == None and self.afficher_confirmation_envoi == True :
            dlg = wx.MessageDialog(parent_dialogue, _(u"Confirmez-vous l'envoi de ce message pour %d destinataires ?\n\nAttention, l'envoi peut prendre quelques minutes...") % len(listeDestinataires), _(u"Confirmation"), wx.YES_NO|wx.YES_DEFAULT|wx.CANCEL|wx.ICON_QUESTION)
            if dlg.ShowModal() != wx.ID_YES :
                dlg.Destroy()
                return
            dlg.Destroy()

        # Préparation des messages
        liste_messages = []
        for track in listeDestinataires:
            adresse = track.adresse
            if adresseTest != None:
                adresse = adresseTest
            listePiecesPersonnelles = track.pieces
            dictChamps = track.champs

            # Pièces Personnelles + communes
            listePieces = listePiecesPersonnelles
            listePieces.extend(listePiecesCommunes)

            # Traitement des champs pour la fusion
            texte = copy.deepcopy(texteHTML)
            for motcle, valeur in CTRL_Editeur_email.GetChampsStandards().items():
                texte = texte.replace(motcle, valeur)
            for motcle, valeur in dictChamps.items():
                texte = texte.replace(motcle, _ValeurFusion(valeur))

            # Mémorisation du message
            message = UTILS_Envoi_email.Message(
                destinataires=[adresse,],
                sujet=sujet,
                texte_html=texte,
                fichiers=listePieces,
                images=listeImages,
                champs=dictChamps,
            )
            liste_messages.append(message)

        # Connexion messagerie
        # parent jamais None : une ProgressDialog sans owner Win32 est une
        # fenêtre top-level orpheline ; à sa destruction (fin d'envoi), le
        # gestionnaire de fenêtres doit choisir seul la prochaine fenêtre
        # active et peut brièvement révéler le bureau (ou une autre
        # application) avant que Noethys ne reprenne le focus -- clignotement
        # reproduit en recette.
        # Mais self ne convient pas non plus systématiquement : dans le
        # chemin EnvoiEmailFamille(visible=False), ce DLG_Mailer.Dialog
        # n'est lui-même jamais affiché (cf. OnBoutonEnvoyer appelé
        # directement) -- son HWND existe mais est caché, donc l'owner Win32
        # immédiat de la ProgressDialog serait une fenêtre invisible (vérifié
        # mécaniquement : GetParent()/IsShownOnScreen()/GW_OWNER). On utilise
        # donc la première fenêtre réellement visible à l'écran : self s'il
        # est affiché, sinon son parent (déjà visible dans ce cas précis).
        parent_progress = parent_dialogue

        # Le chemin le plus courant des commandes de repas est un envoi
        # interactif vers un seul destinataire. Jusqu'ici connexion SMTP et
        # sendmail s'exécutaient sur le thread wx : Windows pouvait afficher
        # "ne répond pas" pendant l'attente réseau bien que l'envoi poursuive.
        # On traite ce cas hors UI, tout en gardant le dialogue modal et les
        # erreurs sur le thread wx. Les envois par lot conservent pour l'instant
        # leur moteur historique afin de ne pas modifier leur sémantique RC2.
        if len(liste_messages) == 1 and self.IsShownOnScreen():
            self._envoi_en_cours = True
            try:
                try:
                    messagerie = UTILS_Envoi_email.Messagerie(
                        backend=dictExp["moteur"], hote=dictExp["smtp"], port=dictExp["port"],
                        utilisateur=dictExp["utilisateur"], motdepasse=dictExp["motdepasse"],
                        email_exp=dictExp["adresse"], nom_exp=dictExp["nom_adresse"],
                        timeout=20, use_tls=dictExp["startTLS"], parametres=dictExp["parametres"],
                    )
                except Exception as err:
                    self.listeSucces = []
                    dlg_erreur = DLG_Messagebox.Dialog(
                        self, titre=_(u"Erreur"),
                        introduction=_(u"La messagerie ne peut pas être initialisée :"),
                        detail=_FormateErreurMessagerie(err),
                        conclusion=_(u"Vérifiez les paramètres de votre adresse d'expédition."),
                        icone=wx.ICON_ERROR, boutons=[_(u"Ok")],
                    )
                    dlg_erreur.ShowModal()
                    dlg_erreur.Destroy()
                    return False

                self._EnvoyerMessageUnique(messagerie, liste_messages[0], parent_progress)
                if self.listeSucces:
                    message = liste_messages[0]
                    try:
                        self.MemorisationHistorique(
                            message.GetLabelDestinataires(), message.sujet,
                            message=message,
                        )
                    except Exception:
                        # Le serveur a deja accepte le message. L'absence
                        # d'historique local ne justifie jamais un renvoi.
                        dlg = wx.MessageDialog(
                            self,
                            _(u"Email accepté par le serveur, mais historique local "
                              u"indisponible. Ne renvoyez pas pour cette raison."),
                            _(u"Historique des emails"),
                            wx.OK | wx.ICON_EXCLAMATION,
                        )
                        dlg.ShowModal()
                        dlg.Destroy()
                self.envoi_complet = adresseTest is None and bool(self.listeSucces)
                return bool(self.listeSucces)
            finally:
                self._envoi_en_cours = False
                handler.DeleteTemporaryImages()

        # Les confirmations Connecthys utilisent toujours un dialogue Mailer
        # cache. Mailjet ET SMTP executent desormais tout reseau hors wx ; les
        # lots interactifs visibles conservent les commandes et pauses RC9.
        if not self.IsShownOnScreen():
            self._envoi_en_cours = True
            try:
                if dictExp["moteur"] == "mailjet":
                    complet = self._EnvoyerLotMailjetHorsUI(dictExp, liste_messages, parent_progress)
                else:
                    complet = self._EnvoyerLotSmtpHorsUI(dictExp, liste_messages, parent_progress)
                self.envoi_complet = adresseTest is None and complet
                return complet
            finally:
                self._envoi_en_cours = False
                handler.DeleteTemporaryImages()

        # UI-2B : les lots SMTP depuis l'editeur visible passent aussi par
        # le worker deja qualifie pour Connecthys. Les interactions et les
        # confirmations restent sur le thread wx; Mailjet visible garde
        # provisoirement son moteur d'envoi par lot historique.
        if self.IsShownOnScreen() and dictExp["moteur"] == "smtp" and len(liste_messages) > 1:
            self._envoi_en_cours = True
            try:
                complet = self._EnvoyerLotSmtpHorsUI(dictExp, liste_messages, parent_progress)
                self.envoi_complet = adresseTest is None and complet
                return complet
            finally:
                self._envoi_en_cours = False
                handler.DeleteTemporaryImages()

        # UI-2C : le lot Mailjet ouvert dans l'editeur ne doit pas
        # monopoliser la boucle wx pendant la requete HTTP. Les choix d'erreur
        # historiques sont proposes sur le thread wx, avec anti-double clic.
        # Les confirmations Connecthys masquees conservent leurs choix propres.
        if self.IsShownOnScreen() and dictExp["moteur"] == "mailjet" and len(liste_messages) > 1:
            self._envoi_en_cours = True
            try:
                complet = self._EnvoyerLotMailjetHorsUI(
                    dictExp, liste_messages, parent_progress, options_lot=True,
                )
                self.envoi_complet = adresseTest is None and complet
                return complet
            finally:
                self._envoi_en_cours = False
                handler.DeleteTemporaryImages()

        dlg_progress = wx.ProgressDialog(_(u"Envoi des mails"), _(u"Connexion au serveur de messagerie..."), maximum=len(liste_messages)+1, parent=parent_progress)
        dlg_progress.SetSize((450, 140))
        dlg_progress.CenterOnScreen()

        try :
            messagerie = UTILS_Envoi_email.Messagerie(backend=dictExp["moteur"], hote=dictExp["smtp"], port=dictExp["port"], utilisateur=dictExp["utilisateur"], motdepasse=dictExp["motdepasse"],
                                                    email_exp=dictExp["adresse"], nom_exp=dictExp["nom_adresse"], timeout=20, use_tls=dictExp["startTLS"], parametres=dictExp["parametres"])
            messagerie.Connecter()
        except Exception as err:
            dlg_progress.Destroy()
            detail_erreur = _FormateErreurMessagerie(err)
            intro = _(u"La connexion au serveur de messagerie est impossible :")
            conclusion = _(u"Vérifiez votre connexion internet ou les paramètres de votre adresse d'expédition.")
            dlgErreur = DLG_Messagebox.Dialog(parent_dialogue, titre=_(u"Erreur"), introduction=intro, detail=detail_erreur, conclusion=conclusion, icone=wx.ICON_ERROR, boutons=[_(u"Ok"),])
            dlgErreur.ShowModal()
            dlgErreur.Destroy()
            return False

        # Envoi des messages. L'historique est écrit au fil de l'eau, dès
        # qu'un message est accepté par le serveur d'envoi : une interruption
        # du lot (arrêt, fermeture, plantage) ne fait plus perdre la trace des
        # messages déjà acceptés.
        def MemoriserSucces(message):
            self.MemorisationHistorique(message.GetLabelDestinataires(), message.sujet, message=message)
        rappel_disponible = "callback_succes" in inspect.signature(messagerie.Envoyer_lot).parameters
        if rappel_disponible :
            self.listeSucces = messagerie.Envoyer_lot(messages=liste_messages, dlg_progress=dlg_progress, afficher_confirmation_envoi=self.afficher_confirmation_envoi, callback_succes=MemoriserSucces)
        else :
            # Moteur sans rappel par message : historique en fin de lot (comportement d'origine)
            self.listeSucces = messagerie.Envoyer_lot(messages=liste_messages, dlg_progress=dlg_progress, afficher_confirmation_envoi=self.afficher_confirmation_envoi)
            for message in (self.listeSucces or []) :
                MemoriserSucces(message)

        self.envoi_complet = (adresseTest is None and len(self.listeSucces or []) == len(liste_messages))

        # Fermeture messagerie
        try :
            messagerie.Fermer()
        except:
            pass

        # Fermeture dlg_progress si besoin -- Envoyer_lot() la détruit déjà
        # systématiquement avant de rendre la main (fin normale de l'envoi,
        # erreur bloquante, ou arrêt utilisateur) : cet appel est un filet de
        # sécurité pour un backend qui ne la détruirait pas elle-même, pas le
        # chemin normal. dlg_progress (variable locale à cette méthode)
        # référence alors un objet déjà détruit : Destroy() y lève RuntimeError
        # ("wrapped C/C++ object ... has been deleted"), vérifié à l'exécution
        # -- on ne masque donc que ce cas précis et documenté, jamais une
        # erreur inattendue.
        if dlg_progress != None:
            try :
                dlg_progress.Destroy()
            except RuntimeError:
                pass

        # Suppression des images temporaires incluses dans le message
        handler.DeleteTemporaryImages()

    def MemorisationHistorique(self, adresse="", sujet="", message=None):
        # Apostrophe doublée : une adresse valide comme o'brien@... ne doit
        # pas casser la requête après un envoi accepté.
        adresse_sql = (adresse or u"").replace("'", "''")
        DB = GestionDB.DB()
        req = """SELECT individus.IDindividu, rattachements.IDfamille
        FROM individus
        LEFT JOIN rattachements ON rattachements.IDindividu = individus.IDindividu
        WHERE (mail='%s' OR travail_mail='%s'); """ % (adresse_sql, adresse_sql)
        DB.ExecuterReq(req)
        listeDonnees = DB.ResultatReq()
        action = _(u"Envoi de l'Email '%s'") % sujet
        # Identifiant Mailjet conservé : il permet de retrouver le message
        # dans l'historique Mailjet (accepté ne veut pas dire remis).
        identifiants = [six.text_type(mid) for email, uuid, mid in getattr(message, "mailjet_ids", []) or [] if mid]
        if identifiants :
            action += _(u" (accepté par Mailjet, MessageID %s)") % u", ".join(identifiants)
        for IDindividu, IDfamille in listeDonnees :
            UTILS_Historique.InsertActions([{
                "IDindividu" : IDindividu,
                "IDfamille" : IDfamille,
                "IDcategorie" : 33,
                "action" : action,
                },])
        DB.Close()

    def VerifieFusion(self, texteHTML="", listeDestinataires=[]):
        """ Vérifie que tous les mots-clés ont été remplacés """
        listeResultats = []
        for track in listeDestinataires :
            dictChamps = track.champs      
            
            # Remplacement des champs pour la fusion
            texte = copy.deepcopy(texteHTML)
            for motcle, valeur in CTRL_Editeur_email.GetChampsStandards().items():
                texte = texte.replace(motcle, valeur)
            for motcle, valeur in dictChamps.items() :
                # RC12.1 (A5) : même conversion que pour l'envoi réel.
                texte = texte.replace(motcle, _ValeurFusion(valeur))
            
            # Vérifie si champs non remplacés
            x = r"\{[A-Za-z0-9_]*?\}"
            regex = re.compile(x)
            listeAnomalies = regex.findall(texte)
            if len(listeAnomalies) > 0 :
                listeResultats.append((track.adresse, listeAnomalies))
        
        # Affichage des résultats
        if len(listeResultats) > 0 :
            message = _(u"Certains mots-clés semblent ne pas avoir été remplacés lors de la fusion des données. Est-ce normal ?\n\n")
            affichageMax = 10
            for adresse, listeAnomalies in listeResultats[:affichageMax] :
                message += u"   - %s : %s.\n" % (adresse, ", ".join(listeAnomalies))
            if len(listeResultats) > affichageMax :
                message += _(u"   - Ainsi que %d autres...\n") % (len(listeResultats) - affichageMax)
            message += _(u"\nSouhaitez-vous tout de même continuer l'envoi ?")
            dlgErreur = wx.MessageDialog(self._ParentVisiblePourDialogue(), message, _(u"Anomalies"), wx.YES_NO|wx.NO_DEFAULT|wx.CANCEL|wx.ICON_EXCLAMATION)
            reponse = dlgErreur.ShowModal()
            dlgErreur.Destroy()
            if reponse == wx.ID_YES :
                return True
            else :
                return False
        else :
            return True

    def SetPiecesJointes(self, listeFichiers=[]):
        self.ctrl_pieces.SetFichiers(listeFichiers)





if __name__ == u"__main__":
    app = wx.App(0)
    dlg = Dialog(None)
    listeDonnees = [
        {"adresse" : "test@gmail.com", "pieces" : [], "champs" : {} },
        ]
    dlg.SetDonnees(listeDonnees, modificationAutorisee=True)
    dlg.ctrl_editeur.EcritTexte(u"Ceci est un texte de test.")
    dlg.ctrl_objet.SetValue(u"Test")
    app.SetTopWindow(dlg)
    dlg.ShowModal()
    app.MainLoop()
