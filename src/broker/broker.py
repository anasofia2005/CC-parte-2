import random
import socket
import sys
import threading
import time

from broker.subscriptions import SubscriptionTable, valid_filter, valid_topic
from eventcast import header as ev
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
        self.topics = {}              # publicador: tópico registado -> qos
        self.seq = ev.SeqCounter()    # numeração dos datagramas enviados a este cliente


class Broker:
    def __init__(self, node_id, cfg):
        self.node_id = node_id
        self.bind = cfg.text("bind")
        self.control_port = cfg.integer("control_port")
        self.data_port = cfg.integer("data_port")
        self.duration = cfg.number("duration")
        self.sessions = {}
        self.table = SubscriptionTable()
        self.lock = threading.Lock()
        self.stats = {"rx": 0, "invalidos": 0, "descartados": 0, "tx": 0}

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
        self.table.remove_session(s.session_id)
        with self.lock:
            self.sessions.pop(s.session_id, None)

    def _session(self, sid):
        with self.lock:
            return self.sessions.get(sid)

    # ---- plano de controlo: um cliente por thread ---------------------------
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
            ok = qos in (1, 2) and valid_topic(topic)
            if ok:
                session.topics[topic] = qos
        elif msg_type == h.SUBSCRIBE and session.role == h.ROLE_SUBSCRIBER:
            req_id, qos, flt = h.unpack_subscribe(body)
            ok = qos in (1, 2) and valid_filter(flt)
            if ok:
                self.table.add(session.session_id, flt, qos)
        elif msg_type == h.UNSUBSCRIBE and session.role == h.ROLE_SUBSCRIBER:
            req_id, flt = h.unpack_unsubscribe(body)
            self.table.remove(session.session_id, flt)
            ok = True
        else:
            raise h.ProtocolError(f"mensagem inesperada: tipo {msg_type}")
        send_msg(conn, h.REQ_ACK,
                 h.pack_req_ack(req_id, h.STATUS_OK if ok else h.STATUS_ERROR))

    # ---- plano de dados ------------------------------------------------------
    def _data_loop(self, udp, end):
        udp.settimeout(0.2)
        while time.monotonic() < end:
            try:
                data, addr = udp.recvfrom(65535)
            except socket.timeout:
                continue
            except ConnectionResetError:
                continue
            except OSError:
                break
            self.stats["rx"] += 1
            try:
                pkt = ev.parse(data)
            except ev.DatagramError:
                self.stats["invalidos"] += 1
                continue
            if not isinstance(pkt, ev.Data):
                continue                      # os ACK entram na fase 2
            sess = self._session(pkt.session_id)
            if (sess is None or sess.role != h.ROLE_PUBLISHER
                    or (sess.ip, sess.udp_port) != addr
                    or pkt.topic not in sess.topics):
                self.stats["descartados"] += 1
                continue
            self._fanout(udp, pkt)

    def _fanout(self, udp, pkt):
        """Um datagrama por subscritor interessado (cópia única por subscritor)."""
        for sid, filter_qos in self.table.match(pkt.topic).items():
            sub = self._session(sid)
            if sub is None:
                continue
            qos = min(pkt.qos, filter_qos)
            dgram = ev.pack_data(sub.session_id, sub.seq.next(),
                                 pkt.message_id, pkt.topic, pkt.payload, qos=qos)
            try:
                udp.sendto(dgram, (sub.ip, sub.udp_port))
                self.stats["tx"] += 1
            except OSError:
                pass

    # ---- ciclo principal -----------------------------------------------------
    def serve(self):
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
        data_thread = threading.Thread(target=self._data_loop, args=(udp, end),
                                       daemon=True)
        data_thread.start()
        try:
            while time.monotonic() < end:
                try:
                    conn, addr = lsock.accept()
                except socket.timeout:
                    continue
                threading.Thread(target=self.serve_client, args=(conn, addr),
                                 daemon=True).start()
        finally:
            data_thread.join(timeout=1)
            lsock.close()
            udp.close()
            with self.lock:
                for s in list(self.sessions.values()):
                    try:
                        s.conn.shutdown(socket.SHUT_RDWR)
                    except OSError:
                        pass
            self.log(f"datagramas: recebidos={self.stats['rx']} "
                     f"entregues={self.stats['tx']} "
                     f"inválidos={self.stats['invalidos']} "
                     f"descartados={self.stats['descartados']}")


def run(node_id, cfg):
    Broker(node_id, cfg).serve()