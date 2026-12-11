"""Entrega ponta a ponta (fase 1), sem perdas: vários publicadores -> broker -> subscritores.

Dois publicadores nunca partilham tópico, e o message_id recomeça em 1 em cada
fluxo: a publicação identifica-se pelo par (tópico, message_id). Verifica esse
par entre os registos, a seletividade dos filtros e a cópia única com filtros
sobrepostos.   Correr:  python3 test/test_entrega.py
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
                open(p, "w").write(text)
                return p

            # Tópicos disjuntos: o enunciado garante que dois publicadores nunca
            # partilham um tópico. pub3 publica para leste e ninguém o pediu.
            fluxos = {
                "pub1": "publish = north/station7/temperature qos=1 count=20 rate=20\n"
                        "publish = north/station7/humidity qos=2 count=10 rate=10\n",
                "pub2": "publish = south/station1/temperature qos=1 count=12 rate=20\n",
                "pub3": "publish = east/station3/pm25 qos=2 count=8 rate=10\n",
            }
            confs = {
                "broker": conf("broker", f"bind = 127.0.0.1\ncontrol_port = {cp}\n"
                                         f"data_port = {dp}\nduration = 10\n"
                                         "evict_after = 5\n"),
                "sub1": conf("sub1", bc + f"log = {tmp}/sub1.log\nduration = 6\n"
                             "subscribe = north/station7/* qos=1\n"
                             "subscribe = north/station7/temperature qos=1\n"),
                "sub2": conf("sub2", bc + f"log = {tmp}/sub2.log\nduration = 6\n"
                             "subscribe = north/station7/humidity qos=2\n"),
                "sub3": conf("sub3", bc + f"log = {tmp}/sub3.log\nduration = 6\n"
                             "subscribe = south/* qos=1\n"),
            }
            for name, pubs in fluxos.items():
                confs[name] = conf(name, bc + f"log = {tmp}/{name}.log\n"
                                    "start_after = 1\ndrain = 2\n" + pubs)
            ms_antes = int(time.time() * 1000)
            procs = {}
            ordem = (("broker", "broker"), ("sub1", "subscriber"),
                     ("sub2", "subscriber"), ("sub3", "subscriber"),
                     ("pub1", "publisher"), ("pub2", "publisher"),
                     ("pub3", "publisher"))
            for name, role in ordem:
                procs[name] = subprocess.Popen(
                    [sys.executable, MAIN, role, "--id", name,
                     "--config", confs[name]],
                    stderr=subprocess.PIPE, text=True)
            erros = {n: p.communicate(timeout=30)[1] for n, p in procs.items()}
            ms_depois = int(time.time() * 1000)
            for n, p in procs.items():
                self.assertEqual(p.returncode, 0, f"{n}: {erros[n]}")

            pubs = {n: lines(f"{tmp}/{n}.log") for n in fluxos}
            self.assertEqual(len(pubs["pub1"]), 30)
            self.assertEqual(len(pubs["pub2"]), 12)
            self.assertEqual(len(pubs["pub3"]), 8)
            for nome, linhas_pub in pubs.items():
                self.assertTrue(all(l[1] == nome for l in linhas_pub))

            # (tópico, message_id) é único no conjunto; o message_id sozinho não é
            ref = {(l[2], l[3]) for linhas_pub in pubs.values() for l in linhas_pub}
            self.assertEqual(len(ref), 50)
            ids = [l[3] for linhas_pub in pubs.values() for l in linhas_pub]
            self.assertGreater(len(ids), len(set(ids)))

            def chaves(nome):
                return {(l[2], l[3]) for l in lines(f"{tmp}/{nome}.log")}

            todos = []
            for nome in ("pub1", "pub2", "pub3", "sub1", "sub2", "sub3"):
                todos.extend(lines(f"{tmp}/{nome}.log"))
            # formato: <timestamp_ms> <id> <topico> <message_id>
            for l in todos:
                self.assertEqual(len(l), 4)
                self.assertTrue(ms_antes <= int(l[0]) <= ms_depois)

            s1 = lines(f"{tmp}/sub1.log")             # filtros sobrepostos, só o norte
            norte = {r for r in ref if r[0].startswith("north/")}
            self.assertEqual(len(s1), len(norte), erros["broker"])
            self.assertEqual(chaves("sub1"), norte)   # tudo do pub1, uma vez
            self.assertTrue(all(l[1] == "sub1" for l in s1))

            s2 = lines(f"{tmp}/sub2.log")             # só humidity do pub1
            self.assertEqual(len(s2), 10)
            self.assertTrue(all(l[2] == "north/station7/humidity" for l in s2))
            self.assertEqual(chaves("sub2"),
                             {r for r in ref if r[0].endswith("humidity")})

            s3 = lines(f"{tmp}/sub3.log")             # só o sul, do pub2
            sul = {r for r in ref if r[0].startswith("south/")}
            self.assertEqual(chaves("sub3"), sul)
            self.assertEqual(len(s3), len(sul))
            self.assertTrue(all(l[1] == "sub3" for l in s3))

            leste = {r for r in ref if r[0].startswith("east/")}
            self.assertEqual(len(leste), 8)
            for nome in ("sub1", "sub2", "sub3"):
                self.assertTrue(chaves(nome).isdisjoint(leste))


if __name__ == "__main__":
    unittest.main(verbosity=2)
