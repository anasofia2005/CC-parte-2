"""EventCast: fiabilidade sobre UDP.

Sender       janela deslizante com selective repeat (janela 1 = stop-and-wait)
Receiver     estado de receção de um salto: gera ack_seq e sack
RtoEstimator RTT suavizado e variância, como no TCP (RFC 6298)

EVENTCAST_WINDOW (1 a 32) altera a janela, para comparar com o stop-and-wait.
"""
import os
import threading
import time
from collections import deque

from eventcast import header as ev


def _window_from_env():
    try:
        w = int(os.environ.get("EVENTCAST_WINDOW", "16"))
    except ValueError:
        w = 16
    return max(1, min(32, w))      # o bitmap sack cobre 32 números de sequência


WINDOW = _window_from_env()
RTO_INITIAL = 0.2      # s
RTO_MIN = 0.05
RTO_MAX = 2.0
TICK = 0.05            # s: período de verificação de temporizadores
MAX_QUEUE = 10000      # publicações à espera de janela, por destinatário


class RtoEstimator:
    ALPHA, BETA, K = 1 / 8, 1 / 4, 4

    def __init__(self, initial=RTO_INITIAL, lo=RTO_MIN, hi=RTO_MAX):
        self.srtt = None
        self.rttvar = None
        self.rto = initial
        self._lo, self._hi = lo, hi

    def sample(self, r):
        if self.srtt is None:
            self.srtt, self.rttvar = r, r / 2
        else:
            self.rttvar = (1 - self.BETA) * self.rttvar + self.BETA * abs(self.srtt - r)
            self.srtt = (1 - self.ALPHA) * self.srtt + self.ALPHA * r
        self.rto = min(self._hi, max(self._lo,
                                     self.srtt + self.K * max(0.001, self.rttvar)))

    def backoff(self):
        self.rto = min(self._hi, self.rto * 2)


class _Entry:
    __slots__ = ("seq", "make", "dgram", "sent_at", "attempts", "rto")

    def __init__(self, seq, make):
        self.seq, self.make = seq, make
        self.dgram = None
        self.sent_at = 0.0
        self.attempts = 0
        self.rto = RTO_INITIAL


def _mark_retx(dgram):
    return dgram[:1] + bytes([dgram[1] | ev.FLAG_RETX]) + dgram[2:]


class Sender:
    """Emissor de um salto. `send(datagrama)` é quem escreve na rede.

    submit(make): `make(seq)` constrói o datagrama com o seq atribuído.
    É seguro chamar de várias threads.
    """

    def __init__(self, send, window=WINDOW, clock=time.monotonic,
                 max_queue=MAX_QUEUE):
        self._send = send
        self.window = max(1, min(32, window))
        self._clock = clock
        self._max_queue = max_queue
        self._lock = threading.Lock()
        self._seq = ev.SeqCounter()
        self._pending = {}              # seq -> _Entry enviados e por confirmar, por ordem
        self._queue = deque()           # ainda sem janela
        self._est = RtoEstimator()
        self._busy_since = None         # desde quando há algo por entregar
        self._last_ack = None
        self._closed = False
        self.stats = {"enviados": 0, "retx": 0, "confirmados": 0, "recusados": 0}

    @property
    def rto(self):
        return self._est.rto

    # ---- envio ---------------------------------------------------------------
    def submit(self, make):
        with self._lock:
            if self._closed or len(self._queue) >= self._max_queue:
                self.stats["recusados"] += 1
                return False
            if not self._pending and not self._queue:
                self._busy_since = self._clock()
            self._queue.append(_Entry(self._seq.next(), make))
            self._pump()
            return True

    def _pump(self):
        while self._queue:
            e = self._queue[0]
            base = next(iter(self._pending)) if self._pending else e.seq
            if ((e.seq - base) & ev.MASK32) >= self.window:
                break
            self._queue.popleft()
            e.dgram = e.make(e.seq)
            e.sent_at = self._clock()
            e.attempts = 1
            e.rto = self._est.rto
            self._pending[e.seq] = e
            self._send(e.dgram)
            self.stats["enviados"] += 1

    # ---- confirmações --------------------------------------------------------
    def on_ack(self, ack_seq, sack):
        with self._lock:
            now = self._clock()
            self._last_ack = now
            acked = [s for s in self._pending if ev.seq_lt(s, ack_seq)]
            for i in range(32):
                if (sack >> i) & 1:
                    s = ev.seq_add(ack_seq, 1 + i)
                    if s in self._pending:
                        acked.append(s)
            for s in acked:
                e = self._pending.pop(s)
                if e.attempts == 1:               # Karn: só mede o que não foi retransmitido
                    self._est.sample(now - e.sent_at)
                self.stats["confirmados"] += 1
            if not self._pending and not self._queue:
                self._busy_since = None
            self._pump()

    # ---- temporizadores ------------------------------------------------------
    def tick(self):
        """Retransmite só os datagramas cujo RTO expirou. Devolve quantos."""
        with self._lock:
            now = self._clock()
            expired = [e for e in self._pending.values()
                       if now - e.sent_at >= e.rto]
            if expired:
                self._est.backoff()
                for e in expired:
                    e.attempts += 1
                    e.sent_at = now
                    e.rto = self._est.rto
                    e.dgram = _mark_retx(e.dgram)
                    self._send(e.dgram)
                    self.stats["retx"] += 1
            return len(expired)

    # ---- estado --------------------------------------------------------------
    def idle(self):
        with self._lock:
            return not self._pending and not self._queue

    def backlog(self):
        with self._lock:
            return len(self._pending) + len(self._queue)

    def silence(self):
        """Segundos sem confirmar nada, havendo algo por entregar (0 se nada)."""
        with self._lock:
            if self._busy_since is None:
                return 0.0
            ref = max(t for t in (self._last_ack, self._busy_since)
                      if t is not None)
            return self._clock() - ref

    def should_evict(self, evict_after):
        return self.silence() >= evict_after > 0

    def clear(self):
        """Descarta o que estava em fila (subscritor expulso ou sessão fechada)."""
        with self._lock:
            self._pending.clear()
            self._queue.clear()
            self._busy_since = None
            self._closed = True


class Receiver:
    """Estado de receção de um salto: o que já chegou, para construir os ACK."""

    def __init__(self):
        self.next = 1               # próximo seq esperado
        self._ooo = set()           # recebidos à frente de `next`

    def on_data(self, seq):
        """Devolve (duplicado, ack_seq, sack), ou None se o seq está fora da
        janela que o bitmap consegue descrever (o datagrama é ignorado)."""
        if ev.seq_lt(seq, self.next):
            dup = True
        elif seq == self.next:
            dup = False
            self.next = ev.seq_add(self.next, 1)
            while self.next in self._ooo:
                self._ooo.discard(self.next)
                self.next = ev.seq_add(self.next, 1)
        else:
            if ((seq - self.next) & ev.MASK32) > 32:
                return None
            dup = seq in self._ooo
            self._ooo.add(seq)
        return dup, self.next, self._sack()

    def _sack(self):
        bits = 0
        for i in range(32):
            if ev.seq_add(self.next, 1 + i) in self._ooo:
                bits |= 1 << i
        return bits
