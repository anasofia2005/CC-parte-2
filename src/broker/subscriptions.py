"""Tópicos, filtros e tabela de subscrições (secção 3.4 do enunciado).

Tópico de publicação: sempre 3 níveis, regiao/estacao/metrica, sem '*'.
Filtro: um tópico completo ou um prefixo terminado em '/*'.
"""
import threading


def _niveis_ok(parts):
    return all(p and "*" not in p for p in parts)


def valid_topic(topic):
    parts = topic.split("/")
    return len(parts) == 3 and _niveis_ok(parts)


def valid_filter(flt):
    if valid_topic(flt):
        return True
    parts = flt.split("/")
    return parts[-1] == "*" and 1 <= len(parts) - 1 <= 2 \
        and _niveis_ok(parts[:-1])


def match_keys(topic):
    """As únicas 3 chaves de filtro que podem corresponder a um tópico."""
    a, b, _ = topic.split("/")
    return [topic, f"{a}/{b}/*", f"{a}/*"]


class SubscriptionTable:
    """filtro -> {session_id: qos}. A correspondência faz 3 consultas."""

    def __init__(self):
        self._by_filter = {}
        self._lock = threading.Lock()

    def add(self, session_id, flt, qos):
        with self._lock:
            self._by_filter.setdefault(flt, {})[session_id] = qos

    def remove(self, session_id, flt):
        with self._lock:
            subs = self._by_filter.get(flt)
            if subs:
                subs.pop(session_id, None)
                if not subs:
                    del self._by_filter[flt]

    def remove_session(self, session_id):
        with self._lock:
            for flt in list(self._by_filter):
                subs = self._by_filter[flt]
                subs.pop(session_id, None)
                if not subs:
                    del self._by_filter[flt]

    def match(self, topic):
        """{session_id: qos}: uma entrada por subscritor, com o qos mais forte
        dos filtros sobrepostos que correspondem (cópia única)."""
        out = {}
        with self._lock:
            for key in match_keys(topic):
                for sid, qos in self._by_filter.get(key, {}).items():
                    if qos > out.get(sid, 0):
                        out[sid] = qos
        return out
