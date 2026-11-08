"""Parser do ficheiro de configuração (secção 5.2 do enunciado).

Formato: 'chave = valor', '#' inicia comentário. Um valor é um primeiro
termo seguido de opções 'nome=valor'.
"""
from dataclasses import dataclass

SINGLE_KEYS = {"bind", "control_port", "data_port", "broker_control", "log",
               "duration", "start_after", "drain", "evict_after"}
LIST_KEYS = {"peer", "publish", "subscribe", "at"}

# chaves obrigatórias (exatamente uma vez) por papel
REQUIRED = {
    "broker": {"bind", "control_port", "data_port", "duration", "evict_after"},
    "publisher": {"broker_control", "log", "start_after", "drain"},
    "subscriber": {"broker_control", "log", "duration"},
}


class ConfigError(Exception):
    pass


@dataclass
class PublishSpec:
    topic: str
    qos: int
    count: int
    rate: float


@dataclass
class SubscribeSpec:
    filter: str
    qos: int


@dataclass
class TimedAction:
    at: float
    action: str            # "subscribe" | "unsubscribe"
    filter: str
    qos: int = 0           # só para subscribe


def _split(text):
    """'20 subscribe=a/b qos=1' -> ('20', {'subscribe': 'a/b', 'qos': '1'})"""
    tokens = text.split()
    if not tokens:
        raise ConfigError("valor vazio")
    opts = {}
    for tok in tokens[1:]:
        if "=" not in tok:
            raise ConfigError(f"opção inválida: {tok!r}")
        k, v = tok.split("=", 1)
        opts[k] = v
    return tokens[0], opts


def _qos(v):
    q = int(v)
    if q not in (1, 2):
        raise ConfigError(f"qos inválido: {v}")
    return q


def _endpoint(text):
    host, _, port = text.rpartition(":")
    if not host or not port.isdigit():
        raise ConfigError(f"endereço:porta inválido: {text!r}")
    return host, int(port)


class Config:
    def __init__(self, single, lists):
        self._single = single      # chave -> texto do valor
        self._lists = lists        # chave -> [texto, ...]

    @classmethod
    def load(cls, path, role):
        single, lists = {}, {k: [] for k in LIST_KEYS}
        with open(path, encoding="utf-8") as f:
            for n, line in enumerate(f, 1):
                line = line.split("#", 1)[0].strip()
                if not line:
                    continue
                if "=" not in line:
                    raise ConfigError(f"linha {n}: falta '='")
                key, value = (s.strip() for s in line.split("=", 1))
                if key in LIST_KEYS:
                    lists[key].append(value)
                elif key in SINGLE_KEYS:
                    if key in single:
                        raise ConfigError(f"linha {n}: chave repetida: {key}")
                    single[key] = value
                else:
                    raise ConfigError(f"linha {n}: chave desconhecida: {key}")
        missing = REQUIRED[role] - single.keys()
        if missing:
            raise ConfigError(f"faltam chaves: {sorted(missing)}")
        return cls(single, lists)

    # valores simples
    def text(self, key):
        return self._single[key]

    def integer(self, key):
        return int(self._single[key])

    def number(self, key):
        return float(self._single[key])

    def broker_control(self):
        return _endpoint(self._single["broker_control"])

    # listas
    def peers(self):
        return [_endpoint(v) for v in self._lists["peer"]]

    def publishes(self):
        out = []
        for v in self._lists["publish"]:
            topic, o = _split(v)
            out.append(PublishSpec(topic, _qos(o["qos"]), int(o["count"]),
                                   float(o["rate"])))
        return out

    def subscriptions(self):
        out = []
        for v in self._lists["subscribe"]:
            flt, o = _split(v)
            out.append(SubscribeSpec(flt, _qos(o["qos"])))
        return out

    def actions(self):
        out = []
        for v in self._lists["at"]:
            secs, o = _split(v)
            if "subscribe" in o:
                out.append(TimedAction(float(secs), "subscribe",
                                       o["subscribe"], _qos(o["qos"])))
            elif "unsubscribe" in o:
                out.append(TimedAction(float(secs), "unsubscribe",
                                       o["unsubscribe"]))
            else:
                raise ConfigError(f"ação 'at' desconhecida: {v!r}")
        return sorted(out, key=lambda a: a.at)
