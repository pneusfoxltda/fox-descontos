"""Testes do rede_fox.py (sem rede)."""
import os, sys
from datetime import date
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import rede_fox as rf


def t_regioes():
    casos = {"Vendas Guajará Região Cacoal": "CACOAL", "Vendas Guajará região Ji Parana": "JI-PARANA",
             "Vendas Guajará Região Ariquemes": "ARIQUEMES", "Vendas Guajará Região Porto Velho - Atacado": "ATACADO",
             "Vendas Guajará Região Porto Velho - Recap - PVH": "RECAP-PVH", "Vendas Guajará Região Vilhena - Auto Center VLH": "C.AUTO VLH",
             "Vendas Guajará Região Vilhena - Recap. VLH": "RECAP-VLH", "Vendas Guajará Região Marte": None}
    for t, esperado in casos.items():
        assert rf.loja_da_regiao(t) == esperado, (t, rf.loja_da_regiao(t))


def t_periodo():
    assert rf.periodo(date(2026, 12, 21)) == (date(2026, 12, 1), date(2026, 12, 1), date(2026, 12, 20))
    assert rf.periodo(date(2027, 1, 1)) == (date(2026, 12, 1), date(2026, 12, 1), date(2026, 12, 31))


def t_somas():
    csv = [["Nome Estabelecimento", "Faturamento"], ["MATRIZ", "605308.99"], ["CACOAL", "556738.38"], ["", "1"]]
    assert rf.somar_por_loja(csv) == {"MATRIZ": 605308.99, "CACOAL": 556738.38}
    assert round(rf.total([["Vendedor", "Faturamento"], ["A", "14274.14"], ["B", "404398.20"]]), 2) == 418672.34


def nota(loja, dia, valor, desc="VENDA DE MERCADORIA", tipopreco=1, cancelada=False):
    nf = {"dtaemissao": dia + "T10:00:00", "valortotalnota": valor, "descricaoentradaesaida": desc, "Comercial": {"tipopreco": tipopreco}}
    if cancelada:
        nf["Cancelamento"] = {"dtacancelamento": dia}
    return {"_loja": loja, "NF": nf}


def t_somar_api():
    nomes = {"1": "MATRIZ", "10": "FOX-GM", "202": "MANAUS"}
    ns = [nota("1", "2026-12-20", 1000), nota("1", "2026-12-21", 500), nota("1", "2026-12-21", 200, "DEVOLUÇÃO DE VENDA"),
          nota("1", "2026-12-21", 999, tipopreco=7),                                   # INTERNO: o BI tira
          nota("1", "2026-12-21", 888, cancelada=True),
          nota("1", "2026-12-21", 777, "VENDA P/ ENTREGA FUTURA - REMESSA FÍSICA DA MERCADORIA"),
          nota("1", "2026-12-21", 666, "TRANSFERENCIA"),
          nota("10", "2026-12-21", 5000),                                              # FOX-GM vai pelas regiões
          nota("202", "2026-11-30", 300)]                                              # fora do período
    r = rf.somar_api(ns, nomes, date(2026, 12, 1), date(2026, 12, 21))
    assert r == {"MATRIZ": 1300.0}, r
    assert rf.somar_api(ns, nomes, date(2026, 12, 21), date(2026, 12, 21)) == {"MATRIZ": 300.0}
    print("ok somar_api")


def t_por_dia():
    """TI, 29/12/2026: venda de cada dia × estabelecimento (zero quando não vendeu); a soma dos dias = o mês."""
    nomes = {"1": "MATRIZ", "10": "FOX-GM"}
    ns = [nota("1", "2026-12-20", 1000), nota("1", "2026-12-21", 500), nota("1", "2026-12-21", 200, "DEVOLUÇÃO DE VENDA"),
          nota("1", "2026-12-21", 888, cancelada=True)]
    orig = rf.gm_por_loja
    rf.gm_por_loja = lambda n, c, a, b, r: {"CACOAL": 50.0} if a == date(2026, 12, 20) else {}
    try:
        d = rf.por_dia(ns, nomes, "10", date(2026, 12, 20), date(2026, 12, 21), [])
    finally:
        rf.gm_por_loja = orig
    assert len(d) == 2 * len(rf.ESTAB), len(d)
    m = {(x["dia"], x["loja"]): (x["loja_valor"], x["gm_valor"]) for x in d}
    assert m[("2026-12-20", "MATRIZ")] == (1000.0, 0.0) and m[("2026-12-21", "MATRIZ")] == (300.0, 0.0), m
    assert m[("2026-12-20", "CACOAL")] == (0.0, 50.0) and m[("2026-12-21", "CACOAL")] == (0.0, 0.0)
    mes = rf.somar_api(ns, nomes, date(2026, 12, 20), date(2026, 12, 21))["MATRIZ"]
    assert sum(x["loja_valor"] for x in d if x["loja"] == "MATRIZ") == mes
    print("ok por_dia")


if __name__ == "__main__":
    n = 0
    for nome, f in list(globals().items()):
        if nome.startswith("t_"):
            f(); n += 1; print("OK", nome)
    print(f"{n} testes OK")
