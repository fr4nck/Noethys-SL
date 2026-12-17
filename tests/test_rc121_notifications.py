# -*- coding: utf-8 -*-
"""RC12.1 — notifications Connecthys : A1 (refus explicites vs incertitudes, SMTP = Mailjet),
persistance du suivi et renvoi volontaire confirmé, annulation du choix des adresses (C7).
Aucun envoi réel (gardes réseau et envois)."""
import sys as _sys_garde, os as _os_garde; _sys_garde.path.insert(0, _os_garde.path.dirname(_os_garde.path.abspath(__file__)))
import _garde_envois  # noqa: E402,F401
import smtplib
import unittest
from pathlib import Path
from unittest import mock

import test_connecthys_mail_multi as MM          # harnais existant (base SQLite fictive, transporteur factice)
import test_connecthys_smtp_lot_asynchrone as SA  # harnais existant du lot SMTP hors UI

RACINE = Path(__file__).resolve().parents[1]
UTILS_Envoi_email = MM.UTILS_Envoi_email
Suivis = MM.Suivis
A, B, C = MM.A, MM.B, MM.C


@unittest.skipIf(UTILS_Envoi_email is None, MM.SANS_WX)
class ClassementEchecsTests(unittest.TestCase):
    def classe(self, erreur, phase="envoi", detail=None):
        return UTILS_Envoi_email.ClasserEchecEnvoi(erreur, phase, detail)

    def test_refus_explicites_smtp_sont_des_echecs_certains(self):
        refus = [smtplib.SMTPRecipientsRefused({A: (550, b"5.1.1 inconnu")}),
                 smtplib.SMTPSenderRefused(553, b"refus", "from@example.test"),
                 smtplib.SMTPDataError(550, b"5.1.1 Destinataire refuse"),
                 smtplib.SMTPDataError(451, b"4.7.1 reessayez plus tard")]
        for err in refus:
            with self.subTest(err=err):
                self.assertEqual(self.classe(err), UTILS_Envoi_email.ECHEC_REFUS)

    def test_vraies_incertitudes_restent_incertaines(self):
        for err in (smtplib.SMTPServerDisconnected("coupure"), TimeoutError("délai"), OSError("socket"),
                    RuntimeError("Le serveur de messagerie n'a pas confirmé l'envoi.")):
            with self.subTest(err=err):
                self.assertEqual(self.classe(err), UTILS_Envoi_email.ECHEC_INCERTAIN)

    def test_connexion_non_etablie(self):
        self.assertEqual(self.classe(ConnectionError("refus"), "connexion"), UTILS_Envoi_email.ECHEC_CONNEXION)

    def test_mailjet_aligne_sur_smtp(self):
        self.assertEqual(self.classe(UTILS_Envoi_email.ErreurMailjet("HTTP 400 adresse invalide")),
                         UTILS_Envoi_email.ECHEC_REFUS)
        self.assertEqual(self.classe(UTILS_Envoi_email.ErreurMailjet("réponse illisible")),
                         UTILS_Envoi_email.ECHEC_INCERTAIN)

    def test_trois_chemins_utilisent_la_regle_commune(self):
        source = (RACINE / "noethys" / "Dlg" / "DLG_Mailer.py").read_text(encoding="utf-8")
        self.assertEqual(source.count("UTILS_Envoi_email.ClasserEchecEnvoi("), 3)
        self.assertNotIn('retry_sur = etat["phase"] == "connexion"\n', source)


@unittest.skipIf(SA.wx is None, "wxPython requis")
class LotSmtpRefusExpliciteTests(SA.SmtpSimulationTests):
    """Le lot SMTP (Connecthys) : un refus 550 n'est plus « incertain »."""

    def test_refus_550_echec_certain_retentable(self):
        ok = dict(succes=True, erreur=None, phase="envoi")
        refus = dict(succes=False, erreur=smtplib.SMTPDataError(550, b"5.1.1 Destinataire refuse"), phase="envoi")
        self.Dialogue.choix = [1]  # « Arreter » (dernier message : Reessayer / Arreter)
        result, appels, bilan, _ = self.executer([ok, refus])
        self.assertFalse(result)
        self.assertEqual(self.fake.listeIncertains, [])
        self.assertIn("Reessayer", self.Dialogue.instances[0][1]["boutons"])
        self.assertIn("Refusé par le serveur", self.Dialogue.instances[0][1]["detail"])

    def test_refus_550_puis_nouvel_essai_accepte(self):
        refus = dict(succes=False, erreur=smtplib.SMTPRecipientsRefused({"x": (550, b"non")}), phase="envoi")
        ok = dict(succes=True, erreur=None, phase="envoi")
        self.Dialogue.choix = [0]  # Reessayer
        result, appels, _, _ = self.executer([ok, refus, ok], messages=self.messages)
        self.assertTrue(result)
        self.assertEqual([x[0] for x in appels][-2:], ["contact-002@example.test", "contact-002@example.test"])

    def test_timeout_toujours_incertain_sans_reessayer(self):
        ok = dict(succes=True, erreur=None, phase="envoi")
        doute = dict(succes=False, erreur=TimeoutError("délai"), phase="envoi")
        self.Dialogue.choix = [0]
        self.executer([ok, doute])
        self.assertEqual(self.fake.listeIncertains, [self.messages[1]])
        self.assertNotIn("Reessayer", self.Dialogue.instances[0][1]["boutons"])


@unittest.skipIf(UTILS_Envoi_email is None, MM.SANS_WX)
class SuiviPersistantEtRenvoiTests(unittest.TestCase):
    ADRESSES = [A, B, C]
    setUp = MM.EnvoiMultiDestinatairesTests.setUp
    _installer = MM.EnvoiMultiDestinatairesTests._installer
    envoyes = MM.EnvoiMultiDestinatairesTests.envoyes

    def envoyer(self, scenario=None, empreinte="v1", renvoi=False):
        MM._Transporteur.scenario = dict(scenario or {})
        return UTILS_Envoi_email.EnvoiEmailFamille(
            parent=None, IDfamille=3, nomDoc=False, categorie="portail_demande_reservation",
            listeAdresses=list(self.ADRESSES), visible=False, log=self.journal,
            CreationPDF=lambda nomDoc="", afficherDoc=True: {"{X}": "y"}, cle_suivi=MM.CLE,
            empreinte=empreinte, renvoi_volontaire=renvoi)

    def test_message_identique_deja_accepte_jamais_renvoye_automatiquement(self):
        self.assertTrue(self.envoyer())
        self.assertTrue(self.envoyer())          # aucun renvoi, résultat « déjà accepté »
        self.assertEqual(len(MM._Transporteur.instances), 1)

    def test_renvoi_volontaire_confirme_envoie_a_tous(self):
        self.assertTrue(self.envoyer())
        self.assertTrue(self.envoyer(renvoi=True))
        self.assertEqual(MM._Transporteur.instances[-1].adresses, [A, B, C])
        self.assertTrue(any("Renvoi volontaire confirmé" in l for l in self.journal.lignes))
        self.assertTrue(Suivis.LireSuivi(MM.CLE).complet)

    def test_renvoi_volontaire_ne_debloque_jamais_une_adresse_a_verifier(self):
        self.assertFalse(self.envoyer({B: "incertain"}))
        self.assertFalse(self.envoyer(renvoi=True))   # suivi non complet : le renvoi volontaire est ignoré
        self.assertEqual(self.envoyes().count(B), 1)

    def test_reponse_modifiee_reste_un_nouvel_envoi(self):
        self.assertTrue(self.envoyer(empreinte="v1"))
        self.assertTrue(self.envoyer(empreinte="v2"))
        self.assertEqual(MM._Transporteur.instances[-1].adresses, [A, B, C])

    def test_refus_puis_nouvelle_tentative_ciblee(self):
        self.assertFalse(self.envoyer({B: "echec"}))
        etat = Suivis.EtatNotification(Suivis.LireSuivi(MM.CLE))
        self.assertEqual((etat["statut"], etat["echecs"]), (Suivis.NOTIF_PARTIELLE, [B]))
        self.assertTrue(self.envoyer())
        self.assertEqual(MM._Transporteur.instances[-1].adresses, [B])

    def test_enregistrement_de_la_demande_conserve_le_suivi(self):
        source = (RACINE / "noethys" / "Dlg" / "DLG_Saisie_portail_demande.py").read_text(encoding="utf-8")
        corps = source[source.index("def EnregistrerDemande"):source.index("def EnregistrerDemande") + 2500]
        self.assertNotIn("EffacerConfirmationsCompletes(", corps)
        self.assertIn("Message déjà envoyé", source)
        self.assertIn("renvoi_volontaire=renvoi_volontaire", source)


@unittest.skipIf(UTILS_Envoi_email is None, MM.SANS_WX)
class AnnulationChoixAdressesTests(unittest.TestCase):
    def test_annulation_du_choix_n_est_pas_un_echec(self):
        with mock.patch.object(UTILS_Envoi_email, "GetAdresseFamille", return_value=False):
            r = UTILS_Envoi_email._EnvoyerDocument(None, 3, False, "portail_demande_inscription", [], False,
                                                  lambda nomDoc="", afficherDoc=True: {"{X}": "y"}, None)
        self.assertEqual(r, (None, None))

    def test_aucune_adresse_reste_un_echec(self):
        with mock.patch.object(UTILS_Envoi_email, "GetAdresseFamille", return_value=[]):
            r = UTILS_Envoi_email._EnvoyerDocument(None, 3, False, "portail_demande_inscription", [], False,
                                                  lambda nomDoc="", afficherDoc=True: {"{X}": "y"}, None)
        self.assertEqual(r, (False, None))

    def test_ecran_de_demande_ne_presente_pas_l_annulation_comme_un_echec(self):
        source = (RACINE / "noethys" / "Dlg" / "DLG_Saisie_portail_demande.py").read_text(encoding="utf-8")
        i = source.index("if resultat is None:")
        self.assertIn("Envoi annulé par l'opérateur", source[i:i + 400])
        self.assertLess(i, source.index("L'envoi de l'Email a échoué."))


if __name__ == "__main__":
    unittest.main()
