import random
import sys
import threading
import time

from eventcast import header as ev
from eventlog import EventLog
from subcontrol import client
from subcontrol import header as h


def _payload(topic):
    """Conteúdo sintético: opaco para o protocolo."""
    metrica = topic.rsplit("/", 1)[-1]
    return f"{metrica}={random.uniform(10, 40):.1f}".encode()


def _flow(sess, log, spec, seq, dest):
    """Um fluxo: count publicações a rate por segundo; message_id = 1, 2, 3..."""
    interval = 1.0 / spec.rate if spec.rate > 0 else 0.0
    t0 = time.monotonic()
    for mid in range(1, spec.count + 1):
        wait = t0 + (mid - 1) * interval - time.monotonic()
        if wait > 0:
            time.sleep(wait)
        dgram = ev.pack_data(sess.session_id, seq.next(), mid, spec.topic,
                             _payload(spec.topic), qos=spec.qos)
        sess.udp.sendto(dgram, dest)
        log.write(spec.topic, str(mid))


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

    time.sleep(cfg.number("start_after"))
    seq = ev.SeqCounter()                       # numeração do salto publicador -> broker
    dest = (sess.broker_ip, sess.data_port)
    threads = [threading.Thread(target=_flow, args=(sess, log, spec, seq, dest))
               for spec in cfg.publishes()]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    # TODO fase 2: aqui o publicador continua a retransmitir até drain
    time.sleep(cfg.number("drain"))
    sess.close()
    log.close()