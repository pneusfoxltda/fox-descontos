"""Testes da busca em paralelo (movere_api.buscar_paralelo), API imitada. Rodar: python tests/test_movere_api_paralelo.py"""
import os, sys, threading, time
from datetime import date, timedelta
from urllib.parse import parse_qs, urlparse

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import httpx
import movere_api as ma

# 3 lojas; cada dia de novembro tem (loja × 37 + dia) notas → força páginas cheias de 100 e páginas parciais
NOTAS = {(l, date(2026, 11, d)): [{"NF": {"id": f"{l}-{d}-{i}", "dtaemissao": f"2026-11-{d:02d}T10:00:00"}} for i in range(l * 37 + d)]
         for l in (1, 2, 3) for d in range(1, 31)}
ao_mesmo_tempo, maximo, trava = 0, 0, threading.Lock()


def responder(req):
    global ao_mesmo_tempo, maximo
    with trava:
        ao_mesmo_tempo += 1
        maximo = max(maximo, ao_mesmo_tempo)
    time.sleep(0.01)
    q = {k: v[0] for k, v in parse_qs(urlparse(str(req.url)).query).items()}
    loja, a, b, p = int(q["codigoLoja"]), date.fromisoformat(q["emissaoInicial"]), date.fromisoformat(q["emissaoFinal"]), int(q["pagina"])
    todas, d = [], a
    while d <= b:
        todas += NOTAS.get((loja, d), [])
        d += timedelta(days=1)
    with trava:
        ao_mesmo_tempo -= 1
    return httpx.Response(200, json=todas[(p - 1) * 100: p * 100])


def t_paralelo_igual_ao_sequencial():
    cli = httpx.Client(transport=httpx.MockTransport(responder))
    ini, fim = date(2026, 11, 1), date(2026, 11, 29)
    r = ma.buscar_paralelo(cli, "tok", "/api/NotasFiscaisEmitidas", ini, fim, lojas_=[1, 2, 3])
    ids = [x["NF"]["id"] for x in r]
    esperado = sum(len(v) for (l, d), v in NOTAS.items() if ini <= d <= fim)
    assert len(ids) == esperado == len(set(ids)), (len(ids), esperado, len(set(ids)))   # nenhuma perdida, nenhuma repetida
    assert maximo > 1, maximo                                                            # pediu vários pedaços ao mesmo tempo
    r2 = ma.buscar_paralelo(cli, "tok", "/api/NotasFiscaisEmitidas", date(2026, 11, 28), date(2026, 11, 28), lojas_=[2])
    assert len(r2) == 2 * 37 + 28


if __name__ == "__main__":
    t_paralelo_igual_ao_sequencial(); print("OK t_paralelo_igual_ao_sequencial\n1 teste OK")
