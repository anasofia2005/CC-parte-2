import sys
import time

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

    # TODO: executar as ações 'at' (cfg.actions()) à hora certa
    # TODO (EventCast): receber DATA por UDP, confirmar e
    #      log.write(topic, message_id) por cada entrega
    time.sleep(max(0.0, cfg.number("duration") - (time.monotonic() - t0)))
    sess.close()
    log.close()