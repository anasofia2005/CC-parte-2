"""EventCast: cabeçalhos binários do plano de dados (UDP), em big-endian.

DATA (17 bytes + topic + payload):
    type(1) flags(1) session_id(4) seq(4) message_id(4) topic_len(1) payload_len(2)
ACK (14 bytes):
    type(1) flags(1) session_id(4) ack_seq(4) sack(4)

flags (DATA): bits 0-1 = qos (1 ou 2); bit 2 = retransmissão; bit 3 = encaminhado
"""
import struct
import threading
from typing import NamedTuple

TYPE_DATA, TYPE_ACK = 1, 2
FLAG_QOS_MASK = 0x03
FLAG_RETX = 0x04
FLAG_FWD = 0x08

DATA_HDR = struct.Struct("!BBIIIBH")
ACK_MSG = struct.Struct("!BBIII")
DATA_HDR_SIZE = DATA_HDR.size      # 17
ACK_SIZE = ACK_MSG.size            # 14
MAX_PAYLOAD = 1200                 # evita fragmentação IP
MASK32 = 0xFFFFFFFF


class DatagramError(Exception):
    """Datagrama truncado ou inválido: o recetor descarta-o em silêncio."""


class Data(NamedTuple):
    flags: int
    session_id: int
    seq: int
    message_id: int
    topic: str
    payload: bytes

    @property
    def qos(self):
        return self.flags & FLAG_QOS_MASK

    @property
    def retx(self):
        return bool(self.flags & FLAG_RETX)

    @property
    def fwd(self):
        return bool(self.flags & FLAG_FWD)


class Ack(NamedTuple):
    session_id: int
    ack_seq: int
    sack: int


# ---- construção --------------------------------------------------------------
def pack_data(session_id, seq, message_id, topic, payload=b"", qos=1,
              retx=False, fwd=False):
    raw_topic = topic.encode("utf-8")
    if len(raw_topic) > 255:
        raise ValueError("tópico com mais de 255 bytes")
    if len(payload) > MAX_PAYLOAD:
        raise ValueError("payload demasiado grande")
    if qos not in (1, 2):
        raise ValueError("qos tem de ser 1 ou 2")
    flags = qos | (FLAG_RETX if retx else 0) | (FLAG_FWD if fwd else 0)
    hdr = DATA_HDR.pack(TYPE_DATA, flags, session_id, seq & MASK32,
                        message_id, len(raw_topic), len(payload))
    return hdr + raw_topic + payload


def pack_ack(session_id, ack_seq, sack=0):
    return ACK_MSG.pack(TYPE_ACK, 0, session_id, ack_seq & MASK32, sack)


# ---- interpretação -----------------------------------------------------------
def parse(datagram):
    """Devolve Data ou Ack; lança DatagramError se o datagrama for inválido."""
    if not datagram:
        raise DatagramError("datagrama vazio")
    t = datagram[0]
    if t == TYPE_DATA:
        if len(datagram) < DATA_HDR_SIZE:
            raise DatagramError("cabeçalho DATA truncado")
        (_, flags, sid, seq, mid, tlen, plen) = DATA_HDR.unpack(
            datagram[:DATA_HDR_SIZE])
        if len(datagram) != DATA_HDR_SIZE + tlen + plen:
            raise DatagramError("tamanho incoerente com topic_len/payload_len")
        if (flags & FLAG_QOS_MASK) not in (1, 2):
            raise DatagramError("qos inválido")
        try:
            topic = datagram[DATA_HDR_SIZE:DATA_HDR_SIZE + tlen].decode("utf-8")
        except UnicodeDecodeError:
            raise DatagramError("tópico não é UTF-8")
        return Data(flags, sid, seq, mid, topic,
                    datagram[DATA_HDR_SIZE + tlen:])
    if t == TYPE_ACK:
        if len(datagram) != ACK_SIZE:
            raise DatagramError("ACK com tamanho errado")
        _, _, sid, ack_seq, sack = ACK_MSG.unpack(datagram)
        return Ack(sid, ack_seq, sack)
    raise DatagramError(f"tipo desconhecido: {t}")


# ---- números de sequência (32 bits, com volta) --------------------------------
def seq_add(a, n):
    """a + n em aritmética modular de 32 bits."""
    return (a + n) & MASK32


def seq_lt(a, b):
    """a < b em aritmética modular de 32 bits."""
    return a != b and ((b - a) & MASK32) < 0x80000000


class SeqCounter:
    """Gerador thread-safe de números de sequência: 1, 2, 3, ... e, depois de
    2^32 - 1, volta a 0 (a aritmética é módulo 2^32, como no TCP)."""

    def __init__(self):
        self._n = 0
        self._lock = threading.Lock()

    def next(self):
        with self._lock:
            self._n = (self._n + 1) & MASK32
            return self._n
