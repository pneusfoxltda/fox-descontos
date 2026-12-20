"""Testes da conversão por cotação (sem rede): python tests/test_conversao_cotacoes.py"""
import os, sys
from datetime import date
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import conversao_cotacoes as cc


def t_segmento():
    assert cc.medida_segmento("195/65R15 LISO BC100 SUMITOMO 91H") == ("195/65R15", "LISO")
    assert cc.medida_segmento("205/65R15 MISTO A/T+ X-TREK A/T 94H") == ("205/65R15", "MISTO A/T")
    assert cc.medida_segmento("175/75R14 MISTO T/A SCORPION") == ("175/75R14", "MISTO T/A")
    assert cc.medida_segmento("LT265/70R16 MUD MT2") == ("265/70R16", "MUD")
    assert cc.medida_segmento("195/75R16C CARGA R660") == ("195/75R16", "CARGA")
    assert cc.medida_segmento("31X10.50R15 MUD") == ("31X10.50R15", "MUD")
    assert cc.medida_segmento("185/60R15 ECOPIA EP150") == ("185/60R15", "OUTRO")
    assert cc.medida_segmento("VALVULA 14") == (None, None)


def t_montar():
    cad = {"1": "20084", "2": "20088", "3": "20084"}
    nada = lambda n, c: n == "CAMILA RAMOS"
    p = lambda cod, d, q=4: {"codigo": cod, "descricao": d, "quantidade": q}
    abertas = [
        {"idcotacao": 10, "_loja": "1", "_status": 5, "dtcriacaocotacao": "2026-12-08T10:00", "comercial": {"nomevendedor": "WAGNER"},
         "valortotalorcamento": 1000, "produtos": [p("1", "195/65R15 LISO A"), p("2", "195/65R15 LISO B"), p("3", "185/65R15 LISO C"), p("9", "VALVULA")]},
        {"idcotacao": 11, "_loja": "1", "_status": 5, "dtcriacaocotacao": "2026-12-08", "comercial": {}, "produtos": [p("9", "VALVULA")]},
        {"idcotacao": 12, "_loja": "4", "_status": 5, "dtcriacaocotacao": "2026-12-08", "comercial": {}, "produtos": [p("1", "195/65R15 LISO")]},
        {"idcotacao": 13, "_loja": "5", "_status": 5, "dtcriacaocotacao": "2026-12-08", "comercial": {"nomevendedor": "CAMILA RAMOS"}, "produtos": [p("1", "195/65R15 LISO")]},
    ]
    oss = [
        {"idcotacao": 20, "idorcamento": 500, "_loja": "5", "_status": 1, "dtcriacaocotacao": "2026-12-08", "datacricaoos": "2026-12-09",
         "descricaoentradaesaida": "VENDA", "comercial": {"tipopreco": 1}, "valortotalorcamento": 800, "produtos": [p("1", "175/70R14 LISO", 2)]},
        {"idcotacao": 20, "idorcamento": 500, "_loja": "5", "_status": 2, "dtcriacaocotacao": "2026-12-08", "dataemissaonf": "2026-12-10",
         "descricaoentradaesaida": "VENDA", "comercial": {"tipopreco": 1, "valortotalnota": 790, "nomeoperador": "KESSYA"}, "valortotalorcamento": 800, "produtos": [p("1", "175/70R14 LISO", 2)]},
        {"idcotacao": 21, "idorcamento": 501, "_loja": "5", "_status": 2, "dtcriacaocotacao": "2026-12-08", "descricaoentradaesaida": "VENDA",
         "comercial": {"tipopreco": 4}, "produtos": [p("1", "175/70R14 LISO")]},
        {"idcotacao": 22, "idorcamento": 502, "_loja": "5", "_status": 1, "dtcriacaocotacao": "2026-11-01", "descricaoentradaesaida": "VENDA",
         "comercial": {"tipopreco": 1}, "produtos": [p("1", "175/70R14 LISO")]},
        {"idcotacao": None, "idorcamento": 503, "_loja": "5", "_status": 2, "descricaoentradaesaida": "VENDA", "comercial": {"tipopreco": 1}, "produtos": []},
    ]
    cont = {"fora_atacado": 0, "fora_tipo_preco": 0, "sem_pneu": 0}
    out = cc.montar(abertas, oss, cad, date(2026, 12, 1), cont, nada)
    assert set(out) == {"10", "20"}, out.keys()
    a = out["10"]
    assert a["situacao"] == "pendente" and a["pneus"] == 12 and a["loja"] == "MATRIZ"
    assert [(i["m"], i["g"]) for i in a["itens"]] == [("185/65R15", "20084"), ("195/65R15", "20084"), ("195/65R15", "20088")]
    assert [i["c"] for i in a["itens"]] == ["3", "1", "2"] and all(i["b"] == "" for i in a["itens"])
    v = out["20"]
    assert v["situacao"] == "venda" and v["dia_venda"] == "2026-12-10" and v["valor_venda"] == 790 and v["operador"] == "KESSYA" and v["os"] == "500"
    assert cont == {"fora_atacado": 1, "fora_tipo_preco": 1, "sem_pneu": 1}, cont


def t_marca():
    cad = {"71081": {"g": "20151", "b": "FUZION"}, "71828": {"g": "20151", "b": "DAYTON"}}
    p = lambda cod, d, q=4: {"codigo": cod, "descricao": d, "quantidade": q}
    its = cc.itens_de([p("71081", "175/70R14 LISO FUZION 84T", 2), p("71828", "175/70R14 LISO DT45 84T"), p("71081", "175/70R14 LISO FUZION 84T", 2)], cad)
    assert its == [{"m": "175/70R14", "s": "LISO", "g": "20151", "b": "FUZION", "c": "71081", "q": 4.0},
                   {"m": "175/70R14", "s": "LISO", "g": "20151", "b": "DAYTON", "c": "71828", "q": 4.0}], its
    # O.S. 105836 (Parintins): FUZION tirado fica com quantidade 0, vendeu o MIRAGE
    cad["69196"] = {"g": "20151", "b": "MIRAGE"}
    its = cc.itens_de([p("71081", "175/70R14 LISO FUZION 84T - PROMOÇÃO 25%", 0.0), p("69196", "175/70R14 LISO MR-163 TL 84T", 2.0)], cad)
    assert [i["c"] for i in its] == ["69196"] and its[0]["q"] == 2.0, its
    assert cc.itens_de([p("71081", "175/70R14 LISO FUZION 84T", 0)], cad) == []
    assert cc.grupo_marca("20084") == ("20084", "") and cc.grupo_marca({"g": "1", "b": " pirelli "}) == ("1", "PIRELLI")


def t_os_sem_pneu():
    """Virou O.S. sem levar pneu (pneus da cotação com quantidade 0): conta como criada e não fechada, nas medidas cotadas."""
    cad = {"1": {"g": "20084", "b": "XBRI"}, "2": {"g": "20084", "b": "MIRAGE"}}
    p = lambda cod, d, q: {"codigo": cod, "descricao": d, "quantidade": q}
    os_ = [{"idcotacao": 50, "idorcamento": 900, "_loja": "1", "_status": 2, "dtcriacaocotacao": "2026-12-08",
            "comercial": {"tipopreco": 1}, "produtos": [p("1", "175/75R14 LISO A", 0), p("9", "ALINHAMENTO", 1)]},
           {"idcotacao": 51, "idorcamento": 901, "_loja": "1", "_status": 2, "dtcriacaocotacao": "2026-12-08",
            "comercial": {"tipopreco": 1, "valortotalnota": 500}, "produtos": [p("1", "175/75R14 LISO A", 0), p("2", "175/70R14 LISO B", 2)]}]
    cont = {"fora_atacado": 0, "fora_tipo_preco": 0, "sem_pneu": 0}
    out = cc.montar([], os_, cad, date(2026, 12, 1), cont, lambda n, c: False)
    assert out["50"]["situacao"] == "sem_pneu" and out["50"]["os"] == "900" and out["50"]["pneus"] == 0
    # colunas obrigatórias no banco (SQL 68: not null): nada pode ir vazio
    for l in out.values():
        for k in ("cotacao", "loja_cod", "loja", "dia", "valor_cotacao", "pneus", "itens", "situacao"):
            assert l[k] is not None, (k, l)
    assert [(i["m"], i["b"], i["q"]) for i in out["50"]["itens"]] == [("175/75R14", "XBRI", 0)]
    assert out["51"]["situacao"] == "venda" and [i["b"] for i in out["51"]["itens"]] == ["MIRAGE"]


def t_modo():
    from datetime import datetime
    m = lambda d, h, mi: cc.decidir_modo(datetime(2026, 12, d, h, mi))
    assert m(14, 6, 45) == "completo"            # segunda 6h40
    assert m(14, 10, 50) == "hoje"
    assert m(14, 18, 35) == "hoje"               # 18h25
    assert m(14, 18, 58) == "completo"           # 18h55 = a última (fechamento)
    assert m(19, 12, 35) == "hoje"               # sábado 12h25
    assert m(19, 12, 58) == "completo"           # sábado 12h55 = a última
    assert m(19, 11, 50) == "hoje"


for f in (t_segmento, t_montar, t_marca, t_os_sem_pneu, t_modo):
    f(); print("ok", f.__name__)
