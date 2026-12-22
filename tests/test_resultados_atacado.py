"""Testes do robô resultados_atacado.py (sem rede). Rodar: python tests/test_resultados_atacado.py"""
import os, sys
from datetime import date
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import resultados_atacado as ra
from varejo_filtros import ler_resumos


def t_dias_uteis_pula_domingo_e_feriado():
    # 25/11/2026 é quarta; 22/11 domingo; 20/11 feriado
    d = ra.dias_uteis(date(2026, 11, 25), {date(2026, 11, 20)})
    assert d == [date(2026, 11, 19), date(2026, 11, 21), date(2026, 11, 23), date(2026, 11, 24), date(2026, 11, 25)], d


def t_dias_a_ler():
    ult = ra.dias_uteis(date(2026, 11, 25), set())
    ja = {date(2026, 11, 20), date(2026, 11, 21), date(2026, 11, 23), date(2026, 11, 24)}
    # hoje e o dia útil anterior sempre; 20/11, 21/11 e 23/11 já lidos
    # o domingo 22/11 (sem expediente) também entra enquanto não foi lido (TI, 21/12/2026: venda em dia sem expediente conta)
    assert ra.dias_a_ler(ult, date(2026, 11, 25), ja) == [date(2026, 11, 22), date(2026, 11, 24), date(2026, 11, 25)]
    assert ra.dias_a_ler(ult, date(2026, 11, 25), ja | {date(2026, 11, 22)}) == [date(2026, 11, 24), date(2026, 11, 25)]
    assert ra.dias_a_ler(ult, date(2026, 11, 25), set()) == [date(2026, 11, d) for d in range(20, 26)]
    # hoje é domingo: lê sexta, sábado e domingo
    assert ra.dias_a_ler(ra.dias_uteis(date(2026, 11, 29), set()), date(2026, 11, 29), set(ra.dias_uteis(date(2026, 11, 29), set()))) == [date(2026, 11, 27), date(2026, 11, 28), date(2026, 11, 29)]


def t_relatorio_e_pneus():
    cab = ["Cod", "Descrição", "Peso Bruto", "Quant.", "Qtd. Mont", "Preço Tabela", "Vlr Venda", "Vlr C Rep", "Vlr Lucro",
           "%Lucro", "% Marg. Liq.", "% Desc. Cond. Pag.", "Qtd. Vendas. Real.", "Ticket Médio"]
    lin = lambda c, n, v, q, it: [str(c), n, "1,0", it, "0,000", "10,00", v, "1,00", "1,00", "1,00", "1,00", "0,00", str(q), "10,00"]
    tot = ["Total Geral:", "1", "2", "0", "1", "1.500,50", "1", "1", "1", "1", "0", "5", "300"]
    toks = (["Resumo por Vendedor"] + cab + lin(303101, "NAYZA  MINELLI", "1.000,50", 3, "40,000") + lin(107560, "KLEBER", "500,00", 2, "10,000") + tot
            + ["Resumo por Estabelecimento"] + cab + lin(10, "FOX-GM", "1.200,50", 4, "45,000") + lin(202, "MANAUS", "300,00", 1, "5,000") + tot
            + ["Valor Venda Líquida (Venda - Devolução)", "1.500,50", "Quantidade Clientes Atendidos", "4"])
    r = ler_resumos("<html>" + "".join(f"<div>{t}</div>" for t in toks) + "</html>")
    lojas, total = ra.lojas_e_total(r)
    assert [l["loja"] for l in lojas] == ["FOX-GM", "MANAUS"] and total["venda"] == 1500.5 and total["clientes"] == 4 and total["itens"] == 50.0
    vend = ra.vendedores(r)
    assert vend[0] == {"cod": "303101", "nome": "Nayza Minelli", "venda": 1000.5, "clientes": 3, "itens": 40.0}
    ra.juntar_pneus(vend, [{"cod": "303101", "itens": 36.0, "clientes": 3}], "cod")
    assert vend[0]["pneus"] == 36.0 and vend[1]["pneus"] == 0.0 and vend[1]["pneus_vendas"] == 0


def t_montar_api():
    from datetime import date as D
    def n(nome, dia, valor, tp=4, tipo="VENDA", itens=(("295/80R22.5 X", 2), ("ALINHAMENTO", 1))):
        return {"NF": {"dtaemissao": f"{dia}T09:00:00", "valortotalnota": valor, "descricaoentradaesaida": tipo,
                       "Comercial": {"tipopreco": tp, "nomevendedor": nome, "idvendedor": 999},
                       "Produtos": [{"descricao": d, "quantidade": q} for d, q in itens]}}
    notas = [n("NAYZA MINELLI PEREIRA OLIVEIRA", "2026-11-10", 1000.0),
             n("NAYZA MINELLI PEREIRA OLIVEIRA", "2026-11-11", 300.0, itens=(("CAMARA 1000R20", 4),)),
             n("NAYZA MINELLI PEREIRA OLIVEIRA", "2026-11-12", 100.0, tipo="DEVOLUCAO DE VENDA", itens=(("295/80R22.5 X", 1),)),
             n("NAYZA MINELLI PEREIRA OLIVEIRA", "2026-11-12", 500.0, tp=1, itens=()),  # tipo VAREJO: conta (TI 29/11)
             n("FULANO DA LOJA", "2026-11-12", 900.0),                                # não é da equipe: fora
             n("KLEBER CAZUZA SILVA", "2026-11-13", 200.0, tipo="TRANSFERENCIA")]     # não é venda: fora
    eq, tot = ra.montar_api(notas, D(2026, 11, 1), D(2026, 11, 30))
    assert len(eq) == 1 and eq[0]["nome"] == "NAYZA" and eq[0]["cod"] == "303101"   # código da 553 (metas)
    x = eq[0]
    assert x["venda"] == 1700.0 and x["clientes"] == 2 and x["pneus"] == 1.0 and x["pneus_vendas"] == 0, x
    assert tot["loja"] == ra.TOTAL and tot["venda"] == 1700.0
    eq2, tot2 = ra.montar_api(notas, D(2026, 11, 10), D(2026, 11, 10))
    assert eq2[0]["venda"] == 1000.0 and eq2[0]["pneus"] == 2.0 and eq2[0]["pneus_vendas"] == 1


def t_passeio_truck():
    """TI, 22/12/2026: Truck = itens das famílias de caminhão (proporcional na nota); o resto é Passeio."""
    from datetime import date as D
    nf = {"NF": {"dtaemissao": "2026-12-10T09:00:00", "valortotalnota": 1100.0, "descricaoentradaesaida": "VENDA",
                 "Comercial": {"tipopreco": 4, "nomevendedor": "NIORRANA CARRIÇO GHISLERI", "idvendedor": 1},
                 "Produtos": [{"codigo": 70943, "descricao": "295/80R22.5 X", "quantidade": 1, "valortotalitem": 750.0},
                              {"codigo": 111, "descricao": "175/70R14 Y", "quantidade": 1, "valortotalitem": 250.0}]}}
    try:
        ra.TRUCK = {"70943"}
        eq, tot = ra.montar_api([nf], D(2026, 12, 1), D(2026, 12, 31))
        assert eq[0]["truck"] == 825.0 and eq[0]["venda"] == 1100.0 and tot["truck"] == 825.0, eq   # 75% da nota (com frete/impostos)
        ra.TRUCK = None
        eq, tot = ra.montar_api([nf], D(2026, 12, 1), D(2026, 12, 31))
        assert "truck" not in eq[0] and "truck" not in tot
    finally:
        ra.TRUCK = None


def t_montar_gm():
    from datetime import date as D
    def n(loja, vend, dia, valor, tipo="VENDA", itens=(("295/80R22.5 X", 2),), canc=False):
        x = {"_loja": loja, "NF": {"dtaemissao": f"{dia}T09:00:00", "valortotalnota": valor, "descricaoentradaesaida": tipo,
                                    "Comercial": {"tipopreco": 1, "nomevendedor": vend, "idvendedor": 7},
                                    "Produtos": [{"descricao": d, "quantidade": q} for d, q in itens]}}
        if canc:
            x["NF"]["Cancelamento"] = {"dtacancelamento": f"{dia}T10:00:00"}
        return x
    notas = [n("10", "JOAO DA SILVA", "2026-11-10", 1000.0), n("10", "JOAO DA SILVA", "2026-11-11", 200.0, itens=(("CAMARA", 3),)),
             n("10", "JOAO DA SILVA", "2026-11-11", 50.0, canc=True), n("1", "JOAO DA SILVA", "2026-11-11", 999.0)]
    m = ra.montar_gm(notas, "10", D(2026, 11, 1), D(2026, 11, 30))
    assert m == [{"cod": "7", "nome": "Joao Da Silva", "venda": 1200.0, "vendas": 2, "pneus": 2.0, "pneus_vendas": 1}], m
    assert ra.montar_gm(notas, "10", D(2026, 11, 11), D(2026, 11, 11))[0]["pneus"] == 0
    assert ra.montar_gm(notas, "10", D(2026, 11, 1), D(2026, 11, 30), {"OUTRO NOME"}) == []          # só a equipe do posto
    assert len(ra.montar_gm(notas, "10", D(2026, 11, 1), D(2026, 11, 30), {"JOAO DA SILVA"})) == 1


if __name__ == "__main__":
    n = 0
    for nome, f in list(globals().items()):
        if nome.startswith("t_"):
            f(); n += 1; print("OK", nome)
    print(f"{n} testes OK")
