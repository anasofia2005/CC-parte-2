"""Testes do mecanismo de fiabilidade com relógio simulado (sem rede, sem esperas).

Correr:  python3 tests/test_fiabilidade.py
"""
import os
import random
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                "..", "src"))
from eventcast import header as ev  # noqa: E402
from eventcast.reliability import Receiver, RtoEstimator, Sender  # noqa: E402


class Relogio:
    def __init__(self):
        self.t = 0.0

    def __call__(self):
        return self.t

    def avancar(self, dt):
        self.t += dt


def novo(window, **kw):
    enviados, clock = [], Relogio()
    return Sender(enviados.append, window=window, clock=clock, **kw), enviados, clock


def msg(mid=1):
    return lambda seq: ev.pack_data(1, seq, mid, "a/b/c", b"x", qos=1)


def seqs(enviados):
    return [ev.parse(d).seq for d in enviados]


class TestStopAndWait(unittest.TestCase):
    def test_um_em_transito(self):
        s, env, _ = novo(1)
        for i in range(3):
            s.submit(msg(i + 1))
        self.assertEqual(seqs(env), [1])               # só o primeiro segue
        s.on_ack(2, 0)
        self.assertEqual(seqs(env), [1, 2])            # o ACK liberta o seguinte
        s.on_ack(3, 0)
        self.assertEqual(seqs(env), [1, 2, 3])
        s.on_ack(4, 0)
        self.assertTrue(s.idle())


class TestJanela(unittest.TestCase):
    def test_janela_limita_e_desliza(self):
        s, env, _ = novo(4)
        for i in range(6):
            s.submit(msg(i + 1))
        self.assertEqual(seqs(env), [1, 2, 3, 4])      # 5 e 6 esperam
        s.on_ack(3, 0)                                 # 1 e 2 confirmados
        self.assertEqual(seqs(env), [1, 2, 3, 4, 5, 6])

    def test_retransmissao_seletiva(self):
        s, env, clock = novo(4)
        for i in range(4):
            s.submit(msg(i + 1))
        s.on_ack(2, 0b11)                              # 1 chegou; 3 e 4 chegaram; 2 não
        n = len(env)
        clock.avancar(0.25)                            # passa o RTO inicial (0,2 s)
        self.assertEqual(s.tick(), 1)
        novos = env[n:]
        self.assertEqual(seqs(novos), [2])             # só o que se perdeu
        self.assertTrue(ev.parse(novos[0]).retx)       # marcado como retransmissão
        self.assertFalse(ev.parse(env[1]).retx)        # o original não

    def test_nada_a_retransmitir_antes_do_rto(self):
        s, env, clock = novo(4)
        s.submit(msg())
        clock.avancar(0.1)
        self.assertEqual(s.tick(), 0)
        self.assertEqual(len(env), 1)


class TestTemporizadores(unittest.TestCase):
    def test_backoff_duplica_ate_ao_teto(self):
        s, env, clock = novo(1)
        s.submit(msg())
        esperados = [0.2, 0.4, 0.8, 1.6, 2.0, 2.0]
        for rto in esperados:
            clock.avancar(rto - 0.02)
            self.assertEqual(s.tick(), 0)              # ainda não expirou
            clock.avancar(0.021)
            self.assertEqual(s.tick(), 1)              # expirou ao fim de ~rto

    def test_rto_adapta_ao_rtt(self):
        s, _, clock = novo(1)
        s.submit(msg())
        clock.avancar(0.02)
        s.on_ack(2, 0)
        self.assertLess(s.rto, 0.2)                    # RTT de 20 ms baixa o RTO
        self.assertGreaterEqual(s.rto, 0.05)

    def test_karn_nao_mede_retransmitidos(self):
        s, _, clock = novo(1)
        s.submit(msg())
        clock.avancar(0.25)
        s.tick()                                       # retransmite
        clock.avancar(0.01)
        s.on_ack(2, 0)
        self.assertIsNone(s._est.srtt)                 # sem amostra de RTT

    def test_estimador_rfc6298(self):
        e = RtoEstimator()
        e.sample(0.1)
        self.assertAlmostEqual(e.srtt, 0.1)
        self.assertAlmostEqual(e.rto, 0.1 + 4 * 0.05)  # SRTT + 4*RTTVAR


class TestExpulsao(unittest.TestCase):
    def test_expulsa_so_depois_de_evict_after(self):
        s, _, clock = novo(4)
        s.submit(msg())
        clock.avancar(4.9)
        self.assertFalse(s.should_evict(5))            # nem antes
        clock.avancar(0.2)
        self.assertTrue(s.should_evict(5))

    def test_ack_reinicia_a_contagem(self):
        s, _, clock = novo(4)
        s.submit(msg())
        clock.avancar(4)
        s.on_ack(1, 0)                                 # confirma "nada", mas está vivo
        clock.avancar(4)
        self.assertFalse(s.should_evict(5))

    def test_sem_nada_por_entregar_nao_expulsa(self):
        s, _, clock = novo(4)
        clock.avancar(1000)
        self.assertFalse(s.should_evict(5))
        s.submit(msg())                                # a contagem começa aqui
        self.assertFalse(s.should_evict(5))

    def test_clear_descarta_a_fila(self):
        s, env, _ = novo(1)
        for i in range(3):
            s.submit(msg(i + 1))
        s.clear()
        self.assertTrue(s.idle())
        self.assertFalse(s.submit(msg()))              # já não aceita nada

    def test_fila_limitada(self):
        s, _, _ = novo(1, max_queue=2)
        resultados = [s.submit(msg(i)) for i in range(4)]
        self.assertEqual(resultados, [True, True, True, False])
        self.assertEqual(s.stats["recusados"], 1)


class TestReceiver(unittest.TestCase):
    def test_em_ordem(self):
        r = Receiver()
        self.assertEqual(r.on_data(1), (False, 2, 0))
        self.assertEqual(r.on_data(2), (False, 3, 0))

    def test_fora_de_ordem_e_sack(self):
        r = Receiver()
        r.on_data(1)
        self.assertEqual(r.on_data(3), (False, 2, 0b1))
        self.assertEqual(r.on_data(4), (False, 2, 0b11))
        self.assertEqual(r.on_data(2), (False, 5, 0))   # o buraco fechou

    def test_duplicado_e_confirmado(self):
        r = Receiver()
        r.on_data(1)
        self.assertEqual(r.on_data(1), (True, 2, 0))    # duplicado, mas há ACK

    def test_fora_da_janela_do_bitmap(self):
        r = Receiver()
        r.on_data(1)                                    # next = 2
        self.assertIsNotNone(r.on_data(34))             # 2 + 32: último bit
        self.assertIsNone(r.on_data(35))                # 2 + 33: não cabe

    def test_volta_do_seq(self):
        r = Receiver()
        r.next = 0xFFFFFFFE
        self.assertEqual(r.on_data(0xFFFFFFFE), (False, 0xFFFFFFFF, 0))
        self.assertEqual(r.on_data(1), (False, 0xFFFFFFFF, 0b10))   # 0 em falta
        self.assertEqual(r.on_data(0xFFFFFFFF), (False, 0, 0b1))
        self.assertEqual(r.on_data(0), (False, 2, 0))

    def test_emissor_com_volta(self):
        s, env, _ = novo(2)
        s._seq._n = 0xFFFFFFFD
        for i in range(4):
            s.submit(msg(i + 1))
        self.assertEqual(seqs(env), [0xFFFFFFFE, 0xFFFFFFFF])
        s.on_ack(0, 0)                                  # confirma os dois primeiros
        self.assertEqual(seqs(env), [0xFFFFFFFE, 0xFFFFFFFF, 0, 1])
        s.on_ack(2, 0)
        self.assertTrue(s.idle())


class TestSimulacaoComPerdas(unittest.TestCase):
    """Emissor + recetor ligados por um canal que perde datagramas e ACK."""

    def simular(self, window, perda, n=200, seed=1):
        rng = random.Random(seed)
        clock, rx, acks, recebidos = Relogio(), Receiver(), [], []

        def canal(d):
            if rng.random() < perda:
                return
            p = ev.parse(d)
            recebidos.append(p.message_id)              # G1: regista tudo
            res = rx.on_data(p.seq)
            if res and rng.random() >= perda:
                acks.append(res[1:])

        s = Sender(canal, window=window, clock=clock)
        for mid in range(1, n + 1):
            s.submit(msg(mid))
        passos = 0
        while not s.idle():
            for a, k in acks:
                s.on_ack(a, k)
            acks.clear()
            clock.avancar(0.05)
            s.tick()
            passos += 1
            self.assertLess(passos, 200000, "não convergiu")
        return s, recebidos

    def verificar(self, window, perda):
        s, recebidos = self.simular(window, perda)
        self.assertEqual(set(recebidos), set(range(1, 201)))   # chegou tudo
        self.assertGreater(s.stats["retx"], 0)                 # e houve retransmissões
        self.assertGreater(len(recebidos), 200)                # G1: houve repetidos
        return s

    def test_stop_and_wait_30_por_cento(self):
        self.verificar(1, 0.30)

    def test_janela_16_30_por_cento(self):
        self.verificar(16, 0.30)

    def test_janela_32_50_por_cento(self):
        self.verificar(32, 0.50)

    def test_sem_perdas_nao_retransmite(self):
        s, recebidos = self.simular(16, 0.0)
        self.assertEqual(s.stats["retx"], 0)
        self.assertEqual(len(recebidos), 200)

    def test_dois_publicadores_message_id_repete(self):
        """Dois emissores, cada um com a sua sessão. O message_id recomeça em 1
        nos dois; o que os distingue neste salto é o session_id, não o id."""
        clock, acks = Relogio(), []
        recebidos = []

        def canal(d):
            p = ev.parse(d)
            recebidos.append((p.session_id, p.message_id, p.topic))
            acks.append((p.session_id, p.seq + 1))

        s1 = Sender(canal, window=4, clock=clock)
        s2 = Sender(canal, window=4, clock=clock)
        for mid in range(1, 6):
            s1.submit(lambda seq, mid=mid: ev.pack_data(1, seq, mid, "a/b/c", b"x"))
            s2.submit(lambda seq, mid=mid: ev.pack_data(2, seq, mid, "d/e/f", b"y"))
        emissores = {1: s1, 2: s2}
        passos = 0
        while not (s1.idle() and s2.idle()):
            for sid, a in acks:
                emissores[sid].on_ack(a, 0)
            acks.clear()
            clock.avancar(0.05)
            s1.tick()
            s2.tick()
            passos += 1
            self.assertLess(passos, 1000, "não convergiu")
        self.assertEqual(sorted((m, t) for sid, m, t in recebidos if sid == 1),
                         [(1, "a/b/c"), (2, "a/b/c"), (3, "a/b/c"), (4, "a/b/c"), (5, "a/b/c")])
        self.assertEqual(sorted((m, t) for sid, m, t in recebidos if sid == 2),
                         [(1, "d/e/f"), (2, "d/e/f"), (3, "d/e/f"), (4, "d/e/f"), (5, "d/e/f")])


if __name__ == "__main__":
    unittest.main(verbosity=2)
