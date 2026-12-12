import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace as NS

import sqlite_vec

from copilot.semantic import CACHE, Encoder, ScreenMemory, completion
from copilot.storage.db import Store


class MemoryTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        store = Store(Path(tmp.name) / "memory.sqlite")
        self.addCleanup(store.con.close)
        store.con.enable_load_extension(True)
        sqlite_vec.load(store.con)
        store.con.enable_load_extension(False)
        core = NS(
            store=store,
            desktop=NS(kind="native", display=":77"),
            paused=False,
            executor=NS(current=None),
            suggestions=NS(values={"autocomplete_enabled": True}),
        )
        self.memory = ScreenMemory(core)
        self.memory.encoder = NS(
            encode=lambda texts: [sqlite_vec.serialize_float32([1, 0]) for _ in texts]
        )

    def test_context_and_secrets(self):
        self.assertEqual(
            completion(
                "Contact Nordli", [("Firma: Nordlicht Werkstoffe GmbH }", 0.32)]
            ),
            "cht Werkstoffe GmbH",
        )
        self.assertEqual(completion("password", [("Password: sensitive", 0.01)]), "")
        self.assertEqual(
            completion("Shipping address:", [("Meeting: Monday", 0.95)]), ""
        )

    def test_pause_reset_and_dedup(self):
        m = self.memory
        m.index("one", ["Nordlicht Werkstoffe"], 0)
        m.index("two", ["Nordlicht Werkstoffe"], 0)
        self.assertEqual(m.status()["lines"], 1)
        self.assertEqual(m.query("Nord"), "licht Werkstoffe")
        m.core.paused = True
        self.assertEqual(m.query("Nord"), "")
        m.index("three", ["Hidden phrase"], 0)
        self.assertEqual(m.status()["lines"], 1)
        m.core.paused = False
        m.core.suggestions.values["autocomplete_enabled"] = False
        self.assertEqual(m.query("Nord"), "")
        m.event({"event": "memory.reset"})
        m.index("late", ["Old phrase"], 0)
        self.assertEqual(m.status()["lines"], 0)

    def test_records_view(self):
        m = self.memory
        m.index("one", ["Nordlicht Werkstoffe", "100% sicher_test"], 0)
        view = m.records()
        self.assertEqual(view["lines"], 2)
        self.assertEqual(view["frames"], [])
        self.assertEqual({r["text"] for r in view["records"]}, {"Nordlicht Werkstoffe", "100% sicher_test"})
        self.assertTrue(all(r["embedded"] for r in view["records"]))
        self.assertEqual([r["text"] for r in m.records("nordlicht")["records"]], ["Nordlicht Werkstoffe"])
        self.assertEqual(m.records("%")["matches"], 1)
        self.assertEqual(m.records("_")["matches"], 1)
        self.assertEqual(m.records("missing")["records"], [])

    @unittest.skipUnless(
        (CACHE / "model.onnx").exists(),
        "Run python -m copilot.semantic for local model test",
    )
    def test_real_semantic_retrieval(self):
        m = self.memory
        m.encoder = Encoder()
        m.index("one", ["Delivery location: 42 Market Street", "Color: blue"], 0)
        self.assertEqual(m.query("Shipping address:"), " 42 Market Street")
