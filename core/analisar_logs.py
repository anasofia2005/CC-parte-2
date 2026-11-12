#!/usr/bin/env python3
"""Compara o registo de um publicador com o de um subscritor.

Uso:
  python3 core/analisar_logs.py PUB.log SUB.log [--filtro 'north/station7/*'] ...
                                [--sem-repetidas]

--filtro (repetível) diz o que o subscritor pediu; sem filtro, conta tudo o que
o publicador publicou. --sem-repetidas exige que o registo não tenha repetições
(o que se espera em G2). Termina com código 1 se faltar alguma publicação.
"""
import argparse
import sys


def corresponde(topico, filtros):
    if not filtros:
        return True
    for f in filtros:
        if f.endswith("/*"):
            if topico.startswith(f[:-1]):
                return True
        elif topico == f:
            return True
    return False


def ler(caminho):
    linhas, mal = [], 0
    with open(caminho, encoding="utf-8") as fh:
        for l in fh:
            p = l.split()
            if len(p) != 4 or not p[0].isdigit():
                mal += 1
                continue
            linhas.append((int(p[0]), p[2], p[3]))
    return linhas, mal


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("pub")
    ap.add_argument("sub")
    ap.add_argument("--filtro", action="append", default=[])
    ap.add_argument("--sem-repetidas", action="store_true")
    a = ap.parse_args()

    pub, mal_p = ler(a.pub)
    sub, mal_s = ler(a.sub)

    publicadas = {}
    for ts, topico, mid in pub:
        if corresponde(topico, a.filtro):
            publicadas.setdefault((topico, mid), ts)

    primeira = {}
    for ts, topico, mid in sub:
        k = (topico, mid)
        primeira[k] = min(ts, primeira.get(k, ts))

    em_falta = sorted(k for k in publicadas if k not in primeira)
    inesperadas = sorted(k for k in primeira if k not in publicadas)
    distintas = len(primeira) - len(inesperadas)
    repetidas = len(sub) - len(primeira)

    print(f"Publicadas (no filtro):          {len(publicadas)}")
    print(f"Entregues (distintas):           {distintas}")
    print(f"Em falta:                        {len(em_falta)}")
    print(f"Registos no subscritor:          {len(sub)}")
    print(f"Repetidas (registos a mais):     {repetidas}")
    if inesperadas:
        print(f"Não publicadas (inesperadas):    {len(inesperadas)}")
    if mal_p or mal_s:
        print(f"Linhas mal formadas ignoradas:   {mal_p + mal_s}")

    lat = [primeira[k] - publicadas[k] for k in publicadas if k in primeira]
    if lat:
        print(f"Latência até à 1.ª entrega (ms): média {sum(lat) / len(lat):.1f}, "
              f"máx {max(lat)}")
    if publicadas and not em_falta:
        t = (max(primeira[k] for k in publicadas) - min(publicadas.values())) / 1000
        print(f"Tempo até à entrega completa:    {t:.2f} s")
    elif em_falta:
        print("Tempo até à entrega completa:    incompleta; primeiras em falta: "
              + ", ".join(f"{t}#{m}" for t, m in em_falta[:5]))

    falhou = bool(em_falta) or bool(inesperadas)
    if a.sem_repetidas and repetidas > 0:
        print("G2: FALHA (há publicações registadas mais do que uma vez)")
        falhou = True
    elif a.sem_repetidas:
        print("G2: OK (nenhuma repetição)")
    print("RESULTADO:", "FALHA" if falhou else "OK")
    return 1 if falhou else 0


if __name__ == "__main__":
    sys.exit(main())
