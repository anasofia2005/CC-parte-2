import sys
import time


def run(node_id, cfg):
    bind = cfg.text("bind")
    control_port = cfg.integer("control_port")
    data_port = cfg.integer("data_port")
    print(f"[broker {node_id}] {bind} tcp={control_port} udp={data_port} "
          f"peers={cfg.peers()}", file=sys.stderr)
    # TODO fase 1: SubControl (TCP) -> sessão + enviar data_port ao cliente
    # TODO fase 1: EventCast (UDP) -> publicador -> subscritor
    time.sleep(cfg.number("duration"))