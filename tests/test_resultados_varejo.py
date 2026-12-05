"""Testes do robô resultados_varejo.py (sem rede). Rodar: python tests/test_resultados_varejo.py"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import resultados_varejo as rv
from varejo_filtros import ler_resumos


def t_conferencia_explica_revenda():
    # Exemplo (números de mentira): uma loja com uma devolução de REVENDA de 1.266,00; a outra bate.
    v553 = {"ARIQUEMES": 1000.0, "MATRIZ": 500.0}
    ana = {"ARIQUEMES": 2266.0, "MATRIZ": 500.0}
    rev = [{"loja": "ARIQUEMES", "vendedor": "Camila", "dia": "2026-11-13", "cod_cliente": "000001", "nota": "1301", "valor": -1266.0}]
    c = rv.conferir(v553, ana, rev)
    assert c["MATRIZ"]["diferenca"] == 0 and c["MATRIZ"]["motivos"] == []
    a = c["ARIQUEMES"]
    assert a["diferenca"] == -1266.0, a
    assert len(a["motivos"]) == 1 and a["motivos"][0]["motivo"] == "Devolução de REVENDA" and a["motivos"][0]["cod_cliente"] == "000001"


def t_conferencia_sobra_sem_explicacao():
    c = rv.conferir({"CACOAL": 1000.0}, {"CACOAL": 900.0}, [{"loja": "CACOAL", "vendedor": "X", "dia": "2026-11-02", "cod_cliente": "1", "nota": "9", "valor": 60.0}])
    m = c["CACOAL"]["motivos"]
    assert [x["motivo"] for x in m] == ["Venda de REVENDA", "Diferença sem explicação automática"], m
    assert m[1]["valor"] == 40.0


def t_vendedores_somam_a_loja():
    cab = ["Cod", "Descrição", "Peso Bruto", "Quant.", "Qtd. Mont", "Preço Tabela", "Vlr Venda", "Vlr C Rep", "Vlr Lucro",
           "%Lucro", "% Marg. Liq.", "% Desc. Cond. Pag.", "Qtd. Vendas. Real.", "Ticket Médio"]
    lin = lambda c, n, v, q: [str(c), n, "1,0", "2,000", "0,000", "10,00", v, "1,00", "1,00", "1,00", "1,00", "0,00", str(q), "10,00"]
    toks = (["Resumo por Vendedor"] + cab + lin(10, "ANA  SILVA", "1.000,50", 3) + ["FULANO - Principal MOVERE Pagina: 1 de 2", "Resumo por Vendedor"]
            + cab + lin(11, "BIA", "500,00", 2) + ["Total Geral:", "1", "2", "0", "1", "1.500,50", "1", "1", "1", "1", "0", "5", "300"]
            + ["Resumo por Estabelecimento"] + cab + lin(5, "JI-PARANA", "1.500,50", 5)
            + ["Total Geral:", "1", "2", "0", "1", "1.500,50", "1", "1", "1", "1", "0", "5", "300"])
    r = ler_resumos("<html>" + "".join(f"<div>{t}</div>" for t in toks) + "</html>")
    lj, vd = rv.linha_loja(r, "JI-PARANA", 5), rv.linhas_vendedores(r, "JI-PARANA")
    assert lj["venda"] == 1500.5 and lj["clientes"] == 5
    assert [v["nome"] for v in vd] == ["Ana Silva", "Bia"]
    assert round(sum(v["venda"] for v in vd), 2) == lj["venda"]


def t_pneus_por_loja_e_vendedor():
    mes = {"lojas": [{"loja": "MATRIZ", "venda": 10.0}, {"loja": "CACOAL", "venda": 5.0}],
           "vend": [{"loja": "MATRIZ", "cod": "1"}, {"loja": "MATRIZ", "cod": "2"}, {"loja": "CACOAL", "cod": "9"}]}
    rv.juntar_pneus(mes, "MATRIZ", {"itens": 12.0, "clientes": 5}, [{"cod": "1", "itens": 12.0, "clientes": 5}])
    assert mes["lojas"][0]["pneus"] == 12.0 and mes["lojas"][0]["pneus_vendas"] == 5
    assert "pneus" not in mes["lojas"][1]
    assert mes["vend"][0]["pneus"] == 12.0 and mes["vend"][1]["pneus"] == 0.0 and "pneus" not in mes["vend"][2]


def t_gravar_mesmas_colunas():
    enviados = []
    class R:
        status_code, text = 201, ""
        def raise_for_status(self): pass
    class Cli:
        def post(self, url, headers=None, json=None): enviados.append(json); return R()
    rv._post(Cli(), "u", {}, [{"loja": "A", "pneus": 1}, {"loja": "B"}])
    assert enviados[0][1] == {"loja": "B", "pneus": None}


def t_data_analytics():
    assert rv.iso_analytics("11/3/2026") == "2026-11-03"


def t_modo_do_dia():
    from datetime import date as D
    os.environ.pop("MODO", None)
    qua = D(2026, 11, 25)
    assert rv.decidir_modo(qua, 10, D(2026, 11, 24)) == "hoje"          # de dia, com o retrato de ontem
    assert rv.decidir_modo(qua, 19, D(2026, 11, 24)) == "completo"      # 19h: mês completo
    assert rv.decidir_modo(qua, 10, D(2026, 11, 23)) == "completo"      # a rodada das 19h de ontem não aconteceu
    assert rv.decidir_modo(qua, 10, None) == "completo"                 # mês novo, sem retrato
    assert rv.decidir_modo(D(2026, 11, 30), 8, D(2026, 11, 28)) == "hoje"   # segunda: o anterior útil é sábado


def t_situacao_amarelo_e_vermelho():
    base = {"mes": {"lojas": [], "vend": []}, "hoje": {"lojas": [{"loja": "A"}], "vend": []}, "erros": [], "sem_hoje": []}
    assert rv.situacao(dict(base, sem_hoje=["B"]), "hoje", 8) == (True, [])                 # cedo: loja sem venda ainda
    ok, p = rv.situacao(dict(base, sem_hoje=["B"]), "hoje", 14)
    assert ok and p == ["hoje B (sem relatório)"]                                            # 1 faltando: amarelo
    ok, p = rv.situacao(dict(base, sem_hoje=["B", "C", "D"]), "hoje", 14)
    assert not ok and len(p) == 3                                                            # muita coisa: vermelho
    assert rv.situacao(dict(base, hoje={"lojas": [], "vend": []}), "completo", 19)[0] is False   # nada veio



def t_separar_por_loja():
    r = {"estabelecimentos": [{"cod": "1", "venda": 300.0, "vendas": 3, "itens": 5.0, "ticket": 100.0},
                              {"cod": "5", "venda": 50.0, "vendas": 1, "itens": 1.0, "ticket": 50.0},
                              {"cod": "999", "venda": 9.0, "vendas": 1, "itens": 1.0, "ticket": 9.0}],
         "vendedores": [{"cod": "10", "nome": "ANA", "venda": 200.0, "vendas": 2, "itens": 3.0, "ticket": 100.0},
                        {"cod": "11", "nome": "BIA", "venda": 100.0, "vendas": 1, "itens": 2.0, "ticket": 100.0},
                        {"cod": "20", "nome": "CAIO", "venda": 50.0, "vendas": 1, "itens": 1.0, "ticket": 50.0}]}
    s = rv.separar_por_loja(r, {"10": "MATRIZ", "11": "MATRIZ"})          # CAIO (20) não está no mapa
    assert set(s) == {"MATRIZ", "JI-PARANA"}
    lj, vd, bate = s["MATRIZ"]
    assert bate and lj["venda"] == 300.0 and lj["clientes"] == 3 and [v["cod"] for v in vd] == ["10", "11"] and vd[0]["loja"] == "MATRIZ"
    assert s["JI-PARANA"][2] is False                                     # não bate: a loja é lida sozinha


def t_montar_varejo_api():
    from datetime import date as D
    def n(loja, dia, valor, tp=1, tipo="VENDA", itens=(("10", "175/70R14 P", 2, 600.0),), vend=(7, "JOAO DA SILVA")):
        return {"_loja": loja, "NF": {"dtaemissao": f"{dia}T09:00:00", "valortotalnota": valor, "descricaoentradaesaida": tipo,
                "Comercial": {"tipopreco": tp, "idvendedor": vend[0], "nomevendedor": vend[1]},
                "Produtos": [{"codigo": c, "descricao": d, "quantidade": q, "valortotalitem": v} for c, d, q, v in itens]}}
    cad = {"10"}                                                    # cadastro de pneus de carro da API
    notas = [n("1", "2026-11-10", 1000.0, itens=(("10", "175/70R14 P", 2, 600.0), ("S1", "ALINHAMENTO", 1, 400.0))),
             n("1", "2026-11-11", 1000.0, itens=(("10", "175/70R14 P", 1, 500.0), ("T1", "295/80R22.5 X", 1, 500.0))),  # metade caminhão
             n("1", "2026-11-12", 800.0, itens=(("X9", "II E IPI EM GM", 1, 800.0),)),                                   # estranho fora do cadastro
             n("1", "2026-11-12", 300.0, itens=(("10", "II E IPI EM GM", 1, 300.0),)),                                   # estranho no cadastro: conta
             n("1", "2026-11-13", 100.0, tipo="DEVOLUCAO DE VENDA", itens=(("10", "175/70R14 P", 1, 100.0),)),
             n("1", "2026-11-13", 999.0, tp=4),                                                                          # atacado: fora
             n("99", "2026-11-13", 999.0),                                                                               # Guajará/outra loja: fora
             n("5", "2026-11-14", 200.0, itens=(("S1", "ALINHAMENTO", 1, 200.0),), vend=(8, "MARIA")),
             n("8", "2026-11-14", 924.0, vend=(9, "CAMILA RAMOS BRILHANTE")),                                          # equipe do Atacado pelo nome
             n("8", "2026-11-15", 500.0, vend=(318707, "C R BRILHANTE"))]                                          # equipe do Atacado: fora (TI 04/12)
    lojas, vend = rv.montar_varejo(notas, cad, D(2026, 11, 1), D(2026, 11, 30))
    m = {l["loja"]: l for l in lojas}
    assert set(m) == {"MATRIZ", "JI-PARANA"}, m                    # XAPURI só tinha a venda da Camila Ramos (Atacado)
    x = m["MATRIZ"]
    assert x["venda"] == 1000 + 500 + 300 - 100, x["venda"]      # 1000 + metade de 1000 + 300 − devolução 100
    assert x["clientes"] == 2 and x["pneus"] == 2 + 1 + 1 - 1, x  # 3 vendas (a nota só de item estranho sai) − 1 devolução
    assert x["pneus_vendas"] == 2 and m["JI-PARANA"]["venda"] == 200
    assert {v["nome"] for v in vend} == {"Joao Da Silva", "Maria"}
    lh, _ = rv.montar_varejo(notas, cad, D(2026, 11, 14), D(2026, 11, 14))
    assert [l["loja"] for l in lh] == ["JI-PARANA"]


def t_cadastro_inflado_usa_reserva():
    """01/12/2026: a API devolveu 49.912 itens no cadastro de pneus de carro (eram ~3.100): usa a lista guardada."""
    import resultados_varejo as r
    res = r.cadastro_reserva()
    assert len(res) > 3000
    velho = r._cadastro_api, r.CACHE_CAD
    r._cadastro_api = lambda c, t: {str(i) for i in range(50000)}
    r.CACHE_CAD = "/nao/existe/cad.json"
    try:
        assert r.cadastro_carro(None, None) == res
    finally:
        r._cadastro_api, r.CACHE_CAD = velho


def t_ler_api_grava_ontem():
    """Vendido ontem (TI, 05/12/2026): a rodada completa grava o dia útil anterior (segunda → sábado; dia 1º → mês anterior)."""
    from datetime import date as D
    import types, movere_api as ma
    nota = lambda loja, dia, v: {"_loja": loja, "NF": {"dtaemissao": f"{dia}T09:00:00", "valortotalnota": v, "descricaoentradaesaida": "VENDA",
                                 "Comercial": {"tipopreco": 1, "idvendedor": 7, "nomevendedor": "JOAO"},
                                 "Produtos": [{"codigo": "10", "descricao": "175/70R14", "quantidade": 2, "valortotalitem": v}]}}
    base = [nota("1", "2026-11-28", 300.0), nota("1", "2026-11-30", 500.0), nota("1", "2026-12-01", 100.0), nota("5", "2026-12-01", 50.0)]
    pedidos = []
    def buscar(cli, tok, rota, ini, fim, lojas_=None):
        pedidos.append((ini, fim))
        return [dict(x) for x in base if str(x["_loja"]) == lojas_[0] and ini.isoformat() <= x["NF"]["dtaemissao"][:10] <= fim.isoformat()]
    velho = ma.login, ma.buscar_paralelo, rv.cadastro_carro, rv.comparar_com_banco
    ma.login, ma.buscar_paralelo = (lambda c: "tok"), buscar
    rv.cadastro_carro, rv.comparar_com_banco = (lambda c, t: {"10"}), (lambda r, h: None)
    try:
        gravado = []
        res = rv.ler_api(D(2026, 12, 1), "completo", lambda per, lj, vd, dia: gravado.append((per, lj["loja"], lj["venda"], dia)))
        assert min(i for i, _ in pedidos) == D(2026, 11, 30), pedidos          # dia 1º (terça): lê também o 30/11 (segunda)
        o = {l["loja"]: l for l in res["ontem"]["lojas"]}
        assert len(o) == 8 and o["MATRIZ"]["venda"] == 500.0 and o["MATRIZ"]["pneus"] == 2 and o["JI-PARANA"]["venda"] == 0, o
        assert ("ontem", "MATRIZ", 500.0, D(2026, 11, 30)) in gravado
        assert {l["loja"]: l["venda"] for l in res["mes"]["lojas"]} == {"MATRIZ": 100.0, "JI-PARANA": 50.0}   # o mês não pega o 30/11
        pedidos.clear(); gravado.clear()
        res = rv.ler_api(D(2026, 12, 1), "hoje", lambda per, lj, vd, dia: gravado.append(per))
        assert "ontem" not in gravado and pedidos[0][0] == D(2026, 12, 1)       # rodada de hora em hora: só hoje (rápida)
        assert rv.dia_util_anterior(D(2026, 11, 30)) == D(2026, 11, 28)        # segunda → sábado
    finally:
        ma.login, ma.buscar_paralelo, rv.cadastro_carro, rv.comparar_com_banco = velho


if __name__ == "__main__":
    n = 0
    for nome, f in list(globals().items()):
        if nome.startswith("t_"):
            f(); n += 1; print("OK", nome)
    print(f"{n} testes OK")
