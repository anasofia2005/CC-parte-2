import sys
import time

from eventlog import EventLog


def run(node_id, cfg):
    host, port = cfg.broker_control()
    log = EventLog(cfg.text("log"), node_id)
    print(f"[subscriber {node_id}] broker={host}:{port} "
          f"subs={cfg.subscriptions()} at={cfg.actions()}", file=sys.stderr)
    # TODO fase 1: sessão SubControl, subscrever filtros do arranque,
    #              executar as ações 'at' à hora certa,
    #              log.write(topic, message_id) por cada entrega
    time.sleep(cfg.number("duration"))
    log.close()