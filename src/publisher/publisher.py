import sys
import time

from eventlog import EventLog
from subcontrol import client
from subcontrol import header as h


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
    # TODO fase 1 (EventCast): gerar as publicações (conteúdo sintético),
    #      enviá-las por UDP a (sess.broker_ip, sess.data_port)
    #      e log.write(topic, message_id) por cada uma
    time.sleep(cfg.number("drain"))
    sess.close()
    log.close()