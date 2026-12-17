# -*- coding: utf-8 -*-
"""Directive permanente du 17/12/2026 — « L'utilisateur est maître à bord ».

Tests de non-régression : une opération manuelle volontaire n'est ni bloquée, ni soumise à une confirmation
supplémentaire, ni à une justification, ni à une trace spécifique au seul motif qu'elle dépasse un seuil
organisationnel (capacité). Les automatismes continuent de respecter les capacités. La directive elle-même ne
peut pas disparaître silencieusement d'AGENTS.md ni de la documentation de gouvernance.

Toute modification de ces tests ou de la directive exige l'accord explicite de Franck, directeur du projet."""
import sys as _sys_garde, os as _os_garde; _sys_garde.path.insert(0, _os_garde.path.dirname(_os_garde.path.abspath(__file__)))
import _garde_reseau  # noqa: E402,F401
from _fixtures_noethys_db import BaseTest  # noqa: E402,F401  (chemin noethys/)
import ast
import re
import unittest
from pathlib import Path

RACINE = Path(__file__).resolve().parents[1]
SOURCES = [p for d in ("noethys", "noethys_qt") if (RACINE / d).is_dir() for p in sorted((RACINE / d).rglob("*.py"))]
TITRE = u"L'UTILISATEUR EST MAÎTRE À BORD"


def _textes_litteraux(chemin):
    import warnings
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")   # séquences d'échappement anciennes du code d'origine
            arbre = ast.parse(chemin.read_text(encoding="utf-8"))
    except (SyntaxError, UnicodeDecodeError):
        return []
    return [n.value for n in ast.walk(arbre) if isinstance(n, ast.Constant) and isinstance(n.value, str)]


class DirectiveDocumenteeTests(unittest.TestCase):
    def test_directive_dans_agents_md(self):
        texte = (RACINE / "AGENTS.md").read_text(encoding="utf-8")
        self.assertIn(TITRE, texte)
        self.assertIn(u"Les opérations manuelles volontaires ne doivent pas être bloquées", texte)
        self.assertIn(u"autorisation explicite de Franck", texte)

    def test_directive_dans_la_gouvernance(self):
        doc = RACINE / "docs" / "governance" / "DIRECTIVE_UTILISATEUR_MAITRE_A_BORD.md"
        self.assertTrue(doc.is_file())
        texte = doc.read_text(encoding="utf-8")
        for point in range(1, 11):
            self.assertRegex(texte, r"(?m)^%d[.] " % point)


class AucunVerrouHorsCapaciteTests(unittest.TestCase):
    """Le forçage manuel hors capacité ne déclenche ni confirmation ni trace spécifique (A4 retiré)."""

    MOTIFS = (u"hors capacité", u"dépassement de capacité", u"capacité dépassée")

    def test_aucun_message_de_confirmation_ou_de_trace_hors_capacite(self):
        fautifs = []
        for chemin in SOURCES:
            for texte in _textes_litteraux(chemin):
                bas = texte.lower()
                if any(m in bas for m in self.MOTIFS) and ("confirm" in bas or "tracée" in bas or "?" in texte):
                    fautifs.append("%s : %s" % (chemin.relative_to(RACINE), texte[:80]))
        self.assertEqual(fautifs, [])

    def test_grille_sans_confirmation_ni_trace_specifique(self):
        cases = (RACINE / "noethys" / "Ctrl" / "CTRL_Grille_cases.py").read_text(encoding="utf-8")
        grille = (RACINE / "noethys" / "Ctrl" / "CTRL_Grille.py").read_text(encoding="utf-8")
        for code in (cases, grille):
            self.assertNotIn("ConfirmerHorsCapacite", code)
            self.assertNotIn("decisions_hors_capacite", code)

    def test_modification_d_etat_manuelle_sans_boite_liee_a_la_capacite(self):
        source = (RACINE / "noethys" / "Ctrl" / "CTRL_Grille_cases.py").read_text(encoding="utf-8")
        arbre = ast.parse(source)
        for fonction in [n for n in ast.walk(arbre) if isinstance(n, ast.FunctionDef) and n.name == "ModifieEtat"]:
            segment = ast.get_source_segment(source, fonction)
            self.assertNotIn("HasPlaceDisponible", segment, "contrôle de capacité dans une modification manuelle")


class AutomatismesRespectentLesCapacitesTests(unittest.TestCase):
    """Point 5 : le traitement automatique continue de placer en attente selon les capacités ; seul le
    traitement manuel explicite force la capacité."""

    def test_forcage_reserve_au_traitement_manuel_explicite(self):
        source = (RACINE / "noethys" / "Dlg" / "DLG_Portail_reservations.py").read_text(encoding="utf-8")
        self.assertIn("forcer_capacite=True", source)
        self.assertTrue((RACINE / "tests" / "test_connecthys_priorites_435.py").is_file())
        priorites = (RACINE / "tests" / "test_connecthys_priorites_435.py").read_text(encoding="utf-8")
        self.assertRegex(priorites, r"def test_attente_")


class DecisionReservationsTests(unittest.TestCase):
    """Décision fonctionnelle permanente du 17/12/2026 (réservations) : l'utilisateur reprend manuellement une
    réservation en attente et la confirme, même capacité atteinte ou dépassée, sans aucune boîte ajoutée par
    Noethys-SL, avec la seule trace historique normale de Noethys."""

    def setUp(self):
        try:
            import wx  # noqa: F401
            from Ctrl import CTRL_Grille_cases
        except Exception as err:  # pragma: no cover
            self.skipTest("wxPython requis : %s" % err)
        self.module = CTRL_Grille_cases

    def _grille(self):
        from types import SimpleNamespace
        return SimpleNamespace(gestion=SimpleNamespace(Verification=lambda *a: True), dictPrestations={},
                               listeHistorique=[], Autogeneration=lambda **k: None)

    def _boites_interdites(self):
        from unittest import mock
        interdit = mock.Mock(side_effect=AssertionError("boîte affichée lors d'une modification manuelle"))
        wx = self.module.wx
        return [mock.patch.object(wx, "MessageDialog", interdit), mock.patch.object(wx, "MessageBox", interdit)]

    def test_attente_vers_reservation_case_standard_complete(self):
        from types import SimpleNamespace
        from unittest import mock
        import datetime
        grille = self._grille()
        case = SimpleNamespace(etat="attente", grid=grille, date=datetime.date(2027, 1, 13), IDprestation=None,
                               forfait=None, IDindividu=51, IDunite=1, ligne=0, IDactivite=1,
                               HasPlaceDisponible=mock.Mock(return_value=False),
                               MemoriseValeurs=mock.Mock(), MAJ_facturation=mock.Mock(), Refresh=mock.Mock(),
                               MAJremplissage=mock.Mock())
        patches = self._boites_interdites()
        with patches[0], patches[1]:
            retour = self.module.CaseStandard.ModifieEtat(case, etat="reservation")
        self.assertNotEqual(retour, False)
        self.assertEqual(case.etat, "reservation")
        self.assertEqual([h[3] for h in grille.listeHistorique], [u"Modification de l'état d'une consommation"])
        case.MAJ_facturation.assert_called_once_with(action="modification_etat")

    def test_attente_vers_reservation_case_multihoraires_complete(self):
        from types import SimpleNamespace
        from unittest import mock
        import datetime
        grille = self._grille()
        barre = SimpleNamespace(MemoriseValeurs=mock.Mock(), Refresh=mock.Mock())
        conso = SimpleNamespace(etat="attente", IDprestation=None, forfait=None, barre=barre)
        barre.conso = conso
        case = SimpleNamespace(grid=grille, date=datetime.date(2027, 1, 13), IDindividu=51, IDunite=1,
                               HasPlaceDisponible=mock.Mock(return_value=False),
                               MAJ_facturation=mock.Mock(), MAJremplissage=mock.Mock())
        patches = self._boites_interdites()
        with patches[0], patches[1]:
            retour = self.module.CaseMultihoraires.ModifieEtat(case, conso, "reservation")
        self.assertNotEqual(retour, False)
        self.assertEqual(conso.etat, "reservation")
        self.assertEqual([h[3] for h in grille.listeHistorique],
                         [u"Modification de l'état d'une consommation multihoraires"])

    def test_parametre_historique_blocage_si_complet_inchange(self):
        # Point 6 : paramètres historiques de Noethys et valeurs par défaut non modifiés sans autorisation.
        grille = (RACINE / "noethys" / "Ctrl" / "CTRL_Grille.py").read_text(encoding="utf-8")
        self.assertIn('"blocage_si_complet" : True,', grille)


if __name__ == "__main__":
    unittest.main()
