import random
import socket
import sys
import threading
import time

from eventcast import header as ev
from eventcast import transport
from eventcast.reliability import TICK, Sender
from eventlog import EventLog
from subcontrol import client
from subcontrol import header as h


def _payload(topic):
    """Conteúdo sintético: opaco para o protocolo."""
    metrica = topic.rsplit("/", 1)[-1]
    return f"{metrica}={random.uniform(10, 40):.1f}".encode()


def _flow(sess, log, spec, sender):
    """Um fluxo: count publicações a rate por segundo; message_id = 1, 2, 3..."""
    interval = 1.0 / spec.rate if spec.rate > 0 else 0.0
    t0 = time.monotonic()
    for mid in range(1, spec.count + 1):
        wait = t0 + (mid - 1) * interval - time.monotonic()
        if wait > 0:
            time.sleep(wait)
        payload = _payload(spec.topic)
        make = lambda seq, mid=mid, payload=payload: ev.pack_data(
            sess.session_id, seq, mid, spec.topic, payload, qos=spec.qos)
        while not sender.submit(make):          # fila cheia: espera, não perde
            time.sleep(0.005)
        log.write(spec.topic, str(mid))


def _drain_acks(sess, dest, sender):
    """Lê ACK do broker durante um TICK e trata dos temporizadores."""
    sess.udp.settimeout(TICK)
    try:
        data, addr = sess.udp.recvfrom(65535)
    except (socket.timeout, ConnectionResetError):
        data = None
    if data is not None and addr == dest:
        try:
            pkt = ev.parse(data)
        except ev.DatagramError:
            pkt = None
        if isinstance(pkt, ev.Ack) and pkt.session_id == sess.session_id:
            sender.on_ack(pkt.ack_seq, pkt.sack)
    sender.tick()


def run(node_id, cfg):
    host, port = cfg.broker_control()
    log = EventLog(cfg.text("log"), node_id)
    try:
        sess = client.connect(host, port, h.ROLE_PUBLISHER, node_id)
        print(f"[publisher {node_id}] sessão {sess.session_id:08X} "
              f"data_port={sess.data_port}", file=sys.stderr, flush=True)
        for spec in cfg.publishes():
            sess.register(spec.qos, spec.topic)
    except client.SessionError as e:
        print(f"[publisher {node_id}] erro: {e}", file=sys.stderr)
        log.close()
        sys.exit(1)

    dest = (sess.broker_ip, sess.data_port)
    sender = Sender(lambda d: transport.sendto(sess.udp, d, dest))
    time.sleep(cfg.number("start_after"))
    threads = [threading.Thread(target=_flow, args=(sess, log, spec, sender))
               for spec in cfg.publishes()]
    for t in threads:
        t.start()

    # recebe ACK e retransmite; depois da última publicação continua até drain
    drain = cfg.number("drain")
    drain_start = None
    while True:
        _drain_acks(sess, dest, sender)
        if all(not t.is_alive() for t in threads):
            now = time.monotonic()
            if drain_start is None:
                drain_start = now
            if sender.idle() or now - drain_start >= drain:
                break
    for t in threads:
        t.join()

    s = sender.stats
    pend = sender.backlog()
    print(f"[publisher {node_id}] enviados={s['enviados']} "
          f"retransmitidos={s['retx']} confirmados={s['confirmados']} "
          f"por confirmar={pend}", file=sys.stderr, flush=True)
    sess.close()
    log.close()
