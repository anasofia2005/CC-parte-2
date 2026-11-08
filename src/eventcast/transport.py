"""Envio de datagramas UDP, com um gancho de teste para simular perdas.

EVENTCAST_LOSS=0.15 faz cada processo descartar 15 % dos datagramas que envia
(DATA e ACK). Serve para testar em loopback antes de usar o `tc netem` do CORE;
fica desligado por omissão. EVENTCAST_SEED torna as perdas reproduzíveis.
"""
import os
import random

_loss = 0.0
_rng = random.Random()


def configure(salt):
    global _loss, _rng
    try:
        _loss = float(os.environ.get("EVENTCAST_LOSS", "0"))
    except ValueError:
        _loss = 0.0
    seed = os.environ.get("EVENTCAST_SEED")
    _rng = random.Random(f"{seed}:{salt}" if seed is not None else None)


def sendto(sock, data, addr):
    """Envia um datagrama (ou finge que a rede o perdeu). Devolve False se perdido."""
    if _loss > 0 and _rng.random() < _loss:
        return False
    try:
        sock.sendto(data, addr)
    except OSError:
        return False
    return True
