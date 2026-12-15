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
from Ctrl import CTRL_Saisie_date
import datetime
import GestionDB

from Ol import OL_Unites_cotisations



def DateComplete(dateDD):
    """ Transforme une date DD en date complète : Ex : lundi 15 janvier 2008 """
    listeJours = (_(u"Lundi"), _(u"Mardi"), _(u"Mercredi"), _(u"Jeudi"), _(u"Vendredi"), _(u"Samedi"), _(u"Dimanche"))
    listeMois = (_(u"janvier"), _(u"février"), _(u"mars"), _(u"avril"), _(u"mai"), _(u"juin"), _(u"juillet"), _(u"août"), _(u"septembre"), _(u"octobre"), _(u"novembre"), _(u"décembre"))
    dateComplete = listeJours[dateDD.weekday()] + " " + str(dateDD.day) + " " + listeMois[dateDD.month-1] + " " + str(dateDD.year)
    return dateComplete

def DateEngEnDateDD(dateEng):
    return datetime.date(int(dateEng[:4]), int(dateEng[5:7]), int(dateEng[8:10]))


class _ModifieAilleurs(Exception):
    """ Le type a changé en base depuis l'ouverture de la fenêtre. """


class Dialog(wx.Dialog):
    def __init__(self, parent, IDtype_cotisation=None, premiereCotisation=False):
        wx.Dialog.__init__(self, parent, -1, name="DLG_Saisie_type_cotisation", style=wx.DEFAULT_DIALOG_STYLE|wx.RESIZE_BORDER|wx.MAXIMIZE_BOX|wx.MINIMIZE_BOX)
        self.parent = parent
        self.IDtype_cotisation = IDtype_cotisation
        self.dictUnites = {}
        self.mode_association_invalide = None
        self.signature = None
        self.issue_incertaine = False
        if premiereCotisation == True :
            self.defaut = 1
        else:
            self.defaut = 0

        # Généralités
        self.staticbox_generalites_staticbox = wx.StaticBox(self, -1, _(u"Généralités"))
        self.label_nom = wx.StaticText(self, -1, _(u"Nom :"))
        self.ctrl_nom = wx.TextCtrl(self, -1, u"")
        self.label_type = wx.StaticText(self, -1, _(u"Type :"))
        self.ctrl_type = wx.Choice(self, -1, choices=[_(u"Cotisation familiale"), _(u"Cotisation individuelle")])
        self.ctrl_type.Select(0)
        self.ctrl_carte = wx.CheckBox(self, -1, _(u"Est représentée par une carte d'adhérent"))

        # Unités
        self.staticbox_unites_staticbox = wx.StaticBox(self, -1, _(u"Unités"))
        self.ctrl_unites = OL_Unites_cotisations.ListView(self, IDtype_cotisation=self.IDtype_cotisation, id=-1, name="OL_Unites_cotisations", style=wx.LC_REPORT|wx.SUNKEN_BORDER|wx.LC_SINGLE_SEL|wx.LC_HRULES|wx.LC_VRULES)

        self.bouton_ajouter_unite = wx.BitmapButton(self, -1, wx.Bitmap(Chemins.GetStaticPath(u"Images/16x16/Ajouter.png"), wx.BITMAP_TYPE_ANY))
        self.bouton_modifier_unite = wx.BitmapButton(self, -1, wx.Bitmap(Chemins.GetStaticPath(u"Images/16x16/Modifier.png"), wx.BITMAP_TYPE_ANY))
        self.bouton_supprimer_unite = wx.BitmapButton(self, -1, wx.Bitmap(Chemins.GetStaticPath(u"Images/16x16/Supprimer.png"), wx.BITMAP_TYPE_ANY))
        self.bouton_defaut = wx.BitmapButton(self, -1, wx.Bitmap(Chemins.GetStaticPath("Images/16x16/Ok.png"), wx.BITMAP_TYPE_ANY))

        # Options
        self.staticbox_options_staticbox = wx.StaticBox(self, -1, _(u"Options"))
        self.label_code_comptable = wx.StaticText(self, -1, _(u"Code comptable :"))
        self.ctrl_code_comptable = wx.TextCtrl(self, -1, u"")
        self.label_code_produit_local = wx.StaticText(self, -1, _(u"Code produit local :"))
        self.ctrl_code_produit_local = wx.TextCtrl(self, -1, "")
        self.label_mode_adhesion = wx.StaticText(self, -1, _(u"Activités associées automatiquement :"))
        self.ctrl_mode_adhesion = wx.Choice(self, -1, choices=[
            _(u"Toutes les inscriptions valides (conseillé)"),
            _(u"Participations constatées uniquement"),
        ])
        self.ctrl_mode_adhesion.SetSelection(0)
        # Noethys-SL L2 : point de départ du contrôle des adhésions manquantes
        # (facultatif ; ne glisse jamais automatiquement).
        self.label_debut_controle = wx.StaticText(self, -1, _(u"Contrôler les adhésions depuis le :"))
        self.ctrl_debut_controle = CTRL_Saisie_date.Date2(self)

        self.bouton_aide = CTRL_Bouton_image.CTRL(self, texte=_(u"Aide"), cheminImage="Images/32x32/Aide.png")
        self.bouton_ok = CTRL_Bouton_image.CTRL(self, texte=_(u"Ok"), cheminImage="Images/32x32/Valider.png")
        self.bouton_annuler = CTRL_Bouton_image.CTRL(self, id=wx.ID_CANCEL, texte=_(u"Annuler"), cheminImage="Images/32x32/Annuler.png")

        self.__set_properties()
        self.__do_layout()
        
        self.Bind(wx.EVT_BUTTON, self.OnAjouterUnite, self.bouton_ajouter_unite)
        self.Bind(wx.EVT_BUTTON, self.OnModifierUnite, self.bouton_modifier_unite)
        self.Bind(wx.EVT_BUTTON, self.OnSupprimerUnite, self.bouton_supprimer_unite)
        self.Bind(wx.EVT_BUTTON, self.OnBoutonAide, self.bouton_aide)
        self.Bind(wx.EVT_BUTTON, self.OnBoutonOk, self.bouton_ok)
        self.Bind(wx.EVT_BUTTON, self.SetDefaut, self.bouton_defaut)
        self.Bind(wx.EVT_CHOICE, self.OnTypeCotisation, self.ctrl_type)
        
        if self.IDtype_cotisation == None :
            self.SetTitle(_(u"Saisie d'un type de cotisation"))
            self.ctrl_unites.MAJ() 
        else:
            self.SetTitle(_(u"Modification d'un type de cotisation"))
            self.Importation()
        self.OnTypeCotisation(None)
            
            

    def __set_properties(self):
        self.ctrl_nom.SetToolTip(wx.ToolTip(_(u"Saisissez ici le nom de la cotisation")))
        self.ctrl_type.SetToolTip(wx.ToolTip(_(u"Sélectionnez ici le type de la cotisation")))
        self.ctrl_carte.SetToolTip(wx.ToolTip(_(u"Cochez cette case si la cotisation est représentée par une carte d'adhérent")))
        self.bouton_ajouter_unite.SetToolTip(wx.ToolTip(_(u"Cliquez ici pour ajouter une unité")))
        self.bouton_modifier_unite.SetToolTip(wx.ToolTip(_(u"Cliquez ici pour modifier l'unité sélectionnée dans la liste")))
        self.bouton_supprimer_unite.SetToolTip(wx.ToolTip(_(u"Cliquez ici pour supprimer l'unité sélectionnée dans la liste")))
        self.bouton_defaut.SetToolTip(wx.ToolTip(_(u"Cliquez ici pour définir l'unité de cotisation sélectionnée comme celle par défaut")))
        self.ctrl_code_comptable.SetToolTip(wx.ToolTip(_(u"Saisissez un code comptable pour cette cotisation si vous souhaitez exporter les écritures comptables vers des logiciels de compta")))
        self.bouton_aide.SetToolTip(wx.ToolTip(_(u"Cliquez ici pour obtenir de l'aide")))
        self.bouton_ok.SetToolTip(wx.ToolTip(_(u"Cliquez ici pour valider")))
        self.bouton_annuler.SetToolTip(wx.ToolTip(_(u"Cliquez ici pour annuler")))
        self.ctrl_mode_adhesion.SetToolTip(wx.ToolTip(
            _(u"Les inscriptions peuvent enrichir une adhésion existante. "
              u"Elles ne déclenchent pas la création d'une prestation financière.")))
        self.ctrl_debut_controle.SetToolTip(wx.ToolTip(
            _(u"Date à partir de laquelle la facturation signale les participations sans adhésion "
              u"valable, jusqu'à leur régularisation. Cette date n'avance jamais automatiquement.\n"
              u"Laissée vide : contrôle depuis le début de la période de l'unité de cotisation "
              u"contenant le début du lot facturé (à défaut, le 1er janvier de son année).")))
        self.SetMinSize((650, 590))

    def __do_layout(self):
        grid_sizer_base = wx.FlexGridSizer(rows=4, cols=1, vgap=10, hgap=10)
        
        staticbox_generalites = wx.StaticBoxSizer(self.staticbox_generalites_staticbox, wx.VERTICAL)
        grid_sizer_generalites = wx.FlexGridSizer(rows=3, cols=2, vgap=5, hgap=5)
        grid_sizer_generalites.Add(self.label_nom, 0, wx.ALIGN_RIGHT|wx.ALIGN_CENTER_VERTICAL, 0)
        grid_sizer_generalites.Add(self.ctrl_nom, 0, wx.EXPAND, 0)
        grid_sizer_generalites.Add(self.label_type, 0, wx.ALIGN_RIGHT|wx.ALIGN_CENTER_VERTICAL, 0)
        grid_sizer_generalites.Add(self.ctrl_type, 0, 0, 0)
        grid_sizer_generalites.Add( (5, 5), 0, 0, 0)
        grid_sizer_generalites.Add(self.ctrl_carte, 0, 0, 0)
        grid_sizer_generalites.AddGrowableCol(1)
        staticbox_generalites.Add(grid_sizer_generalites, 1, wx.ALL|wx.EXPAND, 10)
        grid_sizer_base.Add(staticbox_generalites, 1, wx.LEFT|wx.RIGHT|wx.TOP|wx.EXPAND, 10)

        staticbox_unites = wx.StaticBoxSizer(self.staticbox_unites_staticbox, wx.VERTICAL)
        grid_sizer_unites = wx.FlexGridSizer(rows=1, cols=2, vgap=5, hgap=5)
        grid_sizer_boutons_unites = wx.FlexGridSizer(rows=5, cols=1, vgap=5, hgap=5)
        grid_sizer_unites.Add(self.ctrl_unites, 1, wx.EXPAND, 0)
        grid_sizer_boutons_unites.Add(self.bouton_ajouter_unite, 0, 0, 0)
        grid_sizer_boutons_unites.Add(self.bouton_modifier_unite, 0, 0, 0)
        grid_sizer_boutons_unites.Add(self.bouton_supprimer_unite, 0, 0, 0)
        grid_sizer_boutons_unites.Add( (5, 5), 0, 0, 0)
        grid_sizer_boutons_unites.Add(self.bouton_defaut, 0, 0, 0)
        grid_sizer_unites.Add(grid_sizer_boutons_unites, 1, wx.EXPAND, 0)
        grid_sizer_unites.AddGrowableRow(0)
        grid_sizer_unites.AddGrowableCol(0)
        staticbox_unites.Add(grid_sizer_unites, 1, wx.ALL|wx.EXPAND, 10)
        grid_sizer_base.Add(staticbox_unites, 1, wx.LEFT|wx.RIGHT|wx.EXPAND, 10)

        staticbox_options = wx.StaticBoxSizer(self.staticbox_options_staticbox, wx.VERTICAL)
        grid_sizer_options = wx.FlexGridSizer(rows=2, cols=5, vgap=5, hgap=5)
        grid_sizer_options.Add(self.label_code_comptable, 0, wx.ALIGN_RIGHT|wx.ALIGN_CENTER_VERTICAL, 0)
        grid_sizer_options.Add(self.ctrl_code_comptable, 1, wx.ALIGN_CENTER_VERTICAL|wx.EXPAND, 0)
        grid_sizer_options.Add((5, 5), 0, 0, 0)
        grid_sizer_options.Add(self.label_code_produit_local, 0, wx.ALIGN_RIGHT|wx.ALIGN_CENTER_VERTICAL, 0)
        grid_sizer_options.Add(self.ctrl_code_produit_local, 1, wx.ALIGN_CENTER_VERTICAL|wx.EXPAND, 0)
        grid_sizer_options.Add(self.label_mode_adhesion, 0, wx.ALIGN_RIGHT|wx.ALIGN_CENTER_VERTICAL, 0)
        grid_sizer_options.Add(self.ctrl_mode_adhesion, 1, wx.EXPAND, 0)
        grid_sizer_options.Add((5, 5), 0, 0, 0)
        grid_sizer_options.Add(self.label_debut_controle, 0, wx.ALIGN_RIGHT|wx.ALIGN_CENTER_VERTICAL, 0)
        grid_sizer_options.Add(self.ctrl_debut_controle, 0, 0, 0)
        grid_sizer_options.AddGrowableCol(1)
        grid_sizer_options.AddGrowableCol(4)
        staticbox_options.Add(grid_sizer_options, 1, wx.ALL|wx.EXPAND, 10)
        grid_sizer_base.Add(staticbox_options, 1, wx.LEFT|wx.RIGHT|wx.EXPAND, 10)

        grid_sizer_boutons = wx.FlexGridSizer(rows=1, cols=4, vgap=10, hgap=10)
        grid_sizer_boutons.Add(self.bouton_aide, 0, 0, 0)
        grid_sizer_boutons.Add((20, 20), 0, wx.EXPAND, 0)
        grid_sizer_boutons.Add(self.bouton_ok, 0, 0, 0)
        grid_sizer_boutons.Add(self.bouton_annuler, 0, 0, 0)
        grid_sizer_boutons.AddGrowableCol(1)
        grid_sizer_base.Add(grid_sizer_boutons, 1, wx.LEFT|wx.RIGHT|wx.BOTTOM|wx.EXPAND, 10)
        
        self.SetSizer(grid_sizer_base)
        grid_sizer_base.Fit(self)
        grid_sizer_base.AddGrowableRow(1)
        grid_sizer_base.AddGrowableCol(0)
        self.Layout()
        self.CenterOnScreen()

    def OnTypeCotisation(self, event):
        # Les règles automatiques visent les adhésions individuelles
        # (les cotisations familiales restent entièrement manuelles).
        self.ctrl_mode_adhesion.Enable(self.ctrl_type.GetSelection() == 1)
        if getattr(self, "ctrl_debut_controle", None) is not None:
            self.ctrl_debut_controle.Enable(self.ctrl_type.GetSelection() == 1)

    def Importation(self):
        """ Importation des donnees de la base """
        DB = GestionDB.DB()
        # État enregistré lu avant l'affichage : une modification faite
        # ailleurs avant la validation sera détectée, jamais écrasée.
        self.signature = self._Signature(DB, self.IDtype_cotisation)
        req = """SELECT nom, type, carte, defaut, code_comptable, code_produit_local
        FROM types_cotisations 
        WHERE IDtype_cotisation=%d;""" % self.IDtype_cotisation
        DB.ExecuterReq(req)
        listeDonnees = DB.ResultatReq()
        if len(listeDonnees) == 0 : return
        nom, type, carte, defaut, code_comptable, code_produit_local = listeDonnees[0]
        # Insertion du nom
        self.ctrl_nom.SetValue(nom)
        # Insertion du type
        if type == "famille" : self.ctrl_type.Select(0)
        if type == "individu" : self.ctrl_type.Select(1)
        # Checkox carte
        if carte == 1 : self.ctrl_carte.SetValue(True)
        # Code comptable
        if code_comptable != None :
            self.ctrl_code_comptable.SetValue(code_comptable)
        # Code produit local
        if code_produit_local != None :
            self.ctrl_code_produit_local.SetValue(code_produit_local)
        # Mémorisation du DEFAUT
        self.defaut = defaut
        if type == "individu":
            from Utils import UTILS_Adhesions
            try:
                mode = UTILS_Adhesions.LireModeAssociation(self.IDtype_cotisation)
            except UTILS_Adhesions.ConfigurationAdhesionInvalide as err:
                # Paramètre en double ou inconnu : le type reste consultable ;
                # la validation de la fenêtre enregistre le mode choisi.
                self.mode_association_invalide = u"%s" % err
                wx.CallAfter(self.SignalerModeAssociationInvalide)
            else:
                self.ctrl_mode_adhesion.SetSelection(
                    0 if mode == UTILS_Adhesions.MODE_ASSOCIATION_INSCRIPTIONS else 1)
            from Utils import UTILS_Adhesions_couverture as couverture
            lignes = self._Lire(DB, "SELECT parametre FROM parametres WHERE categorie=? AND nom=?",
                                [couverture.CATEGORIE_DEBUT_CONTROLE,
                                 couverture.NomParametreDebutControle(self.IDtype_cotisation)])
            ctrl_debut = getattr(self, "ctrl_debut_controle", None)
            if ctrl_debut is not None and len(lignes) == 1 and lignes[0][0]:
                ctrl_debut.SetDate(lignes[0][0])

        # Importation des unités de pièces
        req = """SELECT IDunite_cotisation, date_debut, date_fin, 
        defaut, nom, montant, label_prestation, duree
        FROM unites_cotisations 
        WHERE IDtype_cotisation=%d;""" % self.IDtype_cotisation
        DB.ExecuterReq(req)
        listeDonnees = DB.ResultatReq()
        DB.Close()
        self.listeUnites = []
        for IDunite_cotisation, date_debut, date_fin, defaut, nom, montant, label_prestation, duree in listeDonnees :
            if date_debut != None : date_debut = DateEngEnDateDD(date_debut)
            if date_fin != None : date_fin = DateEngEnDateDD(date_fin)
            dictTemp = {
                "IDunite_cotisation" : IDunite_cotisation,
                "date_debut" : date_debut,
                "date_fin" : date_fin,
                "defaut" : defaut,
                "nom" : nom,
                "montant" : montant,
                "label_prestation" : label_prestation,
                "etat" : None,
                "duree" : duree,
                }
            self.listeUnites.append(dictTemp)
        self.ctrl_unites.SetListeDonnees(self.listeUnites)
        self.ctrl_unites.MAJ() 

    def SignalerModeAssociationInvalide(self):
        dlg = wx.MessageDialog(
            self, _(u"Le mode d'association des activités de ce type est invalide ou enregistré "
                    u"plusieurs fois :\n%s\n\nLa création automatique des adhésions de ce type "
                    u"reste bloquée. Vérifiez le mode choisi puis validez pour le corriger.")
            % self.mode_association_invalide,
            _(u"Paramétrage à corriger"), wx.OK | wx.ICON_EXCLAMATION,
        )
        dlg.ShowModal()
        dlg.Destroy()

    def _Annuler(self, DB):
        """ Vrai seulement si l'annulation de la transaction est confirmée. """
        if getattr(DB, "connexion", None) is None :
            return getattr(DB, "echec", 0) == 1
        try:
            DB.connexion.rollback()
            return True
        except Exception:
            return False

    def SignalerEchec(self, err):
        from Utils import UTILS_Adhesions
        if isinstance(err, UTILS_Adhesions.TransactionsNonSupportees):
            moteurs = err.args[0] if err.args else {}
            tables = u", ".join(u"%s (%s)" % (table, moteurs.get(table) or _(u"absente"))
                                for table in UTILS_Adhesions.TABLES_PARAMETRAGE)
            texte = _(u"Enregistrement refusé avant toute écriture : les tables suivantes doivent permettre "
                      u"l'annulation des écritures (moteur InnoDB) :\n%s\n\nAucune table n'a été convertie. "
                      u"Rien n'a été modifié.") % tables
        elif isinstance(err, UTILS_Adhesions.VerrouIndisponible):
            texte = _(u"Ce type de cotisation est en cours d'enregistrement sur un autre poste. "
                      u"Rien n'a été modifié : réessayez dans un instant.")
        elif isinstance(err, _ModifieAilleurs):
            texte = _(u"Ce type de cotisation a été modifié ailleurs depuis l'ouverture de cette fenêtre. "
                      u"Rien n'a été modifié : fermez la fenêtre puis rouvrez le type pour repartir "
                      u"des données enregistrées.")
        else:
            texte = _(u"Le type de cotisation n'a pas pu être enregistré. Rien n'a été modifié :\n%s") % err
        dlg = wx.MessageDialog(self, texte, _(u"Enregistrement impossible"), wx.OK | wx.ICON_ERROR)
        dlg.ShowModal()
        dlg.Destroy()

    def SignalerIssueIncertaine(self, err=None):
        texte = _(u"L'issue de l'enregistrement de ce type de cotisation est indéterminée : la base n'a pas "
                  u"confirmé la validation ou l'annulation des écritures.")
        if err is not None :
            texte += u"\n%s" % err
        texte += _(u"\n\nFermez cette fenêtre puis rouvrez le type pour vérifier ce qui a été enregistré "
                   u"avant toute nouvelle saisie. Une nouvelle validation depuis cette fenêtre est bloquée.")
        dlg = wx.MessageDialog(self, texte, _(u"Enregistrement à vérifier"), wx.OK | wx.ICON_ERROR)
        dlg.ShowModal()
        dlg.Destroy()

    def _Lire(self, DB, req, valeurs=()):
        if DB.isNetwork == True :
            req = req.replace("?", "%s")
        DB.cursor.execute(req, tuple(valeurs))
        return list(DB.cursor.fetchall())

    def _Signature(self, DB, IDtype_cotisation):
        """ Type, unités et paramétrage du mode tels qu'enregistrés. """
        from Utils import UTILS_Adhesions
        return repr((
            self._Lire(DB, "SELECT nom, type, carte, defaut, code_comptable, code_produit_local "
                           "FROM types_cotisations WHERE IDtype_cotisation=?", [IDtype_cotisation]),
            self._Lire(DB, "SELECT IDunite_cotisation, date_debut, date_fin, defaut, nom, montant, "
                           "label_prestation, duree FROM unites_cotisations WHERE IDtype_cotisation=? "
                           "ORDER BY IDunite_cotisation", [IDtype_cotisation]),
            self._Lire(DB, "SELECT IDparametre, parametre FROM parametres WHERE categorie=? AND nom=? "
                           "ORDER BY IDparametre",
                       [UTILS_Adhesions.CATEGORIE_MODE_ASSOCIATION, "type_%d" % int(IDtype_cotisation)]),
            self._Lire(DB, "SELECT IDparametre, parametre FROM parametres WHERE categorie=? AND nom=? "
                           "ORDER BY IDparametre",
                       ["noethys_sl_adhesions_controle", "type_%d_debut" % int(IDtype_cotisation)]),
        ))

    def _EcrireDebutControle(self, DB, IDtype_cotisation, date_debut):
        """ Date de départ du contrôle (ou aucune), dans la transaction en
        cours. Une seule ligne au plus ; vide = suppression (comportement
        par défaut documenté). """
        from Utils import UTILS_Adhesions_couverture as couverture
        categorie = couverture.CATEGORIE_DEBUT_CONTROLE
        nom = couverture.NomParametreDebutControle(IDtype_cotisation)
        lignes = self._Lire(DB, "SELECT IDparametre, parametre FROM parametres WHERE categorie=? AND nom=? "
                                "ORDER BY IDparametre", [categorie, nom])
        valeur = str(date_debut) if date_debut is not None else None
        if valeur is None:
            for IDparametre, _v in lignes:
                self._Ecrire(DB, "DELETE FROM parametres WHERE IDparametre=?", [IDparametre])
            return
        if not lignes:
            self._Ecrire(DB, "INSERT INTO parametres (categorie, nom, parametre) VALUES (?, ?, ?)",
                         [categorie, nom, valeur])
            return
        for IDparametre, _v in lignes[1:]:
            self._Ecrire(DB, "DELETE FROM parametres WHERE IDparametre=?", [IDparametre])
        if lignes[0][1] != valeur:
            self._Ecrire(DB, "UPDATE parametres SET parametre=? WHERE IDparametre=?", [valeur, lignes[0][0]])

    def _EcrireMode(self, DB, IDtype_cotisation, mode, reparer):
        """ Mode d'association écrit dans la transaction en cours, pour ce
        seul type. Ligne valide identique : aucune écriture. Réparation
        (valeur inconnue, doublons, reste d'un type supprimé) : la première
        ligne est conservée et mise à jour, les autres supprimées. """
        from Utils import UTILS_Adhesions
        nom = "type_%d" % int(IDtype_cotisation)
        lignes = self._Lire(DB, "SELECT IDparametre, parametre FROM parametres WHERE categorie=? AND nom=? "
                                "ORDER BY IDparametre", [UTILS_Adhesions.CATEGORIE_MODE_ASSOCIATION, nom])
        if not reparer and (len(lignes) > 1 or (lignes and lignes[0][1] not in UTILS_Adhesions.MODES_ASSOCIATION)):
            raise UTILS_Adhesions.ConfigurationAdhesionInvalide(
                _(u"Le mode d'association de ce type est devenu invalide depuis l'ouverture de la fenêtre."))
        if not lignes:
            self._Ecrire(DB, "INSERT INTO parametres (categorie, nom, parametre) VALUES (?, ?, ?)",
                         [UTILS_Adhesions.CATEGORIE_MODE_ASSOCIATION, nom, mode])
            return
        for IDparametre, valeur in lignes[1:]:
            self._Ecrire(DB, "DELETE FROM parametres WHERE IDparametre=?", [IDparametre])
        if lignes[0][1] != mode:
            self._Ecrire(DB, "UPDATE parametres SET parametre=? WHERE IDparametre=?", [mode, lignes[0][0]])
            if DB.cursor.rowcount != 1:
                raise RuntimeError(_(u"Mise à jour du mode d'association non confirmée."))

    def _Ecrire(self, DB, req, valeurs=()):
        """ Écriture contrôlée dans la transaction en cours : ReqInsert,
        ReqMAJ et ReqDEL masquent les erreurs SQL, ici elles interrompent
        l'enregistrement. Retourne l'ID créé par un INSERT. """
        if DB.isNetwork == True :
            req = req.replace("?", "%s")
        DB.cursor.execute(req, tuple(valeurs))
        return DB.cursor.lastrowid

    def OnAjouterUnite(self, event): 
        self.ctrl_unites.Ajouter(None)

    def OnModifierUnite(self, event): 
        self.ctrl_unites.Modifier(None)

    def OnSupprimerUnite(self, event): 
        self.ctrl_unites.Supprimer(None)

    def SetDefaut(self, event):
        self.ctrl_unites.SetDefaut(None)

    def OnBoutonAide(self, event): 
        from Utils import UTILS_Aide
        UTILS_Aide.Aide("Cotisations")
    
    def GetIDtype_cotisation(self):
        return self.IDtype_cotisation

    def OnBoutonOk(self, event):
        # Récupération des données
        nom = self.ctrl_nom.GetValue()
        if self.ctrl_type.GetSelection() == 0 :
            type = "famille"
        else:
            type = "individu"
        carte = int(self.ctrl_carte.GetValue())
        listeUnites = self.ctrl_unites.GetListeDonnees() 
        
        # Vérification des données
        if nom == "" :
            dlg = wx.MessageDialog(self, _(u"Vous devez obligatoirement saisir un nom pour ce type de cotisation !"), _(u"Erreur de saisie"), wx.OK | wx.ICON_EXCLAMATION)
            dlg.ShowModal()
            dlg.Destroy()
            self.ctrl_nom.SetFocus()
            return False
        
        nbreUnites = 0
        for dictUnite in listeUnites :
            if dictUnite["etat"] != "SUPPR" :
                nbreUnites += 1
        if nbreUnites == 0 :
            dlg = wx.MessageDialog(self, _(u"Vous devez obligatoirement saisir au moins une unité de cotisation !"), _(u"Erreur de saisie"), wx.OK | wx.ICON_EXCLAMATION)
            dlg.ShowModal()
            dlg.Destroy()
            return False
        
        code_comptable = self.ctrl_code_comptable.GetValue() 
        code_produit_local = self.ctrl_code_produit_local.GetValue()

        # Date de départ du contrôle : facultative, jamais devinée.
        ctrl_debut = getattr(self, "ctrl_debut_controle", None)
        gerer_debut = ctrl_debut is not None and type == "individu"
        debut_controle = None
        if gerer_debut :
            if ctrl_debut.FonctionValiderDate() == False :
                dlg = wx.MessageDialog(self, _(u"La date de départ du contrôle des adhésions n'est pas valide !"),
                                       _(u"Erreur de saisie"), wx.OK | wx.ICON_EXCLAMATION)
                dlg.ShowModal()
                dlg.Destroy()
                return False
            debut_controle = ctrl_debut.GetDate()

        mode = None
        if type == "individu":
            from Utils import UTILS_Adhesions
            mode = (UTILS_Adhesions.MODE_ASSOCIATION_INSCRIPTIONS
                    if self.ctrl_mode_adhesion.GetSelection() == 0
                    else UTILS_Adhesions.MODE_ASSOCIATION_PARTICIPATIONS)

        if self.issue_incertaine :
            self.SignalerIssueIncertaine()
            return False

        # Type, unités et mode d'association : une seule connexion, une seule
        # transaction, ouverte avant toute écriture. La liste des unités n'est
        # mise à jour qu'après validation.
        from Utils import UTILS_Adhesions
        IDtype_cotisation = self.IDtype_cotisation
        reparerMode = self.mode_association_invalide != None or IDtype_cotisation == None
        unitesEnregistrees = []
        signature = None
        liberer = None
        DB = GestionDB.DB()
        try:
            try:
                if getattr(DB, "echec", 0) == 1 :
                    raise RuntimeError(_(u"Base inaccessible : %s") % getattr(DB, "erreur", u""))
                liberer = UTILS_Adhesions.VerrouillerParametrageType(DB, IDtype_cotisation)
                if IDtype_cotisation != None and self.signature != None :
                    if self._Signature(DB, IDtype_cotisation) != self.signature :
                        raise _ModifieAilleurs()

                listeDonnees = [
                        ("nom", nom),
                        ("type", type),
                        ("carte", carte),
                        ("defaut", self.defaut),
                        ("code_comptable", code_comptable),
                        ("code_produit_local", code_produit_local),
                    ]
                champs = [champ for champ, valeur in listeDonnees]
                valeurs = [valeur for champ, valeur in listeDonnees]
                if IDtype_cotisation == None :
                    IDtype_cotisation = self._Ecrire(DB, "INSERT INTO types_cotisations (%s) VALUES (%s)" % (
                        ", ".join(champs), ", ".join(["?"] * len(champs))), valeurs)
                    if not IDtype_cotisation :
                        raise RuntimeError(_(u"Type de cotisation créé sans identifiant."))
                else:
                    self._Ecrire(DB, "UPDATE types_cotisations SET %s WHERE IDtype_cotisation=?" % (
                        ", ".join("%s=?" % champ for champ in champs)), valeurs + [IDtype_cotisation])

                # Sauvegarde des unités de cotisation
                for dictUnite in listeUnites :
                    IDunite_cotisation = dictUnite["IDunite_cotisation"]
                    etat = dictUnite["etat"]
                    listeDonnees = [
                        ("IDtype_cotisation", IDtype_cotisation),
                        ("date_debut", dictUnite["date_debut"]),
                        ("date_fin", dictUnite["date_fin"]),
                        ("defaut", dictUnite["defaut"]),
                        ("nom", dictUnite["nom"]),
                        ("montant", dictUnite["montant"]),
                        ("label_prestation", dictUnite["label_prestation"]),
                        ("duree", dictUnite["duree"]),
                    ]
                    champs = [champ for champ, valeur in listeDonnees]
                    valeurs = [valeur for champ, valeur in listeDonnees]
                    # Ajout
                    if etat == "MODIF" and IDunite_cotisation == None :
                        IDunite_cotisation = self._Ecrire(DB, "INSERT INTO unites_cotisations (%s) VALUES (%s)" % (
                            ", ".join(champs), ", ".join(["?"] * len(champs))), valeurs)
                        if not IDunite_cotisation :
                            raise RuntimeError(_(u"Unité de cotisation créée sans identifiant."))
                        unitesEnregistrees.append((dictUnite, IDunite_cotisation, None))
                    # Modification
                    elif etat == "MODIF" :
                        self._Ecrire(DB, "UPDATE unites_cotisations SET %s WHERE IDunite_cotisation=?" % (
                            ", ".join("%s=?" % champ for champ in champs)), valeurs + [IDunite_cotisation])
                        unitesEnregistrees.append((dictUnite, IDunite_cotisation, None))
                    # Suppression
                    elif etat == "SUPPR" and IDunite_cotisation != None :
                        self._Ecrire(DB, "DELETE FROM unites_cotisations WHERE IDunite_cotisation=?", [IDunite_cotisation])
                        unitesEnregistrees.append((dictUnite, None, "SUPPR"))

                # Mode d'association (types individuels), dans la même transaction.
                if mode != None :
                    self._EcrireMode(DB, IDtype_cotisation, mode, reparerMode)
                if gerer_debut :
                    self._EcrireDebutControle(DB, IDtype_cotisation, debut_controle)
                signature = self._Signature(DB, IDtype_cotisation)
            except Exception as err:
                if self._Annuler(DB) :
                    self.SignalerEchec(err)
                else :
                    self.issue_incertaine = True
                    self.SignalerIssueIncertaine(err)
                return False

            # Validation : une erreur ici laisse l'issue indéterminée.
            try:
                DB.Commit()
            except Exception as err:
                self.issue_incertaine = True
                self._Annuler(DB)
                self.SignalerIssueIncertaine(err)
                return False
        finally:
            if liberer != None :
                liberer()
            DB.Close()

        self.IDtype_cotisation = IDtype_cotisation
        for dictUnite, IDunite_cotisation, etat in unitesEnregistrees :
            dictUnite["IDunite_cotisation"] = IDunite_cotisation
            dictUnite["etat"] = etat
        self.mode_association_invalide = None
        self.signature = signature

        # Fermeture
        self.EndModal(wx.ID_OK)


if __name__ == u"__main__":
    app = wx.App(0)
    #wx.InitAllImageHandlers()
    dialog_1 = Dialog(None, IDtype_cotisation=1)
    app.SetTopWindow(dialog_1)
    dialog_1.ShowModal()
    app.MainLoop()

