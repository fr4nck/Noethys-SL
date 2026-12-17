# -*- coding: utf-8 -*-
"""CONNECTHYS-MAIL-MULTI-01 : notifications de réservation envoyées à toutes
les adresses retenues de la famille, sans boîte de choix, sans doublon.

Base SQLite fictive, adresses fictives (domaines réservés), transporteur
factice : aucun email n'est envoyé. La garde _garde_envois bloque en outre
techniquement tout envoi SMTP ou Mailjet réel (testé ici).
"""
import ast
import re
import sys
import time
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

RACINE = Path(__file__).resolve().parents[1]
for chemin in (RACINE / "noethys", RACINE / "tests"):
    if str(chemin) not in sys.path:
        sys.path.insert(0, str(chemin))

import _garde_reseau  # noqa: E402,F401
import _garde_envois  # noqa: E402
import GestionDB  # noqa: E402
from _fixtures_noethys_db import BaseTest, RedirectionGestionDB  # noqa: E402
from Data import DATA_Tables as Tables  # noqa: E402
from Utils import UTILS_Emails_acceptes as Suivis  # noqa: E402

try:
    import wx  # noqa: E402
    from Utils import UTILS_Envoi_email  # noqa: E402
    import Dlg  # noqa: E402
except Exception:  # pragma: no cover - wx indisponible
    UTILS_Envoi_email = None

A, B, C = "a@example.test", "b@example.test", "c@example.test"
CLE = "portail_action_7_reponse"
SANS_WX = "UTILS_Envoi_email non importable"


# --------------------------------------------------------------------------
# Règle des destinataires
# --------------------------------------------------------------------------

class _CompteurRequetes(object):
    """ Connexion de test comptant les requêtes exécutées. """

    def __init__(self, db):
        self._db = db
        self.requetes = []
        compteur = self

        class _Curseur(object):
            def execute(self_, req, *args):
                compteur.requetes.append(req)
                return db.cursor.execute(req, *args)

            def fetchall(self_):
                return db.cursor.fetchall()
        self.cursor = _Curseur()
        self.isNetwork = False
        self.echec = 0

    def Close(self):
        pass


@unittest.skipIf(UTILS_Envoi_email is None, SANS_WX)
class RegleDestinatairesTests(unittest.TestCase):
    def setUp(self):
        self.base = BaseTest()
        self.addCleanup(self.base.fermer)
        self.ind = 100

    def famille(self, IDfamille, membres, etat=None, email_factures=None, email_recus=None, email_depots=None):
        """ membres : liste de dict(mail, travail_mail, titulaire, categorie, deces, etat). """
        self.base.inserer("familles", ["IDfamille", "etat", "email_factures", "email_recus", "email_depots"],
                          [(IDfamille, etat, email_factures, email_recus, email_depots)])
        ids = []
        for m in membres:
            self.ind += 1
            self.base.inserer("individus", ["IDindividu", "prenom", "mail", "travail_mail", "deces", "etat"],
                              [(self.ind, m.get("prenom", "P%d" % self.ind), m.get("mail"), m.get("travail_mail"),
                                m.get("deces", 0), m.get("etat"))])
            self.base.inserer("rattachements", ["IDindividu", "IDfamille", "IDcategorie", "titulaire"],
                              [(self.ind, IDfamille, m.get("categorie", 1), m.get("titulaire", 1))])
            ids.append(self.ind)
        return ids

    def adresses(self, IDfamille):
        res = UTILS_Envoi_email.AdressesNotificationFamille(IDfamille, DB=self.base.db)
        return [e["adresse"] for e in res["adresses"]], dict((e["adresse"], e["motif"]) for e in res["exclues"])

    def test_aucune_adresse(self):
        self.famille(1, [{"mail": None}, {"mail": u""}])
        self.assertEqual(self.adresses(1), ([], {}))

    def test_une_adresse(self):
        self.famille(1, [{"mail": A}])
        self.assertEqual(self.adresses(1), ([A], {}))

    def test_deux_titulaires_deux_adresses_sans_choix(self):
        self.famille(1, [{"mail": A}, {"mail": B}])
        self.assertEqual(self.adresses(1), ([A, B], {}))

    def test_aucune_limite_du_nombre_d_adresses(self):
        mails = ["p%d@example.test" % i for i in range(6)]
        self.famille(1, [{"mail": m} for m in mails])
        self.assertEqual(self.adresses(1)[0], mails)  # la synchro Connecthys en garde 3, pas ici

    def test_plusieurs_adresses_dans_un_meme_champ(self):
        self.famille(1, [{"mail": u"%s; %s,%s" % (A, B, C)}])
        self.assertEqual(self.adresses(1)[0], [A, B, C])

    def test_adresses_identiques_dedoublonnees_sans_casse_ni_espaces(self):
        self.famille(1, [{"mail": A}, {"mail": u"  A@Example.TEST "}])
        adresses, exclues = self.adresses(1)
        self.assertEqual(adresses, [A])
        self.assertEqual(exclues, {u"A@Example.TEST": "doublon"})

    def test_adresses_invalides_ecartees(self):
        for i, invalide in enumerate([u"sans-arobase.example.test", u"a@b", u"a@@b.fr", u"a b@c.fr",
                                      u"a@domaine..fr", u"a@-tiret.fr", u"<a@b.fr>", u"jean dupont@example.test"]):
            self.famille(10 + i, [{"mail": invalide}])
            adresses, exclues = self.adresses(10 + i)
            self.assertEqual(adresses, [], invalide)
            self.assertTrue(set(exclues.values()) <= {"invalide"}, (invalide, exclues))

    def test_domaines_longs_acceptes(self):
        self.famille(1, [{"mail": u"x@exemple.info"}, {"mail": u"y@sous.domaine.email"}])
        self.assertEqual(self.adresses(1)[0], [u"x@exemple.info", u"y@sous.domaine.email"])

    def test_adresse_pro_jamais_automatique(self):
        self.famille(1, [{"mail": A, "travail_mail": B}])
        self.assertEqual(self.adresses(1), ([A], {B: "pro"}))

    def test_adresse_pro_choisie_pour_les_factures_non_autorisee_pour_les_reservations(self):
        # Une adresse retenue pour les factures, reçus ou avis de dépôt ne vaut
        # pas autorisation pour les notifications de réservation (15/12/2026).
        ID = self.ind + 1
        self.famille(1, [{"mail": A, "travail_mail": B}, {"mail": C, "titulaire": 0}],
                     email_factures=u"%d;travail;" % ID, email_recus=u"%d;travail;##%d;perso;" % (ID, ID + 1),
                     email_depots=u";;libre@example.test")
        self.assertEqual(self.adresses(1), ([A], {B: "pro", C: "non_titulaire"}))

    def test_responsable_non_titulaire_jamais_automatique(self):
        self.famille(1, [{"mail": A}, {"mail": B, "titulaire": 0}])
        self.assertEqual(self.adresses(1), ([A], {B: "non_titulaire"}))

    def test_enfants_et_contacts_jamais_destinataires(self):
        self.famille(1, [{"mail": A}, {"mail": B, "categorie": 2, "titulaire": 0}, {"mail": C, "categorie": 3, "titulaire": 0}])
        self.assertEqual(self.adresses(1), ([A], {}))

    def test_restrictions_existantes_respectees(self):
        self.famille(1, [{"mail": A}, {"mail": B, "deces": 1}, {"mail": C, "etat": "archive"}])
        self.assertEqual(self.adresses(1), ([A], {B: "deces", C: "individu_archive"}))
        self.famille(2, [{"mail": "x@example.test"}], etat="archive")
        self.assertEqual(self.adresses(2), ([], {"x@example.test": "famille_archivee"}))

    def test_famille_inconnue_ou_absente(self):
        self.assertEqual(UTILS_Envoi_email.AdressesNotificationFamille(None), {"adresses": [], "exclues": []})
        self.assertEqual(self.adresses(999), ([], {}))

    def test_exclusions_lisibles_pour_le_journal(self):
        self.famille(1, [{"mail": A, "travail_mail": B, "prenom": u"Zoé"}])
        textes = UTILS_Envoi_email.TexteExclusionsNotification(
            UTILS_Envoi_email.AdressesNotificationFamille(1, DB=self.base.db)["exclues"])
        self.assertEqual(textes, [u"%s (Zoé) : adresse professionnelle, jamais utilisée automatiquement" % B])

    def test_performance_traitement_collectif_requetes_constantes(self):
        for IDfamille in range(1, 301):
            self.famille(IDfamille, [{"mail": "p%d@example.test" % IDfamille},
                                     {"mail": "q%d@example.test" % IDfamille, "travail_mail": "t%d@example.test" % IDfamille}])
        compteur = _CompteurRequetes(self.base.db)
        debut = time.perf_counter()
        res = UTILS_Envoi_email.AdressesNotificationFamilles(range(1, 301), DB=compteur)
        duree = time.perf_counter() - debut
        self.assertEqual(len(compteur.requetes), 2)  # 300 familles : 2 SELECT, aucune requête par famille
        self.assertEqual(sum(len(r["adresses"]) for r in res.values()), 600)  # les 300 adresses pro écartées
        self.assertLess(duree, 2.0)
        compteur = _CompteurRequetes(self.base.db)
        UTILS_Envoi_email.AdressesNotificationFamilles(range(1, 1201), DB=compteur)
        self.assertEqual(len(compteur.requetes), 6)  # tranches de 500 : 3 x 2

    def test_erreur_de_lecture_levee_jamais_aucune_adresse(self):
        db = SimpleNamespace(echec=1, erreur="panne", isNetwork=False)
        with self.assertRaises(RuntimeError):
            UTILS_Envoi_email.AdressesNotificationFamilles([1], DB=db)


# --------------------------------------------------------------------------
# Envoi, échecs partiels, reprises
# --------------------------------------------------------------------------

class _Message(object):
    def __init__(self, adresse):
        self.destinataires = [adresse]


class _Transporteur(object):
    """ Double de DLG_Mailer.Dialog : un message par destinataire.
    `scenario[adresse]` : "ok", "echec" (non transmis), "incertain", "arret"
    (arrêt brutal du logiciel avant le compte rendu : BaseException). """
    scenario = {}
    instances = []

    def __init__(self, parent, categorie="", afficher_confirmation_envoi=True):
        self.donnees = []
        self.listeSucces = []
        self.listeIncertains = []
        _Transporteur.instances.append(self)

    def SetDonnees(self, donnees, modificationAutorisee=True):
        self.donnees = list(donnees)

    @property
    def adresses(self):
        return [d["adresse"] for d in self.donnees]

    def SetPiecesJointes(self, pieces):
        pass

    def ChargerModeleDefaut(self):
        pass

    def ChargerModele(self, IDmodele):
        pass

    def ShowModal(self):
        self.OnBoutonEnvoyer(None)

    def OnBoutonEnvoyer(self, event):
        for adresse in self.adresses:
            issue = _Transporteur.scenario.get(adresse, "ok")
            if issue == "arret":
                raise KeyboardInterrupt("arrêt brutal du logiciel")
            message = _Message(adresse)
            if issue == "ok":
                self.listeSucces.append(message)
                rappel = getattr(self, "rappel_acceptation", None)
                if rappel is not None:
                    rappel(message)
            elif issue == "incertain":
                self.listeIncertains.append(message)
        self.envoi_complet = len(self.listeSucces) == len(self.adresses)

    def Destroy(self):
        pass


class _Journal(object):
    def __init__(self):
        self.lignes = []

    def EcritLog(self, texte):
        self.lignes.append(texte)


@unittest.skipIf(UTILS_Envoi_email is None, SANS_WX)
class EnvoiMultiDestinatairesTests(unittest.TestCase):
    ADRESSES = [A, B, C]

    def setUp(self):
        self.base = BaseTest()
        self.addCleanup(self.base.fermer)
        self.base.db.CreationTable("portail_actions", dicoDB=Tables.DB_DATA)
        self._installer()

    def _installer(self):
        """ Redirection vers la base de test et transporteur factice (aussi
        utilisé par la variante MySQL/MariaDB). """
        self.redirection = RedirectionGestionDB(self.base.chemin)
        self.redirection.__enter__()
        self.addCleanup(lambda: self.redirection.__exit__(None, None, None))
        _Transporteur.instances = []
        _Transporteur.scenario = {}
        self.journal = _Journal()
        faux = mock.Mock(Dialog=_Transporteur)
        for p in (mock.patch.dict(sys.modules, {"Dlg.DLG_Mailer": faux}),
                  mock.patch.object(Dlg, "DLG_Mailer", faux, create=True),
                  mock.patch.object(UTILS_Envoi_email, "GetAdresseFamille",
                                    side_effect=AssertionError("boîte de choix interdite"))):
            p.start()
            self.addCleanup(p.stop)

    def envoyer(self, scenario=None, adresses=None, empreinte="v1"):
        _Transporteur.scenario = dict(scenario or {})
        return UTILS_Envoi_email.EnvoiEmailFamille(
            parent=None, IDfamille=3, nomDoc=False, categorie="portail_demande_reservation",
            listeAdresses=list(adresses or self.ADRESSES), visible=False, log=self.journal,
            CreationPDF=lambda nomDoc="", afficherDoc=True: {"{X}": "y"}, cle_suivi=CLE, empreinte=empreinte)

    def envoyes(self):
        return [a for t in _Transporteur.instances for a in t.adresses]

    def test_envoi_individuel_a_chaque_destinataire(self):
        self.assertTrue(self.envoyer())
        self.assertEqual(self.envoyes(), [A, B, C])
        # Un élément de fusion par destinataire : DLG_Mailer en fait un
        # message distinct, sans les adresses des autres responsables.
        self.assertTrue(all(len(t.donnees) == 3 for t in _Transporteur.instances))
        source = (RACINE / "noethys" / "Dlg" / "DLG_Mailer.py").read_text(encoding="utf-8")
        self.assertIn("destinataires=[adresse,],", source)
        self.assertTrue(Suivis.LireSuivi(CLE).complet)

    def test_echec_partiel_identifie_puis_nouvelle_tentative_vers_les_seuls_echecs(self):
        self.assertFalse(self.envoyer({B: "echec"}))
        suivi = Suivis.LireSuivi(CLE)
        self.assertEqual((suivi.acceptees, suivi.echecs, suivi.en_cours), ({A, C}, {B}, set()))
        etat = Suivis.EtatNotification(suivi)
        self.assertEqual((etat["statut"], etat["echecs"]), (Suivis.NOTIF_PARTIELLE, [B]))
        self.assertIn(u"en échec : %s" % B, Suivis.TexteNotification(etat))
        self.assertTrue(self.envoyer())
        self.assertEqual(_Transporteur.instances[-1].adresses, [B])
        self.assertEqual(self.envoyes().count(A), 1)
        self.assertEqual(Suivis.EtatNotification(Suivis.LireSuivi(CLE))["statut"], Suivis.NOTIF_COMPLETE)

    def test_incertaine_jamais_renvoyee_sans_bloquer_les_autres(self):
        self.assertFalse(self.envoyer({B: "incertain", C: "echec"}))
        self.assertFalse(self.envoyer())  # C renvoyée, B jamais
        self.assertEqual(_Transporteur.instances[-1].adresses, [C])
        self.assertEqual(self.envoyes().count(B), 1)
        etat = Suivis.EtatNotification(Suivis.LireSuivi(CLE))
        self.assertEqual((etat["statut"], etat["a_verifier"]), (Suivis.NOTIF_A_VERIFIER, [B]))
        self.assertTrue(any(u"Aucune relance automatique" in l for l in self.journal.lignes))

    def test_arret_brutal_du_logiciel_pendant_l_envoi_aucun_double_envoi(self):
        # A est acceptée (enregistrée immédiatement), le logiciel s'arrête
        # avant le compte rendu de B : aucune écriture finale.
        with self.assertRaises(KeyboardInterrupt):
            self.envoyer({B: "arret"})
        brut = Suivis.LireSuivi(CLE)
        self.assertEqual((brut.acceptees, brut.en_cours), ({A}, {B, C}))
        # « Redémarrage » : nouvelles connexions au même fichier.
        self.redirection.__exit__(None, None, None)
        self.redirection = RedirectionGestionDB(self.base.chemin)
        self.redirection.__enter__()
        self.assertFalse(self.envoyer())
        self.assertEqual(len(_Transporteur.instances), 1)  # aucun message renvoyé à A, B ni C
        suivi = Suivis.LireSuivi(CLE)
        self.assertEqual((suivi.acceptees, suivi.incertaines, suivi.en_cours), ({A}, {B, C}, set()))
        self.assertTrue(any(u"interrompu sans compte rendu" in l for l in self.journal.lignes))

    def test_acceptation_enregistree_avant_le_message_suivant(self):
        vus = []
        original = _Transporteur.OnBoutonEnvoyer

        def observe(transporteur, event):
            rappel = transporteur.rappel_acceptation

            def espion(message):
                rappel(message)
                vus.append((message.destinataires[0], set(Suivis.LireSuivi(CLE).acceptees)))
            transporteur.rappel_acceptation = espion
            original(transporteur, event)
        with mock.patch.object(_Transporteur, "OnBoutonEnvoyer", observe):
            self.assertTrue(self.envoyer())
        self.assertEqual(vus, [(A, {A}), (B, {A, B}), (C, {A, B, C})])

    def test_adresse_corrigee_dans_le_dossier_recoit_la_nouvelle_tentative(self):
        self.assertFalse(self.envoyer({B: "echec"}))
        self.assertTrue(self.envoyer(adresses=[A, "b2@example.test", C]))
        self.assertEqual(_Transporteur.instances[-1].adresses, ["b2@example.test"])

    def test_document_modifie_nouvel_envoi_a_tous(self):
        self.assertTrue(self.envoyer())
        self.assertTrue(self.envoyer(empreinte="v2"))
        self.assertEqual(self.envoyes(), [A, B, C, A, B, C])

    def test_doublons_de_la_liste_jamais_envoyes_deux_fois(self):
        self.assertTrue(self.envoyer(adresses=[A, " A@EXAMPLE.TEST", B]))
        self.assertEqual(self.envoyes(), [A, B])

    def test_echec_total_identifie_sans_rien_bloquer(self):
        self.assertFalse(self.envoyer({A: "echec", B: "echec", C: "echec"}))
        etat = Suivis.EtatNotification(Suivis.LireSuivi(CLE))
        self.assertEqual((etat["statut"], etat["echecs"]), (Suivis.NOTIF_ECHEC, [A, B, C]))
        self.assertTrue(self.envoyer())
        self.assertEqual(self.envoyes(), [A, B, C, A, B, C])

    def test_a_verifier_maintenu_meme_si_le_document_change(self):
        self.assertFalse(self.envoyer({B: "incertain"}, empreinte="v1"))
        self.assertFalse(self.envoyer(empreinte="v2"))  # réponse modifiée : A et C reçoivent v2
        self.assertEqual(_Transporteur.instances[-1].adresses, [A, C])
        self.assertEqual(self.envoyes().count(B), 1)
        etat = Suivis.EtatNotification(Suivis.LireSuivi(CLE))
        self.assertEqual((etat["statut"], etat["a_verifier"]), (Suivis.NOTIF_A_VERIFIER, [B]))

    def test_a_verifier_conserve_apres_validation_de_la_demande(self):
        with self.assertRaises(KeyboardInterrupt):
            self.envoyer({B: "arret"})
        DB = GestionDB.DB()
        try:
            Suivis.EffacerConfirmationsCompletes(DB, 7)  # enregistrement « Traité » de la demande
            DB.connexion.commit()
        finally:
            DB.Close()
        etat = Suivis.EtatNotification(Suivis.LireSuivi(CLE))
        self.assertEqual((etat["statut"], etat["a_verifier"]), (Suivis.NOTIF_A_VERIFIER, [B, C]))
        self.assertFalse(self.envoyer())
        self.assertEqual(len(_Transporteur.instances), 1)

    def test_envoi_en_cours_sur_un_autre_poste_jamais_double(self):
        # Un autre poste a écrit ses adresses « en cours » et transmet encore.
        Suivis.Enregistrer(CLE, Suivis.Suivi([], [], "v1", False, en_cours=[A, B, C], visees=[A, B, C]))
        self.assertFalse(self.envoyer())
        self.assertEqual(_Transporteur.instances, [])
        self.assertEqual(Suivis.EtatNotification(Suivis.LireSuivi(CLE))["statut"], Suivis.NOTIF_A_VERIFIER)

    def test_suivi_v2_existant_reste_lisible(self):
        Suivis.Enregistrer(CLE, Suivis.Suivi([A], [], "v1", False))  # suivi écrit par la RC11.5
        self.base.db.ExecuterReq("SELECT parametre FROM parametres;")
        self.assertIn('"version": 2', self.base.db.ResultatReq()[0][0])
        self.assertTrue(self.envoyer())
        self.assertEqual(self.envoyes(), [B, C])


# --------------------------------------------------------------------------
# Statut des notifications, distinct de la demande
# --------------------------------------------------------------------------

class StatutNotificationTests(unittest.TestCase):
    def test_libelles_ne_confondent_jamais_acceptation_et_remise(self):
        import datetime
        etat = Suivis.EtatNotification(Suivis.Suivi([A, B], [], None, True))
        # RC12.1 (décision du 17/12/2026) : un envoi entièrement accepté n'est plus signalé.
        self.assertEqual(etat["statut"], Suivis.NOTIF_COMPLETE)
        self.assertEqual(Suivis.TexteNotification(etat, datetime.date(2026, 12, 15)), u"")
        for statut_suivi in (Suivis.Suivi([A], [B], None, False), Suivis.Suivi([A], [], None, False, echecs=[B]),
                             Suivis.Suivi([], [], None, False, en_cours=[A])):
            texte = Suivis.TexteNotification(Suivis.EtatNotification(statut_suivi))
            self.assertNotRegex(texte.lower(), r"livr|remise effectu|reçu par")

    def test_colonne_de_la_liste_ne_signale_que_les_envois_non_aboutis(self):
        # RC12.1 (décision du 17/12/2026)
        L = Suivis.LibelleColonneNotification
        self.assertEqual(L(None), u"")
        self.assertEqual(L(Suivis.Suivi([A, B], [], None, True)), u"")
        self.assertEqual(L(None, email_date=object()), u"")
        self.assertEqual(L(Suivis.Suivi([A], [], None, False, echecs=[B])), u"Notification partielle")
        self.assertEqual(L(Suivis.Suivi([], [], None, False, echecs=[B])), u"Notification en échec")
        self.assertEqual(L(Suivis.Suivi([A], [B], None, False)), u"Notification à vérifier")
        self.assertEqual(L(Suivis.SuiviIllisible("x")), u"Suivi illisible")
        source = (RACINE / "noethys" / "Ol" / "OL_Portail_demandes.py").read_text(encoding="utf-8")
        self.assertIn("LibelleColonneNotification(", source)

    def test_statuts(self):
        E = Suivis.EtatNotification
        self.assertEqual(E(None)["statut"], Suivis.NOTIF_AUCUNE)
        self.assertEqual(Suivis.TexteNotification(E(None)), u"")
        self.assertEqual(E(None, email_date=object())["statut"], Suivis.NOTIF_COMPLETE)
        self.assertEqual(E(Suivis.Suivi([A], [], None, False, echecs=[B]))["statut"], Suivis.NOTIF_PARTIELLE)
        self.assertEqual(E(Suivis.Suivi([], [], None, False, echecs=[B]))["statut"], Suivis.NOTIF_ECHEC)
        self.assertEqual(E(Suivis.Suivi([A], [B], None, False))["statut"], Suivis.NOTIF_A_VERIFIER)
        self.assertEqual(E(Suivis.Suivi([], [], None, False, en_cours=[B]))["statut"], Suivis.NOTIF_A_VERIFIER)
        self.assertEqual(E(Suivis.SuiviIllisible("x"))["statut"], Suivis.NOTIF_ILLISIBLE)

    def test_format_relu_et_corruption_refusee(self):
        s = Suivis.Suivi([A], [], "e", False, echecs=[B], en_cours=[C], visees=[A, B, C])
        relu = Suivis._Decoder(s.VersJSON())
        self.assertEqual((relu.acceptees, relu.echecs, relu.en_cours, relu.visees), ({A}, {B}, {C}, [A, B, C]))
        with self.assertRaises(Suivis.SuiviIllisible):
            Suivis._Decoder('{"version": 2, "acceptees": [], "incertaines": [], "echecs": "x"}')
        self.assertIn('"version": 2', Suivis.Suivi([A], [], None, True).VersJSON())

    def test_retour_arriere_rc115_lit_le_suivi_sans_double_envoi(self):
        """ Décodeur de la RC11.5 (version == 2, acceptées/incertaines) : une
        adresse « en cours » y apparaît incertaine, un échec y reste renvoyable. """
        import json
        brut = json.loads(Suivis.Suivi([A], [], "e", False, echecs=[B], en_cours=[C], visees=[A, B, C]).VersJSON())
        self.assertEqual(brut["version"], 2)
        self.assertEqual((brut["acceptees"], brut["incertaines"]), ([A], [C]))
        self.assertNotIn(B, brut["acceptees"] + brut["incertaines"])


@unittest.skipIf(UTILS_Envoi_email is None, SANS_WX)
class LectureGroupeeTests(unittest.TestCase):
    def setUp(self):
        self.base = BaseTest()
        self.addCleanup(self.base.fermer)
        self.redirection = RedirectionGestionDB(self.base.chemin)
        self.redirection.__enter__()
        self.addCleanup(lambda: self.redirection.__exit__(None, None, None))

    def test_une_seule_requete_pour_toute_la_liste_des_demandes(self):
        for ID in range(1, 201):
            Suivis.Enregistrer("portail_action_%d_reponse" % ID, Suivis.Suivi([A], [], None, ID % 2 == 0, echecs=[B]))
        Suivis.Enregistrer("portail_action_5_recu", Suivis.Suivi([C]))
        self.base.inserer("parametres", ["categorie", "nom", "parametre"], [(Suivis.CATEGORIE, "portail_action_300_reponse", "{x")])
        requetes = []
        classe = GestionDB.DB

        def instrumentee(*args, **kwargs):
            db = classe(*args, **kwargs)
            curseur = db.cursor

            class _C(object):
                def execute(self_, req, *a):
                    requetes.append(req)
                    return curseur.execute(req, *a)

                def __getattr__(self_, nom):
                    return getattr(curseur, nom)
            db.cursor = _C()
            return db
        with mock.patch.object(GestionDB, "DB", side_effect=instrumentee):
            suivis = Suivis.LireSuivisDemandes(list(range(1, 201)) + [300, 999])
        self.assertEqual(len(requetes), 1)
        self.assertEqual(len([s for s in suivis.values() if isinstance(s, Suivis.Suivi)]), 200)
        self.assertIsInstance(suivis[300], Suivis.SuiviIllisible)
        self.assertNotIn(999, suivis)
        self.assertEqual(suivis[5].acceptees, {A})  # la clé « reçu » n'est pas confondue


# --------------------------------------------------------------------------
# Écran de traitement des demandes
# --------------------------------------------------------------------------

@unittest.skipIf(UTILS_Envoi_email is None, SANS_WX)
class EcranDemandeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = wx.App.Get() or wx.App(False)
        from Dlg import DLG_Saisie_portail_demande
        cls.D = DLG_Saisie_portail_demande

    def fausse_dialog(self, categorie="reservations"):
        frame = wx.Frame(None)
        self.addCleanup(frame.Destroy)
        frame.ctrl_reponse = SimpleNamespace(GetValue=lambda: u"Réponse")
        frame.ctrl_modele_email = SimpleNamespace(GetID=lambda: 42)
        frame.journal = _Journal()
        frame.track = SimpleNamespace(categorie=categorie, IDfamille=3, IDaction=7, email_date=None, etat="validation",
                                      EcritLog=frame.journal.EcritLog)
        frame.categorie_email = "portail_demande_reservation"
        frame.CreationPDF = lambda **k: {}
        frame.MAJ_email_date = lambda: None
        return frame

    def selection(self, adresses, exclues=()):
        return {"adresses": [{"adresse": a, "IDindividu": 1, "prenom": "P", "origine": "perso"} for a in adresses],
                "exclues": list(exclues)}

    def envoyer(self, frame, selection, visible=False, resultat=True):
        with mock.patch.object(self.D.UTILS_Envoi_email, "AdressesNotificationFamille", return_value=selection), \
                mock.patch.object(self.D.UTILS_Envoi_email, "EnvoiEmailFamille", return_value=resultat) as envoi, \
                mock.patch.object(self.D, "_EtatNotificationDemande", return_value=None), \
                mock.patch.object(wx, "MultiChoiceDialog", side_effect=AssertionError("boîte de choix")), \
                mock.patch.object(wx.MessageDialog, "ShowModal", return_value=wx.ID_OK) as modale:
            retour = self.D.Dialog.Envoyer(frame, visible=visible)
        return retour, envoi, modale

    def test_toutes_les_adresses_sans_boite_de_choix(self):
        frame = self.fausse_dialog()
        retour, envoi, _ = self.envoyer(frame, self.selection([A, B]))
        self.assertTrue(retour)
        self.assertEqual(envoi.call_args.kwargs["listeAdresses"], [A, B])
        self.assertEqual(envoi.call_args.kwargs["cle_suivi"], CLE)

    def test_editeur_prerempli_avec_toutes_les_adresses(self):
        frame = self.fausse_dialog()
        retour, envoi, _ = self.envoyer(frame, self.selection([A, B]), visible=True)
        self.assertEqual((envoi.call_args.kwargs["listeAdresses"], envoi.call_args.kwargs["visible"]), ([A, B], True))

    def test_aucune_adresse_aucun_envoi_demande_inchangee(self):
        frame = self.fausse_dialog()
        exclue = {"adresse": B, "IDindividu": 1, "prenom": "P", "motif": "deces"}
        retour, envoi, modale = self.envoyer(frame, self.selection([], [exclue]))
        self.assertFalse(retour)
        envoi.assert_not_called()
        modale.assert_called_once_with()
        self.assertEqual((frame.track.etat, frame.track.email_date), ("validation", None))
        self.assertTrue(any(u"responsable décédé" in l for l in frame.journal.lignes))

    def test_echec_partiel_ne_modifie_pas_la_demande(self):
        frame = self.fausse_dialog()
        retour, envoi, _ = self.envoyer(frame, self.selection([A, B]), resultat=False)
        self.assertFalse(retour)
        self.assertEqual((frame.track.etat, frame.track.email_date), ("validation", None))

    def test_factures_recus_et_autres_demandes_hors_perimetre(self):
        frame = self.fausse_dialog(categorie="renseignements")
        retour, envoi, _ = self.envoyer(frame, self.selection([A, B]))
        self.assertEqual(envoi.call_args.kwargs["listeAdresses"], [])  # comportement d'origine
        source = (RACINE / "noethys" / "Dlg" / "DLG_Saisie_portail_demande.py").read_text(encoding="utf-8")
        for debut, fin in (("def Traitement_recus(self):", "def Traitement_paiement_en_ligne"),
                           ("def Traitement_factures(self):", "def Traitement_inscriptions")):
            bloc = source[source.index(debut):source.index(fin)]
            self.assertNotIn("AdressesNotification", bloc)
        self.assertEqual(self.D.CATEGORIES_NOTIFICATION_MULTI, ("reservations",))

    def test_compte_rendu_par_destinataire(self):
        etat = Suivis.EtatNotification(Suivis.Suivi([A], [C], None, False, echecs=[B]))
        texte = self.D._DetailNotification(etat)
        for attendu in (B, C, u"En échec", u"incertaine", u"n'est pas modifié"):
            self.assertIn(attendu, texte)
        # RC12.1 (décision du 17/12/2026) : les adresses acceptées ne sont plus énumérées.
        self.assertNotIn(A, texte)
        self.assertEqual(self.D._DetailNotification(Suivis.EtatNotification(Suivis.Suivi([A, B], [], None, True))), u"")

    def test_compte_rendu_de_lot_sans_editeur_n_enumere_pas_les_acceptees(self):
        # RC12.1 (décision du 17/12/2026)
        capture = {}

        class _Boite(object):
            def __init__(self, parent, titre=u"", introduction=u"", detail=u"", **kw):
                capture.setdefault("details", []).append(introduction + u"\n" + detail)

            def ShowModal(self):
                return 0

            def Destroy(self):
                pass

        def message(adresse):
            return SimpleNamespace(GetLabelDestinataires=lambda: adresse)
        messagerie = SimpleNamespace(LIBELLE_SERVICE=u"SMTP")
        with mock.patch.object(UTILS_Envoi_email.DLG_Messagebox, "Dialog", _Boite):
            for visible in (False, True):
                UTILS_Envoi_email._AfficherCompteRendu(messagerie, [message(A), message(B)], [message(A)],
                                                       [(message(B), u"refus")], [], visible)
        sans_editeur, avec_editeur = capture["details"]
        self.assertIn(B, sans_editeur)
        self.assertNotIn(A, sans_editeur)
        self.assertIn(u"1 Email(s) accepté(s)", sans_editeur)
        self.assertIn(A, avec_editeur)  # éditeur affiché : comportement inchangé

    def test_succes_silencieux_echec_signale(self):
        # RC12.1 (décision du 17/12/2026) : aucune boîte après un envoi réussi ; une boîte d'erreur après un échec.
        retour, _, modale = self.envoyer(self.fausse_dialog(), self.selection([A, B]), resultat=True)
        self.assertTrue(retour)
        self.assertEqual(modale.call_count, 0)
        retour, _, modale = self.envoyer(self.fausse_dialog(), self.selection([A, B]), resultat=False)
        self.assertFalse(retour)
        self.assertEqual(modale.call_count, 1)


class DlgMailerContratTests(unittest.TestCase):
    def setUp(self):
        self.source = (RACINE / "noethys" / "Dlg" / "DLG_Mailer.py").read_text(encoding="utf-8")
        arbre = ast.parse(self.source)
        dlg = next(x for x in arbre.body if isinstance(x, ast.ClassDef) and x.name == "Dialog")
        self.methodes = {x.name: ast.get_source_segment(self.source, x) for x in dlg.body if isinstance(x, ast.FunctionDef)}

    def test_acceptation_signalee_dans_les_deux_routes_cachees(self):
        for route in ("_EnvoyerLotSmtpHorsUI", "_EnvoyerLotMailjetHorsUI"):
            code = self.methodes[route]
            self.assertLess(code.index("self.listeSucces.append(message)"), code.index("self._SignalerAcceptation(message)"))

    @unittest.skipIf(UTILS_Envoi_email is None, SANS_WX)
    def test_rappel_en_erreur_n_interrompt_pas_l_envoi(self):
        from Dlg import DLG_Mailer
        hote = SimpleNamespace(rappel_acceptation=mock.Mock(side_effect=RuntimeError("panne")))
        DLG_Mailer.Dialog._SignalerAcceptation(hote, _Message(A))
        DLG_Mailer.Dialog._SignalerAcceptation(SimpleNamespace(), _Message(A))  # sans rappel


# --------------------------------------------------------------------------
# Garde technique : aucun envoi réel pendant les tests
# --------------------------------------------------------------------------

class GardeEnvoisTests(unittest.TestCase):
    def test_smtp_reel_bloque_avant_toute_connexion(self):
        import smtplib
        for classe in (smtplib.SMTP, smtplib.SMTP_SSL):
            with mock.patch("socket.create_connection", side_effect=AssertionError("socket ouverte")):
                with self.assertRaises(_garde_envois.EnvoiReelInterdit):
                    classe("smtp.exemple-reel.fr", 587, timeout=1)
        self.assertIn(("smtp", "smtp.exemple-reel.fr", 587), _garde_envois.TENTATIVES_ENVOI)

    def test_mailjet_reel_bloque(self):
        import requests
        with self.assertRaises(_garde_envois.EnvoiReelInterdit):
            requests.post("https://api.mailjet.com/v3.1/send", json={}, timeout=1)
        try:
            from mailjet_rest import Client
        except ImportError:
            return
        client = Client(auth=("CLE-FACTICE", "SECRET-FACTICE"), version="v3.1")
        with self.assertRaises(_garde_envois.EnvoiReelInterdit):
            client.send.create(data={"Messages": []})

    def test_boucle_locale_autorisee(self):
        self.assertTrue(_garde_envois._hote_local("127.0.0.1"))
        self.assertTrue(_garde_envois._hote_local("hote-inexistant.invalid"))
        self.assertFalse(_garde_envois._hote_local("in-v3.mailjet.com"))

    def test_tout_module_de_test_d_envoi_importe_une_garde(self):
        motif = re.compile(r"smtplib|Messagerie\(|mailjet|DLG_Mailer|EnvoiEmailFamille|Envoyer_lot|UTILS_Envoi_email")
        garde = re.compile(r"import _garde_envois|import _garde_reseau|from _fixtures_noethys_db|_fixtures_noethys_db import"
                           r"|import test_noethys_sl_mailjet_acceptation")
        sans = [f.name for f in sorted((RACINE / "tests").glob("test_*.py"))
                if motif.search(f.read_text(encoding="utf-8", errors="replace"))
                and not garde.search(f.read_text(encoding="utf-8", errors="replace"))]
        self.assertEqual(sans, [])


if __name__ == "__main__":
    unittest.main()
