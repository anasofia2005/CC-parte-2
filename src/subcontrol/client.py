"""SubControl, lado do cliente (publicador, subscritor e, mais tarde, brokers).

Estabelece a sessão TCP, abre o socket UDP e recebe a porta de dados do broker.
"""
import socket
import time

from subcontrol import header as h
from subcontrol.framing import ConnectionClosed, recv_msg, send_msg

CONNECT_WINDOW = 3.0     # s a tentar ligar (os processos arrancam todos ao mesmo tempo)
REQUEST_TIMEOUT = 3.0    # s à espera de uma resposta do broker


class SessionError(Exception):
    pass


class Session:
    def __init__(self, sock, udp, session_id, data_port, broker_ip):
        self.sock = sock
        self.udp = udp                  # socket UDP já aberto (usado no EventCast)
        self.session_id = session_id
        self.data_port = data_port      # porta UDP do broker, recebida no HELLO_ACK
        self.broker_ip = broker_ip
        self._next_req = 1

    def _request(self, msg_type, build_body):
        req_id = self._next_req
        self._next_req = (self._next_req + 1) & 0xFFFF
        try:
            send_msg(self.sock, msg_type, build_body(req_id))
            rtype, _, body = recv_msg(self.sock)
        except (OSError, ConnectionClosed, h.ProtocolError) as e:
            raise SessionError(f"sem resposta do broker: {e}")
        if rtype != h.REQ_ACK:
            raise SessionError(f"resposta inesperada: tipo {rtype}")
        ack_id, status = h.unpack_req_ack(body)
        if ack_id != req_id:
            raise SessionError("REQ_ACK com req_id errado")
        if status != h.STATUS_OK:
            raise SessionError("pedido recusado pelo broker")

    def register(self, qos, topic):
        self._request(h.REGISTER, lambda r: h.pack_register(r, qos, topic))

    def subscribe(self, qos, flt):
        self._request(h.SUBSCRIBE, lambda r: h.pack_subscribe(r, qos, flt))

    def unsubscribe(self, flt):
        self._request(h.UNSUBSCRIBE, lambda r: h.pack_unsubscribe(r, flt))

    def close(self):
        """Terminação ordenada: BYE, espera BYE_ACK, fecha os sockets."""
        try:
            send_msg(self.sock, h.BYE, h.pack_bye(h.BYE_NORMAL))
            recv_msg(self.sock)
        except (OSError, ConnectionClosed, h.ProtocolError):
            pass
        finally:
            self.sock.close()
            self.udp.close()


def connect(host, port, role, node_id):
    deadline = time.monotonic() + CONNECT_WINDOW
    while True:
        try:
            sock = socket.create_connection((host, port), timeout=1.0)
            break
        except OSError as e:
            if time.monotonic() >= deadline:
                raise SessionError(f"não consegui ligar a {host}:{port}: {e}")
            time.sleep(0.1)

    # socket UDP no mesmo IP local da ligação TCP; a porta vai no HELLO
    udp = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    udp.bind((sock.getsockname()[0], 0))
    udp_port = udp.getsockname()[1]

    try:
        sock.settimeout(REQUEST_TIMEOUT)
        send_msg(sock, h.HELLO, h.pack_hello(role, udp_port, node_id))
        rtype, _, body = recv_msg(sock)
        if rtype != h.HELLO_ACK:
            raise SessionError(f"esperava HELLO_ACK, recebi tipo {rtype}")
        status, session_id, data_port = h.unpack_hello_ack(body)
        if status != h.STATUS_OK:
            raise SessionError("HELLO recusado pelo broker")
    except (OSError, ConnectionClosed, h.ProtocolError) as e:
        sock.close()
        udp.close()
        raise SessionError(f"falha no HELLO: {e}")
    return Session(sock, udp, session_id, data_port, host)
