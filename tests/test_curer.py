import datetime
import json
import os
import shutil
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(ICI))
import curer  # noqa: E402

DONNEES = os.path.join(ICI, "donnees")
MAINTENANT = datetime.datetime(2026, 12, 3, 9, 0, tzinfo=datetime.timezone.utc)
FAUX_LLM = "{} {}".format(sys.executable, os.path.join(DONNEES, "faux_llm.py"))


def contenu_flux():
    with open(os.path.join(DONNEES, "flux.xml"), "rb") as f:
        return f.read()


class TestLecture(unittest.TestCase):
    def test_episodes_avec_audio_seulement(self):
        eps = curer.lire_episodes(contenu_flux(), "Test")
        self.assertEqual([e["titre"] for e in eps],
                         ["Les agents de code en production", "Levée de fonds record",
                          "Vieil épisode sur les agents"])

    def test_champs_et_nettoyage(self):
        e = curer.lire_episodes(contenu_flux(), "Test")[0]
        self.assertEqual(e["id"], "Test::ep-agents")
        self.assertEqual(e["description"], "Retour d'expérience sur un harnais d'agents & leur coût.")
        self.assertEqual(e["date"], "2026-11-30T05:00:00Z")  # +0100 ramené en UTC
        self.assertEqual(e["url"], "https://exemple.org/agents.mp3?a=1&b=2")
        self.assertEqual(e["duree"], "00:42:00")

    def test_fenetre_de_jours(self):
        eps = curer.recents(curer.lire_episodes(contenu_flux(), "T"), 30, MAINTENANT)
        self.assertEqual(len(eps), 2)

    def test_sources(self):
        with tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False) as f:
            f.write("# commentaire\n\nA | https://a/x.xml\nB|https://b/y.rss\n")
        try:
            self.assertEqual(curer.lire_sources(f.name),
                             [("A", "https://a/x.xml"), ("B", "https://b/y.rss")])
        finally:
            os.unlink(f.name)

    def test_sources_du_depot_lisibles(self):
        self.assertGreaterEqual(len(curer.lire_sources(os.path.join(os.path.dirname(ICI), "sources.txt"))), 1)


class TestNotation(unittest.TestCase):
    def test_reponse_llm_tolerante(self):
        eps = [{"id": "a"}, {"id": "b"}]
        notes = curer.analyser_reponse(
            'Bla [{"n": 1, "score": 12, "raison": "x"}, {"n": 2, "score": "4.6"},'
            ' {"n": 7, "score": 5}, {"score": 3}] fin', eps)
        self.assertEqual(notes["a"]["score"], 10)
        self.assertEqual(notes["b"]["score"], 5)
        self.assertEqual(len(notes), 2)

    def test_reponse_sans_json(self):
        with self.assertRaises(ValueError):
            curer.analyser_reponse("désolé", [{"id": "a"}])

    def test_mots_cles(self):
        interets = "## Intérêts\n- pas ici\n## Mots-clés\n\nTexte.\n- agent\n- coût\n## Autre\n- non\n"
        self.assertEqual(curer.mots_cles(interets), ["agent", "coût"])

    def test_scoreur_motscles(self):
        eps = curer.lire_episodes(contenu_flux(), "T")
        notes = curer.scorer_motscles(eps, "## Mots-clés\n- agent\n- harnais\n- coût\n")
        self.assertEqual(notes["T::ep-agents"]["score"], 6)
        self.assertEqual(notes["T::ep-levee"]["score"], 0)

    def test_scorer_llm_par_lots(self):
        eps = curer.lire_episodes(contenu_flux(), "T")
        notes = curer.scorer_llm(eps, "agents", FAUX_LLM, taille_lot=2)
        self.assertEqual({k: v["score"] for k, v in notes.items()},
                         {"T::ep-agents": 9, "T::ep-levee": 2, "T::ep-vieux": 9})

    def test_scorer_llm_echec(self):
        with self.assertRaises(RuntimeError):
            curer.scorer_llm([{"id": "a", "source": "s", "titre": "t", "description": ""}],
                             "x", "false")

    def test_prompt_contient_interets(self):
        p = curer.construire_prompt([{"source": "S", "titre": "T", "description": "D"}], "MES INTÉRÊTS")
        self.assertIn("MES INTÉRÊTS", p)
        self.assertIn("### 1 — [S] T", p)


class TestBoutEnBout(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.sources = os.path.join(self.dir, "sources.txt")
        with open(self.sources, "w") as f:
            f.write("Test | https://exemple.org/flux.xml\n")
        shutil.copy(os.path.join(os.path.dirname(ICI), "interets.md"), self.dir)
        self.appels = 0

    def tearDown(self):
        shutil.rmtree(self.dir)

    def lecteur(self, url):
        self.appels += 1
        return contenu_flux()

    def args(self, *extra):
        return curer.analyser_arguments([
            "--sources", self.sources, "--interets", os.path.join(self.dir, "interets.md"),
            "--etat", os.path.join(self.dir, "etat.json"),
            "--sortie", os.path.join(self.dir, "sortie.xml"),
            "--llm-cmd", FAUX_LLM] + list(extra))

    def test_flux_produit(self):
        self.assertEqual(curer.executer(self.args(), MAINTENANT, self.lecteur), 0)
        racine = ET.parse(os.path.join(self.dir, "sortie.xml")).getroot()
        items = racine.findall("channel/item")
        self.assertEqual([i.findtext("title") for i in items], ["[Test] Les agents de code en production"])
        encl = items[0].find("enclosure")
        self.assertEqual(encl.get("url"), "https://exemple.org/agents.mp3?a=1&b=2")
        self.assertIn("Note 9/10", items[0].findtext("description"))
        self.assertEqual(items[0].findtext("pubDate"), "Mon, 30 Nov 2026 05:00:00 +0000")

    def test_pas_de_renotation(self):
        curer.executer(self.args(), MAINTENANT, self.lecteur)
        with open(os.path.join(self.dir, "etat.json")) as f:
            etat = json.load(f)
        self.assertEqual(len(etat["episodes"]), 2)
        # Second passage : un LLM qui échouerait n'est pas appelé, rien de nouveau.
        args = self.args("--llm-cmd", "false")
        self.assertEqual(curer.executer(args, MAINTENANT, self.lecteur), 0)

    def test_a_blanc(self):
        curer.executer(self.args("--a-blanc"), MAINTENANT, self.lecteur)
        self.assertFalse(os.path.exists(os.path.join(self.dir, "sortie.xml")))
        self.assertFalse(os.path.exists(os.path.join(self.dir, "etat.json")))

    def test_source_en_panne(self):
        def panne(url):
            raise OSError("réseau")
        self.assertEqual(curer.executer(self.args(), MAINTENANT, panne), 2)

    def test_seuil_et_max(self):
        curer.executer(self.args("--seuil", "0", "--max", "1"), MAINTENANT, self.lecteur)
        items = ET.parse(os.path.join(self.dir, "sortie.xml")).getroot().findall("channel/item")
        self.assertEqual(len(items), 1)

    def test_purge(self):
        etat = {"episodes": {"x": {"date": "2026-01-01T00:00:00Z"}, "y": {"date": "2026-11-30T00:00:00Z"}}}
        curer.purger(etat, 90, MAINTENANT)
        self.assertEqual(list(etat["episodes"]), ["y"])


if __name__ == "__main__":
    unittest.main()
