"""Teste de integração da sessão SubControl: broker real (processo) + clientes.

Correr a partir de qualquer diretoria:  python3 tests/test_sessao.py
"""
import os
import socket
import subprocess
import sys
import tempfile
import time
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, "..", "src")
sys.path.insert(0, SRC)

from subcontrol import client                       # noqa: E402
from subcontrol import header as h                  # noqa: E402
from subcontrol.framing import recv_msg, send_msg  # noqa: E402

MAIN = os.path.join(SRC, "main.py")


def free_port(kind):
    s = socket.socket(socket.AF_INET, kind)
    s.bind(("127.0.0.1", 0))
    p = s.getsockname()[1]
    s.close()
    return p


def write_conf(path, text):
    with open(path, "w") as f:
        f.write(text)
    return path


class TestSessao(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.cport = free_port(socket.SOCK_STREAM)
        cls.dport = free_port(socket.SOCK_DGRAM)
        conf = write_conf(os.path.join(cls.tmp.name, "broker.conf"),
                          f"bind = 127.0.0.1\ncontrol_port = {cls.cport}\n"
                          f"data_port = {cls.dport}\nduration = 40\n"
                          f"evict_after = 5\n")
        cls.broker = subprocess.Popen(
            [sys.executable, MAIN, "broker", "--id", "b1", "--config", conf],
            stderr=subprocess.PIPE, text=True)
        # espera até o broker aceitar ligações
        deadline = time.monotonic() + 5
        while True:
            try:
                socket.create_connection(("127.0.0.1", cls.cport), 0.5).close()
                break
            except OSError:
                if time.monotonic() > deadline:
                    raise
                time.sleep(0.05)

    @classmethod
    def tearDownClass(cls):
        cls.broker.terminate()
        cls.broker.wait()
        cls.tmp.cleanup()

    def conectar(self, role, node_id):
        return client.connect("127.0.0.1", self.cport, role, node_id)

    def test_hello_devolve_data_port(self):
        s = self.conectar(h.ROLE_SUBSCRIBER, "sub1")
        self.assertEqual(s.data_port, self.dport)
        self.assertNotEqual(s.session_id, 0)
        s.close()

    def test_session_ids_distintos(self):
        a = self.conectar(h.ROLE_PUBLISHER, "pubA")
        b = self.conectar(h.ROLE_SUBSCRIBER, "subB")
        self.assertNotEqual(a.session_id, b.session_id)
        a.close()
        b.close()

    def test_register_subscribe_unsubscribe(self):
        p = self.conectar(h.ROLE_PUBLISHER, "pubC")
        p.register(2, "north/station7/humidity")
        p.close()
        s = self.conectar(h.ROLE_SUBSCRIBER, "subC")
        s.subscribe(1, "north/*")
        s.unsubscribe("north/*")
        s.close()

    def test_qos_invalido_recusado(self):
        s = self.conectar(h.ROLE_SUBSCRIBER, "subD")
        with self.assertRaises(client.SessionError):
            s.subscribe(3, "north/*")
        s.close()

    def test_papel_errado_fecha_ligacao(self):
        p = self.conectar(h.ROLE_PUBLISHER, "pubE")
        with self.assertRaises(client.SessionError):     # publicador a subscrever
            p.subscribe(1, "north/*")
        p.close()

    def test_primeira_mensagem_nao_hello(self):
        sock = socket.create_connection(("127.0.0.1", self.cport), timeout=3)
        send_msg(sock, h.BYE, h.pack_bye())
        self.assertEqual(sock.recv(16), b"")             # o broker fechou
        sock.close()

    def test_cabecalho_invalido_fecha_ligacao(self):
        sock = socket.create_connection(("127.0.0.1", self.cport), timeout=3)
        sock.sendall(bytes([99, 0, 0, 0]))
        self.assertEqual(sock.recv(16), b"")
        sock.close()

    def test_bye_ordenado(self):
        sock = socket.create_connection(("127.0.0.1", self.cport), timeout=3)
        send_msg(sock, h.HELLO, h.pack_hello(h.ROLE_SUBSCRIBER, 9999, "subF"))
        t, _, _ = recv_msg(sock)
        self.assertEqual(t, h.HELLO_ACK)
        send_msg(sock, h.BYE, h.pack_bye())
        t, _, _ = recv_msg(sock)
        self.assertEqual(t, h.BYE_ACK)
        sock.close()

    def test_publicador_e_subscritor_pelo_main(self):
        pub = write_conf(os.path.join(self.tmp.name, "pub.conf"),
            f"broker_control = 127.0.0.1:{self.cport}\n"
            f"log = {self.tmp.name}/pub.log\nstart_after = 0\ndrain = 0\n"
            "publish = a/b/c qos=1 count=1 rate=1\n")
        sub = write_conf(os.path.join(self.tmp.name, "sub.conf"),
            f"broker_control = 127.0.0.1:{self.cport}\n"
            f"log = {self.tmp.name}/sub.log\nduration = 0.5\n"
            "subscribe = a/b/* qos=2\n")
        for role, cfg in (("publisher", pub), ("subscriber", sub)):
            r = subprocess.run([sys.executable, MAIN, role, "--id", role[:3],
                                "--config", cfg], capture_output=True,
                               text=True, timeout=15)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertIn(f"data_port={self.dport}", r.stderr)

    def test_dois_publicadores_entregam(self):
        """Dois publicadores em paralelo, tópicos disjuntos, um subscritor dos dois.

        O message_id recomeça em 1 em cada um; a entrega compara (tópico, message_id).
        """
        d = self.tmp.name
        specs = {
            "pub1": ("north/station7/temperature", 4),
            "pub2": ("south/station1/humidity", 3),
        }
        procs = []
        for name, (topic, count) in specs.items():
            cfg = write_conf(os.path.join(d, name + "-multi.conf"),
                f"broker_control = 127.0.0.1:{self.cport}\n"
                f"log = {d}/{name}-multi.log\nstart_after = 1\ndrain = 2\n"
                f"publish = {topic} qos=1 count={count} rate=10\n")
            procs.append(subprocess.Popen(
                [sys.executable, MAIN, "publisher", "--id", name, "--config", cfg],
                stderr=subprocess.PIPE, text=True))
        sub = write_conf(os.path.join(d, "sub-multi.conf"),
            f"broker_control = 127.0.0.1:{self.cport}\n"
            f"log = {d}/sub-multi.log\nduration = 4\n"
            "subscribe = north/station7/* qos=1\n"
            "subscribe = south/* qos=1\n")
        procs.append(subprocess.Popen(
            [sys.executable, MAIN, "subscriber", "--id", "sub1", "--config", sub],
            stderr=subprocess.PIPE, text=True))
        erros = []
        for p in procs:
            err = p.communicate(timeout=20)[1]
            erros.append(err)
            self.assertEqual(p.returncode, 0, err)

        ref = []
        vistos = []
        for name, (topic, count) in specs.items():
            with open(os.path.join(d, name + "-multi.log")) as f:
                linhas = [l.split() for l in f.read().splitlines()]
            self.assertEqual(len(linhas), count, erros[0])
            self.assertTrue(all(l[1] == name and l[2] == topic for l in linhas))
            ref.extend((l[2], l[3]) for l in linhas)
            vistos.extend(l[3] for l in linhas)
        self.assertEqual(len(ref), len(set(ref)))
        self.assertGreater(len(vistos), len(set(vistos)))    # ids repetidos entre pubs
        with open(os.path.join(d, "sub-multi.log")) as f:
            sub_linhas = [l.split() for l in f.read().splitlines()]
        self.assertTrue(all(l[1] == "sub1" for l in sub_linhas))
        self.assertEqual({(l[2], l[3]) for l in sub_linhas}, set(ref))
        self.assertEqual(len(sub_linhas), len(ref))


if __name__ == "__main__":
    unittest.main(verbosity=2)
