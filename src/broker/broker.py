import random
import socket
import sys
import threading
import time

from subcontrol import header as h
from subcontrol.framing import ConnectionClosed, recv_msg, send_msg

HANDSHAKE_TIMEOUT = 5.0     # s para o cliente enviar o HELLO
ROLE_NAMES = {h.ROLE_PUBLISHER: "publisher", h.ROLE_SUBSCRIBER: "subscriber",
              h.ROLE_BROKER: "broker"}


class ClientSession:
    def __init__(self, session_id, role, node_id, ip, udp_port, conn):
        self.session_id = session_id
        self.role = role
        self.node_id = node_id
        self.ip = ip
        self.udp_port = udp_port
        self.conn = conn
        self.topics = {}     # publicador: tópico -> qos
        self.filters = {}    # subscritor: filtro -> qos


class Broker:
    def __init__(self, node_id, cfg):
        self.node_id = node_id
        self.bind = cfg.text("bind")
        self.control_port = cfg.integer("control_port")
        self.data_port = cfg.integer("data_port")
        self.duration = cfg.number("duration")
        self.sessions = {}
        self.lock = threading.Lock()

    def log(self, msg):
        print(f"[broker {self.node_id}] {msg}", file=sys.stderr, flush=True)

    # ---- sessões -------------------------------------------------------------
    def _new_session(self, role, node_id, ip, udp_port, conn):
        with self.lock:
            while True:
                sid = random.getrandbits(32)
                if sid and sid not in self.sessions:
                    break
            s = ClientSession(sid, role, node_id, ip, udp_port, conn)
            self.sessions[sid] = s
        return s

    def _drop(self, s):
        with self.lock:
            self.sessions.pop(s.session_id, None)

    # ---- um cliente (uma thread por ligação) --------------------------------
    def serve_client(self, conn, addr):
        session = None
        try:
            conn.settimeout(HANDSHAKE_TIMEOUT)
            msg_type, _, body = recv_msg(conn)
            if msg_type != h.HELLO:
                raise h.ProtocolError("a primeira mensagem não é HELLO")
            role, udp_port, node_id = h.unpack_hello(body)
            session = self._new_session(role, node_id, addr[0], udp_port, conn)
            send_msg(conn, h.HELLO_ACK,
                     h.pack_hello_ack(h.STATUS_OK, session.session_id,
                                      self.data_port))
            conn.settimeout(None)
            self.log(f"sessão {session.session_id:08X} "
                     f"{ROLE_NAMES[role]} {node_id} udp={addr[0]}:{udp_port}")
            while True:
                msg_type, _, body = recv_msg(conn)
                if msg_type == h.BYE:
                    send_msg(conn, h.BYE_ACK)
                    break
                self._handle(session, conn, msg_type, body)
        except ConnectionClosed:
            pass
        except (h.ProtocolError, OSError) as e:
            self.log(f"ligação de {addr[0]} terminada: {e}")
        finally:
            if session:
                self._drop(session)
                self.log(f"sessão {session.session_id:08X} fechada")
            conn.close()

    def _handle(self, session, conn, msg_type, body):
        if msg_type == h.REGISTER and session.role == h.ROLE_PUBLISHER:
            req_id, qos, topic = h.unpack_register(body)
            ok = qos in (1, 2)
            if ok:
                session.topics[topic] = qos
        elif msg_type == h.SUBSCRIBE and session.role == h.ROLE_SUBSCRIBER:
            req_id, qos, flt = h.unpack_subscribe(body)
            ok = qos in (1, 2)
            if ok:
                session.filters[flt] = qos
        elif msg_type == h.UNSUBSCRIBE and session.role == h.ROLE_SUBSCRIBER:
            req_id, flt = h.unpack_unsubscribe(body)
            session.filters.pop(flt, None)
            ok = True
        else:
            raise h.ProtocolError(f"mensagem inesperada: tipo {msg_type}")
        send_msg(conn, h.REQ_ACK,
                 h.pack_req_ack(req_id, h.STATUS_OK if ok else h.STATUS_ERROR))

    # ---- ciclo principal -----------------------------------------------------
    def serve(self):
        # reserva já a porta UDP de dados (ainda sem uso: EventCast vem a seguir)
        udp = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        udp.bind((self.bind, self.data_port))
        lsock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        lsock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        lsock.bind((self.bind, self.control_port))
        lsock.listen(64)
        lsock.settimeout(0.5)
        self.log(f"a escutar tcp={self.bind}:{self.control_port} "
                 f"udp={self.bind}:{self.data_port}")
        end = time.monotonic() + self.duration
        try:
            while time.monotonic() < end:
                try:
                    conn, addr = lsock.accept()
                except socket.timeout:
                    continue
                threading.Thread(target=self.serve_client, args=(conn, addr),
                                 daemon=True).start()
        finally:
            lsock.close()
            udp.close()
            with self.lock:
                for s in list(self.sessions.values()):
                    try:
                        s.conn.shutdown(socket.SHUT_RDWR)
                    except OSError:
                        pass


def run(node_id, cfg):
    Broker(node_id, cfg).serve()