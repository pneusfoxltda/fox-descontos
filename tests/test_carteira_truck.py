"""Testes do robô da Carteira Ativa Truck (sem rede): python tests/test_carteira_truck.py"""
import os
import sys
from datetime import date

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import carteira_truck as ct


def t_linha():
    c = {"codigoCliente": 200240, "razaoSocial": "EMPRESA X", "nomeFantasia": "X", "telefoneCelular": "(69) 99999-1234",
         "telefone": "", "cidade": "PORTO VELHO", "uf": "RO", "limiteCredito": 50000, "limiteCreditoDisponivel": "35.000,50",
         "situacaoCreditoDesc": "Aprovado", "vendedorResponsavel": 311580}
    ln = ct.linha_cliente(c, {"311580"}, "x")
    assert ln["cod_cliente"] == 200240 and ln["vendedor_cod"] == "311580" and ln["celular"] == "69999991234"
    assert ln["limite_disp"] == 35000.5 and ln["telefone"] is None
    assert ct.linha_cliente(dict(c, vendedorResponsavel=0), {"311580"}, "x") is None
    assert ct.linha_cliente(dict(c, vendedorResponsavel=324865), {"311580"}, "x") is None


def t_dias():
    assert ct.dias_uteis(2026, 12) == 23        # dezembro/2026: 23 dias de segunda a sexta
    assert ct.por_dia(300, date(2026, 12, 17)) == 14
    assert ct.por_dia(0, date(2026, 12, 17)) == 0


def t_escolher():
    hoje = date(2026, 12, 17)
    cl = [{"cod_cliente": i, "status": "pendente", "dist_dia": None, "ult_mov": None, "na_carteira": True} for i in range(1, 47)]
    cl[0]["dist_dia"] = "2026-12-17"                         # já entrou hoje: fora
    cl[1]["ult_mov"] = "2026-12-15T10:00:00+00:00"           # trabalhado/comprou: continua na vez (roleta)
    cl[2].update(status="agendou", agendado_para="2026-12-19")   # agendado: continua na vez
    cl[3]["dist_dia"] = "2026-12-10"                         # já recebeu: vai para o fim da fila
    cl[4]["na_carteira"] = False
    esc = ct.escolher(cl, hoje)
    cods = [c["cod_cliente"] for c in esc]
    assert len(esc) == 2, len(esc)                           # 45 na carteira ÷ 23 dias = 2
    assert cods == [3, 6], cods                              # nunca distribuídos primeiro (sem contato antes); 2 tem contato recente
    # Roleta: 30 clientes, 10 por dia → em 3 dias todos passam uma vez, sem repetir
    cl = [{"cod_cliente": i, "dist_dia": None, "ult_mov": None} for i in range(1, 31)]
    vistos = []
    for d in (date(2026, 2, 2), date(2026, 2, 3), date(2026, 2, 4)):
        orig = ct.dias_uteis
        ct.dias_uteis = lambda a, m: 3
        esc = ct.escolher(cl, d)
        ct.dias_uteis = orig
        assert len(esc) == 10
        for c in esc:
            c["dist_dia"] = d.isoformat()
        vistos += [c["cod_cliente"] for c in esc]
    assert sorted(vistos) == list(range(1, 31)), vistos



def t_regra_nova():
    """TI, 22/12/2026: Desafio do dia (2, maior Cont.) + de baixo para cima; pausa de 25 dias; volta = o mês; calendário."""
    ct.VOLTA_MES_DESDE = date(2026, 1, 1)   # a regra completa (sem o limite de dezembro); o limite é testado em t_dezembro
    hoje = date(2026, 12, 22)          # terça · dias úteis até o fim do mês: 22..31 sem o domingo 27 e o Natal 25 = 8
    assert ct.dias_uteis_restantes(hoje, set()) == 8
    assert ct.dias_uteis_restantes(hoje, {24, 31}) == 6
    assert not ct.dia_util(date(2026, 12, 27), set()) and not ct.dia_util(date(2026, 12, 24), {24}) and ct.dia_util(date(2026, 12, 26), set())
    assert not ct.dia_util(date(2026, 12, 25), set()) and not ct.dia_util(date(2027, 1, 1), set())
    # pausa: compra em 01/12 → pausado até 25/12 (25 dias) e volta em 26/12 (o 26º dia)
    c = {"ult_compra": "2026-12-01"}
    assert ct.pausado(c, date(2026, 12, 25)) and not ct.pausado(c, date(2026, 12, 26)) and not ct.pausado({"ult_compra": None}, hoje)
    cl = []
    for i, cont in enumerate([142, 136, 0, 1, 1, 3, 5, 8, 12, 2, 4, 6, 7, 9, 10, 11, 20, 30], start=1):
        cl.append({"cod_cliente": i, "cont": cont, "ult_compra": None, "dist_dia": None, "na_carteira": True, "vendedor_cod": "1"})
    cl[2]["ult_compra"] = "2026-12-10"     # cont 0: comprou há 13 dias → pausado
    cl[3]["ult_compra"] = "2026-11-20"     # cont 1: 33 dias → entra
    cl[4]["ult_compra"] = "2026-11-25"     # cont 1: 28 dias, mais recente → antes do cod 4
    cl[5]["dist_dia"] = "2026-12-03"       # já passou neste mês → fora
    cl[6]["dist_dia"] = "2026-11-28"       # passou no mês passado → volta
    des, dist = ct.escolher_dia(cl, hoje, set())
    # faltam: 18 − pausado(3) − já passou(6) = 16 · 8 dias → 2 por dia (os 2 do desafio)
    assert [c["cod_cliente"] for c in des] == [1, 2], des
    assert dist == [], dist
    des, dist = ct.escolher_dia(cl, hoje, {23, 24, 26, 28, 29, 30, 31})   # só 22/12 (o 25 é Natal) → os 16 hoje
    assert [c["cod_cliente"] for c in des] == [1, 2]
    assert [c["cod_cliente"] for c in dist][:6] == [5, 4, 10, 11, 7, 12], [c["cod_cliente"] for c in dist]   # menor Cont.; Cont. 1: quem comprou mais recente
    assert ct.escolher_dia(cl, date(2026, 12, 27), set()) == ([], [])    # domingo: ninguém
    # Grupo = 1 cliente (empresas dele não entram sozinhas); grupo vazio e cliente tirado da carteira também não
    g = [{"cod_cliente": -1, "cont": 0, "ult_compra": "2026-12-20", "na_carteira": True, "vendedor_cod": "1"},
         {"cod_cliente": 50, "cont": 0, "grupo_cod": -1, "na_carteira": True, "vendedor_cod": "1"},
         {"cod_cliente": -2, "cont": 12, "na_carteira": True, "vendedor_cod": "1"},
         {"cod_cliente": 51, "cont": 7, "retirado_de": "1", "na_carteira": True, "vendedor_cod": "1"},
         {"cod_cliente": 52, "cont": 7, "retirado_de": "9", "na_carteira": True, "vendedor_cod": "1"}]
    assert [c["cod_cliente"] for c in ct.unidades(g)] == [-1, 52]
    assert ct.pausado(g[0], hoje)          # o grupo segue a compra mais recente de qualquer empresa dele
    # Em todos os dias úteis do mês, cada um passa uma vez (sem repetir) e os pausados entram quando completam 26 dias
    cl = [{"cod_cliente": i, "cont": i % 13, "ult_compra": None, "dist_dia": None, "na_carteira": True} for i in range(1, 101)]
    cl[0]["ult_compra"] = "2026-11-20"     # volta a contar em 15/12
    vistos, d = [], date(2026, 12, 1)
    while d.month == 12:
        des, dist = ct.escolher_dia(cl, d, {25})
        for c in des + dist:
            c["dist_dia"] = d.isoformat()
        vistos += [c["cod_cliente"] for c in des + dist]
        d = date.fromordinal(d.toordinal() + 1)
    assert sorted(vistos) == list(range(1, 101)), (len(vistos), len(set(vistos)))


class _SbFalso:
    def __init__(self, linhas, feriados=(), sem85=False):
        self.linhas, self.feriados, self.sem85, self.mudou, self.hist, self.est = linhas, feriados, sem85, [], [], {}

    def get(self, tabela, params):
        import httpx
        if self.sem85 and "dist_tipo" in params:
            raise httpx.HTTPStatusError("x", request=None, response=None)
        if tabela == "carteira_truck_metas":
            return [{"vendedor_cod": f"feriado_{d:02d}"} for d in self.feriados]
        return [dict(c) for c in self.linhas] if tabela == "carteira_truck" else []

    def mudar(self, tabela, filtro, campos):
        self.mudou.append((filtro, campos))

    def inserir(self, tabela, linhas):
        self.hist += linhas

    def estado(self, chave):
        return self.est.get(chave, {})

    def guardar(self, chave, valor):
        self.est[chave] = valor


def t_feriados():
    assert ct.pascoa(2027) == date(2027, 3, 28) and ct.pascoa(2026) == date(2026, 4, 5)
    f = ct.feriados_nacionais(2027)
    assert {date(2027, 2, 8), date(2027, 2, 9), date(2027, 3, 26), date(2027, 1, 1), date(2027, 11, 20)} <= f   # Carnaval, Sexta Santa


def t_dezembro():
    """Dezembro/2026 (TI): ordem e pausa novas, mas no máximo a quantidade de antes (carteira ÷ dias úteis de seg a sex)."""
    ct.VOLTA_MES_DESDE = date(2027, 1, 1)
    cl = [{"cod_cliente": i, "cont": i % 13, "ult_compra": None, "dist_dia": None, "na_carteira": True} for i in range(1, 201)]
    des, dist = ct.escolher_dia(cl, date(2026, 12, 23), set())
    assert len(des) + len(dist) == ct.por_dia(200, date(2026, 12, 23)) == 9 and len(des) == 2
    des, dist = ct.escolher_dia(cl, date(2027, 1, 4), set())        # janeiro: a volta pelo mês (200 ÷ 24 dias úteis restantes)
    assert len(des) + len(dist) == 9, len(des) + len(dist)    # 04 a 31/01 sem os 4 domingos = 24 dias → 9
    ct.VOLTA_MES_DESDE = date(2026, 1, 1)


def t_distribuir():
    from datetime import datetime
    ct.VOLTA_MES_DESDE = date(2026, 1, 1)
    cl = [{"cod_cliente": i, "vendedor_cod": "1", "status": "pendente", "cont": i, "ult_compra": None, "dist_dia": None,
           "na_carteira": True, "ult_mov": None} for i in range(1, 21)]
    cl[19].update(status="agendou", agendado_para="2026-12-30")
    sb = _SbFalso(cl, feriados=(24, 31))
    n = ct.distribuir(sb, {"1": "Fulano"}, datetime(2026, 12, 22, 7, 0, tzinfo=ct.PVH))
    assert n == 4, n                                    # 19 faltam ÷ 6 dias úteis (22,23,26,28,29,30; 24/31 marcados, 25 Natal) = 4
    tipos = {c: d["dist_tipo"] for f, d in sb.mudou for c in f[len("cod_cliente=in.("):-1].split(",")}
    # TI, 29/12/2026: o agendado (20) não entra na roleta do mês; só quem está em Pendente de contato
    assert tipos == {"19": "desafio", "18": "desafio", "1": "distribuicao", "2": "distribuicao"}, tipos
    assert any("Desafio do dia" in h["texto"] for h in sb.hist)
    assert ct.distribuir(sb, {"1": "Fulano"}, datetime(2026, 12, 22, 9, 0, tzinfo=ct.PVH)) == 0    # 1x por dia
    assert ct.distribuir(_SbFalso(cl, feriados=(24,)), {"1": "F"}, datetime(2026, 12, 24, 7, 0, tzinfo=ct.PVH)) == 0   # dia marcado
    # Sem o SQL 85: regra antiga (seg a sex, carteira ÷ dias úteis), sem dist_tipo
    sb = _SbFalso(cl, sem85=True)
    assert ct.distribuir(sb, {"1": "Fulano"}, datetime(2026, 12, 22, 7, 0, tzinfo=ct.PVH)) == 1
    assert all("dist_tipo" not in d for f, d in sb.mudou)


def t_conferir_retiradas():
    """Tirar da carteira: saiu do vendedor → ok; ainda com ele → só avisa depois de uma volta COMPLETA do cadastro que começou
    depois da conclusão (mexer no cliente pela tela não conta como leitura)."""
    class Sb(_SbFalso):
        def get(self, tabela, params):
            if tabela == "carteira_truck_retiradas":
                return [{"id": 1, "cod_cliente": 10, "vendedor_cod": "1", "resp_em": "2026-12-22T12:00:00.5+00:00", "movere": None},
                        {"id": 2, "cod_cliente": 11, "vendedor_cod": "1", "resp_em": "2026-12-22T12:00:00+00:00", "movere": None}]
            return [{"cod_cliente": 10, "vendedor_cod": "2", "na_carteira": True, "retirado_de": "1"},
                    {"cod_cliente": 11, "vendedor_cod": "1", "na_carteira": True, "retirado_de": "1"}]
    sb = Sb([])
    sb.est["varredura"] = {"fim_ini_em": "2026-12-22T09:00:00+00:00"}        # a última volta completa começou ANTES da conclusão
    assert ct.conferir_retiradas(sb) == 1
    assert ({"movere": "ok"}.items() <= dict(sb.mudou[0][1]).items()) and sb.mudou[0][0] == "id=eq.1"
    assert ("cod_cliente=eq.10", {"retirado_de": None}) in sb.mudou                      # mudou de vendedor: volta a aparecer para o novo
    assert not any(f == "id=eq.2" for f, d in sb.mudou)                                   # 11 ainda não foi relido: espera
    # TI, 22/12/2026 (SQL 91): só avisa a Bel 2 dias depois da confirmação (ou do "Continuar") e com o cadastro lido de novo
    from datetime import datetime as _dt, timedelta as _td, timezone as _tz
    agora = _dt.now(_tz.utc)

    class Sb2(_SbFalso):
        def __init__(self, resp, prazo=None):
            super().__init__([]); self.resp, self.prazo = resp, prazo
        def get(self, tabela, params):
            if tabela == "carteira_truck_retiradas":
                return [{"id": 2, "cod_cliente": 11, "vendedor_cod": "1", "resp_em": self.resp, "prazo_desde": self.prazo, "movere": None}]
            return [{"cod_cliente": 11, "vendedor_cod": "1", "na_carteira": True, "retirado_de": None}]
    volta = (agora - _td(hours=1)).isoformat()
    sb = Sb2((agora - _td(days=3)).isoformat())
    sb.est["varredura"] = {"fim_ini_em": volta}
    ct.conferir_retiradas(sb)
    assert any(f == "id=eq.2" and d["movere"] == "nao_saiu" for f, d in sb.mudou)          # 3 dias e ainda com o vendedor: avisa
    sb = Sb2((agora - _td(days=1)).isoformat())
    sb.est["varredura"] = {"fim_ini_em": volta}
    ct.conferir_retiradas(sb)
    assert not sb.mudou                                                                   # só 1 dia: ainda não avisa
    sb = Sb2((agora - _td(days=5)).isoformat(), (agora - _td(days=1)).isoformat())
    sb.est["varredura"] = {"fim_ini_em": volta}
    ct.conferir_retiradas(sb)
    assert not sb.mudou                                                                   # "Continuar" há 1 dia: espera mais


def t_medida():
    assert ct.medida("PNEU 295/80R22.5 XZE2 MICHELIN") == "295/80R22.5"
    assert ct.medida("PNEU 275/80 R 22,5 X") == "275/80R22.5"
    assert ct.medida("PNEU 1000R20 RODOVIARIO") == "10.00R20"
    assert ct.medida("PNEU 11.00-22 LISO") == "11.00R22"
    assert ct.medida("CAMARA 1000-20") == "" and ct.medida("OLEO 15W40") == ""
    assert ct.eh_caminhao("295/80R22.5") and ct.eh_caminhao("215/75R17.5") and not ct.eh_caminhao("185/65R15")


def t_compra():
    nf = {"NF": {"idnotafiscal": "5501", "dtaemissao": "2026-12-10T00:00:00", "valortotalnota": "3200.5",
                 "descricaoentradaesaida": "VENDA DE MERCADORIA", "Cliente": {"idclifor": "200240"},
                 "Comercial": {"idorcamento": "77"},
                 "Produtos": [{"codigo": "1", "descricao": "PNEU 295/80R22.5", "quantidade": "2", "valortotalitem": "3000",
                               "custocompra": "999"},
                              {"codigo": "2", "descricao": "TIRADO", "quantidade": "0", "valortotalitem": "0"}]}, "_loja": "9"}
    ln = ct.compra_de(nf, {200240}, {"9": "RECAP-PVH"})
    assert ln["nota"] == "5501" and ln["loja"] == "9" and ln["loja_nome"] == "RECAP-PVH" and ln["valor"] == 3200.5 and ln["dia"] == "2026-12-10"
    assert ln["itens"] == [{"c": "1", "d": "PNEU 295/80R22.5", "m": "295/80R22.5", "q": 2.0, "t": 3000.0}]   # sem custo
    assert ct.compra_de(nf, {1}) is None                                      # não é da carteira
    nf["NF"]["Cancelamento"] = {"dtacancelamento": "2026-12-11"}
    assert ct.compra_de(nf, {200240}) is None                                 # cancelada


def t_orcamento():
    o = {"idcotacao": "976880", "dtcriacaocotacao": "2026-12-16T14:35:10", "valortotalorcamento": "1200",
         "cliente": {"idclifor": "200240"}, "comercial": {"nomevendedor": "JERILEE"}, "_loja": "3",
         "produtos": [{"codigo": "1", "descricao": "PNEU 295/80R22.5", "codFabricacao": "X1", "quantidade": "1",
                       "precotabela": "1300", "precounitario": "1200", "valortotalitem": "1200", "custocompra": "800"}]}
    ln = ct.orcamento_de(o, {200240}, {"3": "RECAP-PVH"})
    assert ln["numero"] == "976880" and ln["loja_nome"] == "RECAP-PVH" and ln["dia"] == "2026-12-16"
    assert ln["criado_em"] == "2026-12-16T14:35:00-04:00" and ln["vendedor"] == "JERILEE"
    assert "800" not in str(ln) and ln["itens"][0]["u"] == 1300 and ln["itens"][0]["p"] == 1200
    assert ct.orcamento_de(dict(o, cliente={}), {200240}, {}) is None         # cotação sem cliente cadastrado
    # quem fez o orçamento (código do vendedor no Movere): a tela mostra só os que o dono da carteira fez
    assert ct.orcamento_de(dict(o, comercial={"nomevendedor": "JERILEE", "idvendedor": 311580}), {200240}, {})["vendedor_cod"] == "311580"
    assert ln["vendedor_cod"] is None


def t_avulsa():
    por_cod, por_nome = {"311580": "311580"}, {"WAGNER DE BRITO": "201350"}
    base = {"idcotacao": 9001, "dtcriacaocotacao": "2026-12-18T09:15:00", "valortotalorcamento": "1500,50", "_loja": "5"}
    sem = dict(base, cliente={}, comercial={"idvendedor": 311580})
    a = ct.avulsa_de(sem, por_cod, por_nome, {"5": "RECAP-PVH"})
    assert a["vendedor_cod"] == "311580" and a["dia"] == "2026-12-18" and a["loja_nome"] == "RECAP-PVH" and "cliente" not in str(a)
    # consumidor final (código 1 ou nome) e pelo nome do vendedor
    assert ct.avulsa_de(dict(base, cliente={"idclifor": 1}, comercial={"idvendedor": 311580}), por_cod, por_nome, {})
    assert ct.avulsa_de(dict(base, cliente={"idclifor": 555, "razaosocial": "Consumidor Final"}, comercial={"nomevendedor": "Wagner de Brito"}), por_cod, por_nome, {})["vendedor_cod"] == "201350"
    # empresa cadastrada: não é avulsa · vendedor de fora do Truck: não conta
    assert ct.avulsa_de(dict(base, cliente={"idclifor": 123456, "razaosocial": "TRANSPORTES X"}, comercial={"idvendedor": 311580}), por_cod, por_nome, {}) is None
    assert ct.avulsa_de(dict(base, cliente={}, comercial={"idvendedor": 999, "nomevendedor": "OUTRO"}), por_cod, por_nome, {}) is None



def t_avulsa_aberta():
    """SQL 75: a avulsa que virou O.S. (ou sumiu da lista de abertas do período) fica aberta = false."""
    import datetime as dt
    class SB:
        dry = False
        def __init__(self): self.up, self.mud = [], []
        def get(self, t, p):
            if t == "carteira_truck_vendedores": return [{"cod": "311580", "nome": "JOAO"}]
            if "aberta=is.true" in p: return [{"numero": "1"}, {"numero": "2"}, {"numero": "3"}]
            return []
        def upsert(self, t, l, c): self.up += l
        def mudar(self, t, f, c): self.mud.append((f, c["aberta"]))
    o = {"idcotacao": 3, "dtcriacaocotacao": "2026-12-18T09:15:00", "valortotalorcamento": "10", "_loja": "5",
         "cliente": {}, "comercial": {"idvendedor": 311580}}
    ct.SUPABASE_URL = "http://x"
    class Cli:
        def delete(self, *a, **k): pass
    sb = SB(); sb.cli = Cli(); sb.chave = "k"
    hoje = dt.date(2026, 12, 18)
    ct.gravar_avulsas(sb, [o], {}, hoje, hoje - dt.timedelta(days=90))   # completo: 1 e 2 sumiram
    assert sb.up[0]["aberta"] is True and sb.mud == [("aberta=is.true&numero=in.(1,2)", False)]
    sb = SB(); sb.cli = Cli(); sb.chave = "k"
    ct.gravar_avulsas(sb, [o], {}, hoje, None, {"2", "3"})              # rodada curta: só as que viraram O.S. (3 ainda aberta)
    assert sb.mud == [("aberta=is.true&numero=in.(2)", False)]


def t_excel_718():
    import tempfile, openpyxl
    wb = openpyxl.Workbook(); ws = wb.active
    ws.append(["Vendedor: 187187", None, "Grupo de Itens: Todos"]); ws.append([])
    ws.append(["Cód.", None, "Cliente", None, "Pot.", "Celular", "Cont."])   # colunas espalhadas (células mescladas)
    ws.append([None, "Carteira: X"]); ws.append(["Total Clientes : 3"])
    ws.append([322387, None, "A", None, "G", "66", 0]); ws.append([2761, None, "B", None, "M ", "", "32"]); ws.append(["318695", None, "C", None, "Não Atribuído", "", None])
    c = tempfile.mktemp(suffix=".xlsx"); wb.save(c)
    assert ct._ler_718(c) == {322387: 0, 2761: 32}
    # base: mês de hoje − Cont. (32 em 12/2026 → 04/2024; 0 = este mês)
    assert ct.mes_base(date(2026, 12, 18), 32) == date(2024, 4, 1)
    assert ct.mes_base(date(2026, 12, 18), 0) == date(2026, 12, 1)
    assert ct.mes_base(date(2026, 1, 5), 1) == date(2025, 12, 1)

def t_orcamento_virou_venda():
    # hora da nota; sem hora na nota, a da O.S.; devolução/sem cotação não conta
    assert ct.venda_do_orcamento({"idcotacao": 981268, "idorcamento": 555, "dataemissaonf": "2026-12-22T10:25:31"}) == ("981268", "555", "2026-12-22T10:25:00-04:00")
    assert ct.venda_do_orcamento({"idcotacao": 1, "dataemissaonf": "2026-12-22T00:00:00", "datacricaoos": "2026-12-21T16:40:00"})[2] == "2026-12-21T16:40:00-04:00"
    assert ct.venda_do_orcamento({"idcotacao": 1, "dataemissaonf": "2026-12-22"})[2] == "2026-12-22T00:00:00-04:00"
    assert ct.venda_do_orcamento({"idorcamento": 5}) is None
    assert ct.venda_do_orcamento({"idcotacao": 2, "descricaoentradaesaida": "TRANSFERENCIA ENTRE LOJAS"}) is None

    class SB:
        def __init__(s): s.mud, s.hist = [], []
        def get(s, tabela, params):
            if tabela == "carteira_truck_orcamentos":
                return [{"numero": "981268", "cod_cliente": 82691}, {"numero": "981116", "cod_cliente": 124364}]   # 981999 já ligado: não volta
            return [{"cod_cliente": 82691, "grupo_cod": None, "status": "pendente"}, {"cod_cliente": 124364, "grupo_cod": -3, "status": "pendente"}]
        def mudar(s, t, f, c): s.mud.append((t, f, c))
        def inserir(s, t, l): s.hist += l
    sb = SB()
    antes, ct.tem_coluna = ct.tem_coluna, (lambda *a: True)
    n = ct.vendas_dos_orcamentos(sb, [{"idcotacao": 981268, "idorcamento": 555, "dataemissaonf": "2026-12-22T10:25:00"},
                                      {"idcotacao": 981116, "idorcamento": 556, "dataemissaonf": "2026-12-20T09:00:00"}])
    assert n == 2
    orc = [m for m in sb.mud if m[0] == "carteira_truck_orcamentos"]
    assert orc[0][2]["venda_os"] == "555" and orc[0][2]["situacao"] == "fechado"
    # TI, 29/12/2026: o status NÃO muda sozinho; a venda fica só no histórico (no grupo, a linha vai para o grupo)
    assert not [m for m in sb.mud if m[0] == "carteira_truck"]
    assert {h["cod_cliente"] for h in sb.hist} == {82691, -3} and all("Venda confirmada: Sistema Movere" in h["texto"] for h in sb.hist)
    assert all(h["status"] is None and h["tipo"] == "venda" for h in sb.hist)
    assert "às 10:25" in sb.hist[0]["texto"]
    ct.tem_coluna = antes


def t_mesma_venda_mesma_medida():
    # O.S. 555 (orçamento 981268) levou 295/80R22.5. Irmãos do mesmo cliente: 981257 tem a mesma medida → mesma venda;
    # 981200 só tem 275/80R22.5 → continua aberto.
    os_ = {"idcotacao": 981268, "idorcamento": 555, "dataemissaonf": "2026-12-22T10:25:00",
           "produtos": [{"descricao": "PNEU 295/80R22.5 X MULTI", "quantidade": 2}, {"descricao": "PNEU 275/80R22.5 Y", "quantidade": 0}]}
    assert ct.medidas_vendidas(os_) == {"295/80R22.5"}

    class SB:
        def __init__(s): s.mud = []
        def get(s, tabela, params):
            if "numero=in." in params:
                return [{"numero": "981268", "cod_cliente": 82691, "dia": "2026-12-22"}]
            assert "cod_cliente=eq.82691" in params and "numero=neq.981268" in params and "dia=lte.2026-12-22" in params
            return [{"numero": "981257", "dia": "2026-12-22", "itens": [{"d": "PNEU 295/80R22.5 X MULTI"}]},
                    {"numero": "981200", "dia": "2026-12-21", "itens": [{"d": "PNEU 275/80R22.5 Y"}]}]
        def mudar(s, t, f, c): s.mud.append((f, c))
    sb = SB()
    antes, ct.tem_coluna = ct.tem_coluna, (lambda *a: True)
    n = ct.mesma_venda(sb, {"981268": ("981268", "555", "2026-12-22T10:25:00-04:00")}, {"981268": {"295/80R22.5"}})
    ct.tem_coluna = antes
    assert n == 1 and sb.mud[0][0].startswith("numero=eq.981257") and sb.mud[0][1]["venda_de"] == "981268" and sb.mud[0][1]["venda_os"] == "555"



def t_faturamento_do_vendedor():
    """TI, 23/12/2026: faturamento = notas que o VENDEDOR emitiu (qualquer loja, qualquer cliente), devolução desconta,
    cancelada não conta; nota de outro vendedor (mesmo com cliente da carteira) não entra."""
    def nota(num, vend, desc, valor, cancel=False, cli=1):
        nf = {"idnotafiscal": num, "dtaemissao": "2026-12-22T10:00:00", "descricaoentradaesaida": desc, "valortotalnota": valor,
              "Comercial": {"idvendedor": vend}, "Cliente": {"idclifor": cli}}
        if cancel:
            nf["Cancelamento"] = {"dtacancelamento": "2026-12-23"}
        return {"NF": nf, "_loja": "6"}
    V, N = {"187187"}, {"6": "CACOAL"}
    a = ct.venda_do_vendedor(nota("1", "187187", "VENDA DE MERCADORIA", "1000,50"), V, N)
    assert a["valor"] == 1000.5 and a["tipo"] == "venda" and a["loja_nome"] == "CACOAL"
    d = ct.venda_do_vendedor(nota("2", "187187", "DEVOLUÇÃO DE VENDA", "200"), V, N)
    assert d["valor"] == -200 and d["tipo"] == "devolucao"
    assert ct.venda_do_vendedor(nota("3", "187187", "VENDA DE MERCADORIA", "500", cancel=True), V, N) is None
    assert ct.venda_do_vendedor(nota("4", "999999", "VENDA DE MERCADORIA", "700"), V, N) is None
    assert ct.venda_do_vendedor(nota("5", "187187", "VENDA P/ ENTREGA FUTURA - REMESSA FISICA", "900"), V, N) is None


def t_faturamento_da_gerente():
    """TI, 31/12/2026: as 2 vendedoras da gerente contam no geral, pelo nome da nota; ninguém parecido entra."""
    def nota(nome, desc="VENDA DE MERCADORIA", cod=555):
        return {"_loja": "6", "NF": {"idnotafiscal": "1", "dtaemissao": "2026-12-10", "descricaoentradaesaida": desc, "valortotalnota": "100",
                                     "Comercial": {"idvendedor": cod, "nomevendedor": nome}}}
    v = lambda *a, **k: ct.venda_do_vendedor(nota(*a, **k), {"187187"}, {})
    assert v("BELIZIA  AMÉLIA DE ALMEIDA SILVA")["vendedor_cod"] == "fat_bel"
    assert v("Belizia")["vendedor_cod"] == "fat_bel"
    assert v("CARTEIRA 2.0 BEL ")["vendedor_cod"] == "fat_carteira20"
    assert v("CARTEIRA 2.0 BEL", "DEVOLUÇÃO DE VENDA")["valor"] == -100
    assert v("BELIZIA", cod=187187)["vendedor_cod"] == "187187"
    for n in ("BELIZIA SOUZA", "CARTEIRA 2.0", "CARTEIRA 2.0 BELA", "AMELIA DE ALMEIDA SILVA", "", None):
        assert v(n) is None, n


def t_tirar_canceladas():
    apagados = []
    class Cli:
        def delete(s, url, headers=None): apagados.append(url)
    class SB:
        dry, chave, cli = False, "k", Cli()
    assert ct.tirar_canceladas(SB(), "carteira_truck_vendas", {("6", "10"), ("6", "11"), ("10", "5")}) == 3
    assert len(apagados) == 2 and any("loja=eq.6&nota=in.(" in u for u in apagados)



def t_orcamento_zerado_ganha_produto():
    """TI, 23/12/2026: criado dia 22 sem produto; o produto entrou dia 23 → aparece no dia 23 e fica assim nas rodadas seguintes."""
    class SB:
        def __init__(s, rows): s.rows = rows
        def get(s, t, params): return s.rows
    L = lambda: {"900": {"numero": "900", "dia": "2026-12-22", "criado_em": "2026-12-22T11:20:00-04:00", "valor": 1500.0},
                 "901": {"numero": "901", "dia": "2026-12-22", "criado_em": "x", "valor": 800.0}}
    hoje = ct.date(2026, 12, 23)
    ln = L()
    assert ct.produto_hoje(SB([{"numero": "900", "valor": 0, "dia": "2026-12-22", "criado_em": "y"},
                               {"numero": "901", "valor": 800, "dia": "2026-12-22", "criado_em": "x"}]), ln, hoje) == 1
    assert ln["900"]["dia"] == "2026-12-23" and ln["901"]["dia"] == "2026-12-22"
    ln = L()   # rodada seguinte: a API manda dia 22 de novo, mas no banco já está 23
    assert ct.produto_hoje(SB([{"numero": "900", "valor": 1500, "dia": "2026-12-23", "criado_em": "z"}]), ln, ct.date(2026, 12, 24)) == 0
    assert ln["900"]["dia"] == "2026-12-23" and ln["900"]["criado_em"] == "z"



def t_comprou_so_no_mes():
    """TI, 29/12/2026: na virada do mês TODOS os status voltam para Pendente, menos o Agendou; quem teve o status mudado neste mês fica."""
    class SB:
        def __init__(s): s.mud, s.ins = [], []
        def get(s, t, params):
            if t == "carteira_truck":
                assert "status=not.in.(pendente,agendou)" in params
                return [{"cod_cliente": 1, "status": "comprou"}, {"cod_cliente": 2, "status": "perdido"},
                        {"cod_cliente": 3, "status": "sem_interesse"}, {"cod_cliente": 4, "status": "orcamento"}]
            assert "em=gte.2026-12-01" in params and "tipo=in.(status,retorno)" in params
            return [{"cod_cliente": 4}]   # o vendedor mudou o status neste mês: fica
        def mudar(s, t, f, c): s.mud.append((f, c))
        def inserir(s, t, l): s.ins += l
    sb = SB()
    assert ct.virar_mes(sb, ct.date(2026, 12, 1)) == 3
    assert "cod_cliente=in.(1,2,3)" in sb.mud[0][0] and sb.mud[0][1] == {"status": "pendente", "agendado_para": None, "motivo_perda": None}
    assert [h["cod_cliente"] for h in sb.ins] == [1, 2, 3] and "Venda perdida" in sb.ins[1]["texto"]


def t_sc_primeiro_no_desafio():
    """TI, 23/12/2026: Cont. vazio (S/C) vem antes de 190 meses no Desafio do dia; na distribuição fica por último."""
    cl = [{"cod_cliente": 1, "cont": 190, "ult_compra": None, "dist_dia": None, "vendedor_cod": "1"},
          {"cod_cliente": 2, "cont": None, "ult_compra": None, "dist_dia": None, "vendedor_cod": "1"},
          {"cod_cliente": 3, "cont": None, "ult_compra": None, "dist_dia": None, "vendedor_cod": "1"},
          {"cod_cliente": 4, "cont": 158, "ult_compra": None, "dist_dia": None, "vendedor_cod": "1"},
          {"cod_cliente": 5, "cont": 3, "ult_compra": "2026-08-10", "dist_dia": None, "vendedor_cod": "1"},
          {"cod_cliente": 6, "cont": None, "ult_compra": None, "dist_dia": None, "vendedor_cod": "1"}]
    des, dist = ct.escolher_dia(cl, ct.date(2027, 1, 29), set())   # fim do mês: todos entram hoje
    assert [c["cod_cliente"] for c in des] == [2, 3]
    assert dist and dist[0]["cod_cliente"] == 5 and (len(dist) < 4 or dist[-1]["cod_cliente"] == 6)



def t_compra_guarda_vendedor():
    """SQL 98: a compra guarda o vendedor da nota (faturamento do cliente só com as vendas do dono da carteira)."""
    x = {"NF": {"idnotafiscal": "1", "dtaemissao": "2026-11-21T10:00:00", "descricaoentradaesaida": "VENDAS DE MERC/SERV",
                "valortotalnota": "1000,00", "Comercial": {"idvendedor": 2001}, "Cliente": {"idclifor": 99001}, "Produtos": []},
         "_loja": "6"}
    ln = ct.compra_de(x, {99001}, {"6": "CACOAL"})
    assert ln["vendedor_cod"] == "2001" and ln["valor"] == 1000.0


def t_saiu_da_api():
    """TI, 24/12/2026: no fim da volta a API e a 718 precisam concordar. Sumiu da API e não está na 718 = sai (histórico fica) ·
    sumiu da API e está na 718 = aviso sem_api · está na API e não está na 718 = aviso sem_718 · 718 falhou = não mexe."""
    class SB:
        def __init__(s, est, avisos=(), tipo=True):
            s.est, s.mud, s.hist, s.up, s.apag, s.avisos, s.tipo = est, [], [], [], [], dict(avisos), tipo
        def estado(s, k): return dict(s.est)
        def guardar(s, k, v): s.est = v
        def get(s, t, q):
            if t == "carteira_truck_alerta_718":
                if "tipo" in q and not s.tipo:
                    raise RuntimeError("400 column tipo does not exist")
                return [{"cod_cliente": c, "vendedor_cod": "100", "tipo": tp} for c, tp in s.avisos.items()]
            return [{"cod_cliente": 1, "vendedor_cod": "100", "na_carteira": True, "nome": "A"},
                    {"cod_cliente": 2, "vendedor_cod": "100", "na_carteira": True, "nome": "B"},
                    {"cod_cliente": 3, "vendedor_cod": "100", "na_carteira": False, "nome": "C"},
                    {"cod_cliente": -5, "vendedor_cod": "100", "na_carteira": True, "nome": "G"}]
        def upsert(s, t, l, c):
            if t == "carteira_truck_alerta_718":
                s.up += l
        def mudar(s, t, f, c): s.mud.append((f, c))
        def inserir(s, t, l): s.hist += l
        def apagar(s, t, f): s.apag.append(f)
    api = {1: [{"codigoCliente": 1, "vendedorResponsavel": 100, "razaoSocial": "A"}], 2: [{"codigoCliente": 9, "vendedorResponsavel": 555}]}
    velho_get, velho_lista, velho_718 = ct.ma._get, ct.ma._lista, ct.membros_718
    ct.ma._get = lambda cli, tok, rota, par: api.get(par["pagina"], [])
    ct.ma._lista = lambda x: x
    pedidos = []
    try:
        # 2 sumiu da API e não está na 718: sai (1 apareceu na API e está na 718; 3 já fora; -5 é grupo). O aviso antigo do 1 é apagado.
        ct.membros_718 = lambda v: (pedidos.append(v), {"100": {1, 7}})[1]
        sb = SB({}, avisos={1: "sem_api"})
        ct.varrer(None, None, sb, {"100": "NATCHELY", "200": "WAGNER"}, 1)
        assert pedidos == [["100", "200"]], pedidos                         # a 718 de todos os vendedores
        assert sb.mud == [("cod_cliente=in.(2)", {"na_carteira": False})], sb.mud
        assert len(sb.hist) == 1 and sb.hist[0]["cod_cliente"] == 2 and "NATCHELY" in sb.hist[0]["texto"]
        assert sb.apag == ["cod_cliente=in.(1)"] and sb.up == [], (sb.apag, sb.up)
        assert sb.est["vistos"] == [] and sb.est["vistos_ok"] and sb.est["pagina"] == 1
        # 2 sumiu da API mas está na 718 → aviso sem_api; 1 está na API mas não na 718 → aviso sem_718. Ninguém sai.
        ct.membros_718 = lambda v: {"100": {2}}
        sb = SB({})
        ct.varrer(None, None, sb, {"100": "NATCHELY"}, 1)
        assert sb.mud == [] and sb.hist == [], (sb.mud, sb.hist)
        assert sorted((a["cod_cliente"], a["tipo"], a["cliente_nome"]) for a in sb.up) == [(1, "sem_718", "A"), (2, "sem_api", "B")], sb.up
        # o aviso do 2 mudou de situação (era sem_718): aparece de novo mesmo se tinha OK
        sb = SB({}, avisos={2: "sem_718"})
        ct.varrer(None, None, sb, {"100": "NATCHELY"}, 1)
        assert [a for a in sb.up if a["cod_cliente"] == 2][0].get("ok_em", "x") is None, sb.up
        # sem o SQL 100: o 2 continua avisado (sem_api), o caso "na API e fora da 718" fica de fora
        sb = SB({}, tipo=False)
        ct.varrer(None, None, sb, {"100": "NATCHELY"}, 1)
        assert [a["cod_cliente"] for a in sb.up] == [2] and "tipo" not in sb.up[0], sb.up
        # a 718 da vendedora falhou: não mexe e o aviso antigo fica
        ct.membros_718 = lambda v: {}
        sb = SB({}, avisos={1: "sem_718"})
        ct.varrer(None, None, sb, {"100": "NATCHELY"}, 1)
        assert sb.mud == [] and sb.hist == [] and sb.up == [] and sb.apag == [], (sb.mud, sb.up, sb.apag)
        # volta que começou no meio (sem a lista desde a página 1): ninguém sai
        ct.membros_718 = lambda v: {"100": set()}
        sb = SB({"pagina": 2, "ciclo": 3, "completa": True})
        ct.varrer(None, None, sb, {"100": "NATCHELY"}, 1)
        assert sb.mud == [] and sb.hist == [], (sb.mud, sb.hist)
    finally:
        ct.ma._get, ct.ma._lista, ct.membros_718 = velho_get, velho_lista, velho_718

def t_cont_familias():
    """TI, 24/12/2026: Cont. só pelos itens das famílias 17/31/35/10/7/1 e o item 10074; histórico inteiro, de hoje para trás."""
    from datetime import date as D
    assert ct.conta_cont([{"c": "500"}, {"c": "10074"}], {"10074"}) and not ct.conta_cont([{"c": "500"}], {"10074"})
    assert not ct.conta_cont([{"c": "500"}], set())
    chamadas, notas = [], {}

    class SB:
        def __init__(s): s.est = {}
        def estado(s, k): return dict(s.est)
        def guardar(s, k, v): s.est = v
    velho_ler, velho_col, velho_it = ct.ler_compras, ct.tem_coluna, ct.ITENS_CONT

    def ler(cli, tok, sb, carteira, nomes, ini, fim, so_cont=False):
        chamadas.append((ini, fim, so_cont))
        ler.notas = 0 if ini < D(2025, 3, 1) else 10
    ct.ler_compras, ct.tem_coluna, ct.ITENS_CONT = ler, (lambda sb, t, c: True), {"10074"}
    velho_pausa, ct.PAUSA_HIST_CONT = ct.PAUSA_HIST_CONT, False
    try:
        sb = SB()
        assert ct.historico_cont(None, None, sb, set(), {}, D(2026, 12, 24), 5)
        assert chamadas[0] == (D(2026, 12, 1), D(2026, 12, 24), False), chamadas[0]       # começa no mês de hoje
        assert (D(2025, 12, 1), D(2025, 12, 31), False) in chamadas                         # últimos 12 meses: todas as compras
        assert (D(2025, 11, 1), D(2025, 11, 30), True) in chamadas                          # antes: só as que contam
        assert chamadas[-1][0] == D(2024, 9, 1) and sb.est["completo"], (chamadas[-1], sb.est)   # 6 meses seguidos sem nota: fim
        n = len(chamadas)
        assert ct.historico_cont(None, None, sb, set(), {}, D(2026, 12, 24), 5) and len(chamadas) == n   # já lido: não lê de novo
    finally:
        ct.ler_compras, ct.tem_coluna, ct.ITENS_CONT = velho_ler, velho_col, velho_it
        ct.PAUSA_HIST_CONT = velho_pausa


def t_orc_tira_do_mes():
    """TI, 24/12/2026: orçamento do dono no mês tira das tarefas futuras (status Orçamento enviado); de outro vendedor não."""
    from datetime import date as D

    class SB:
        dry = False
        def __init__(s): s.mud, s.hist = [], []
        def get(s, t, q):
            if t == "carteira_truck_orcamentos":
                return [{"numero": "1", "cod_cliente": 10, "vendedor_cod": "100", "dia": "2026-12-05"},
                        {"numero": "2", "cod_cliente": 11, "vendedor_cod": "999", "dia": "2026-12-05"},   # outro vendedor
                        {"numero": "3", "cod_cliente": 12, "vendedor_cod": "100", "dia": "2026-12-05"},   # já entrou na lista do mês
                        {"numero": "4", "cod_cliente": 13, "vendedor_cod": "100", "dia": "2026-12-06"},   # empresa de grupo
                        {"numero": "5", "cod_cliente": 14, "vendedor_cod": "100", "dia": "2026-12-06"}]   # agendado: não muda o status
            base = {10: {"status": "pendente"}, 11: {"status": "pendente"}, 12: {"status": "pendente", "dist_dia": "2026-12-02"},
                    13: {"status": "pendente", "grupo_cod": -1}, -1: {"status": "pendente"}, 14: {"status": "agendou"}}
            return [{"cod_cliente": k, "vendedor_cod": "100", "na_carteira": True, **v} for k, v in base.items()
                    if str(k) in q.split("in.(")[1].split(")")[0].split(",")]
        def mudar(s, t, f, c): s.mud.append((f, c))
        def inserir(s, t, l): s.hist += l
    velho = ct.tem_coluna
    ct.tem_coluna = lambda sb, t, c: True
    try:
        sb = SB()
        assert ct.orc_tira_do_mes(sb, D(2026, 12, 8)) == 3
        # TI, 29/12/2026: o status nunca muda sozinho; só sai das tarefas do mês e fica a linha no histórico
        assert sb.mud == [("cod_cliente=in.(-1,10,14)", {"fora_mes": "2026-12-01"})], sb.mud
        assert all(h["status"] is None and "orçamento nº" in h["texto"] for h in sb.hist) and len(sb.hist) == 3
    finally:
        ct.tem_coluna = velho
    # a distribuição não escolhe quem tem fora_mes deste mês; de outro mês, sim
    cl = [{"cod_cliente": i, "vendedor_cod": "1", "status": "pendente", "cont": i, "na_carteira": True} for i in range(1, 5)]
    cl[0]["fora_mes"] = "2027-01-01"; cl[1]["fora_mes"] = "2026-12-01"
    des, dist = ct.escolher_dia(cl, D(2027, 1, 30), set())     # último dia útil do mês: entram todos os que faltam
    cods = {c["cod_cliente"] for c in des + dist}
    assert cods == {2, 3, 4}, cods


def t_familias_pelo_nome():
    """TI, 24/12/2026: famílias da planilha e grupos de fora achados pelo nome (sem acento, maiúscula)."""
    est = [{"familiasDeItens": [
        {"codigoFamilia": 31, "nomeFamilia": "Multimarcas Truck", "gruposDeItens": []},
        {"codigoFamilia": 4, "nomeFamilia": "SERVIÇOS PRESTADOS", "gruposDeItens": [
            {"codigoGrupo": 90, "nomeGrupo": "2-MONTAGEM TRUCK"}, {"codigoGrupo": 91, "nomeGrupo": "2-RECAPAGEM X"}]},
        {"codigoFamilia": 30, "nomeFamilia": "PASSEIO BRIDGESTONE", "gruposDeItens": [{"codigoGrupo": 92, "nomeGrupo": "2-MONTAGEM TRUCK"}]}]}]
    fams, grupos, faltam = ct.familias_e_grupos(est)
    assert fams == {"31", "4"} and grupos == {"90"}, (fams, grupos)
    assert "RECAPAGEM" in faltam and "MULTIMARCAS TRUCK" not in faltam, faltam


def t_conferencia_so_a_noite():
    """TI, 24/12/2026: cadastro + 718 só depois da última rodada (seg–sex 19h10, sáb 13h10), 1x por dia, domingo não."""
    from datetime import datetime as dt
    tz = ct.PVH
    assert not ct.hora_da_conferencia(dt(2026, 12, 23, 18, 40, tzinfo=tz), {})          # quarta 18h40: ainda não
    assert ct.hora_da_conferencia(dt(2026, 12, 23, 19, 10, tzinfo=tz), {})              # quarta 19h10: a última
    assert not ct.hora_da_conferencia(dt(2026, 12, 23, 19, 40, tzinfo=tz), {"dia": "2026-12-23"})   # já feita hoje
    assert not ct.hora_da_conferencia(dt(2026, 12, 26, 12, 40, tzinfo=tz), {})          # sábado 12h40: ainda não
    assert ct.hora_da_conferencia(dt(2026, 12, 26, 13, 10, tzinfo=tz), {})              # sábado 13h10
    assert not ct.hora_da_conferencia(dt(2026, 12, 27, 20, 0, tzinfo=tz), {})           # domingo: não


def t_roleta_so_pendente():
    """TI, 29/12/2026: só quem está em Pendente de contato entra na roleta do mês (agendado para frente ou qualquer outro status, não)."""
    from datetime import date as D
    cl = [{"cod_cliente": i, "vendedor_cod": "1", "status": st, "cont": i, "na_carteira": True}
          for i, st in enumerate(["pendente", "agendou", "orcamento", "perdido", "comprou", "sem_contato", None], start=1)]
    des, dist = ct.escolher_dia(cl, D(2027, 1, 30), set())     # último dia útil: entram todos os que faltam
    assert {c["cod_cliente"] for c in des + dist} == {1, 7}, des + dist


if __name__ == "__main__":
    for t in [v for k, v in sorted(globals().items()) if k.startswith("t_") and callable(v)]:
        t()
        print("ok", t.__name__)
