# -*- coding: utf-8 -*-
"""Compatibilité descendante de l'historique avec la RC11.5.

La RC11.5 lit UTILS_Historique.CATEGORIES[IDcategorie] sans valeur par
défaut dans « Chronologie » et « Informations sur le fichier ». Pendant un
déploiement progressif (base MySQL partagée entre postes) ou après un retour
à la RC11.5, toute catégorie inconnue d'elle ferait échouer ces écrans.
"""
import re
import unittest
from pathlib import Path

import _garde_reseau  # noqa: F401

RACINE = Path(__file__).resolve().parents[1]
NOETHYS = RACINE / "noethys"

# Catégories connues de la RC11.5 (4eaaf4c8) : 1 à 41.
CATEGORIES_RC115 = set(range(1, 42))


class HistoriqueCompatRC115Tests(unittest.TestCase):

    def test_aucune_categorie_inconnue_de_la_rc115(self):
        from Utils import UTILS_Historique
        self.assertEqual(set(UTILS_Historique.CATEGORIES), CATEGORIES_RC115)
        self.assertIn(UTILS_Historique.CATEGORIE_ADHESION_A_REGULARISER, CATEGORIES_RC115)
        self.assertIn(UTILS_Historique.CATEGORIE_COTISATION_ANTERIEURE_INTEGREE, CATEGORIES_RC115)

    def test_aucune_ecriture_de_categorie_litterale_hors_rc115(self):
        motif = re.compile(r"""["']IDcategorie["']\s*:\s*(\d+)""")
        hors = []
        for chemin in NOETHYS.rglob("*.py"):
            texte = chemin.read_text(encoding="utf-8", errors="replace")
            if "historique" not in texte.lower() and "InsertActions" not in texte:
                continue
            for valeur in motif.findall(texte):
                if int(valeur) not in CATEGORIES_RC115:
                    hors.append((chemin.name, valeur))
        self.assertEqual(hors, [])

    def test_lecture_tolerante_des_categories_inconnues(self):
        from Utils import UTILS_Historique
        self.assertEqual(UTILS_Historique.NomCategorie(22), UTILS_Historique.CATEGORIES[22])
        self.assertIn(u"43", UTILS_Historique.NomCategorie(43))
        for nom in ("Dlg/DLG_Chronologie.py", "Dlg/DLG_Infos_fichier.py"):
            texte = (NOETHYS / nom).read_text(encoding="utf-8")
            self.assertNotIn("CATEGORIES[", texte, nom)
            self.assertNotIn("dictCategories[", texte, nom)


if __name__ == "__main__":
    unittest.main()
