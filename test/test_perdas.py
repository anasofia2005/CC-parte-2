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
    """Um broker, N subscritores e vários publicadores, todos como processos reais.

    Cada publicador tem os seus tópicos (não os partilha com os outros). O par
    (tópico, message_id) identifica a publicação em todos os registos.
    """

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

    def close(self):
        """Termina o que ainda estiver vivo (um teste que falha a meio)."""
        for p in self.procs.values():
            if p.poll() is None:
                p.terminate()
        for p in self.procs.values():
            try:
                p.wait(timeout=5)
            except subprocess.TimeoutExpired:
                p.kill()
                p.wait(timeout=5)


def pares(linhas):
    """(tópico, message_id): o message_id repete-se entre publicadores."""
    return [(l[2], l[3]) for l in linhas]


def juntar(tmp, nomes):
    linhas = []
    for nome in nomes:
        linhas.extend(lines(f"{tmp}/{nome}.log"))
    return linhas


class TestPerdas(unittest.TestCase):
    def cenario_com_perda(self, env, count):
        extra = max(10, count // 5)
        with tempfile.TemporaryDirectory() as tmp:
            r = Rede(tmp, env=dict(EVENTCAST_LOSS="0.15", EVENTCAST_SEED="7", **env),
                     broker_dur=24)
            # um subscritor pede os dois tópicos; cada um vem de um publicador
            r.subscriber("sub1", [("north/*", 1), ("south/*", 1)], duration=18)
            r.publisher("pub1", [("north/station7/temperature", 1, count, 50)],
                        drain=12)
            r.publisher("pub2", [("south/station1/humidity", 1, extra, 20)],
                        drain=12)
            erros = r.wait()
            pub1 = lines(f"{tmp}/pub1.log")
            pub2 = lines(f"{tmp}/pub2.log")
            pub = pub1 + pub2
            sub = lines(f"{tmp}/sub1.log")
            self.assertEqual(len(pub1), count)
            self.assertEqual(len(pub2), extra)
            self.assertTrue(all(l[1] == "pub1" for l in pub1))
            self.assertTrue(all(l[1] == "pub2" for l in pub2))
            # os message_id coincidem; o par com o tópico é que distingue
            self.assertTrue(set(l[3] for l in pub1) & set(l[3] for l in pub2))
            self.assertEqual(len({(l[2], l[3]) for l in pub}), count + extra)
            # G1: chegam todas, dos dois publicadores...
            self.assertEqual(set(pares(sub)), set(pares(pub)), erros["broker"])
            # ...e, numa rede que perde pacotes, alguma fica registada duas vezes
            self.assertGreater(len(sub), len(set(pares(sub))),
                               "G1 sem duplicados: estaria a eliminá-los")
            # houve retransmissões, e os dois publicadores confirmaram tudo
            self.assertRegex(erros["pub1"], r"retransmitidos=[1-9]")
            self.assertIn("por confirmar=0", erros["pub1"])
            self.assertIn("por confirmar=0", erros["pub2"])
            return erros

    def test_g1_sob_perda_janela_16(self):
        self.cenario_com_perda({}, count=100)

    def test_g1_sob_perda_stop_and_wait(self):
        # com um só datagrama em trânsito cada perda custa um RTO: menos carga
        self.cenario_com_perda({"EVENTCAST_WINDOW": "1"}, count=40)


class TestSubscritorParado(unittest.TestCase):
    # pub1: de t=1 a t=7. pub2: outro tópico, no mesmo intervalo.
    FLOW = [("north/station7/temperature", 1, 150, 25)]
    FLOW2 = [("south/station2/temperature", 1, 40, 10)]
    FILTROS = [("north/*", 1), ("south/*", 1)]

    def setUp(self):
        if not hasattr(signal, "SIGSTOP"):
            self.skipTest("SIGSTOP só existe no Linux, onde corre o CORE")

    def test_parado_menos_que_evict_after_recebe_tudo(self):
        with tempfile.TemporaryDirectory() as tmp:
            r = Rede(tmp, evict_after=5)
            try:
                r.subscriber("sub1", self.FILTROS, duration=13)
                r.publisher("pub1", self.FLOW, drain=8)
                r.publisher("pub2", self.FLOW2, drain=8)
                time.sleep(1.5)
                os.kill(r.pid("sub1"), signal.SIGSTOP)
                time.sleep(2.0)                               # 2 s < evict_after
                os.kill(r.pid("sub1"), signal.SIGCONT)
                erros = r.wait()
            finally:
                r.close()
            self.assertNotIn("expulsa", erros["broker"])
            pub = juntar(tmp, ("pub1", "pub2"))
            self.assertEqual(set(pares(lines(f"{tmp}/sub1.log"))), set(pares(pub)))

    def test_parado_mais_que_evict_after_e_expulso_a_tempo(self):
        with tempfile.TemporaryDirectory() as tmp:
            r = Rede(tmp, evict_after=2)
            try:
                r.subscriber("sub1", self.FILTROS, duration=13)
                r.subscriber("sub2", self.FILTROS, duration=13)
                r.publisher("pub1", self.FLOW, drain=8)
                r.publisher("pub2", self.FLOW2, drain=8)
                time.sleep(1.5)
                os.kill(r.pid("sub1"), signal.SIGSTOP)
                time.sleep(7.0)                               # bem acima de evict_after
                os.kill(r.pid("sub1"), signal.SIGCONT)
                erros = r.wait()
            finally:
                r.close()

            # expulso passado evict_after: nem antes, nem muito depois
            m = re.search(r"expulsa: (\d+\.\d+) s sem confirmar", erros["broker"])
            self.assertIsNotNone(m, erros["broker"])
            self.assertTrue(2.0 <= float(m.group(1)) <= 2.5, m.group(1))

            pub = juntar(tmp, ("pub1", "pub2"))
            s1 = lines(f"{tmp}/sub1.log")
            s2 = lines(f"{tmp}/sub2.log")
            norte = [l for l in s1 if l[2] == "north/station7/temperature"]
            # não entrega o fluxo do pub1 publicado depois de a sessão ser fechada
            # (expulso por volta de t=3,5 s; as publicações seguem até t=7 s)
            self.assertLess(len({l[3] for l in norte}), 150)
            self.assertLessEqual(max(int(l[3]) for l in norte), 80)

            # independência: o outro subscritor recebe os dois publicadores, sem atraso
            self.assertEqual(set(pares(s2)), set(pares(pub)))
            t_pub = {(l[2], l[3]): int(l[0]) for l in pub}
            atraso = max(int(l[0]) - t_pub[(l[2], l[3])] for l in s2)
            self.assertLess(atraso, 1000, f"atraso máximo de {atraso} ms")


if __name__ == "__main__":
    unittest.main(verbosity=2)
