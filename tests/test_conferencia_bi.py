"""Testes da conferência API × BI (sem rede). Rodar: python tests/test_conferencia_bi.py. Dados de mentira."""
import os, sys
from datetime import date
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import conferencia_bi as cb


def nf(os_, cli, dia, valor, desc="VENDA", canc=False, frete=0, nota=1):
    n = {"descricaoentradaesaida": desc, "valortotalnota": valor, "dtaemissao": f"{dia}T10:00:00", "idnotafiscal": nota,
         "Comercial": {"idorcamento": os_}, "Cliente": {"idclifor": cli, "razaosocial": f"CLIENTE {cli}"}, "Frete": {"valorfrete": frete}}
    if canc:
        n["Cancelamento"] = {"dtacancelamento": f"{dia}T15:00:00"}
    return {"NF": n}


def t_periodo_ate_ontem():
    assert cb.periodo(date(2026, 11, 29)) == (date(2026, 11, 1), date(2026, 11, 28))
    assert cb.periodo(date(2026, 12, 1)) == (date(2026, 11, 1), date(2026, 11, 30))   # dia 1º: o mês anterior inteiro


def t_notas_com_canceladas():
    notas = [nf(10, 1, "2026-11-05", 500), nf(11, 2, "2026-11-06", 300, canc=True), nf(12, 3, "2026-11-07", 50, desc="DEVOLUÇÃO DE VENDA"),
             nf(99, 4, "2026-11-07", 999), nf(10, 1, "2026-11-29", 70)]   # O.S. de outro / depois de ontem: fora
    a = cb.notas_para_conferir(notas, {("", "10"): "A", ("", "11"): "A", ("", "12"): "B"}, {"A": "Ana", "B": "Bia"}, date(2026, 11, 1), date(2026, 11, 28))
    assert len(a) == 3
    assert [x["cancelada"] for x in a] == [False, True, False]
    assert a[2]["valor"] == -50 and a[2]["grupo"] == "Bia"


def t_motivos():
    api = [{"grupo": "Ana", "cliente": "1", "nome": "X", "dia": "2026-11-05", "nota": "1", "os": "10", "valor": 500, "frete": 0, "cancelada": False},
           {"grupo": "Ana", "cliente": "2", "nome": "Y", "dia": "2026-11-06", "nota": "2", "os": "11", "valor": 300, "frete": 0, "cancelada": True},
           {"grupo": "Ana", "cliente": "3", "nome": "Z", "dia": "2026-11-07", "nota": "3", "os": "12", "valor": 200, "frete": 0, "cancelada": False},
           {"grupo": "Ana", "cliente": "4", "nome": "W", "dia": "2026-11-08", "nota": "4", "os": "13", "valor": 130, "frete": 30, "cancelada": False},
           {"grupo": "Ana", "cliente": "5", "nome": "V", "dia": "2026-11-09", "nota": "5", "os": "14", "valor": 100, "frete": 0, "cancelada": False}]
    bi = [{"cliente": "1", "dia": "2026-11-05", "nota": "1", "grupo": "Ana", "valor": 500},
          {"cliente": "2", "dia": "2026-11-06", "nota": "2", "grupo": "Ana", "valor": 300},
          {"cliente": "4", "dia": "2026-11-08", "nota": "4", "grupo": "Ana", "valor": 100},
          {"cliente": "5", "dia": "2026-11-09", "nota": "5", "grupo": "Ana", "valor": 90},
          {"cliente": "6", "dia": "2026-11-09", "nota": "6", "grupo": "Ana", "valor": 40}]
    c = cb.comparar(api, bi)["Ana"]
    m = {x["cliente"]: x["motivo"] for x in c["motivos"]}
    assert m == {"2": "Cancelada no Movere e ainda no BI", "3": "Venda no Movere que não foi para o BI", "4": "Frete",
                 "5": "Valor diferente", "6": "No BI e não na API"}, m
    assert c["api"] == 930 and c["bi"] == 1030 and c["diferenca"] == -100


def t_casar_nome():
    ns = ["Graziele Garcia", "Kessya Marques", "Sabrina Rocha", "Ana Clara"]
    assert cb.casar_nome("SABRINA ROCHA PARDO", ns) == "Sabrina Rocha"
    assert cb.casar_nome("SABRINA DUARTE MOREIRA", ns) is None
    assert cb.casar_nome("GRAZIELE MACHADO GARCIA", ns) == "Graziele Garcia"
    assert cb.casar_nome("ANA CLARA MARTINS HENRIQUE", ns) == "Ana Clara"
    assert cb.casar_nome("Não informado", ns) is None


def t_notas_varejo():
    def n(loja, tp, valor, canc=False, prods=None):
        x = nf(1, 7, "2026-11-10", valor, canc=canc)
        x["NF"]["Comercial"]["tipopreco"] = tp
        x["NF"]["Produtos"] = prods or [{"codigo": "9", "descricao": "PASTILHA", "valortotalitem": valor}]
        x["_loja"] = loja
        return x
    ns = [n("1", 1, 100), n("1", 4, 500), n("7", 1, 300), n("5", 11, 200, canc=True),
          n("1", 1, 400, prods=[{"codigo": "9", "descricao": "PASTILHA", "valortotalitem": 100},
                                 {"codigo": "8", "descricao": "PNEU 295/80R22.5", "valortotalitem": 300}])]
    a = cb.notas_varejo(ns, set(), date(2026, 11, 1), date(2026, 11, 28))
    assert [(x["grupo"], x["valor"], x["cancelada"]) for x in a] == [("MATRIZ", 100, False), ("JI-PARANA", 200, True), ("MATRIZ", 100, False)], a


def t_notas_atacado():
    def n(vend, tp, valor, cli=1, canc=False):
        x = nf(1, cli, "2026-11-10", valor, canc=canc)
        x["NF"]["Comercial"].update({"tipopreco": tp, "nomevendedor": vend})
        return x
    api = cb.notas_atacado([n("NAYZA MINELLI PEREIRA OLIVEIRA", 4, 100), n("NAYZA MINELLI PEREIRA OLIVEIRA", 1, 50, cli=2),
                            n("FULANO DE TAL", 4, 999), n("RAFAELA FERNANDES DA SILVA", 1, 70, canc=True)],
                           date(2026, 11, 1), date(2026, 11, 28))
    assert [(x["grupo"], x["valor"], x["tipopreco"]) for x in api] == [("NAYZA", 100, 4), ("NAYZA", 50, 1), ("RAFAELA", 70, 1)], api
    m = cb.motivos_outro_tipo(api)
    assert list(m) == ["NAYZA"] and m["NAYZA"][0]["diferenca"] == 0 and "VAREJO" in m["NAYZA"][0]["explica"]   # cancelada não entra


def t_devolucao_nao_e_outro_operador():
    api = [{"grupo": "Gra", "cliente": "9", "nome": "X", "dia": "2026-11-24", "nota": "83112", "os": "1", "valor": 5358.23, "frete": 0, "cancelada": False},
           {"grupo": "Gra", "cliente": "9", "nome": "X", "dia": "2026-11-27", "nota": "83242", "os": "1", "valor": -5358.23, "frete": 0, "cancelada": False}]
    bi = [{"cliente": "9", "dia": "2026-11-24", "nota": "83112", "grupo": "Gra", "valor": 5358.23}]
    m = cb.comparar(api, bi)["Gra"]["motivos"]
    assert len(m) == 1 and m[0]["motivo"] == "Devolução" and "24/11" in m[0]["explica"], m


def t_iso():
    assert cb._iso("2026-11-13") == "2026-11-13"
    assert cb._iso("13/11/2026") == "2026-11-13"


def t_devolucao_emitida_pelo_cliente():
    """TI 30/11/2026: cliente empresa devolve com a nota DELE (7480, 10040); a API não tem, o BI tem (negativo)."""
    from resultados_atacado import montar_api
    def v(cli, dia, valor, nota, desc="VENDA DE MERCADORIA ADQUIRIDA DE TERCEIROS"):
        return {"NF": {"descricaoentradaesaida": desc, "valortotalnota": valor, "dtaemissao": f"{dia}T00:00:00", "idnotafiscal": nota,
                       "Comercial": {"nomevendedor": "ALYSSANDRA SALES MARINHO", "tipopreco": 4}, "Cliente": {"idclifor": cli}, "Produtos": []}}
    notas = [v("326147", "2026-11-24", 5097, 83129), v("263197", "2026-11-16", 572, 82921), v("263197", "2026-11-23", 390, 83063),
             v("999", "2026-11-20", 100, 83000), v("999", "2026-11-21", 100, 83001, desc="DEVOLUÇÃO DE VENDA")]
    bi = [{"cliente": "326147", "dia": "2026-11-24", "nota": "83129", "grupo": "ALYSSANDRA", "grupo_bi": "ALYSSANDRA SALES MARINHO", "valor": 5097},
          {"cliente": "326147", "dia": "2026-11-27", "nota": "7480", "grupo": "ALYSSANDRA", "grupo_bi": "ALYSSANDRA SALES MARINHO", "valor": -4152},
          {"cliente": "263197", "dia": "2026-11-23", "nota": "83063", "grupo": "ALYSSANDRA", "grupo_bi": "ALYSSANDRA SALES MARINHO", "valor": 390},
          {"cliente": "263197", "dia": "2026-11-23", "nota": "10040", "grupo": "ALYSSANDRA", "grupo_bi": "ALYSSANDRA SALES MARINHO", "valor": -572},
          # devolução que a Fox emitiu (está na API): não entra de novo
          {"cliente": "999", "dia": "2026-11-21", "nota": "83001", "grupo": "ALYSSANDRA", "grupo_bi": "ALYSSANDRA SALES MARINHO", "valor": -100}]
    devs = cb.devolucoes_do_cliente(notas, bi)
    assert sorted((d["NF"]["idnotafiscal"], d["NF"]["valortotalnota"]) for d in devs) == [("10040", 572), ("7480", 4152)], devs
    assert cb.devolucoes_do_cliente(notas + devs, bi) == []   # rodar de novo não duplica
    eq, total = montar_api(notas + devs, date(2026, 11, 1), date(2026, 11, 28))
    assert round(eq[0]["venda"], 2) == 5097 + 572 + 390 + 100 - 100 - 4152 - 572, eq
    api = cb.notas_atacado(notas + devs, date(2026, 11, 1), date(2026, 11, 28))
    conf = cb.comparar(api, bi)
    assert not [m for m in conf["ALYSSANDRA"]["motivos"] if m["dia"] in ("2026-11-27", "2026-11-23")], conf   # os dois casos batem
    ms = cb.motivos_devolucao_cliente(api)["ALYSSANDRA"]
    assert len(ms) == 2 and all(m["diferenca"] == 0 for m in ms)

def t_atacado_no_varejo():
    """Venda da equipe do Atacado numa loja do Varejo: não conta, aparece como motivo informativo (TI, 05/12/2026), com o operador da O.S."""
    def n(vend, codv, os_, valor):
        x = nf(1, 7, "2026-12-02", valor)
        x["NF"]["Comercial"].update({"tipopreco": 1, "nomevendedor": vend, "idvendedor": codv, "idorcamento": os_})
        x["NF"]["Produtos"] = [{"codigo": "9", "descricao": "PASTILHA", "valortotalitem": valor}]
        x["_loja"] = "101"
        return x
    ns = [n("CAMILA RAMOS BRILHANTE", 1, "85289", 924.0), n("JOAO DA LOJA", 2, "85290", 100.0), n("CAMILA RAMOS BRILHANTE", 1, "85291", 50.0)]
    v = cb.notas_varejo(ns, set(), date(2026, 12, 1), date(2026, 12, 4))
    a = cb.notas_varejo(ns, set(), date(2026, 12, 1), date(2026, 12, 4), so_atacado=True)
    assert [x["os"] for x in v] == ["85290"] and [x["os"] for x in a] == ["85289", "85291"]
    m = cb.motivos_atacado_no_varejo(a, {("101", "85291"): "294862"})["XAPURI"]
    assert [x["motivo"] for x in m] == [cb.MOTIVO_ATACADO] * 2 and m[0]["diferenca"] == 0 and m[0]["api"] == 924.0
    assert m[0]["operador"] == "" and "não tem operador" in m[0]["explica"]
    assert m[1]["operador"] == "Graziele Garcia" and "Televendas" in m[1]["explica"]


if __name__ == "__main__":
    n = 0
    for nome, f in list(globals().items()):
        if nome.startswith("t_"):
            f(); n += 1; print("OK", nome)
    print(f"{n} testes OK")
