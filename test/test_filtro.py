"""Testes de tópicos, filtros e correspondência.  Correr:  python3 tests/test_filtros.py"""
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                "..", "src"))
from broker.subscriptions import (SubscriptionTable, match_keys,  # noqa: E402
                                  valid_filter, valid_topic)


class TestValidacao(unittest.TestCase):
    def test_topicos(self):
        self.assertTrue(valid_topic("north/station7/temperature"))
        for t in ("north", "north/station7", "a/b/c/d", "a//c", "a/b/*", ""):
            self.assertFalse(valid_topic(t), t)

    def test_filtros(self):
        for f in ("north/station7/temperature", "north/station7/*", "north/*"):
            self.assertTrue(valid_filter(f), f)
        for f in ("north/*/temperature", "*", "/*", "north/**", "a/b/c/*",
                  "north", "north/station7"):
            self.assertFalse(valid_filter(f), f)

    def test_chaves(self):
        self.assertEqual(match_keys("north/station7/temperature"),
                         ["north/station7/temperature", "north/station7/*",
                          "north/*"])


class TestTabela(unittest.TestCase):
    def test_correspondencia_seletiva(self):
        t = SubscriptionTable()
        t.add(1, "north/station7/humidity", 2)
        t.add(2, "north/*", 1)
        t.add(3, "south/*", 1)
        self.assertEqual(t.match("north/station7/humidity"), {1: 2, 2: 1})
        self.assertEqual(t.match("north/station7/temperature"), {2: 1})
        self.assertEqual(t.match("east/s1/x"), {})

    def test_copia_unica_com_filtros_sobrepostos(self):
        t = SubscriptionTable()
        t.add(1, "north/station7/temperature", 1)
        t.add(1, "north/station7/*", 1)
        r = t.match("north/station7/temperature")
        self.assertEqual(list(r), [1])             # um só subscritor, uma só cópia

    def test_qos_mais_forte_dos_filtros(self):
        t = SubscriptionTable()
        t.add(1, "north/station7/temperature", 1)
        t.add(1, "north/*", 2)
        self.assertEqual(t.match("north/station7/temperature"), {1: 2})

    def test_publicacoes_de_varios_publicadores(self):
        """Cada tópico é de um publicador. O mesmo subscritor pode receber os dois;
        um filtro que não casa não recebe o do outro."""
        t = SubscriptionTable()
        t.add(1, "north/*", 1)
        t.add(2, "south/station1/*", 2)
        t.add(2, "east/*", 1)
        self.assertEqual(t.match("north/station7/temperature"), {1: 1})
        self.assertEqual(t.match("south/station1/humidity"), {2: 2})
        self.assertEqual(t.match("east/station3/pm25"), {2: 1})
        self.assertEqual(t.match("west/station9/wind"), {})

    def test_remover(self):
        t = SubscriptionTable()
        t.add(1, "north/*", 1)
        t.remove(1, "north/*")
        self.assertEqual(t.match("north/a/b"), {})
        t.add(1, "north/*", 1)
        t.add(1, "south/*", 1)
        t.remove_session(1)
        self.assertEqual(t.match("north/a/b"), {})


if __name__ == "__main__":
    unittest.main(verbosity=2)
