"""Testes do cabeçalho e da delimitação do SubControl.

Correr a partir de qualquer diretoria:  python3 tests/test_subcontrol.py
"""
import os
import socket
import sys
import threading
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                "..", "src"))

from subcontrol import header as h                       # noqa: E402
from subcontrol.framing import (ConnectionClosed, recv_msg,   # noqa: E402
                                send_msg)


class TestBodies(unittest.TestCase):
    def test_dois_publicadores(self):
        a = h.pack_hello(h.ROLE_PUBLISHER, 5000, "pub1")
        b = h.pack_hello(h.ROLE_PUBLISHER, 5001, "pub2")
        self.assertNotEqual(a, b)
        self.assertEqual(h.unpack_hello(a), (h.ROLE_PUBLISHER, 5000, "pub1"))
        self.assertEqual(h.unpack_hello(b), (h.ROLE_PUBLISHER, 5001, "pub2"))

    def test_hello_roundtrip(self):
        b = h.pack_hello(h.ROLE_SUBSCRIBER, 9001, "sub1")
        self.assertEqual(h.unpack_hello(b), (h.ROLE_SUBSCRIBER, 9001, "sub1"))

    def test_hello_ack_roundtrip(self):
        b = h.pack_hello_ack(h.STATUS_OK, 0xA1B2C3D4, 7311)
        self.assertEqual(len(b), 7)
        self.assertEqual(h.unpack_hello_ack(b), (0, 0xA1B2C3D4, 7311))

    def test_subscribe_unsubscribe_register(self):
        self.assertEqual(h.unpack_subscribe(h.pack_subscribe(1, 2, "north/*")),
                         (1, 2, "north/*"))
        self.assertEqual(h.unpack_unsubscribe(h.pack_unsubscribe(5, "a/b/c")),
                         (5, "a/b/c"))
        self.assertEqual(h.unpack_register(h.pack_register(3, 1, "a/b/c")),
                         (3, 1, "a/b/c"))

    def test_bytes_exatos(self):
        # HELLO de sub1: role=2 udp_port=9001 (0x2329) id_len=4 id=sub1
        self.assertEqual(h.pack_hello(2, 9001, "sub1"),
                         bytes([2, 0x23, 0x29, 4]) + b"sub1")

    def test_corpo_truncado(self):
        with self.assertRaises(h.ProtocolError):
            h.unpack_hello(b"\x02\x23")
        with self.assertRaises(h.ProtocolError):
            h.unpack_hello(h.pack_hello(2, 9001, "sub1")[:-1])   # id cortado

    def test_role_invalido(self):
        with self.assertRaises(h.ProtocolError):
            h.unpack_hello(bytes([9, 0, 1, 0]))

    def test_tipo_desconhecido_e_length_excessivo(self):
        with self.assertRaises(h.ProtocolError):
            h.unpack_header(bytes([99, 0, 0, 0]))
        with self.assertRaises(h.ProtocolError):
            h.unpack_header(bytes([1, 0, 0xFF, 0xFF]))
        with self.assertRaises(h.ProtocolError):
            h.unpack_header(b"\x01\x00")                      # truncado


class TestFraming(unittest.TestCase):
    def setUp(self):
        self.a, self.b = socket.socketpair()

    def tearDown(self):
        self.a.close()
        self.b.close()

    def test_mensagem_simples(self):
        send_msg(self.a, h.HELLO, h.pack_hello(1, 5000, "pub1"))
        t, f, body = recv_msg(self.b)
        self.assertEqual((t, f), (h.HELLO, 0))
        self.assertEqual(h.unpack_hello(body), (1, 5000, "pub1"))

    def test_corpo_vazio(self):
        send_msg(self.a, h.BYE_ACK)
        self.assertEqual(recv_msg(self.b), (h.BYE_ACK, 0, b""))

    def test_byte_a_byte(self):
        raw = h.pack_msg(h.HELLO, h.pack_hello(2, 9001, "sub1"))
        def writer():
            for i in range(len(raw)):
                self.a.send(raw[i:i + 1])
        th = threading.Thread(target=writer)
        th.start()
        t, _, body = recv_msg(self.b)
        th.join()
        self.assertEqual(t, h.HELLO)
        self.assertEqual(h.unpack_hello(body)[2], "sub1")

    def test_duas_mensagens_num_so_send(self):
        self.a.sendall(h.pack_msg(h.BYE, h.pack_bye(1)) + h.pack_msg(h.BYE_ACK))
        t1, _, b1 = recv_msg(self.b)
        t2, _, b2 = recv_msg(self.b)
        self.assertEqual((t1, h.unpack_bye(b1)), (h.BYE, 1))
        self.assertEqual((t2, b2), (h.BYE_ACK, b""))

    def test_eof_a_meio(self):
        raw = h.pack_msg(h.HELLO, h.pack_hello(2, 9001, "sub1"))
        self.a.sendall(raw[:6])
        self.a.close()
        with self.assertRaises(ConnectionClosed):
            recv_msg(self.b)

    def test_eof_limpo(self):
        self.a.close()
        with self.assertRaises(ConnectionClosed):
            recv_msg(self.b)

    def test_header_invalido_na_stream(self):
        self.a.sendall(bytes([99, 0, 0, 0]))
        with self.assertRaises(h.ProtocolError):
            recv_msg(self.b)


if __name__ == "__main__":
    unittest.main(verbosity=2)
