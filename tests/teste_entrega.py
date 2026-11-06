"""Entrega ponta a ponta (fase 1), sem perdas: publicador -> broker -> subscritores.

Verifica: o registo dos subscritores bate com o do publicador, seletividade dos
filtros e cópia única com filtros sobrepostos.   Correr:  python3 tests/test_entrega.py
"""
import os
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


class TestEntrega(unittest.TestCase):
    def test_fanout_seletividade_copia_unica(self):
        with tempfile.TemporaryDirectory() as tmp:
            cp, dp = free_port(socket.SOCK_STREAM), free_port(socket.SOCK_DGRAM)
            bc = f"broker_control = 127.0.0.1:{cp}\n"

            def conf(name, text):
                p = os.path.join(tmp, name + ".conf")
                with open(p, "w") as f:
                    f.write(text)
                return p

            confs = {
                "broker": conf("broker", f"bind = 127.0.0.1\ncontrol_port = {cp}\n"
                                         f"data_port = {dp}\nduration = 9\n"
                                         "evict_after = 5\n"),
                "sub1": conf("sub1", bc + f"log = {tmp}/sub1.log\nduration = 5\n"
                             "subscribe = north/station7/* qos=1\n"
                             "subscribe = north/station7/temperature qos=1\n"),
                "sub2": conf("sub2", bc + f"log = {tmp}/sub2.log\nduration = 5\n"
                             "subscribe = north/station7/humidity qos=2\n"),
                "sub3": conf("sub3", bc + f"log = {tmp}/sub3.log\nduration = 5\n"
                             "subscribe = south/* qos=1\n"),
                "pub1": conf("pub1", bc + f"log = {tmp}/pub1.log\n"
                             "start_after = 1\ndrain = 0\n"
                             "publish = north/station7/temperature qos=1 count=20 rate=20\n"
                             "publish = north/station7/humidity qos=2 count=10 rate=10\n"),
            }
            ms_antes = int(time.time() * 1000)
            procs = {}
            for name, role in (("broker", "broker"), ("sub1", "subscriber"),
                               ("sub2", "subscriber"), ("sub3", "subscriber"),
                               ("pub1", "publisher")):
                procs[name] = subprocess.Popen(
                    [sys.executable, MAIN, role, "--id", name,
                     "--config", confs[name]],
                    stderr=subprocess.PIPE, text=True)
            erros = {n: p.communicate(timeout=30)[1] for n, p in procs.items()}
            ms_depois = int(time.time() * 1000)
            for n, p in procs.items():
                self.assertEqual(p.returncode, 0, f"{n}: {erros[n]}")

            pub = lines(f"{tmp}/pub1.log")
            self.assertEqual(len(pub), 30)
            ref = {(l[2], l[3]) for l in pub}
            self.assertEqual(len(ref), 30)

            # formato: <timestamp_ms> <id> <topico> <message_id>
            for l in pub + lines(f"{tmp}/sub1.log"):
                self.assertEqual(len(l), 4)
                self.assertTrue(ms_antes <= int(l[0]) <= ms_depois)

            s1 = lines(f"{tmp}/sub1.log")             # filtros sobrepostos
            self.assertEqual(len(s1), 30, erros["broker"])
            self.assertEqual({(l[2], l[3]) for l in s1}, ref)   # tudo, uma vez
            self.assertTrue(all(l[1] == "sub1" for l in s1))

            s2 = lines(f"{tmp}/sub2.log")             # só humidity
            self.assertEqual(len(s2), 10)
            self.assertTrue(all(l[2] == "north/station7/humidity" for l in s2))
            self.assertEqual({(l[2], l[3]) for l in s2},
                             {r for r in ref if r[0].endswith("humidity")})

            self.assertEqual(lines(f"{tmp}/sub3.log"), [])     # nada pedido


if __name__ == "__main__":
    unittest.main(verbosity=2)