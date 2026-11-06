import sys
import time

from eventlog import EventLog


def run(node_id, cfg):
    host, port = cfg.broker_control()
    log = EventLog(cfg.text("log"), node_id)
    print(f"[publisher {node_id}] broker={host}:{port} "
          f"publish={cfg.publishes()}", file=sys.stderr)
    # TODO fase 1: sessão SubControl, receber porta de dados
    time.sleep(cfg.number("start_after"))
    # TODO: gerar publicações (conteúdo sintético), log.write(topic, message_id)
    time.sleep(cfg.number("drain"))
    log.close()