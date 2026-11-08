"""SubControl: cabeçalho binário e corpos das mensagens (big-endian).

Cabeçalho (4 bytes): type(1) flags(1) length(2)
"""
import struct

# ---- tipos de mensagem -------------------------------------------------------
HELLO, HELLO_ACK, REGISTER, SUBSCRIBE, UNSUBSCRIBE = 1, 2, 3, 4, 5
REQ_ACK, BYE, BYE_ACK, ROUTE_ADD, ROUTE_DEL = 6, 7, 8, 9, 10
KNOWN_TYPES = {HELLO, HELLO_ACK, REGISTER, SUBSCRIBE, UNSUBSCRIBE,
               REQ_ACK, BYE, BYE_ACK, ROUTE_ADD, ROUTE_DEL}

# ---- papéis, estados e motivos ----------------------------------------------
ROLE_PUBLISHER, ROLE_SUBSCRIBER, ROLE_BROKER = 1, 2, 3
STATUS_OK, STATUS_ERROR = 0, 1
BYE_NORMAL, BYE_EVICTED = 0, 1

HEADER = struct.Struct("!BBH")
HEADER_SIZE = HEADER.size          # 4
MAX_BODY = 1024                    # corpo máximo aceite; acima disto o recetor fecha


class ProtocolError(Exception):
    """Mensagem malformada ou fora do protocolo."""


# ---- cabeçalho ---------------------------------------------------------------
def pack_msg(msg_type, body=b"", flags=0):
    if len(body) > MAX_BODY:
        raise ValueError("corpo demasiado grande")
    return HEADER.pack(msg_type, flags, len(body)) + body


def unpack_header(data):
    """Devolve (type, flags, length). Valida tipo e tamanho."""
    if len(data) != HEADER_SIZE:
        raise ProtocolError("cabeçalho truncado")
    msg_type, flags, length = HEADER.unpack(data)
    if msg_type not in KNOWN_TYPES:
        raise ProtocolError(f"tipo desconhecido: {msg_type}")
    if length > MAX_BODY:
        raise ProtocolError(f"length {length} acima do máximo")
    return msg_type, flags, length


# ---- auxiliares de strings ---------------------------------------------------
def _enc(text):
    raw = text.encode("utf-8")
    if len(raw) > 255:
        raise ValueError("texto com mais de 255 bytes")
    return raw


def _dec(raw):
    try:
        return raw.decode("utf-8")
    except UnicodeDecodeError:
        raise ProtocolError("texto não é UTF-8 válido")


def _need(body, fixed):
    if len(body) < fixed:
        raise ProtocolError("corpo truncado")


def _tail_string(body, off, n):
    """Lê n bytes a partir de off; o corpo tem de acabar aí."""
    if len(body) != off + n:
        raise ProtocolError("tamanho do texto incoerente com o corpo")
    return _dec(body[off:off + n])


# ---- HELLO: role(1) udp_port(2) id_len(1) id ---------------------------------
def pack_hello(role, udp_port, node_id):
    raw = _enc(node_id)
    return struct.pack("!BHB", role, udp_port, len(raw)) + raw


def unpack_hello(body):
    _need(body, 4)
    role, udp_port, id_len = struct.unpack("!BHB", body[:4])
    if role not in (ROLE_PUBLISHER, ROLE_SUBSCRIBER, ROLE_BROKER):
        raise ProtocolError(f"role inválido: {role}")
    return role, udp_port, _tail_string(body, 4, id_len)


# ---- HELLO_ACK: status(1) session_id(4) data_port(2) -------------------------
def pack_hello_ack(status, session_id, data_port):
    return struct.pack("!BIH", status, session_id, data_port)


def unpack_hello_ack(body):
    if len(body) != 7:
        raise ProtocolError("HELLO_ACK com tamanho errado")
    return struct.unpack("!BIH", body)


# ---- REGISTER: req_id(2) qos(1) topic_len(1) topic ---------------------------
def pack_register(req_id, qos, topic):
    raw = _enc(topic)
    return struct.pack("!HBB", req_id, qos, len(raw)) + raw


def unpack_register(body):
    _need(body, 4)
    req_id, qos, n = struct.unpack("!HBB", body[:4])
    return req_id, qos, _tail_string(body, 4, n)


# ---- SUBSCRIBE: req_id(2) qos(1) filter_len(1) filter ------------------------
def pack_subscribe(req_id, qos, flt):
    raw = _enc(flt)
    return struct.pack("!HBB", req_id, qos, len(raw)) + raw


def unpack_subscribe(body):
    _need(body, 4)
    req_id, qos, n = struct.unpack("!HBB", body[:4])
    return req_id, qos, _tail_string(body, 4, n)


# ---- UNSUBSCRIBE: req_id(2) filter_len(1) filter -----------------------------
def pack_unsubscribe(req_id, flt):
    raw = _enc(flt)
    return struct.pack("!HB", req_id, len(raw)) + raw


def unpack_unsubscribe(body):
    _need(body, 3)
    req_id, n = struct.unpack("!HB", body[:3])
    return req_id, _tail_string(body, 3, n)


# ---- REQ_ACK: req_id(2) status(1) --------------------------------------------
def pack_req_ack(req_id, status):
    return struct.pack("!HB", req_id, status)


def unpack_req_ack(body):
    if len(body) != 3:
        raise ProtocolError("REQ_ACK com tamanho errado")
    return struct.unpack("!HB", body)


# ---- BYE: reason(1); BYE_ACK: vazio ------------------------------------------
def pack_bye(reason=BYE_NORMAL):
    return struct.pack("!B", reason)


def unpack_bye(body):
    if len(body) != 1:
        raise ProtocolError("BYE com tamanho errado")
    return body[0]
