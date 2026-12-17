# -*- coding: utf-8 -*-
"""RC12.1 (ergonomie ciblée, sans refonte) — fenêtres limitées à la zone utile de l'écran, page 1 de la
génération des factures défilante, bloc « Traitement » de la fiche de demande hors du panneau défilant,
colonnes « Adhésion à régulariser » et « Notification » visibles sans défilement. Les mesures sur 5
configurations d'écran sont faites par la campagne graphique (scenario_ergonomie.py)."""
import unittest
from pathlib import Path

RACINE = Path(__file__).resolve().parents[1] / "noethys"
try:
    import wx  # noqa: E402
    from Utils import UTILS_Dialogs  # noqa: E402
except Exception:  # pragma: no cover
    wx = None


def source(rel):
    return (RACINE / rel).read_text(encoding="utf-8")


@unittest.skipIf(wx is None, "wxPython requis")
class ZoneUtileTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = wx.App(False) if not wx.GetApp() else wx.GetApp()

    def zone(self):
        return wx.Display(0).GetClientArea()

    def test_fenetre_trop_grande_ramenee_a_la_zone_utile(self):
        z = self.zone()
        dlg = wx.Dialog(None, style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER)
        try:
            dlg.SetSize((z.width + 400, z.height + 400))
            dlg.SetMinSize((z.width + 400, z.height + 400))
            self.assertTrue(UTILS_Dialogs.AjusterAZoneUtile(dlg))
            l, h = dlg.GetSize()
            self.assertLessEqual(l, z.width)
            self.assertLessEqual(h, z.height)
            ml, mh = dlg.GetMinSize()
            self.assertLessEqual(ml, z.width)
            self.assertLessEqual(mh, z.height)
        finally:
            dlg.Destroy()

    def test_fenetre_qui_tient_inchangee(self):
        dlg = wx.Dialog(None)
        try:
            dlg.SetSize((400, 300))
            self.assertFalse(UTILS_Dialogs.AjusterAZoneUtile(dlg))
            self.assertEqual(tuple(dlg.GetSize()), (400, 300))
        finally:
            dlg.Destroy()


@unittest.skipIf(wx is None, "wxPython requis")
class ConstructionFicheDemandeTests(unittest.TestCase):
    """Construit la VRAIE fiche de demande (hors runner GitHub) : une erreur de parenté
    des contrôles déplacés hors du panneau défilant empêche l'ouverture de la fiche
    (assertion wx « CheckExpectedParentIs », constatée par la campagne graphique RC12.1)."""

    def test_fiche_construite_bloc_traitement_fixe(self):
        import sys
        from types import SimpleNamespace as NS
        from unittest import mock
        sys.path.insert(0, str(RACINE.parent / "tests"))
        import _garde_reseau  # noqa: F401
        from Dlg import DLG_Saisie_portail_demande as Module
        from test_noethys_sl_etat_global_historique import application_wx
        application_wx(wx)
        track = NS(IDaction=41, IDfamille=3, IDindividu=77, categorie="reservations", etat="attente")
        with mock.patch.object(Module.Dialog, "Importation", return_value=None), \
                mock.patch.object(Module.Dialog, "MAJ", return_value=None), \
                mock.patch.object(Module.CTRL_Choix_modele, "MAJ", return_value=None), \
                mock.patch.object(Module.DLG_Badgeage_grille, "CTRL", side_effect=lambda parent: wx.Panel(parent)), \
                mock.patch.object(Module.UTILS_Dialogs, "AjusteSizePerso", return_value=None), \
                mock.patch.object(Module.UTILS_Diagnostic_ui, "Diagnostic", return_value=mock.Mock()):
            d = Module.Dialog(None, track=track, tracks=[track])
        try:
            for c in (d.box_traitement_staticbox, d.bouton_envoyer, d.bouton_editeur, d.ctrl_reponse,
                      d.radio_attente, d.radio_validation, d.ctrl_date_validation):
                self.assertIs(c.GetParent(), d)
            self.assertIs(d.panel_situation.GetParent(), d.scroll_contenu)
        finally:
            d.Destroy()


class StructureTests(unittest.TestCase):
    def test_generation_page1_defilante_et_fenetre_ajustee(self):
        p1 = source("Dlg/DLG_Factures_generation_parametres.py")
        self.assertIn("class Panel(scrolled.ScrolledPanel):", p1)
        self.assertIn("self.SetupScrolling(scroll_x=False, scrollToTop=False)", p1)
        self.assertIn("UTILS_Dialogs.AjusterAZoneUtile(self)", source("Dlg/DLG_Factures_generation.py"))

    def test_fiche_demande_traitement_hors_defilement(self):
        d = source("Dlg/DLG_Saisie_portail_demande.py")
        self.assertNotIn("grid_sizer_contenu.Add(box_traitement", d)
        self.assertIn("grid_sizer_base.Add(box_traitement, 0, wx.LEFT | wx.RIGHT | wx.EXPAND, 10)", d)
        self.assertLess(d.index("grid_sizer_base.Add(self.scroll_contenu"), d.index("grid_sizer_base.Add(box_traitement"))
        self.assertIn("UTILS_Dialogs.AjusterAZoneUtile(self)", d)

    def test_colonnes_cles_en_tete(self):
        sel = source("Ol/OL_Factures_generation_selection.py")
        self.assertLess(sel.index('ColumnDefn(_(u"Adhésion à régulariser")'), sel.index('ColumnDefn(_(u"Total période")'))
        dem = source("Ol/OL_Portail_demandes.py")
        i = dem.index("liste_colonnes = [")
        self.assertIn('"etat", "notification"', dem[i:i + 200])


if __name__ == "__main__":
    unittest.main()


@unittest.skipIf(wx is None, "wxPython requis")
class PetitEcranCommandesAccessiblesTests(unittest.TestCase):
    """RC12.1 (ergonomie, qualification finale) : sur un écran 1366×768 à 125 % (zone utile logique
    1092×576), les VRAIES fenêtres « Génération de factures » et « Traitement des demandes » tiennent dans
    la zone utile et leurs commandes principales restent dans la zone cliente. Défaut constaté avant
    correction : la page 1 de la génération gardait sa hauteur naturelle (SetInitialSize) et repoussait
    Suite / Retour / Annuler sous le bord ; la liste des demandes gardait 900×700."""
    ZONE = (1092, 576)

    @classmethod
    def setUpClass(cls):
        import sys
        sys.path.insert(0, str(RACINE.parent / "tests"))
        import _garde_reseau  # noqa: F401
        from test_noethys_sl_etat_global_historique import application_wx
        application_wx(wx)
        import GestionDB
        from Data import DATA_Tables as Tables
        from _fixtures_noethys_db import BaseTest, RedirectionGestionDB
        cls.base = BaseTest()
        for nom in Tables.DB_DATA:
            try:
                cls.base.db.CreationTable(nom, dicoDB=Tables.DB_DATA)
            except Exception:
                pass
        cls.base.db.Commit()
        cls.redirection = RedirectionGestionDB(cls.base.chemin)
        cls.redirection.__enter__()

    @classmethod
    def tearDownClass(cls):
        cls.redirection.__exit__(None, None, None)
        cls.base.fermer()

    def construire(self, fabrique):
        from unittest import mock
        zone = wx.Rect(0, 0, *self.ZONE)
        with mock.patch.object(wx.Display, "GetClientArea", return_value=zone), \
                mock.patch.object(UTILS_Dialogs, "AjusteSizePerso", return_value=None):
            d = fabrique()
        d.Move((0, 0))
        d.Layout()
        return d

    def verifier(self, d, libelles):
        try:
            l, h = d.GetSize()
            self.assertLessEqual(l, self.ZONE[0])
            self.assertLessEqual(h, self.ZONE[1])
            cw, ch = d.GetClientSize()
            trouves = {c.GetLabel(): c for c in d.GetChildren() if isinstance(c, wx.Control)}
            for lib in libelles:
                self.assertIn(lib, trouves)
                r = trouves[lib].GetRect()
                self.assertGreaterEqual(r.GetTop(), 0, lib)
                self.assertLessEqual(r.GetBottom(), ch, "%s hors de la zone cliente" % lib)
                self.assertLessEqual(r.GetRight(), cw, "%s hors de la zone cliente" % lib)
        finally:
            d.Destroy()

    def test_generation_factures_suite_et_annuler_accessibles(self):
        from Dlg import DLG_Factures_generation as M
        self.verifier(self.construire(lambda: M.Dialog(None)), ("Aide", "Retour", "Suite", "Annuler"))

    def test_liste_demandes_commencer_et_fermer_accessibles(self):
        from Dlg import DLG_Portail_demandes as M
        self.verifier(self.construire(lambda: M.Dialog(None)), ("Aide", "Commencer", "Fermer"))
