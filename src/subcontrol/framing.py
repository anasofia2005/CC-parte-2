"""SubControl: delimitação de mensagens sobre a stream TCP.

Lê sempre exatamente o número de bytes pedido, em ciclo, porque um único
recv() pode devolver menos bytes (ou juntar várias mensagens).
"""
from subcontrol.header import (HEADER_SIZE, ProtocolError, pack_msg,
                               unpack_header)


class ConnectionClosed(Exception):
    """O outro lado fechou a ligação (EOF)."""


def recv_exact(sock, n):
    chunks = []
    remaining = n
    while remaining > 0:
        chunk = sock.recv(remaining)
        if not chunk:
            raise ConnectionClosed(f"EOF com {remaining} bytes por ler")
        chunks.append(chunk)
        remaining -= len(chunk)
    return b"".join(chunks)


def send_msg(sock, msg_type, body=b"", flags=0):
    sock.sendall(pack_msg(msg_type, body, flags))


def recv_msg(sock):
    """Bloqueia até ter uma mensagem completa. Devolve (type, flags, body)."""
    msg_type, flags, length = unpack_header(recv_exact(sock, HEADER_SIZE))
    body = recv_exact(sock, length) if length else b""
    return msg_type, flags, body
