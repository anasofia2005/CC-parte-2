"""Fase 2 com processos reais: perdas, stop-and-wait, subscritor parado, expulsão.

As perdas vêm do gancho EVENTCAST_LOSS (cada processo descarta uma fração dos
datagramas que envia), para testar em loopback antes de usar o `tc netem` do CORE.
O subscritor "que deixa de responder" é simulado com SIGSTOP/SIGCONT.

Correr (demora cerca de 1 min):  python3 tests/test_perdas.py
"""
import os
import re
import signal
import socket
import subprocess
import sys
import tempfile
import time
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
MAIN = os.path.join(HERE, "..", "src", "main.py")


def free_port(kind):
    s = socket.socket(socket.AF_INET, kind)
    s.bind(("127.0.0.1", 0))
    p = s.getsockname()[1]
    s.close()
    return p


def lines(path):
    with open(path) as f:
        return [l.split() for l in f.read().splitlines()]


class Rede:
    """Um broker, N subscritores e um publicador, todos como processos reais."""

    def __init__(self, tmp, env=None, evict_after=5, broker_dur=20):
        self.tmp = tmp
        self.cp = free_port(socket.SOCK_STREAM)
        self.dp = free_port(socket.SOCK_DGRAM)
        self.env = dict(os.environ, **(env or {}))
        self.procs = {}
        self._launch("broker", "broker",
                     f"bind = 127.0.0.1\ncontrol_port = {self.cp}\n"
                     f"data_port = {self.dp}\nduration = {broker_dur}\n"
                     f"evict_after = {evict_after}\n")

    def _launch(self, name, role, conf):
        path = os.path.join(self.tmp, name + ".conf")
        with open(path, "w") as f:
            f.write(conf)
        self.procs[name] = subprocess.Popen(
            [sys.executable, MAIN, role, "--id", name, "--config", path],
            stderr=subprocess.PIPE, text=True, env=self.env)

    def subscriber(self, name, filters, duration):
        subs = "".join(f"subscribe = {f} qos={q}\n" for f, q in filters)
        self._launch(name, "subscriber",
                     f"broker_control = 127.0.0.1:{self.cp}\n"
                     f"log = {self.tmp}/{name}.log\nduration = {duration}\n" + subs)

    def publisher(self, name, flows, start_after=1, drain=10):
        pubs = "".join(f"publish = {t} qos={q} count={c} rate={r}\n"
                       for t, q, c, r in flows)
        self._launch(name, "publisher",
                     f"broker_control = 127.0.0.1:{self.cp}\n"
                     f"log = {self.tmp}/{name}.log\nstart_after = {start_after}\n"
                     f"drain = {drain}\n" + pubs)

    def pid(self, name):
        return self.procs[name].pid

    def wait(self):
        erros = {n: p.communicate(timeout=60)[1] for n, p in self.procs.items()}
        for n, p in self.procs.items():
            assert p.returncode == 0, f"{n}: {erros[n]}"
        return erros


def pares(linhas):
    return [(l[2], l[3]) for l in linhas]


class TestPerdas(unittest.TestCase):
    def cenario_com_perda(self, env, count):
        with tempfile.TemporaryDirectory() as tmp:
            r = Rede(tmp, env=dict(EVENTCAST_LOSS="0.15", EVENTCAST_SEED="7", **env))
            r.subscriber("sub1", [("north/station7/*", 1)], duration=14)
            r.publisher("pub1", [("north/station7/temperature", 1, count, 50)],
                        drain=10)
            erros = r.wait()
            pub = lines(f"{tmp}/pub1.log")
            sub = lines(f"{tmp}/sub1.log")
            self.assertEqual(len(pub), count)
            # G1: chegam todas...
            self.assertEqual(set(pares(sub)), set(pares(pub)), erros["broker"])
            # ...e, numa rede que perde pacotes, alguma fica registada duas vezes
            self.assertGreater(len(sub), len(set(pares(sub))),
                               "G1 sem duplicados: estaria a eliminá-los")
            # houve retransmissões, e o publicador confirmou tudo antes do drain
            self.assertRegex(erros["pub1"], r"retransmitidos=[1-9]")
            self.assertIn("por confirmar=0", erros["pub1"])
            return erros

    def test_g1_sob_perda_janela_16(self):
        self.cenario_com_perda({}, count=100)

    def test_g1_sob_perda_stop_and_wait(self):
        # com um só datagrama em trânsito cada perda custa um RTO: menos carga
        self.cenario_com_perda({"EVENTCAST_WINDOW": "1"}, count=40)


class TestSubscritorParado(unittest.TestCase):
    FLOW = [("north/station7/temperature", 1, 150, 25)]      # publica de t=1 a t=7

    def test_parado_menos_que_evict_after_recebe_tudo(self):
        with tempfile.TemporaryDirectory() as tmp:
            r = Rede(tmp, evict_after=5)
            r.subscriber("sub1", [("north/station7/*", 1)], duration=13)
            r.publisher("pub1", self.FLOW, drain=8)
            time.sleep(1.5)
            os.kill(r.pid("sub1"), signal.SIGSTOP)
            time.sleep(2.0)                                   # 2 s < evict_after
            os.kill(r.pid("sub1"), signal.SIGCONT)
            erros = r.wait()
            self.assertNotIn("expulsa", erros["broker"])
            pub = lines(f"{tmp}/pub1.log")
            self.assertEqual(set(pares(lines(f"{tmp}/sub1.log"))), set(pares(pub)))

    def test_parado_mais_que_evict_after_e_expulso_a_tempo(self):
        with tempfile.TemporaryDirectory() as tmp:
            r = Rede(tmp, evict_after=2)
            r.subscriber("sub1", [("north/station7/*", 1)], duration=13)
            r.subscriber("sub2", [("north/station7/*", 1)], duration=13)
            r.publisher("pub1", self.FLOW, drain=8)
            time.sleep(1.5)
            os.kill(r.pid("sub1"), signal.SIGSTOP)
            time.sleep(7.0)                                   # bem acima de evict_after
            os.kill(r.pid("sub1"), signal.SIGCONT)
            erros = r.wait()

            # expulso passado evict_after: nem antes, nem muito depois
            m = re.search(r"expulsa: (\d+\.\d+) s sem confirmar", erros["broker"])
            self.assertIsNotNone(m, erros["broker"])
            self.assertTrue(2.0 <= float(m.group(1)) <= 2.5, m.group(1))

            pub = lines(f"{tmp}/pub1.log")
            s1 = lines(f"{tmp}/sub1.log")
            s2 = lines(f"{tmp}/sub2.log")
            # não entrega nada publicado depois de a sessão ser fechada
            # (expulso por volta de t=3,5 s; as publicações seguem até t=7 s)
            self.assertLess(len({m for _, m in pares(s1)}), 150)
            self.assertLessEqual(max(int(l[3]) for l in s1), 80)

            # independência: o outro subscritor recebe tudo, sem atraso
            self.assertEqual(set(pares(s2)), set(pares(pub)))
            t_pub = {(l[2], l[3]): int(l[0]) for l in pub}
            atraso = max(int(l[0]) - t_pub[(l[2], l[3])] for l in s2)
            self.assertLess(atraso, 1000, f"atraso máximo de {atraso} ms")


if __name__ == "__main__":
    unittest.main(verbosity=2)
