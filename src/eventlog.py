"""Registo no formato '<timestamp_ms> <id> <topico> <message_id>'.

Flush a cada linha, para que nenhuma forma de terminar a perca (SIGKILL incluído).
"""
import threading
import time


class EventLog:
    def __init__(self, path, node_id):
        self._f = open(path, "a", encoding="utf-8")
        self._id = node_id
        self._lock = threading.Lock()

    def write(self, topic, message_id):
        ts = time.time_ns() // 1_000_000        # tempo Unix em ms
        with self._lock:
            self._f.write(f"{ts} {self._id} {topic} {message_id}\n")
            self._f.flush()

    def close(self):
        self._f.close()
