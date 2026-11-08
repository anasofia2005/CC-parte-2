import random
import socket
import sys
import threading
import time

from broker.subscriptions import SubscriptionTable, valid_filter, valid_topic
from eventcast import header as ev
from eventcast import transport
from eventcast.reliability import TICK, Receiver, Sender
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
        self.topics = {}                 # publicador: tópico registado -> qos
        self.receiver = Receiver() if role == h.ROLE_PUBLISHER else None
        self.sender = None               # subscritor: estado de entrega próprio
        self.evicted = False
        self._tx_lock = threading.Lock()

    def send_tcp(self, msg_type, body=b""):
        with self._tx_lock:
            send_msg(self.conn, msg_type, body)


class Broker:
    def __init__(self, node_id, cfg):
        self.node_id = node_id
        self.bind = cfg.text("bind")
        self.control_port = cfg.integer("control_port")
        self.data_port = cfg.integer("data_port")
        self.duration = cfg.number("duration")
        self.evict_after = cfg.number("evict_after")
        self.sessions = {}
        self.table = SubscriptionTable()
        self.lock = threading.Lock()
        self.udp = None
        self.stats = {"rx": 0, "invalidos": 0, "descartados": 0, "expulsos": 0}
        self.totals = {"enviados": 0, "retx": 0, "recusados": 0}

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
            if role == h.ROLE_SUBSCRIBER:
                dest = (ip, udp_port)
                s.sender = Sender(
                    lambda d, dest=dest: transport.sendto(self.udp, d, dest))
            self.sessions[sid] = s
        return s

    def _accumulate(self, sender):
        for k in self.totals:
            self.totals[k] += sender.stats[k]

    def _drop(self, s):
        self.table.remove_session(s.session_id)
        with self.lock:
            self.sessions.pop(s.session_id, None)
        if s.sender:
            s.sender.clear()
            self._accumulate(s.sender)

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
            session.send_tcp(h.HELLO_ACK,
                             h.pack_hello_ack(h.STATUS_OK, session.session_id,
                                              self.data_port))
            conn.settimeout(None)
            self.log(f"sessão {session.session_id:08X} "
                     f"{ROLE_NAMES[role]} {node_id} udp={addr[0]}:{udp_port}")
            while True:
                msg_type, _, body = recv_msg(conn)
                if msg_type == h.BYE:
                    session.send_tcp(h.BYE_ACK)
                    break
                self._handle(session, msg_type, body)
        except ConnectionClosed:
            pass
        except (h.ProtocolError, OSError) as e:
            self.log(f"ligação de {addr[0]} terminada: {e}")
        finally:
            if session:
                self._drop(session)
                self.log(f"sessão {session.session_id:08X} fechada")
            conn.close()

    def _handle(self, session, msg_type, body):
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
        session.send_tcp(h.REQ_ACK,
                         h.pack_req_ack(req_id,
                                        h.STATUS_OK if ok else h.STATUS_ERROR))

    # ---- plano de dados ------------------------------------------------------
    def _data_loop(self, end):
        self.udp.settimeout(TICK)
        last_tick = time.monotonic()
        while time.monotonic() < end:
            try:
                data, addr = self.udp.recvfrom(65535)
            except (socket.timeout, ConnectionResetError):
                data = None
            except OSError:
                break
            if data is not None:
                self.stats["rx"] += 1
                self._on_datagram(data, addr)
            now = time.monotonic()
            if now - last_tick >= TICK:
                self._tick()
                last_tick = now

    def _on_datagram(self, data, addr):
        try:
            pkt = ev.parse(data)
        except ev.DatagramError:
            self.stats["invalidos"] += 1
            return
        sess = self._session(pkt.session_id)
        if sess is None or (sess.ip, sess.udp_port) != addr:
            self.stats["descartados"] += 1       # sessão desconhecida ou origem errada
            return
        if isinstance(pkt, ev.Data):
            if sess.role != h.ROLE_PUBLISHER or pkt.topic not in sess.topics:
                self.stats["descartados"] += 1
                return
            res = sess.receiver.on_data(pkt.seq)
            if res is None:                       # fora da janela do bitmap
                self.stats["descartados"] += 1
                return
            _dup, ack_seq, sack = res
            # confirma sempre, mesmo um duplicado: o ACK anterior pode ter-se perdido
            transport.sendto(self.udp, ev.pack_ack(sess.session_id, ack_seq, sack),
                             addr)
            self._fanout(pkt)
        else:                                     # ACK de um subscritor
            if sess.role == h.ROLE_SUBSCRIBER and sess.sender and not sess.evicted:
                sess.sender.on_ack(pkt.ack_seq, pkt.sack)
            else:
                self.stats["descartados"] += 1

    def _fanout(self, pkt):
        """Um datagrama por subscritor interessado (cópia única por subscritor)."""
        for sid, filter_qos in self.table.match(pkt.topic).items():
            sub = self._session(sid)
            if sub is None or sub.sender is None or sub.evicted:
                continue
            qos = min(pkt.qos, filter_qos)
            sub.sender.submit(
                lambda seq, sub=sub, qos=qos: ev.pack_data(
                    sub.session_id, seq, pkt.message_id, pkt.topic, pkt.payload,
                    qos=qos))

    def _tick(self):
        """Retransmissões e expulsões, por subscritor (estado independente)."""
        with self.lock:
            subs = [s for s in self.sessions.values() if s.sender]
        for s in subs:
            if s.evicted:
                continue
            s.sender.tick()
            if s.sender.should_evict(self.evict_after):
                self._evict(s)

    def _evict(self, s):
        silence = s.sender.silence()
        s.evicted = True
        self.table.remove_session(s.session_id)   # nada mais lhe é entregue
        self.stats["expulsos"] += 1
        self.log(f"sessão {s.session_id:08X} expulsa: "
                 f"{silence:.2f} s sem confirmar")
        try:
            s.send_tcp(h.BYE, h.pack_bye(h.BYE_EVICTED))
            s.conn.shutdown(socket.SHUT_RDWR)     # a thread TCP acaba e fecha a sessão
        except OSError:
            pass
        s.sender.clear()

    # ---- ciclo principal -----------------------------------------------------
    def serve(self):
        self.udp = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.udp.bind((self.bind, self.data_port))
        lsock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        lsock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        lsock.bind((self.bind, self.control_port))
        lsock.listen(64)
        lsock.settimeout(0.5)
        self.log(f"a escutar tcp={self.bind}:{self.control_port} "
                 f"udp={self.bind}:{self.data_port}")
        end = time.monotonic() + self.duration
        data_thread = threading.Thread(target=self._data_loop, args=(end,),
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
            self.udp.close()
            with self.lock:
                restantes = list(self.sessions.values())
            for s in restantes:
                if s.sender:
                    self._accumulate(s.sender)
                try:
                    s.conn.shutdown(socket.SHUT_RDWR)
                except OSError:
                    pass
            self.log(f"datagramas: recebidos={self.stats['rx']} "
                     f"entregues={self.totals['enviados']} "
                     f"retransmissões={self.totals['retx']} "
                     f"expulsos={self.stats['expulsos']} "
                     f"inválidos={self.stats['invalidos']} "
                     f"descartados={self.stats['descartados']}")


def run(node_id, cfg):
    Broker(node_id, cfg).serve()
