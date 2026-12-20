"""Testes do kommo_venda_ganha.py (sem rede). Rodar: python tests/test_kommo_venda_ganha.py"""
import os, sys
from datetime import date as D
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import kommo_venda_ganha as kv

C1, C2, C3 = kv.CAMPOS_VENDA[:3]


def lead(status=89915967, datas=(), pipeline=kv.FUNIL, criado=None):
    return {"id": 26740893, "status_id": status, "pipeline_id": pipeline, "created_at": criado or kv.ts_dia(D(2026, 12, 1)),
            "custom_fields_values": [{"field_id": c, "values": [{"value": kv.ts_dia(d)}]} for c, d in zip(kv.CAMPOS_VENDA, datas)]}


def t_valor():
    assert kv.valor_inteiro(1200.50) == 1200 and kv.valor_inteiro("1999.99") == 1999 and kv.valor_inteiro(None) == 0


def t_primeira_venda():
    p, sit = kv.plano(lead(), D(2026, 12, 10), 1200.5)
    assert sit == "ok" and p["status_id"] == kv.GANHA and p["pipeline_id"] == kv.FUNIL and p["closed_at"] == kv.ts_dia(D(2026, 12, 10))
    assert p["custom_fields_values"] == [{"field_id": C1, "values": [{"value": kv.ts_dia(D(2026, 12, 10))}]}] and p["price"] == 1200


def t_segunda_e_terceira():
    p, sit = kv.plano(lead(status=kv.GANHA, datas=[D(2026, 11, 2)]), D(2026, 12, 10), 300)
    assert sit == "ok" and "status_id" not in p and p["custom_fields_values"][0]["field_id"] == C2 and p["price"] == 300
    p, _ = kv.plano(lead(datas=[D(2026, 11, 2), D(2026, 11, 20)]), D(2026, 12, 10), 50)
    assert p["custom_fields_values"][0]["field_id"] == C3


def t_nao_repete_e_ultima_compra():
    p, sit = kv.plano(lead(status=kv.GANHA, datas=[D(2026, 12, 10)]), D(2026, 12, 10), 999)
    assert sit == "ja_tinha" and "custom_fields_values" not in p                   # a data já estava: não repete
    p, sit = kv.plano(lead(status=kv.GANHA, datas=[D(2026, 12, 20)]), D(2026, 12, 10), 999)
    assert sit == "ok" and "price" not in p                                         # compra mais antiga: o valor fica o da última


def t_avisos():
    assert kv.plano(lead(pipeline=123), D(2026, 12, 10), 1)[1].startswith("cartão em outro funil")
    seis = [D(2026, 11, d) for d in range(1, 7)]
    assert kv.plano(lead(datas=seis), D(2026, 12, 10), 1) == (None, "as 6 vendas do cartão já estão preenchidas")


def t_sem_resposta_nao_fecha():
    p, sit = kv.plano(lead(), D(2026, 12, 10), 500, fechar=False)
    assert sit == "ok" and "status_id" not in p and p["price"] == 500 and p["custom_fields_values"][0]["field_id"] == C1
    # na rodada seguinte (respondeu ou passou o prazo): a data já está, só fecha
    p, sit = kv.plano(lead(datas=[D(2026, 12, 10)]), D(2026, 12, 10), 500, fechar=True)
    assert sit == "ja_tinha" and p["status_id"] == kv.GANHA


def t_escolher():
    a = dict(lead(criado=kv.ts_dia(D(2026, 11, 1))), id=1)
    b = dict(lead(criado=kv.ts_dia(D(2026, 12, 5))), id=2)
    c = dict(lead(criado=kv.ts_dia(D(2026, 12, 15))), id=3)            # entrou depois da venda
    o = dict(lead(pipeline=999, criado=kv.ts_dia(D(2026, 12, 9))), id=4)  # outro funil
    assert kv.escolher([a, b, c, o], D(2026, 12, 10))["id"] == 2
    assert kv.escolher([c], D(2026, 12, 10))["id"] == 3 and kv.escolher([], D(2026, 12, 10)) is None


def t_caminhao_anota():
    """TI 20/12/2026: venda com pneu de caminhão vai como VENDA GANHA e ganha a anotação "Venda com pneu de caminhão" (uma vez só)."""
    class K:
        def __init__(s): s.chamadas = []
        def pedir(s, metodo, rota, **kw): s.chamadas.append((metodo, rota, kw.get("json")))
    class Conv:
        def sem_resposta(s, lead_id): return None
    orig = kv.buscar_cartoes, kv.conversas
    kv.buscar_cartoes = lambda k, ids, contatos=False: [lead()]
    kv.conversas = lambda: Conv()
    try:
        base = {"loja_cod": "5", "os": "87630", "nota": "83514", "dia": "2026-12-10", "valor": 3678, "kommo_lead": 26740893}
        k = K()
        kv._rodar(k, [dict(base, caminhao=True)], {}, "sim", lambda *a, **kw: None, "teste")
        notas = [c for c in k.chamadas if c[1] == "/leads/notes"]
        assert [c[1] for c in k.chamadas] == ["/leads", "/leads/notes"] and notas[0][2][0]["entity_id"] == 26740893
        assert "Venda com pneu de caminhão" in notas[0][2][0]["params"]["text"] and "83514" in notas[0][2][0]["params"]["text"]
        k = K()                                                                    # venda normal: sem anotação
        kv._rodar(k, [dict(base, caminhao=False)], {}, "sim", lambda *a, **kw: None, "teste")
        assert [c[1] for c in k.chamadas] == ["/leads"]
        kv.buscar_cartoes = lambda k, ids, contatos=False: [lead(status=kv.GANHA, datas=[D(2026, 12, 10)])]
        k = K()                                                                    # a data já estava: não anota de novo
        kv._rodar(k, [dict(base, caminhao=True)], {}, "sim", lambda *a, **kw: None, "teste")
        assert not [c for c in k.chamadas if c[1] == "/leads/notes"]
    finally:
        kv.buscar_cartoes, kv.conversas = orig


if __name__ == "__main__":
    n = 0
    for nome, f in list(globals().items()):
        if nome.startswith("t_"):
            f(); print("ok", nome); n += 1
    print(f"✅ {n} testes passaram")
