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
import wx
import os.path
from Utils import UTILS_Config


def AjusterAZoneUtile(dlg, hauteur_min=None):
    """RC12.1 (ergonomie) : la fenêtre et sa taille minimale ne dépassent jamais
    la zone utile de l'écran qui l'affiche (barre des tâches déduite), quelles
    que soient la résolution et la mise à l'échelle. Sans effet sur un écran
    assez grand. hauteur_min : hauteur minimale souhaitée si l'écran le permet."""
    try:
        index = wx.Display.GetFromWindow(dlg)
        zone = wx.Display(index if index != wx.NOT_FOUND else 0).GetClientArea()
    except Exception:
        return False
    largeur, hauteur = dlg.GetSize()
    mini_l, mini_h = dlg.GetMinSize()
    if hauteur_min is not None:
        mini_h = hauteur_min if mini_h in (-1, None) else min(mini_h, hauteur_min)
    nouvelle = (min(largeur, zone.width), min(hauteur, zone.height))
    dlg.SetMinSize((min(mini_l, zone.width) if mini_l not in (-1, None) else -1,
                    min(mini_h, zone.height) if mini_h not in (-1, None) else -1))
    if nouvelle != (largeur, hauteur):
        dlg.SetSize(nouvelle)
        dlg.Layout()
        return True
    return False


def GetNomModule(chemin_module=""):
    nom_module = os.path.basename(chemin_module)
    for extension in (".pyc", ".py") :
        nom_module = nom_module.replace(extension, "")
    return nom_module


def AjusteSizePerso(parent=None, chemin_module=""):
    """ Ajuste la taille de la fenêtre selon les souhaits de l'utilisateur """
    nom_module = GetNomModule(chemin_module)
    taille_fenetre = UTILS_Config.GetParametre(nom_module)
    if taille_fenetre != None :
        if taille_fenetre == (0, 0) or taille_fenetre == [0, 0]:
            parent.Maximize(True)
        else:
            parent.SetSize(taille_fenetre)


def SaveSizePerso(parent=None, chemin_module=""):
    """ Mémorise la taille de la fenêtre """
    nom_module = GetNomModule(chemin_module)
    if parent.IsMaximized() == True :
        taille_fenetre = (0, 0)
    else:
        taille_fenetre = tuple(parent.GetSize())
    UTILS_Config.SetParametre(nom_module, taille_fenetre)




if __name__ == "__main__":
    pass