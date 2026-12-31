"""Testes da seção 12 · Inteligência de mercado (sem rede): python tests/test_inteligencia_mercado.py"""
import os, sys
from datetime import date, datetime, timezone
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import inteligencia_mercado as im

D = date


def t_medidas():
    assert im.medidas("175/75R14 / 175/70R14") == ["175/75R14", "175/70R14"]
    assert im.medidas("pneu 185 65 r15 e 295/80R22,5") == ["185/65R15", "295/80R22.5"]
    assert im.medidas("205/55-16") == ["205/55R16"]
    assert im.medidas("100/90R18 999/99R99") == []                       # fora da faixa
    assert im.segs_texto("Liso / Misto") == ["Liso", "Misto"]


def t_telefones():
    for t in ("88888888", "99999999", "00000000", "12345678", "(69) 9 9999-9999"):
        assert not im.tels_validos(t), t
    assert im.tels_validos("(69) 99231-4455") == {"92314455"}


def t_segmento():
    conv = {"medidas": ["185/65R15"], "segmentos": [], "medidas_ia": ["185/65R15|Liso", "175/70R14|Liso", "175/70R14|Misto"]}
    s = im.segmentos_por_medida(["185/65R15", "175/70R14", "205/60R15"], "", conv)
    assert s == {"185/65R15": ["Liso"], "175/70R14": [im.NAO_ID], "205/60R15": [im.NAO_ID]}   # IA com 2 segmentos = não identificado
    assert im.segmentos_por_medida(["185/65R15"], "Misto", conv) == {"185/65R15": ["Misto"]}  # o cliente falou vence a IA


def t_preenchimento():
    conv = {"medidas": ["175/75R14", "175/70R14"], "segmentos": [], "medidas_ia": ["175/75R14|Misto", "205/55R16|Liso"]}
    assert im.preenchimento("", "", conv) == {"produtos": "175/75R14 / 175/70R14", "segmento": "Misto"}
    assert im.preenchimento("175/65R14", "", conv) is None                 # já tem Produtos: não sobrescreve
    assert im.preenchimento("", "Liso", conv) is None                      # já tem Segmento
    assert im.preenchimento("", "", {"medidas": [], "medidas_ia": ["205/55R16|Liso"]}) is None   # cliente não pediu medida
    assert im.preenchimento("", "", {"medidas": ["205/55R16"], "segmentos": ["Lameiro"]}) == {"produtos": "205/55R16", "segmento": "Lameiro"}
    assert im.preenchimento("", "", {"medidas": ["205/55R16"]}) == {"produtos": "205/55R16", "segmento": None}


def t_60_dias():
    E = D(2026, 1, 1)
    c = lambda d, op=False, cam="telefone", v=100: {"dia": d, "valor": v, "caminho": cam, "op": op}
    # exemplo do briefing: entrou 01/01, comprou 01/01 e voltou 01/03 (prazo até 02/03): as duas contam
    v = im.compras_validas(E, [], [c(D(2026, 1, 1)), c(D(2026, 3, 1))])
    assert [x["dia"] for x in v] == [D(2026, 1, 1), D(2026, 3, 1)]
    # abril sem orçamento novo: não conta; com operador: conta; com cotação nova 20 dias antes: conta
    assert im.compras_validas(E, [], [c(D(2026, 4, 10))]) == []
    assert im.compras_validas(E, [], [c(D(2026, 4, 10), op=True)])[0]["regra"] == "operador"
    assert im.compras_validas(E, [D(2026, 3, 21)], [c(D(2026, 4, 10))])[0]["regra"] == "60d"
    # venda antes da entrada nunca conta; mesmo dia por 2 caminhos = 1 venda (maior valor)
    assert im.compras_validas(E, [], [c(D(2025, 12, 31))]) == []
    v = im.compras_validas(E, [], [c(D(2026, 1, 5), v=100), c(D(2026, 1, 5), cam="cotacao", v=150)])
    assert len(v) == 1 and v[0]["valor"] == 150 and v[0]["caminhos"] == {"telefone", "cotacao"}


def t_perdas():
    p = datetime(2026, 11, 10, 12, tzinfo=timezone.utc)
    assert im.tipo_perda({"categorias": ["preco", "comprou_outro"]}) == "comprou_outro"      # prioridade 1
    assert im.tipo_perda({"categorias": ["preco"], "sem_estoque": True}) == "preco"
    assert im.tipo_perda({"motivo": "Sem estoque"}) == "sem_estoque"
    assert im.tipo_perda({"categorias": ["sem_interesse"], "preco_em": p, "conversa": True}) == "sem_interesse"
    assert im.tipo_perda({"preco_em": p, "conversa": True, "cli_ult": datetime(2026, 11, 10, 11, tzinfo=timezone.utc)}) == "sumiu"
    assert im.tipo_perda({"preco_em": p, "conversa": True, "cli_ult": datetime(2026, 11, 10, 13, tzinfo=timezone.utc)}) == "outros"
    # sem a conversa lida não dá para saber se sumiu (a última mensagem do cliente é desconhecida)
    assert im.tipo_perda({"preco_em": p, "conversa": False}) == "outros"
    assert im.tipo_perda({"motivo": "Sem retorno: Cotação criada (follow up)"}) == "sumiu"


def t_cruzar_e_montar():
    E = D(2026, 11, 1)
    base = dict(segs={}, cotou=False, fechou=False, compras=[], motivo=None, categorias=[], sem_estoque=False,
                preco_em=None, cli_ult=None, frases=[], conversa=False)
    leads = [dict(base, id=1, loja="Cacoal", entrou=E, medidas=["175/75R14"], tels={"92314455"}, segs={"175/75R14": ["Misto"]}),
             dict(base, id=2, loja="Cacoal", entrou=E, medidas=["175/75R14"], tels={"81112222"}, segs={"175/75R14": ["Liso"]}),
             dict(base, id=3, loja="Manaus", entrou=E, medidas=["185/65R15"], tels={"73334444"}, segs={"185/65R15": ["Liso"]}),
             dict(base, id=4, loja="Manaus", entrou=E, medidas=["185/65R15"], tels={"65556666"}, segs={"185/65R15": ["Liso"]},
                  motivo="Preço"),
             dict(base, id=5, loja="Sem loja", entrou=E, medidas=[], tels=set())]
    cot_tel = {"81112222": [(D(2026, 11, 2), "900")], "73334444": [(D(2026, 11, 3), "901")], "65556666": [(D(2026, 11, 3), "902")]}
    v_tel = {"92314455": [(D(2026, 11, 5), 800.0, False)]}                 # caminho 1
    os_lista = [{"cot": "900", "dia": D(2026, 11, 6), "valor": 700.0, "cod": "5555", "op": True, "tels": set()},   # caminho 2
                {"cot": "", "dia": D(2026, 11, 20), "valor": 650.0, "cod": "7777", "op": False, "tels": {"73334444"}}]
    v_cod = {"7777": [(D(2026, 11, 25), 300.0, False, frozenset({"10001000"}))]}                    # caminho 3 (código achado pela O.S. do telefone)
    from collections import defaultdict
    tel_por_cod = defaultdict(set, {"7777": {"73334444"}})
    im.cruzar(leads, cot_tel, v_tel, v_cod, tel_por_cod, os_lista)
    assert [l["fechou"] for l in leads[:4]] == [True, True, True, False]
    assert leads[1]["cotou"] and not leads[0]["cotou"]
    r = im.montar(leads, D(2026, 10, 1), D(2026, 11, 30))
    g = r["geral"]
    assert (g["procuras"], g["cotacoes"], g["fechadas"]) == (4, 3, 3)
    assert g["perdas"]["preco"] == 1 and g["conv_geral"] == 0.75
    # lead 1: procurou, não recebeu preço e comprou (vai para a lista para conferir no Kommo)
    assert (g["sem_preco"], g["sem_preco_fechou"], g["ids_sem_preco_fechou"]) == (1, 1, [1])
    assert g["fechadas_cotacao"] == 2 and g["conv_cotacao"] == round(2 / 3, 4)
    assert g["vendas"] == 4 and g["faturamento"] == 800 + 700 + 650 + 300
    assert list(r["lojas"]) == ["Cacoal", "Manaus"]
    t = r["lojas"]["Cacoal"]["top"][0]
    assert t["medida"] == "175/75R14" and t["segs"] == {"Misto": 1, "Liso": 1} and t["fechadas"] == 2
    assert r["caminhos"]["telefone"] == 2 and r["caminhos"]["cotacao"] == 1 and r["caminhos"]["codigo"] == 1
    assert r["misto_top"] == [("175/75R14", 1)]
    assert r["caminhos"]["combos"] == {"telefone": 1, "cotacao": 1, "codigo+telefone": 1}
    assert r["caminhos"]["combos_ids"]["cotacao"] == [2]
    # a mesma O.S. achada pelo telefone E pela cotação: os 2 caminhos, uma venda só
    l = dict(base, id=9, loja="Cacoal", entrou=E, medidas=["175/75R14"], tels={"92314455"})
    o = [{"cot": "950", "dia": D(2026, 11, 6), "valor": 500.0, "cod": "", "op": False, "tels": {"92314455"}}]
    im.cruzar([l], {"92314455": [(D(2026, 11, 2), "950")]}, {}, {}, defaultdict(set), o)
    assert len(l["compras"]) == 1 and l["compras"][0]["caminhos"] == {"telefone", "cotacao"}


def t_lista_vendas():
    """Uma linha por venda, com cartão, cotação, O.S., nota, loja e como achou (sem nome nem telefone)."""
    from collections import defaultdict
    E = D(2026, 11, 1)
    l = dict(id=7, loja="Cacoal", entrou=E, medidas=["175/75R14"], tels={"92314455"}, segs={}, cotou=True, fechou=False, compras=[])
    o = [{"cot": "950", "dia": D(2026, 11, 6), "valor": 500.0, "cod": "", "op": True, "tels": set(), "os": "85289",
          "nota": "", "loja": "CACOAL", "aberta": False}]
    v_tel = {"92314455": [(D(2026, 11, 6), 520.0, False, "69751", "CACOAL")]}    # a mesma venda no 742591 (com a nota)
    im.cruzar([l], {"92314455": [(D(2026, 11, 2), "950")]}, v_tel, {}, defaultdict(set), o)
    v = im.lista_vendas([l])
    assert len(v) == 1
    x = v[0]
    assert (x["lead_id"], x["dia"], x["valor"]) == (7, "2026-11-06", 520.0)
    assert x["caminhos"] == ["cotacao", "telefone"] and x["cotacoes"] == ["950"] and x["os"] == ["85289"]
    assert x["notas"] == ["69751"] and x["lojas"] == ["CACOAL"] and x["situacao"] == "nota" and x["operador"]
    assert x["recebeu_preco"] and x["loja_kommo"] == "Cacoal"
    # O.S. ainda aberta (sem nota)
    l2 = dict(l, id=8, compras=[], fechou=False)
    im.cruzar([l2], {"92314455": [(D(2026, 11, 2), "950")]}, {}, {}, defaultdict(set), [dict(o[0], aberta=True)])
    assert im.lista_vendas([l2])[0]["situacao"] == "os_aberta"


def t_sem_cartao():
    """Vendas com operador do televendas na O.S. que não ligam a nenhum cartão com medida: separadas pela origem."""
    from collections import defaultdict
    E = D(2026, 11, 1)
    l = dict(id=7, loja="Cacoal", entrou=E, medidas=["175/75R14"], tels={"92314455"}, segs={}, cotou=True, fechou=False, compras=[])
    base = {"dia": D(2026, 11, 6), "valor": 500.0, "cod": "", "op": True, "op_nome": "Kessya Marques", "nota": "1", "aberta": False}
    o = [dict(base, cot="950", tels={"92314455"}, os="1", loja_cod="6", loja="CACOAL"),          # ligada ao cartão 7
         dict(base, cot="951", tels={"70000001"}, os="2", loja_cod="6", loja="CACOAL"),          # cotação do televendas, outro telefone
         dict(base, cot="", tels={"70000002"}, os="3", loja_cod="201", loja="PARINTINS"),        # 348: sem cotação do televendas
         dict(base, cot="777", tels={"70000003"}, os="4", loja_cod="1", loja="MATRIZ"),          # cotação da loja + 348
         dict(base, cot="", tels={"80000000"}, os="5", loja_cod="8", loja="C.AUTO PVH"),         # cartão do Kommo sem medida
         dict(base, cot="", tels={"70000009"}, os="6", loja_cod="8", loja="C.AUTO PVH", op=False),  # sem operador: fora
         dict(base, cot="", tels={"70000010"}, os="7", loja_cod="8", loja="C.AUTO PVH", dia=D(2026, 8, 30))]  # antes de 01/09: fora
    lig = im.cruzar([l], {"92314455": [(D(2026, 11, 2), "950")]}, {}, {}, defaultdict(set), o)
    sc = im.vendas_sem_cartao(o, lig, {"92314455", "80000000"}, {"950"}, {"950", "951"})
    assert [(v["os"], v["origem"], v["loja"]) for v in sc] == [
        ("2", "cotacao_outro_tel", "Cacoal"), ("3", "inserido_validacao", "Manaus"), ("4", "inserido_validacao", "Matriz (Porto Velho)"),
        ("5", "cartao_sem_medida", "C.Auto Porto Velho")]
    r = im.resumo_sem_cartao(sc, D(2026, 11, 1), D(2026, 11, 30))
    assert r["vendas"] == 4 and r["valor"] == 2000 and r["origens"]["inserido_validacao"]["vendas"] == 2
    assert r["operadores"] == {"Kessya Marques": {"vendas": 4, "valor": 2000.0}}
    assert im.resumo_sem_cartao(sc, D(2026, 12, 1), D(2026, 12, 7))["vendas"] == 0
    v = [x for x in im.lista_vendas([l], sc) if x["lead_id"] == 0]
    assert len(v) == 4 and v[0]["caminhos"] == ["cotacao_outro_tel"] and v[0]["regra"] == "sem_cartao" and v[0]["entrou"] is None


def t_conferencia_profunda():
    """Conferência de 07/12/2026: venda em 2 cartões conta 1 vez · nota cancelada do BI sai · compra antes do cartão vai para 'sem cartão'."""
    from collections import defaultdict
    base = dict(segs={}, cotou=True, fechou=False, compras=[], medidas=["175/75R14"])
    a = dict(base, id=1, loja="Cacoal", entrou=D(2026, 10, 1), tels={"92314455"})
    b = dict(base, id=2, loja="Cacoal", entrou=D(2026, 11, 1), tels={"92314455"})      # mesmo cliente, cartão novo
    v_tel = {"92314455": [(D(2026, 11, 5), 800.0, False, "5001", "CACOAL")]}
    im.cruzar([a, b], {}, v_tel, {}, defaultdict(set), [])
    assert a["fechou"] and b["fechou"]                       # antes: a venda contava nos 2 cartões
    assert im.uma_venda_por_cartao([a, b]) == 1
    assert not a["fechou"] and b["fechou"]                   # fica no cartão que entrou por último antes da venda
    # nota cancelada que o BI ainda mostra
    im.NF_CANCELADAS.clear(); im.NF_VENDAS.clear(); im.NF_CANCELADAS.add("5001")
    vt = {"92314455": [(D(2026, 11, 5), 800.0, False, "5001", "CACOAL"), (D(2026, 11, 6), 90.0, False, "5002", "CACOAL")]}
    vc = {"77": [(D(2026, 11, 5), 800.0, False, frozenset(), "5001", "CACOAL")]}
    assert im.tirar_canceladas(vt, vc) == 2 and [v[3] for v in vt["92314455"]] == ["5002"] and vc["77"] == []
    im.NF_CANCELADAS.clear()
    # O.S. com operador que bate com um cartão, mas a compra foi antes do cartão existir
    c = dict(base, id=3, loja="Cacoal", entrou=D(2026, 11, 10), tels={"81112222"})
    o = [{"cot": "", "dia": D(2026, 11, 2), "valor": 300.0, "cod": "", "op": True, "op_nome": "Ana Clara", "tels": {"81112222"},
          "os": "9", "nota": "1", "loja": "CACOAL", "loja_cod": "6", "aberta": False}]
    lig = im.cruzar([c], {}, {}, {}, defaultdict(set), o)
    cont = {i for l in [c] for x in l["compras"] for i in x.get("_ids") or ()}
    sc = im.vendas_sem_cartao(o, lig, {"81112222"}, set(), set(), cont)
    assert not c["fechou"] and [v["origem"] for v in sc] == ["antes_do_cartao"]


def t_vendidos_e_cartoes():
    """Vendidos no período por medida (cartão de qualquer entrada + sem cartão) e a lista dos cartões por medida."""
    from collections import defaultdict
    from datetime import datetime, timezone
    base = dict(segs={"185/65R15": ["Liso"]}, cotou=True, fechou=False, compras=[], medidas=["185/65R15"], motivo=None, categorias=[],
                sem_estoque=False, preco_em=datetime(2026, 11, 30, 12, tzinfo=timezone.utc), cli_ult=datetime(2026, 11, 30, 11, tzinfo=timezone.utc),
                frases=["quanto fica ••••"], conversa=True)
    a = dict(base, id=1, loja="Manaus", entrou=D(2026, 11, 30), tels={"92314455"})     # entrou em novembro, comprou em dezembro
    b = dict(base, id=2, loja="Manaus", entrou=D(2026, 12, 2), tels={"81112222"})      # recebeu o preço e sumiu
    o = [{"cot": "", "dia": D(2026, 12, 5), "valor": 836.0, "cod": "", "op": True, "op_nome": "Graziele Garcia", "tels": {"92314455"},
          "os": "1", "nota": "9", "loja": "PARINTINS", "loja_cod": "201", "aberta": False, "meds": {"185/65R15": 2}},
         {"cot": "", "dia": D(2026, 12, 1), "valor": 438.0, "cod": "", "op": True, "op_nome": "Kessya Marques", "tels": {"70000001"},
          "os": "2", "nota": "8", "loja": "PARINTINS", "loja_cod": "201", "aberta": False, "meds": {"185/65R15": 1}}]
    lig = im.cruzar([a, b], {}, {}, {}, defaultdict(set), o)
    cont = {i for l in (a, b) for c in l["compras"] for i in c.get("_ids") or ()}
    sc = im.vendas_sem_cartao(o, lig, {"92314455", "81112222"}, set(), set(), cont)
    v = im.vendidos_por_medida([a, b], o, cont, {x["_id"] for x in sc}, D(2026, 12, 1), D(2026, 12, 31))
    assert v["geral"]["185/65R15"] == {"vendas": 2, "pneus": 3} and v["lojas"]["Manaus"]["185/65R15"]["vendas"] == 2
    assert im.vendidos_por_medida([a, b], o, cont, set(), D(2026, 12, 1), D(2026, 12, 31))["geral"]["185/65R15"]["vendas"] == 1
    r = im.montar([a, b], D(2026, 12, 1), D(2026, 12, 31))           # "Este mês": só o b entrou em dezembro
    assert r["geral"]["procuras"] == 1 and r["geral"]["fechadas"] == 0
    cs = {c["lead_id"]: c for c in im.lista_cartoes([a, b])}
    assert cs[1]["fechou"] and cs[1]["comprou_em"] == "2026-12-05" and cs[1]["valor"] == 836 and cs[1]["perda"] is None
    assert not cs[2]["fechou"] and cs[2]["perda"] == "sumiu" and cs[2]["frase"] == "quanto fica ••••" and cs[2]["recebeu_preco"]
    import json; json.dumps(list(cs.values()))                        # vai para o banco: tudo serializável


def t_medida_pelo_bi():
    """Nota cujo item vem "II E IPI EM GM" na API: a medida vem do Item do BI 742591, pela nota (TI, 08/12/2026)."""
    from collections import defaultdict
    im.NF_MEDS.clear()
    linhas = [["Date", "Nome Cliente", "Telefone Celular", "Cód cliente", "idnotafiscal", "Nome Estabelecimento", "Item", "Faturamento"],
              ["01/12/2026", "x", "(92) 99231-4455", "332601", "398381", "PARINTINS", "185/65R15 LISO ENZO G1 TL 88H", "438,00"],
              ["01/12/2026", "x", "(92) 99231-4455", "332601", "398381", "PARINTINS", "SERVIÇO DE MONTAGEM", "0,01"]]
    n = im.vendas_analytics(linhas, defaultdict(list), defaultdict(list), defaultdict(set))
    assert n == 2 and dict(im.NF_MEDS["398381"]) == {"185/65R15": 0.0, "_linhas": 1}
    assert dict(im.CLI_MEDS[("332601", D(2026, 12, 1))]) == {"185/65R15": 0.0, "_linhas": 1}
    im.NF_MEDS.clear(); im.CLI_MEDS.clear()


def t_quantidade_da_api():
    """Nota 398381: a API traz o item como "II E IPI EM GM" (2 un.); a medida vem do BI e a quantidade da API."""
    import types
    import movere_api as ma_real
    im.NF_MEDS.clear(); im.CLI_MEDS.clear(); im.NF_CANCELADAS.clear(); im.NF_VENDAS.clear()
    im.NF_MEDS["398381"].update({"185/65R15": 0.0, "_linhas": 1})
    nota = {"_loja": "201", "NF": {"idnotafiscal": "398381", "descricaoentradaesaida": "VENDA DE MERCADORIA", "dtaemissao": "2026-12-01T00:00:00",
            "valortotalnota": 438, "Comercial": {"idorcamento": "105616"}, "Cliente": {"idclifor": "332601"},
            "Produtos": [{"descricao": "II E IPI EM GM", "quantidade": 2, "valortotalitem": 486.66}]}}
    fake = types.SimpleNamespace(buscar_paralelo=lambda *a, **k: [nota], lojas=lambda *a: ["201"], tipo_nota=ma_real.tipo_nota,
                                 cancelada=ma_real.cancelada, _dia=ma_real._dia)
    r = im.notas_por_os(fake, None, None, D(2026, 12, 1), D(2026, 12, 7))
    assert dict(r[("201", "105616")]["meds"]) == {"185/65R15": 2.0}, r
    # com o XML da NF-e (o que a API devolve em NF.NFe.XMLNFE): a medida e a quantidade vêm dele, sem precisar do BI
    im.NF_MEDS.clear(); im.NF_VENDAS.clear()
    nota["NF"]["NFe"] = {"XMLNFE": '<NFe><infNFe><dest><xNome>CLIENTE</xNome></dest><det nItem="1"><prod><cProd>66100</cProd>'
                                   '<xProd>185/65R15 LISO ENZO G1 TL 88H - SUNSET70 SEM GTIN</xProd><qCom>2.0000</qCom></prod></det>'
                                   '<det nItem="2"><prod><cProd>9</cProd><xProd>VALVULA</xProd><qCom>2.0000</qCom></prod></det></infNFe></NFe>'}
    assert im.itens_do_xml(nota["NF"]) == [("185/65R15 LISO ENZO G1 TL 88H - SUNSET70 SEM GTIN", 2.0), ("VALVULA", 2.0)]
    r = im.notas_por_os(fake, None, None, D(2026, 12, 1), D(2026, 12, 7))
    assert dict(r[("201", "105616")]["meds"]) == {"185/65R15": 2.0}, r
    im.NF_MEDS.clear(); im.NF_VENDAS.clear()


def t_codigo_generico():
    """Código de 'consumidor final' (muita gente com o mesmo código) não serve para o caminho 3."""
    from collections import defaultdict
    E = D(2026, 11, 1)
    l = dict(id=1, loja="Cacoal", entrou=E, medidas=["175/75R14"], tels={"92314455"}, segs={}, cotou=True, fechou=False, compras=[])
    tel_por_cod = defaultdict(set, {"9": {"92314455", "1", "2", "3", "4", "5"}})
    im.cruzar([l], {}, {}, {"9": [(D(2026, 11, 9), 50.0, False, frozenset())]}, tel_por_cod, [])
    assert not l["fechou"]


def t_produtos_pela_cotacao():
    from datetime import date
    import inteligencia_mercado as im
    assert im.item_da_cotacao("PNEU 185/65R15 LISO 88H XBRI") == ("185/65R15", "Liso")
    assert im.item_da_cotacao("PNEU 265/65R17 MISTO A/T 112T") == ("265/65R17", "Misto")
    assert im.item_da_cotacao("PNEU 245/75R16 MUD 120Q") == ("245/75R16", "Lameiro")
    assert im.item_da_cotacao("PNEU 195/75R16C CARGA 107R") == ("195/75R16", "Carga")
    assert im.item_da_cotacao("BALANCEAMENTO") is None
    itens = {"10": [("185/65R15", "Liso"), ("185/65R15", "Misto")], "11": [("175/70R14", "Liso")], "12": [("205/55R16", None)],
             "09": [("195/55R15", "Liso")]}
    cot = {"11111111": [(date(2026, 10, 5), "10"), (date(2026, 10, 5), "11"), (date(2026, 11, 20), "12"), (date(2026, 9, 20), "09")]}
    p = im.preenchimento_cotacao(date(2026, 10, 3), {"11111111"}, cot, itens)
    assert p == {"produtos": "185/65R15 / 175/70R14", "segmento": "Liso / Misto"}, p
    # cotação antes do cartão ou antes de 01/10 não vale; depois do próximo cartão também não
    assert im.preenchimento_cotacao(date(2026, 10, 6), {"11111111"}, cot, itens, ate=date(2026, 11, 1)) is None
    assert im.preenchimento_cotacao(date(2026, 9, 1), {"11111111"}, {"11111111": [(date(2026, 9, 20), "09")]}, itens) is None
    # item sem segmento conhecido: só a medida
    assert im.preenchimento_cotacao(date(2026, 11, 1), {"11111111"}, cot, itens) == {"produtos": "205/55R16", "segmento": None}
    assert im.preenchimento_cotacao(date(2026, 10, 3), {"22222222"}, cot, itens) is None
    lds = [{"id": 1, "entrou": date(2026, 10, 1), "tels": {"a"}}, {"id": 2, "entrou": date(2026, 11, 1), "tels": {"a", "b"}},
           {"id": 3, "entrou": date(2026, 10, 9), "tels": {"c"}}]
    assert im.proximo_cartao(lds) == {1: date(2026, 11, 1), 2: None, 3: None}


class _KommoFalso:
    """Imita o Kommo: recusa (400) o lote que tiver um cartão ruim; ou responde sempre `erro`."""
    def __init__(self, ruins=(), erro=None):
        self.ruins, self.erro, self.gravados, self.pedidos = set(ruins), erro, {}, 0

    def request(self, metodo, url, headers=None, json=None):
        import httpx
        assert metodo == "PATCH"
        self.pedidos += 1
        req = httpx.Request(metodo, url)
        if self.erro:
            return httpx.Response(self.erro, request=req, json={"title": "erro"})
        if self.ruins & {c["id"] for c in json}:
            return httpx.Response(400, request=req, json={"title": "Bad Request", "validation-errors": [
                {"request_id": "0", "errors": [{"code": "NotSupportedChoice", "path": "custom_fields_values.0", "detail": "valor 69999998888"}]}]})
        self.gravados.update({c["id"]: c["custom_fields_values"] for c in json})
        return httpx.Response(200, request=req, json={})


def _preencher(falso, n):
    dorme, im.time.sleep = im.time.sleep, lambda s: None
    try:
        return im.preencher_kommo(im.Kommo(falso, "x"), [(i, {"produtos": "185/65R15", "segmento": "Liso" if i % 2 else None}) for i in range(1, n + 1)])
    finally:
        im.time.sleep = dorme


def t_kommo_recusa_so_o_cartao_ruim():
    f = _KommoFalso()
    assert _preencher(f, 120) == {"feitos": 120, "recusados": [], "parou": None} and f.pedidos == 3
    f = _KommoFalso(ruins={7, 60, 61})
    r = _preencher(f, 120)
    assert r["feitos"] == 117 and [x for x, _ in r["recusados"]] == [7, 60, 61] and r["parou"] is None, r
    assert set(f.gravados) == set(range(1, 121)) - {7, 60, 61}
    assert len(f.gravados[1]) == 2 and len(f.gravados[2]) == 1        # sem segmento: só Produtos
    motivo = r["recusados"][0][1]
    assert "NotSupportedChoice" in motivo and "69999998888" not in motivo, motivo


def t_kommo_problema_geral_nao_derruba():
    f = _KommoFalso(ruins=range(1, 781))          # recusa tudo: para logo, sem centenas de pedidos
    r = _preencher(f, 780)
    assert r["feitos"] == 0 and r["parou"] and f.pedidos == im.MAX_RECUSAS_SEGUIDAS, (r, f.pedidos)
    for erro in (401, 403, 500):
        r = _preencher(_KommoFalso(erro=erro), 60)
        assert r["feitos"] == 0 and r["parou"] and not r["recusados"], r


def t_polegadas():
    """31X10.5R15 (TI, 31/12/2026): cotação, nota e campo Produtos leem igual; peça e serviço continuam sem medida."""
    assert im.item_da_cotacao("31X10.5R15 MISTO A/T+ X-TREK A/T 109S LT") == ("31X10.5R15", "Misto")
    assert im.item_da_cotacao("33X12.5R18 MUD ADVENTURO") == ("33X12.5R18", "Lameiro")
    assert im.item_da_cotacao("31X10.50R15 MUD") == ("31X10.5R15", "Lameiro")
    assert im.item_da_cotacao("185/65R15 LISO") == ("185/65R15", "Liso")
    assert im.item_da_cotacao("VALVULA 14") is None
    assert im.medidas("31X10.5R15 / 265/70R16") == ["265/70R16", "31X10.5R15"]
    assert im.medidas("CODIGO 175 70 14") == []                           # nome de produto: só o formato certo
    assert im.preenchimento("", "", {"medidas": ["31X10.5R15"], "segmentos": ["Misto"]}) == {"produtos": "31X10.5R15", "segmento": "Misto"}


if __name__ == "__main__":
    n = 0
    for nome, f in list(globals().items()):
        if nome.startswith("t_"):
            f(); n += 1; print("ok", nome)
    print(f"✅ {n} testes passaram")
