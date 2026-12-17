# -*- coding: utf-8 -*-
"""RC12.1 (A3) — libellés des adhésions manquantes pour les individus sans prénom
(personnes morales, sections associatives) : jamais « Adhésion annuelle de  », une mention par individu.
Base SQLite fictive (harnais des lots L2/L4/L6)."""
import types
import unittest
from unittest.mock import patch

from tests.test_noethys_sl_adhesions import D
from tests import test_noethys_sl_adhesions_l6 as L6
from Utils import UTILS_Cotisations_manquantes as CM


class LibellesSansPrenomTests(unittest.TestCase):

    def preparer(self, e):
        e.base.inserer("individus", ["IDindividu", "nom", "prenom", "IDcivilite"],
                       [(500, "CLUB TEST - SECTION A", "", 1), (501, "CLUB TEST - SECTION B", None, 1),
                        (502, "", "", 1)])
        e.base.inserer("rattachements", ["IDrattachement", "IDfamille", "IDindividu", "IDcategorie", "titulaire"],
                       [(50, 1, 500, 2, 0), (51, 1, 501, 2, 0), (52, 1, 502, 2, 0)])
        for ind in (500, 501, 502):
            e.inscription(ind)
            e.conso(ind, D(2026, 12, 2), etat="present")

    def test_liste_interne_nomme_chaque_section(self):
        with L6.Env6() as e:
            self.preparer(e)
            texte = e.liste()[1]["cotisations"]
        self.assertNotIn(u" de  ", texte)
        self.assertNotIn(u" de (", texte)
        self.assertIn(u"de CLUB TEST - SECTION A", texte)
        self.assertIn(u"de CLUB TEST - SECTION B", texte)
        self.assertIn(u"de individu n°502", texte)

    def test_champ_de_fusion_familles_nomme_chaque_section(self):
        with L6.Env6() as e:
            self.preparer(e)
            with patch.object(CM, "UTILS_Titulaires", types.SimpleNamespace(GetTitulaires=lambda: {})):
                r = CM.GetListeCotisationsManquantes(dateReference=L6.JOUR, concernes=True, destinataire="familles")
        texte = r.get(1, {}).get("cotisations", u"")
        self.assertNotIn(u" de  ", texte)

    def test_prenom_prioritaire_quand_il_existe(self):
        self.assertEqual(CM.NomAffiche({7: (u"DUPONT", u"Zoé")}, 7), u"Zoé")
        self.assertEqual(CM.NomAffiche({7: (u"CLUB FICTIF", u"  ")}, 7), u"CLUB FICTIF")
        self.assertEqual(CM.NomAffiche({}, 9), u"individu n°9")


if __name__ == "__main__":
    unittest.main()
