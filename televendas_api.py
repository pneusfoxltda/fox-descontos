"""
televendas_api.py · Painel do televendas pela API OFICIAL do Movere (sem abrir a rotina 553 no navegador)
=======================================================================================================
Caminho (conferido em 29/11/2026, nov/2026: total do setor −0,04% da 553; cada operador entre −1,2% e +1,5%):
  nota fiscal de VENDA (NotasFiscaisEmitidas) → nº da O.S. (Comercial.idorcamento) → operador da O.S.
  (ConsultaOrcamentos status 2, comercial.idoperador = "Operador Telemarketing", gravado desde a cotação).
Grava EXATAMENTE como o sync_televendas.py (o painel não muda):
  · vendas_televendas          (data_ref, operador_codigo, operador_nome, valor_venda, qtd_clientes, qtd_itens)
  · vendas_televendas_clientes (… codigo_cliente, nome_cliente, codigo_item, descricao_item, quantidade, vlr_venda)
Dias: os dias úteis do mês até hoje + os últimos 5 do mês anterior (igual ao sync). Para ficar rápido, de hora em hora só os
últimos DIAS_RAPIDO dias; a janela toda nas rodadas das 6h e das 17h (Porto Velho) ou com COMPLETO=1.
Valor = vendas − devoluções da O.S. do operador. Clientes = clientes diferentes. Itens = linhas (cliente × item), como no sync.
Se a API falhar, sai com erro e o workflow roda o sync antigo (553) no lugar. O registro é PÚBLICO: só contagens e totais
do setor por operador (como o sync já fazia), nunca nome nem telefone de cliente. DRY_RUN=1: só mostra, não grava.
Segredos: MOVERE_API_AMBIENTE / _USUARIO / _SENHA, SUPABASE_SERVICE_KEY.
"""
import os, sys, time
from datetime import date, datetime, timedelta, timezone

import httpx

import movere_api as ma
import conferir_vendas_movere as cv
from televendas_config import OPERADORES

try:
    import holidays as _hol
    FERIADOS = _hol.Brazil()
except ImportError:
    FERIADOS = set()

TZ_SP = timezone(timedelta(hours=-3))       # o mesmo "hoje" do sync_televendas.py
TZ_PVH = timezone(timedelta(hours=-4))
DIAS_MES_ANT_JANELA = 5
DIAS_RAPIDO = 7
DRY = os.environ.get("DRY_RUN", "") == "1"


def dia_util(d: date) -> bool:
    return d.weekday() != 6 and d not in FERIADOS


def janela(hoje: date) -> list:
    """Do 5º último dia útil do mês anterior até hoje, TODOS os dias: domingo e feriado também (TI, 21/12/2026: o televendas
    agenda e o cliente compra na loja num dia sem expediente; a venda conta para o setor)."""
    ini_ant = (hoje.replace(day=1) - timedelta(days=1)).replace(day=1)
    ant = [ini_ant + timedelta(days=i) for i in range((hoje.replace(day=1) - ini_ant).days)]
    uteis = [d for d in ant if dia_util(d)][-DIAS_MES_ANT_JANELA:]
    ini = uteis[0] if uteis else hoje.replace(day=1)
    return [ini + timedelta(days=i) for i in range((hoje - ini).days + 1)]


def dias_desta_rodada(hoje: date, hora_pvh: int, completo: bool) -> list:
    """RODADA=completo (7h45 e última do dia): a janela toda · RODADA=hoje (as outras horas): do dia útil anterior até hoje,
    com os dias sem expediente do meio (segunda = sábado + domingo + segunda; TI, 05/12 e 21/12/2026).
    Sem RODADA (rodada à mão ou antiga): janela toda às 7h, 12h e 17h; senão os últimos DIAS_RAPIDO dias."""
    mes = os.environ.get("MES", "").strip()   # à mão (TI, 01/12/2026): "2026-11" relê o mês inteiro (todos os dias)
    if mes:
        a = date(int(mes[:4]), int(mes[5:7]), 1)
        b = min((a.replace(day=28) + timedelta(days=4)).replace(day=1) - timedelta(days=1), hoje)
        return [a + timedelta(days=i) for i in range((b - a).days + 1)]
    j = janela(hoje)
    rodada = os.environ.get("RODADA", "").strip()
    if completo or rodada == "completo":
        return j
    if rodada == "hoje":   # ajuste de ontem (nota tarde, cancelamento, operador) entra na hora seguinte
        ant = [d for d in j if d < hoje and dia_util(d)][-1:]
        return [d for d in j if d >= (ant[0] if ant else hoje)]
    if hora_pvh in (7, 12, 17):
        return j
    return [d for d in j if d >= hoje - timedelta(days=DIAS_RAPIDO)]


def chave_os(loja, numero) -> tuple:
    """O nº da O.S. REPETE entre lojas (30/11/2026: 504 números iguais em lojas diferentes desde set/2026; ex.: uma O.S. de
    XAPURI com o mesmo nº de uma O.S. do televendas em outra loja ia para a operadora errada). Chave = (loja, nº)."""
    return (str(loja or ""), str(numero or ""))


def operador_das_os(os_lista: list, codigos: set) -> dict:
    """{(loja, nº da O.S.): código do operador} só das O.S. dos operadores do painel."""
    out = {}
    for x in os_lista:
        o = x.get("orcamento") or x
        op = str((o.get("comercial") or {}).get("idoperador") or "")
        if o.get("idorcamento") and op in codigos:
            out[chave_os(x.get("_loja"), o["idorcamento"])] = op
    return out


def tirar_fora_do_varejo(notas_brutas: list, cadastro_carro: set):
    """Pneu de caminhão não é venda do televendas (TI, 20/12/2026: nota 83514 de JI-PARANA, item 70943 "II E IPI EM GM", R$ 3.678,
    aparecia para a operadora e o BI não tem). Tira os mesmos itens que o Varejo tira (`varejo_filtros.fora_do_varejo`: pneu pela
    medida ou nome estranho FORA do cadastro de pneus de carro): nota só com esses itens sai; nota com parte deles fica com o valor
    proporcional aos itens que contam (igual ao Varejo). Conferido 01–19/12/2026: explica 4 das 6 "Venda no Movere que não foi para o
    BI" (R$ 10.864) e nenhuma nota que o BI tem. Devolve (notas, quantas saíram, valor tirado)."""
    import varejo_filtros as vf
    out, sairam, tirado = [], 0, 0.0
    for x in notas_brutas:
        nf = x.get("NF") or x
        prods = nf.get("Produtos") or []
        fora = [p for p in prods if vf.fora_do_varejo(str(p.get("codigo") or "").strip(), p.get("descricao"), cadastro_carro)]
        if not fora:
            out.append(x)
            continue
        total = float(nf.get("valortotalnota") or 0)
        soma = sum(float(p.get("valortotalitem") or 0) for p in prods)
        dentro = [p for p in prods if p not in fora]
        parte = (sum(float(p.get("valortotalitem") or 0) for p in dentro) / soma) if soma else 0.0
        if not dentro or parte <= 0:
            sairam += 1
            tirado += total
            continue
        nf2 = dict(nf, Produtos=dentro, valortotalnota=round(total * parte, 2))
        tirado += total - nf2["valortotalnota"]
        out.append(dict(x, NF=nf2) if "NF" in x else dict(nf2, _loja=x.get("_loja")))
    return out, sairam, round(tirado, 2)


def cadastro_carro(cli, tok):
    """O cadastro de pneus de carro do Varejo (guardado 1 dia em .cache). Sem ele, segue sem tirar nada (como antes)."""
    try:
        import resultados_varejo as rv
        return rv.cadastro_carro(cli, tok)
    except Exception as e:
        print(f"⚠️ Não li o cadastro de pneus de carro ({type(e).__name__}): sigo sem tirar o pneu de caminhão")
        return None


def montar(notas_brutas: list, os_op: dict, dias: list) -> dict:
    """{(dia_iso, operador): {"valor", "itens": {(cod_cliente, cod_item): linha}}} a partir das notas da API."""
    validos = {d.isoformat() for d in dias}
    out = {}
    for x in notas_brutas:
        nf = x.get("NF") or x
        op = os_op.get(chave_os(x.get("_loja"), (nf.get("Comercial") or {}).get("idorcamento")))
        if not op:
            continue
        tipo = ma.tipo_nota(nf)
        if tipo == "outra":
            continue
        d = ma._dia(nf.get("dtaemissao"))
        if not d or d.isoformat() not in validos:
            continue
        r = out.setdefault((d.isoformat(), op), {"valor": 0.0, "itens": {}})
        sinal = 1 if tipo == "venda" else -1
        r["valor"] += sinal * float(nf.get("valortotalnota") or 0)
        if tipo != "venda":
            continue
        cl = nf.get("Cliente") or {}
        cod_cli = str(cl.get("idclifor") or "").strip()
        nome = str(cl.get("razaosocial") or cl.get("nome") or cl.get("nomefantasia") or "").strip()
        for p in nf.get("Produtos") or []:
            k = (cod_cli, str(p.get("codigo") or "").strip())
            it = r["itens"].setdefault(k, {"codigo_cliente": cod_cli, "nome_cliente": nome, "codigo_item": k[1],
                                            "descricao_item": str(p.get("descricao") or "").strip(), "quantidade": 0.0, "vlr_venda": 0.0})
            it["quantidade"] += float(p.get("quantidade") or 0)
            it["vlr_venda"] += float(p.get("valortotalitem") or 0)
    return out


def buscar(cli, tok, ini: date, fim: date, log=print):
    """Notas e O.S. (status 2) de todas as lojas no período, em pedaços pedidos ao mesmo tempo (ma.buscar_paralelo)."""
    t0 = time.monotonic()
    lojas_ = ma.lojas(cli, tok)
    notas = ma.buscar_paralelo(cli, tok, "/api/NotasFiscaisEmitidas", ini, fim, lojas_=lojas_)
    # O.S. desde antes do período: pode ter sido aberta antes e faturada dentro dele. Nas rodadas de hora em hora (7 dias) volta
    # 10 dias (menos carga na API); na janela toda (7h, 12h, 17h) volta 30.
    antes = 30 if (fim - ini).days > 10 else 10
    os_ = ma.buscar_paralelo(cli, tok, "/api/ConsultaOrcamentos", ini - timedelta(days=antes), fim, {"status": 2}, lojas_=lojas_)
    log(f"🛰️ API do Movere: {len(notas)} notas e {len(os_)} O.S. de {ini:%d/%m} a {fim:%d/%m} ({time.monotonic() - t0:.0f}s)")
    return notas, os_


def gravar(cli, chave, dias: list, dados: dict, log=print):
    H = cv._sb_headers(chave, {"Prefer": "resolution=merge-duplicates,return=minimal"})
    url, agora = f"{cv.SUPABASE_URL}/rest/v1", datetime.now(TZ_SP).isoformat()
    for d in dias:
        di = d.isoformat()
        for op in OPERADORES:
            r = dados.get((di, op["codigo"]), {"valor": 0.0, "itens": {}})
            linhas = [dict(it, data_ref=di, operador_codigo=op["codigo"], operador_nome=op["nome"], atualizado_em=agora)
                      for it in r["itens"].values() if it["vlr_venda"] > 0]
            # Troca os itens do dia/operador pelos lidos agora (venda cancelada some do painel)
            cli.delete(f"{url}/vendas_televendas_clientes?data_ref=eq.{di}&operador_codigo=eq.{op['codigo']}",
                       headers=cv._sb_headers(chave)).raise_for_status()
            for i in range(0, len(linhas), 400):
                cli.post(f"{url}/vendas_televendas_clientes?on_conflict=data_ref,operador_codigo,codigo_cliente,codigo_item",
                         headers=H, json=linhas[i:i + 400]).raise_for_status()
            total = {"data_ref": di, "operador_codigo": op["codigo"], "operador_nome": op["nome"], "valor_venda": round(r["valor"], 2),
                     "qtd_clientes": len({l["codigo_cliente"] for l in linhas if l["codigo_cliente"]}), "qtd_itens": len(linhas),
                     "atualizado_em": agora}
            cli.post(f"{url}/vendas_televendas?on_conflict=data_ref,operador_codigo", headers=H, json=total).raise_for_status()


def main() -> int:
    if not ma.configurada():
        print("❌ Faltam os segredos da API do Movere (MOVERE_API_*)")
        return 1
    chave = os.environ.get("SUPABASE_SERVICE_KEY", "").strip()
    if not chave and not DRY:
        print("❌ Falta SUPABASE_SERVICE_KEY")
        return 1
    agora = datetime.now(TZ_SP)
    hoje, hora = agora.date(), datetime.now(TZ_PVH).hour
    completo = os.environ.get("COMPLETO", "") == "1"
    dias = dias_desta_rodada(hoje, hora, completo)
    print(f"🔄 Televendas pela API · {agora:%d/%m/%Y %H:%M} · {'janela toda' if len(dias) == len(janela(hoje)) else 'últimos dias'}: "
          f"{', '.join(d.strftime('%d/%m') for d in dias)}")
    with httpx.Client(timeout=120) as cli:
        tok = ma.login(cli)
        notas, os_ = buscar(cli, tok, dias[0], dias[-1])
        cad = cadastro_carro(cli, tok)
        if cad:
            notas, sairam, tirado = tirar_fora_do_varejo(notas, cad)
            print(f"🚛 Pneu de caminhão fora do televendas: {sairam} nota(s) inteira(s) · R$ {tirado:,.2f} tirados")
        os_op = operador_das_os(os_, {o["codigo"] for o in OPERADORES})
        dados = montar(notas, os_op, dias)
        print(f"🎧 O.S. dos operadores: {len(os_op)} · dias com venda: {len({k[0] for k in dados})}")
        for op in OPERADORES:
            tot = sum(v["valor"] for (d, o), v in dados.items() if o == op["codigo"])
            hj = (dados.get((hoje.isoformat(), op["codigo"])) or {}).get("valor", 0.0)
            print(f"   {op['nome']:16} nos dias lidos: R$ {tot:>12,.2f} · hoje: R$ {hj:>10,.2f}")
        if not DRY:
            gravar(cli, chave, dias, dados)
            print("✅ Gravado no banco (vendas_televendas e vendas_televendas_clientes).")
        else:
            print("🧪 Teste: nada gravado.")
        if conferir_agora(hora, completo):
            conferir(cli, tok, notas, os_, dias, hoje, chave)
    return 0


def conferir_agora(hora_pvh: int, completo: bool) -> bool:
    """Conferência com o BI 1x por dia (rodada das 7h45, o BI já atualizou de madrugada), com COMPLETO ou CONFERIR=1."""
    if not (os.environ.get("ANALYTICS_LOGIN") and os.environ.get("ANALYTICS_SENHA")):
        return False
    return hora_pvh == 7 or completo or os.environ.get("CONFERIR", "") == "1"


def conferir(cli, tok, notas, os_, dias, hoje, chave):
    """Nunca derruba o painel: se o BI falhar, só avisa."""
    import conferencia_bi as cb
    try:
        ini, ate = cb.periodo(hoje)
        if dias[0] > ini:   # a janela lida não cobre o mês da conferência (ex.: dia 1º): busca o que falta
            n2, o2 = buscar(cli, tok, ini, dias[0] - timedelta(days=1))
            cad = cadastro_carro(cli, tok)
            if cad:
                n2 = tirar_fora_do_varejo(n2, cad)[0]
            notas, os_ = n2 + notas, o2 + os_
        cb.conferir_televendas(notas, os_, OPERADORES, hoje, chave, gravar_no_banco=not DRY)
    except Exception as e:
        print(f"⚠️ Conferência com o BI não rodou: {type(e).__name__}: {str(e)[:200]}")


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as e:
        print(f"❌ API do Movere falhou: {type(e).__name__}: {str(e)[:200]}")
        sys.exit(1)
