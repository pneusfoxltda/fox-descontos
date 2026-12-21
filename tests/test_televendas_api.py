"""Testes do televendas_api.py (rede imitada). Rodar: python tests/test_televendas_api.py"""
import json, os, sys
from datetime import date

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import httpx
import televendas_api as tv

OPS = {o["codigo"] for o in tv.OPERADORES}
GRAZI = "294862"


def nota(os_, dia, valor, tipo="VENDA", cli=10, itens=(("A1", "175/70R14", 2, 300.0),)):
    return {"NF": {"dtaemissao": f"{dia}T10:00:00", "valortotalnota": valor, "descricaoentradaesaida": tipo,
                   "Comercial": {"idorcamento": os_}, "Cliente": {"idclifor": cli, "razaosocial": "CLIENTE TESTE"},
                   "Produtos": [{"codigo": c, "descricao": d, "quantidade": q, "valortotalitem": v} for c, d, q, v in itens]}}


def t_janela_e_dias():
    j = tv.janela(date(2026, 11, 29))   # domingo
    assert j[0] < date(2026, 11, 1) and len([d for d in j if d.month == 10]) == 5
    assert date(2026, 11, 29) in j and date(2026, 11, 22) in j and j[-1] == date(2026, 11, 29)   # domingo também (TI, 21/12/2026)
    assert all((b - a).days == 1 for a, b in zip(j, j[1:]))
    rapido = tv.dias_desta_rodada(date(2026, 11, 27), 10, False)
    assert rapido[0] >= date(2026, 11, 20) and rapido[-1] == date(2026, 11, 27)
    assert tv.dias_desta_rodada(date(2026, 11, 27), 17, False) == tv.janela(date(2026, 11, 27))
    assert tv.dias_desta_rodada(date(2026, 11, 27), 10, True) == tv.janela(date(2026, 11, 27))
    os.environ["RODADA"] = "hoje"     # de hora em hora: hoje + o dia útil anterior (TI, 05/12/2026)
    try:
        assert tv.dias_desta_rodada(date(2026, 12, 5), 9, False) == [date(2026, 12, 4), date(2026, 12, 5)]
        assert tv.dias_desta_rodada(date(2026, 12, 7), 9, False) == [date(2026, 12, 5), date(2026, 12, 6), date(2026, 12, 7)]   # segunda: sábado + domingo + segunda
        assert tv.dias_desta_rodada(date(2026, 12, 1), 9, False) == [date(2026, 11, 30), date(2026, 12, 1)]  # dia 1º: o último do mês anterior
    finally:
        del os.environ["RODADA"]


def t_operador_e_montar():
    os_ = [{"orcamento": {"idorcamento": 500, "comercial": {"idoperador": int(GRAZI)}}},
           {"orcamento": {"idorcamento": 501, "comercial": {"idoperador": 999}}},          # operador que não é do painel
           {"orcamento": {"idorcamento": 502, "comercial": {}}}]
    m = tv.operador_das_os(os_, OPS)
    assert m == {("", "500"): GRAZI}
    # o mesmo nº de O.S. em outra loja é outra O.S. (30/11/2026)
    m2 = tv.operador_das_os([{"_loja": 101, "orcamento": {"idorcamento": 500, "comercial": {"idoperador": int(GRAZI)}}}], OPS)
    assert m2 == {("101", "500"): GRAZI}
    assert tv.montar([dict(nota(500, "2026-11-27", 10.0), _loja=1)], m2, [date(2026, 11, 27)]) == {}
    dias = [date(2026, 11, 26), date(2026, 11, 27)]
    notas = [nota(500, "2026-11-27", 1000.0, itens=(("A1", "175/70R14", 2, 600.0), ("S9", "ALINHAMENTO", 1, 400.0))),
             nota(500, "2026-11-27", 200.0, cli=11, itens=(("A1", "175/70R14", 1, 200.0),)),
             nota(500, "2026-11-27", 150.0, tipo="DEVOLUCAO DE VENDA"),
             nota(500, "2026-11-27", 999.0, tipo="TRANSFERENCIA"),
             nota(501, "2026-11-27", 5000.0),                     # O.S. de outro operador: fora
             nota(500, "2026-11-20", 777.0)]                     # dia fora da rodada
    d = tv.montar(notas, m, dias)
    r = d[("2026-11-27", GRAZI)]
    assert round(r["valor"], 2) == 1050.0, r["valor"]            # 1000 + 200 − 150
    assert len(r["itens"]) == 3 and r["itens"][("10", "A1")]["quantidade"] == 2
    assert len(d) == 1


def t_gravar():
    feito = {"delete": [], "post": []}
    def responder(req):
        if req.method == "DELETE":
            feito["delete"].append(str(req.url))
            return httpx.Response(204)
        feito["post"].append((str(req.url), json.loads(req.content)))
        return httpx.Response(201)
    cli = httpx.Client(transport=httpx.MockTransport(responder))
    dados = {("2026-11-27", GRAZI): {"valor": 1050.0, "itens": {
        ("10", "A1"): {"codigo_cliente": "10", "nome_cliente": "X", "codigo_item": "A1", "descricao_item": "d", "quantidade": 2, "vlr_venda": 600.0},
        ("11", "A1"): {"codigo_cliente": "11", "nome_cliente": "Y", "codigo_item": "A1", "descricao_item": "d", "quantidade": 1, "vlr_venda": 200.0}}}}
    tv.gravar(cli, "k", [date(2026, 11, 27)], dados)
    assert len(feito["delete"]) == len(tv.OPERADORES)
    totais = [b for u, b in feito["post"] if "vendas_televendas?" in u]
    g = next(b for b in totais if b["operador_codigo"] == GRAZI)
    assert g["valor_venda"] == 1050.0 and g["qtd_clientes"] == 2 and g["qtd_itens"] == 2
    zeros = [b for b in totais if b["operador_codigo"] != GRAZI]
    assert len(zeros) == 3 and all(b["valor_venda"] == 0 for b in zeros)   # quem não vendeu fica com zero (igual ao sync)
    itens = [b for u, b in feito["post"] if "vendas_televendas_clientes" in u]
    assert len(itens) == 1 and len(itens[0]) == 2 and itens[0][0]["data_ref"] == "2026-11-27"


def t_mes_inteiro_a_mao():
    """TI 01/12/2026: MES=2026-11 relê novembro inteiro (dias úteis), mesmo no dia 1º de dezembro."""
    import os
    from datetime import date
    os.environ["MES"] = "2026-11"
    try:
        d = tv.dias_desta_rodada(date(2026, 12, 1), 11, False)
    finally:
        del os.environ["MES"]
    assert d[0] == date(2026, 11, 1) and d[-1] == date(2026, 11, 30) and len(d) == 30


def t_sem_pneu_de_caminhao():
    """Pneu de caminhão não é venda do televendas (TI, 20/12/2026, nota 83514 "II E IPI EM GM"); pneu de PASSEIO com nome
    estranho que está no cadastro de pneus de carro CONTINUA contando (o TI pediu cuidado com isso)."""
    cad = {"A1", "P9"}
    n1 = nota(87630, "2026-12-10", 3678.0, itens=(("70943", "II E IPI EM GM", 2, 3678.0),))            # caminhão importado: sai
    n2 = nota(1, "2026-12-10", 2889.0, itens=(("64714", "1000R20 LISO MISTO T819 146K", 2, 2651.0),
                                              ("S1", "MONTAGEM", 2, 238.0)))                                # parte sai
    n3 = nota(2, "2026-12-10", 900.0, itens=(("P9", "II E IPI EM GM", 2, 900.0),))                     # passeio com nome estranho: fica
    n4 = nota(3, "2026-12-10", 600.0)                                                                      # 175/70R14 normal: fica
    out, sairam, tirado = tv.tirar_fora_do_varejo([n1, n2, n3, n4], cad)
    assert sairam == 1 and len(out) == 3 and tirado == 3678.0 + 2651.0, (sairam, tirado)
    assert out[0]["NF"]["valortotalnota"] == 238.0 and [p["codigo"] for p in out[0]["NF"]["Produtos"]] == ["S1"]
    assert out[1] is n3 and out[2] is n4


if __name__ == "__main__":
    n = 0
    for nome, f in list(globals().items()):
        if nome.startswith("t_"):
            f(); n += 1; print("OK", nome)
    print(f"{n} testes OK")
