"""Testes do cabeçalho do EventCast.  Correr:  python3 tests/test_eventcast.py"""
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                "..", "src"))
from eventcast import header as ev  # noqa: E402


class TestData(unittest.TestCase):
    def test_roundtrip(self):
        d = ev.pack_data(0xA1B2C3D4, 7, 42, "north/station7/humidity",
                         b"humidity=55.2", qos=2, retx=True)
        p = ev.parse(d)
        self.assertEqual((p.session_id, p.seq, p.message_id),
                         (0xA1B2C3D4, 7, 42))
        self.assertEqual((p.topic, p.payload), ("north/station7/humidity",
                                                b"humidity=55.2"))
        self.assertEqual((p.qos, p.retx, p.fwd), (2, True, False))

    def test_bytes_exatos(self):
        d = ev.pack_data(0xA1B2C3D4, 1, 1, "a/b/c", b"hi", qos=2)
        esperado = (bytes([1, 2]) + bytes.fromhex("A1B2C3D4")
                    + (1).to_bytes(4, "big") + (1).to_bytes(4, "big")
                    + bytes([5]) + (2).to_bytes(2, "big") + b"a/b/c" + b"hi")
        self.assertEqual(d, esperado)
        self.assertEqual(len(d), ev.DATA_HDR_SIZE + 5 + 2)
        self.assertEqual(ev.DATA_HDR_SIZE, 17)

    def test_dois_publicadores_mesmo_message_id(self):
        """O message_id recomeça em cada publicador; a sessão e o tópico distinguem-nos."""
        a = ev.pack_data(0x11111111, 1, 1, "north/station7/temperature", b"t=1", qos=1)
        b = ev.pack_data(0x22222222, 1, 1, "south/station1/humidity", b"h=2", qos=2)
        pa, pb = ev.parse(a), ev.parse(b)
        self.assertEqual((pa.message_id, pb.message_id), (1, 1))
        self.assertEqual((pa.seq, pb.seq), (1, 1))
        self.assertNotEqual(pa.session_id, pb.session_id)
        self.assertEqual((pa.topic, pb.topic),
                         ("north/station7/temperature", "south/station1/humidity"))

    def test_payload_vazio(self):
        self.assertEqual(ev.parse(ev.pack_data(1, 1, 1, "a/b/c")).payload, b"")

    def test_truncado(self):
        d = ev.pack_data(1, 1, 1, "a/b/c", b"xyz")
        for corte in (0, 1, 10, 16, len(d) - 1):
            with self.assertRaises(ev.DatagramError):
                ev.parse(d[:corte])

    def test_tamanho_incoerente(self):
        with self.assertRaises(ev.DatagramError):
            ev.parse(ev.pack_data(1, 1, 1, "a/b/c", b"xyz") + b"extra")

    def test_qos_invalido(self):
        d = bytearray(ev.pack_data(1, 1, 1, "a/b/c"))
        for q in (0, 3):
            d[1] = q
            with self.assertRaises(ev.DatagramError):
                ev.parse(bytes(d))

    def test_tipo_desconhecido(self):
        with self.assertRaises(ev.DatagramError):
            ev.parse(bytes([9]) + bytes(20))

    def test_payload_demasiado_grande(self):
        with self.assertRaises(ValueError):
            ev.pack_data(1, 1, 1, "a/b/c", bytes(ev.MAX_PAYLOAD + 1))


class TestAck(unittest.TestCase):
    def test_roundtrip(self):
        d = ev.pack_ack(0xBEEF, 2, 0b1)
        self.assertEqual(len(d), 14)
        self.assertEqual(ev.parse(d), ev.Ack(0xBEEF, 2, 1))

    def test_tamanho_errado(self):
        with self.assertRaises(ev.DatagramError):
            ev.parse(ev.pack_ack(1, 2, 3)[:-1])


class TestSeq(unittest.TestCase):
    def test_comparacao_com_volta(self):
        self.assertTrue(ev.seq_lt(1, 2))
        self.assertFalse(ev.seq_lt(2, 1))
        self.assertFalse(ev.seq_lt(5, 5))
        self.assertTrue(ev.seq_lt(0xFFFFFFFF, 1))      # 1 vem depois de 2^32-1
        self.assertFalse(ev.seq_lt(1, 0xFFFFFFFF))

    def test_contador(self):
        c = ev.SeqCounter()
        self.assertEqual([c.next() for _ in range(3)], [1, 2, 3])
        c._n = 0xFFFFFFFE
        self.assertEqual([c.next(), c.next(), c.next()], [0xFFFFFFFF, 0, 1])  # dá a volta


if __name__ == "__main__":
    unittest.main(verbosity=2)
