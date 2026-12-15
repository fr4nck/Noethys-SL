# -*- coding: utf-8 -*-
"""Lot L4 : synthèse Connecthys alignée sur les règles communes d'adhésion.

Tests OBLIGATOIRES (plan docs/dev/PLAN_CORRECTION_ADHESIONS_2026-12-14.md),
plus deux vérifications demandées sur L5 (choix explicite des cotisations
antérieures non facturées ; persistance avec date de départ renseignée).
Base SQLite fictive ; aucune base réelle ; aucune écriture attendue.
"""
import ast
import datetime
import hashlib
import types
import unittest
from pathlib import Path
from unittest.mock import patch

from tests.test_noethys_sl_adhesions import Env, D
from Data import DATA_Tables as Tables
import GestionDB
from Utils import UTILS_Adhesions_couverture as C
from Utils import UTILS_Portail_situation as S

NOETHYS = Path(__file__).resolve().parents[1] / "noethys"


class Base(Env):
    def __init__(self, **kw):
        super().__init__(**kw)
        for nom in Tables.DB_DATA:
            if not self.base.db.IsTableExists(nom):
                self.base.db.CreationTable(nom, dicoDB=Tables.DB_DATA)
        self.base.db.Commit()
        self.base.inserer("individus", ["IDindividu", "nom", "prenom", "IDcivilite"], [(400, "LEROY", "Tom", 1)])
        self.base.inserer("rattachements", ["IDrattachement", "IDfamille", "IDindividu", "IDcategorie", "titulaire"],
                          [(20, 1, 400, 2, 0)])
        self._insc = {}

    def inscription(self, individu, activite=1, payeur=11):
        cle = (individu, activite, payeur)
        if cle not in self._insc:
            self._seq += 1
            self.base.inserer("inscriptions", ["IDinscription", "IDindividu", "IDfamille", "IDactivite",
                                               "IDcompte_payeur", "statut"],
                              [(self._seq, individu, 1, activite, payeur, "ok")])
            self._insc[cle] = self._seq
        return self._insc[cle]

    def demande(self, IDaction, lignes):
        """lignes : (individu, date, activite, etat 1=ajout/0=suppression)."""
        self.base.inserer("portail_actions", ["IDaction", "IDfamille", "categorie", "etat"],
                          [(IDaction, 1, "reservations", "attente")])
        self.base.inserer("portail_reservations", ["date", "IDinscription", "IDunite", "IDaction", "etat"],
                          [(str(d), self.inscription(i, a), 1, IDaction, etat) for i, d, a, etat in lignes])

    def evaluer(self, IDaction):
        db = GestionDB.DB()
        try:
            return S.AdhesionsDemande(db, IDaction, 1)
        finally:
            db.Close()

    def empreinte(self):
        h = hashlib.sha256()
        for t in ("cotisations", "prestations", "factures", "consommations", "historique"):
            h.update(repr(self.lire("SELECT * FROM %s ORDER BY 1" % t)).encode("utf-8"))
        return h.hexdigest()


def pmsl(e):
    e.base.db.ExecuterReq("UPDATE unites_cotisations SET defaut=0;")
    e.base.db.Commit()
    e.base.inserer("unites_cotisations", ["IDunite_cotisation", "IDtype_cotisation", "date_debut", "date_fin", "nom",
                                          "montant", "defaut"],
                   [(13, 1, "2026-09-01", "2027-08-31", "2026-2027", 7.5, 1),
                    (10, 1, "2026-01-01", "2026-12-31", "2026", 7.5, 0)])


class CouvertureDemandeTests(unittest.TestCase):

    def test_adhesion_valable_aujourd_hui_mais_expiree_aux_dates_demandees(self):
        # Cas Pêle-Mêle : adhésion « 2026 » jusqu'au 31/12, réservations en janvier.
        with Base() as e:
            pmsl(e)
            e.adhesion(100, D(2026, 1, 1), D(2026, 12, 31), unite=10)
            e.demande(1, [(100, D(2026, 12, 16), 1, 1), (100, D(2027, 1, 6), 1, 1), (100, D(2027, 1, 13), 1, 1)])
            r = e.evaluer(1)
            self.assertEqual(r["statut"], "manquante")
            texte = r["enfants"][0]["texte"]
            self.assertIn(u"adhésion valable jusqu'au 31/12/2026 pour 1 date(s) demandée(s)", texte)
            self.assertIn(u"adhésion expirée le 31/12/2026 pour 2 date(s) demandée(s) du 06/01/2027 au 13/01/2027",
                          texte)

    def test_adhesion_d_une_autre_activite_ou_familiale_reconnue(self):
        with Base() as e:
            e.base.inserer("types_cotisations", ["IDtype_cotisation", "nom", "type", "carte", "defaut"],
                           [(2, "Licence multisport", "individu", 0, 0), (3, "Familiale", "famille", 1, 0)])
            e.base.inserer("cotisations_activites", ["IDactivite", "IDtype_cotisation"], [(1, 2), (1, 3)])
            e.base.inserer("cotisations", ["IDcotisation", "IDindividu", "IDtype_cotisation", "date_debut", "date_fin"],
                           [(901, 100, 2, "2026-09-01", "2027-08-31")])
            e.base.inserer("cotisations", ["IDcotisation", "IDfamille", "IDtype_cotisation", "date_debut", "date_fin"],
                           [(902, 1, 3, "2026-09-01", "2027-08-31")])
            e.demande(2, [(100, D(2027, 1, 6), 1, 1), (400, D(2027, 1, 6), 1, 1)])
            r = e.evaluer(2)
            self.assertEqual(r["statut"], "conforme")
            self.assertEqual([x["statut"] for x in r["enfants"]], [C.COUVERTE, C.COUVERTE])

    def test_activite_sans_adhesion_exigee_et_suppressions_sans_anomalie(self):
        # Correction de libellé validée : activité sans obligation = « non requise ».
        with Base() as e:
            e.demande(3, [(100, D(2027, 1, 6), 3, 1), (100, D(2027, 1, 7), 1, 0), (400, D(2027, 1, 8), 1, 0)])
            r = e.evaluer(3)
            self.assertEqual((r["statut"], r["non_soumises"], r["suppressions"], r["enfants"]),
                             ("non_requise", 1, 2, []))

    def test_suppressions_seules_aucun_controle_et_non_dispense(self):
        # L'absence de contrôle n'est pas une dispense d'adhésion.
        with Base() as e:
            e.demande(31, [(100, D(2027, 1, 7), 1, 0), (400, D(2027, 1, 8), 1, 0)])
            r = e.evaluer(31)
            self.assertEqual((r["statut"], r["suppressions"], r["enfants"]), ("aucun_controle", 2, []))

    def test_libelles_distincts_dans_l_encadre(self):
        src = (NOETHYS / "Dlg" / "DLG_Saisie_portail_demande.py").read_text(encoding="utf-8")
        self.assertIn(u"Aucun contrôle nécessaire pour cette demande", src)
        self.assertIn(u"Adhésion non requise pour les activités demandées", src)
        self.assertNotIn(u"Aucune adhésion requise pour cette demande", src)

    def test_modification_seuls_les_ajouts_sont_controles(self):
        with Base() as e:
            e.adhesion(100, D(2026, 9, 1), D(2027, 1, 31), unite=12)
            e.demande(4, [(100, D(2027, 2, 3), 1, 0), (100, D(2027, 1, 27), 1, 1)])   # remplace le 03/02 par le 27/01
            r = e.evaluer(4)
            self.assertEqual(r["statut"], "conforme")
            self.assertEqual(r["enfants"][0]["dates"], [D(2027, 1, 27)])

    def test_plusieurs_enfants_dates_et_activites(self):
        with Base() as e:
            e.adhesion(100, D(2026, 9, 1), D(2027, 8, 31), unite=12)
            e.demande(5, [(100, D(2027, 1, 6), 1, 1), (100, D(2027, 1, 7), 2, 1),
                          (400, D(2027, 1, 6), 1, 1), (400, D(2027, 1, 20), 2, 1)])
            r = e.evaluer(5)
            self.assertEqual(r["statut"], "manquante")
            par_nom = {x["nom"]: x for x in r["enfants"]}
            self.assertEqual(par_nom["Jean"]["statut"], C.COUVERTE)
            self.assertEqual(par_nom["Tom"]["statut"], C.ABSENTE)
            self.assertEqual(par_nom["Tom"]["activites"], ["Activite A", "Activite B"])
            self.assertIn(u"aucune adhésion pour 2 date(s) demandée(s) du 06/01/2027 au 20/01/2027",
                          par_nom["Tom"]["texte"])

    def test_adhesion_a_venir_et_periode_saisonniere(self):
        with Base() as e:
            pmsl(e)
            e.adhesion(400, D(2027, 1, 10), D(2027, 8, 31), unite=13)
            e.adhesion(100, D(2026, 9, 1), D(2027, 8, 31), unite=13)
            e.demande(6, [(400, D(2027, 1, 6), 1, 1), (100, D(2027, 6, 30), 1, 1)])
            r = e.evaluer(6)
            par_nom = {x["nom"]: x for x in r["enfants"]}
            self.assertIn(u"adhésion commençant le 10/01/2027", par_nom["Tom"]["texte"])
            self.assertEqual(par_nom["Jean"]["statut"], C.COUVERTE)
            self.assertEqual(r["statut"], "a_verifier")

    def test_etat_financier_distinct(self):
        for montant, facture, regle, attendu in ((7.5, None, 0, u"non facturée"), (7.5, 9, 0, u"facturée, non réglée"),
                                                 (7.5, 9, 7.5, u"réglée"), (None, None, 0, u"saisie sans facturation")):
            with self.subTest(attendu=attendu), Base() as e:
                idp = None
                if montant is not None:
                    idp = e.prestation(100, D(2026, 9, 1), categorie="cotisation", IDfacture=facture)
                    e.base.db.ExecuterReq("UPDATE prestations SET montant=%s WHERE IDprestation=%d" % (montant, idp))
                    if regle:
                        e.base.inserer("ventilation", ["IDcompte_payeur", "IDreglement", "IDprestation", "montant"],
                                       [(11, 1, idp, regle)])
                    e.base.db.Commit()
                e.adhesion(100, D(2026, 9, 1), D(2027, 8, 31), unite=12, IDprestation=idp)
                e.demande(7, [(100, D(2027, 1, 6), 1, 1)])
                self.assertIn(attendu, e.evaluer(7)["enfants"][0]["texte"])

    def test_lecture_seule_aucune_adhesion_creee(self):
        with Base() as e:
            e.demande(8, [(100, D(2027, 1, 6), 1, 1)])
            avant = e.empreinte()
            self.assertEqual(e.evaluer(8)["statut"], "manquante")
            self.assertEqual(e.empreinte(), avant)
            self.assertEqual(e.compte("cotisations"), 0)

    def test_situation_complete_et_panne_isolee(self):
        with Base() as e:
            e.demande(9, [(100, D(2027, 1, 6), 1, 1)])
            s = S.LireSituation(1, None, D(2026, 12, 14), IDaction=9)
            self.assertEqual(s["adhesions_demande"]["statut"], "manquante")
            self.assertIn("historique_annulations", s)
            self.assertIsNone(S.LireSituation(1, None, D(2026, 12, 14))["adhesions_demande"])
            with patch.object(S, "AdhesionsDemande", side_effect=RuntimeError("panne")):
                s = S.LireSituation(1, None, D(2026, 12, 14), IDaction=9)
            self.assertEqual(s["adhesions_demande"]["statut"], "indisponible")
            self.assertIn("solde_du_jour", s)


class AffichageTests(unittest.TestCase):

    def methode(self, nom):
        path = NOETHYS / "Dlg" / "DLG_Saisie_portail_demande.py"
        racine = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        objet = next(x for x in racine.body if isinstance(x, ast.ClassDef) and x.name == "Dialog")
        noeud = next(x for x in objet.body if isinstance(x, ast.FunctionDef) and x.name == nom)
        return noeud, compile(ast.fix_missing_locations(ast.Module(body=[noeud], type_ignores=[])), str(path), "exec")

    def test_encadre_existant_trois_libelles_sans_nouvelle_commande(self):
        noeud, code = self.methode("_AfficherAdhesionsDemande")
        source = ast.unparse(noeud)
        self.assertNotIn("wx.Button", source)
        self.assertNotIn("wx.StaticText(", source)

        class Libelle:
            def __init__(self):
                self.texte, self.couleur, self.info = None, None, None

            def SetLabel(self, t):
                self.texte = t

            def SetForegroundColour(self, c):
                self.couleur = c

            def SetToolTip(self, t):
                self.info = t
        wx = types.SimpleNamespace(Colour=lambda *a: a)
        g = {"wx": wx, "_": lambda s: s}
        exec(code, g)
        ctx = types.SimpleNamespace(situation_adhesion_statut=Libelle(), situation_adhesion_dates=Libelle(),
                                    situation_adhesion_type=Libelle())
        g["_AfficherAdhesionsDemande"](ctx, {"statut": "manquante", "suppressions": 1, "enfants": [
            {"texte": u"Jean : adhésion expirée le 31/12/2026 pour 2 date(s)", "activites": ["ALSH"]},
            {"texte": u"Tom : adhésion valable jusqu'au 31/08/2027 pour 1 date(s) demandée(s) — réglée",
             "activites": ["ALSH", "Club"]}]})
        self.assertEqual(ctx.situation_adhesion_statut.texte, u"Adhésion manquante pour des dates demandées")
        self.assertEqual(ctx.situation_adhesion_statut.couleur, (180, 34, 34))
        self.assertEqual(ctx.situation_adhesion_dates.texte.count(u"\n"), 1)
        self.assertEqual(ctx.situation_adhesion_type.texte, u"Activités : ALSH, Club")
        self.assertIn(u"1 suppression(s)", ctx.situation_adhesion_dates.info)

    def test_synthese_lue_avec_la_demande_et_indicateurs_conserves(self):
        noeud, _code = self.methode("MAJ_situation")
        source = ast.unparse(noeud)
        self.assertIn("IDaction=getattr(self.track, 'IDaction', None)", source)
        for conserve in ("situation_solde_jour.SetLabel", "situation_solde_annulations.SetLabel",
                         "situation_factures_table.InsertItem", "situation_factures_total.SetLabel"):
            self.assertIn(conserve, source)


class VerificationsL5Tests(unittest.TestCase):
    """Deux points demandés : choix explicite et persistance avec date de départ."""

    def test_cotisation_anterieure_non_facturee_jamais_reprise_sans_nouveau_choix(self):
        from tests.test_noethys_sl_adhesions_l5 import executer_interface, pmsl as pmsl5, seance
        with Env() as e:
            pmsl5(e)
            e.base.inserer("parametres", ["categorie", "nom", "parametre"],
                           [(C.CATEGORIE_DEBUT_CONTROLE, "type_1_debut", "2025-09-01")])
            e.base.inserer("prestations", ["IDprestation", "IDcompte_payeur", "date", "categorie", "label", "montant",
                                           "IDindividu", "IDfamille"],
                           [(700, 11, "2026-06-15", "cotisation", "Adhesion 2025-2026", 7.5, 100, 1)])
            e.adhesion(100, D(2025, 9, 1), D(2026, 8, 31), unite=12, IDprestation=700)
            seance(e, 100, D(2026, 11, 4))
            e.adhesion(100, D(2026, 9, 1), D(2027, 8, 31), unite=13)
            ok, journal, ctx, g = executer_interface(D(2026, 11, 1), D(2026, 11, 30), D(2026, 12, 1), [])
            self.assertTrue(ok)
            self.assertEqual(journal["preselection"], [])               # décochée par défaut
            self.assertEqual(ctx.dictParametres["cotisations_incluses"], [])
            ok, journal, ctx2, g = executer_interface(D(2026, 11, 1), D(2026, 11, 30), D(2026, 12, 1), [0])
            self.assertEqual(ctx2.dictParametres["cotisations_incluses"], [700])
            # Nouveau contrôle sur le MÊME dictionnaire de paramètres, sans choix :
            # le choix précédent n'est jamais repris implicitement.
            ok, journal, ctx3, g = executer_interface(D(2026, 11, 1), D(2026, 11, 30), D(2026, 12, 1), [], ctx=ctx2)
            self.assertIs(ctx3, ctx2)
            self.assertEqual(ctx3.dictParametres["cotisations_incluses"], [])

    def test_anomalie_historique_persistante_avec_date_de_depart_jusqu_a_regularisation(self):
        with Env() as e:
            pmsl(e)
            e.base.db.ExecuterReq("UPDATE unites_cotisations SET montant=7.5 WHERE IDunite_cotisation=12;")
            e.base.db.Commit()
            e.base.inserer("unites_cotisations", ["IDunite_cotisation", "IDtype_cotisation", "date_debut", "date_fin",
                                                  "nom", "montant", "defaut"],
                           [(14, 1, "2027-09-01", "2028-08-31", "2027-2028", 7.5, 0)])
            e.base.inserer("parametres", ["categorie", "nom", "parametre"],
                           [(C.CATEGORIE_DEBUT_CONTROLE, "type_1_debut", "2025-09-01")])
            e.conso(100, D(2025, 10, 8))                 # saison 2025-2026, jamais couverte
            for d, jour in ((D(2026, 11, 4), D(2026, 12, 1)), (D(2027, 1, 6), D(2027, 2, 3)),
                            (D(2027, 9, 8), D(2027, 10, 4))):
                e.conso(100, d)
                if d.year == 2026:
                    e.adhesion(100, D(2026, 9, 1), D(2027, 8, 31), unite=13)
                if d.month == 9:
                    e.adhesion(100, D(2027, 9, 1), D(2028, 8, 31), unite=14)
                with self.subTest(jour=jour):
                    r = C.ControleLot(D(d.year, d.month, 1), d, [1], aujourd_hui=jour)
                    self.assertEqual(r["debut_controle"], D(2025, 9, 1))
                    self.assertEqual([g["premiere"] for g in r["anomalies"]], [D(2025, 10, 8)])
            e.adhesion(100, D(2025, 9, 1), D(2026, 8, 31), unite=12)    # régularisation
            r = C.ControleLot(D(2027, 9, 1), D(2027, 9, 30), [1], aujourd_hui=D(2027, 10, 4))
            self.assertEqual(r["anomalies"], [])


if __name__ == "__main__":
    unittest.main()
