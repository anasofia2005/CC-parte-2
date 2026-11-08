import socket
import sys
import time

from eventcast import header as ev
from eventcast import transport
from eventcast.reliability import Receiver
from eventlog import EventLog
from subcontrol import client
from subcontrol import header as h


def run(node_id, cfg):
    t0 = time.monotonic()
    host, port = cfg.broker_control()
    log = EventLog(cfg.text("log"), node_id)
    try:
        sess = client.connect(host, port, h.ROLE_SUBSCRIBER, node_id)
        print(f"[subscriber {node_id}] sessão {sess.session_id:08X} "
              f"data_port={sess.data_port}", file=sys.stderr, flush=True)
        for spec in cfg.subscriptions():
            sess.subscribe(spec.qos, spec.filter)
    except client.SessionError as e:
        print(f"[subscriber {node_id}] erro: {e}", file=sys.stderr)
        log.close()
        sys.exit(1)

    # TODO fase 4: executar as ações 'at' (cfg.actions()) à hora certa
    end = t0 + cfg.number("duration")
    broker_addr = (sess.broker_ip, sess.data_port)
    receiver = Receiver()
    entregas = duplicados_seq = 0
    while True:
        remaining = end - time.monotonic()
        if remaining <= 0:
            break
        sess.udp.settimeout(min(remaining, 0.2))
        try:
            data, addr = sess.udp.recvfrom(65535)
        except (socket.timeout, ConnectionResetError):
            continue
        if addr != broker_addr:
            continue                           # só aceita datagramas do broker
        try:
            pkt = ev.parse(data)
        except ev.DatagramError:
            continue
        if not isinstance(pkt, ev.Data) or pkt.session_id != sess.session_id:
            continue
        res = receiver.on_data(pkt.seq)
        if res is None:                        # fora da janela: ignora
            continue
        dup, ack_seq, sack = res
        # confirma sempre, mesmo um duplicado: o ACK anterior pode ter-se perdido
        transport.sendto(sess.udp, ev.pack_ack(sess.session_id, ack_seq, sack),
                         broker_addr)
        # G1 (at-least-once): o recetor não guarda estado de duplicados, por isso
        # uma publicação retransmitida fica registada tantas vezes quantas chegar.
        # G2 (fase 3): aqui entra a consulta à tabela de duplicados quando qos == 2.
        log.write(pkt.topic, str(pkt.message_id))
        entregas += 1
        duplicados_seq += dup

    print(f"[subscriber {node_id}] entregas={entregas} "
          f"retransmissões recebidas={duplicados_seq}", file=sys.stderr, flush=True)
    sess.close()
    log.close()
