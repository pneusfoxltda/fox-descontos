"""
validacao_televendas.py · Validação do televendas (TI Fox Pneus, 08/12/2026) · botão "✅ Validação" no painel do televendas (só o admin)
======================================================================================================================================
O cliente cota com o televendas, vai à loja e a loja faz OUTRA cotação, que vira a venda: a O.S. sai sem o operador do televendas e a
venda não conta para a operadora. Este robô faz o "PROCV" do TI, todo dia de manhã:
  · cotações do TELEVENDAS (relatório 782403 + painel 782276) desde o dia 1º de dois meses atrás até ontem (em dez/2026: 01/10 a ontem),
    que NÃO viraram venda (o nº da cotação não está em nenhuma O.S. da API, ConsultaOrcamentos status 2 e 1);
  · × vendas do VAREJO (tipo de preço 1 e 11) dos últimos 7 dias de todas as lojas (API, NotasFiscaisEmitidas, sem canceladas),
    pelos 8 últimos dígitos do telefone (celular ou comercial do cadastro da nota); a venda tem de ser no dia da cotação ou depois;
<<<<<<< HEAD
  · a O.S. da venda JÁ TEM operador (qualquer um) → fica como está; SEM operador → entra na lista com a operadora da cotação mais recente.
  · 🪪 Validação pelo CÓDIGO DO CLIENTE (TI, 08/12/2026): o cliente já comprou com o televendas (O.S. com operador, a cotação já virou venda e
    não aparece no PROCV) e volta a comprar na loja sem operador: o mesmo código do cliente com venda do televendas desde o dia 1º de dois
    meses atrás → a operadora da venda anterior mais recente. Código de "consumidor final" (usado por mais de 5 telefones) fica fora.
    A mesma venda nas duas validações: vale a da cotação ("ambos").
=======
  · a O.S. da venda JÁ TEM operador (qualquer um) → fica como está; SEM operador → entra na lista com a operadora da 1ª cotação (quem atendeu primeiro).
  · 🪪 Validação pelo CÓDIGO DO CLIENTE (TI, 08/12/2026): o cliente já comprou com o televendas (O.S. com operador, a cotação já virou venda e
    não aparece no PROCV) e volta a comprar na loja sem operador: o mesmo código do cliente com venda do televendas desde o dia 1º de dois
    meses atrás → a operadora que vendeu PRIMEIRO para ele no período (TI, 08/12/2026: "já passou por ela"). Código de "consumidor final"
    (usado por mais de 5 telefones) fica fora. A mesma venda nas duas validações ("ambos"): vale a de quem vendeu primeiro (a cotação dele
    não foi usada; se tivesse sido, a O.S. já teria operador e a venda nem entraria).
>>>>>>> origin/main
Grava em validacao_televendas (SQL 52). A API do Movere NÃO grava operador (conferido no Swagger em 08/12/2026); quem coloca é a rotina 348
(pela tela, robô em preparação). Registro público: só contagens. Sem gravar: DRY_RUN=1.
Segredos: ANALYTICS_LOGIN, ANALYTICS_SENHA, SUPABASE_SERVICE_KEY, MOVERE_API_*.
"""
import os, sys, time
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone

import httpx

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import conferir_vendas_movere as cv

ROBO = "validacao_televendas"
DRY = os.environ.get("DRY_RUN") == "1"
DIAS_VENDAS = 7                       # vendas dos últimos 7 dias (TI, 08/12/2026)
TIPOS_VAREJO = {1, 11}                # tipo de preço VAREJO (rotina 440)
REL_COT, DASH_COT = 782403, 782276    # cotações do televendas (as mesmas das Ligações e da seção 12)


def inicio_janela(hoje: date) -> date:
    """Dia 1º de dois meses atrás (TI: em dezembro conta desde 01/10; em janeiro, desde 01/11)."""
    m, a = hoje.month - 2, hoje.year
    if m <= 0:
        m, a = m + 12, a - 1
    return date(a, m, 1)


def tels8(*textos) -> set:
    import inteligencia_mercado as im
    return set().union(*[im.tels_validos(t) for t in textos]) if textos else set()


def operador_da_cotacao(nome: str, operadores: list):
    """Nome do relatório ('KESSYA DIAS MARQUES') → {codigo, nome} da lista do painel (todas as palavras do painel no nome)."""
    import conferencia_bi as cb
    n = cb.casar_nome(nome or "", [o["nome"] for o in operadores])
    return next((o for o in operadores if o["nome"] == n), None)


def cruzar_validacao(cots: list, convertidas: set, os_info: dict, notas: list, ini_v: date, fim_v: date):
    """cots = [{cotacao, data, tels, op}] (op = {codigo, nome}) · convertidas = nºs de cotação que viraram O.S.
    os_info = {(loja, os): {"op": idoperador, "cot": idcotacao}} · notas = [{loja, loja_nome, os, nota, dia, valor, tels, tipo}]
    → (pendentes, resolvidas, contagens). Uma linha por (loja, O.S.)."""
    por_tel = defaultdict(list)
    for c in cots:
        if c["cotacao"] in convertidas or not c.get("op"):
            continue
        for t in c["tels"]:
            por_tel[t].append(c)
    cont = defaultdict(int)
    vendas = {}
    for n in notas:
        if not (ini_v <= n["dia"] <= fim_v) or n.get("tipo") not in TIPOS_VAREJO or not n.get("os"):
            continue
        k = (n["loja"], n["os"])
        v = vendas.setdefault(k, dict(n, valor=0.0))
        v["valor"] += float(n["valor"] or 0)
        v["tels"] = set(v["tels"]) | set(n["tels"])
        v["dia"] = min(v["dia"], n["dia"])
    pend, resol = [], []
    for k, v in vendas.items():
        cands = sorted({c["cotacao"]: c for t in v["tels"] for c in por_tel.get(t, []) if c["data"] <= v["dia"]}.values(),
                       key=lambda c: (c["data"], c["cotacao"]))
        if not cands:
            continue
        cont["batem"] += 1
        info = os_info.get(k) or {}
        if str(info.get("op") or "").strip() not in ("", "0", "None"):
            cont["ja_tem_operador"] += 1
            resol.append({"loja_cod": k[0], "os": k[1]})
            continue
<<<<<<< HEAD
        c = cands[-1]                                   # a cotação mais recente antes da venda
=======
        c = cands[0]                                    # a 1ª cotação no período: quem atendeu primeiro (TI, 08/12/2026)
>>>>>>> origin/main
        cont["sem_operador"] += 1
        pend.append({"loja_cod": k[0], "os": k[1], "loja": v.get("loja_nome") or k[0], "nota": v.get("nota"),
                     "dia": v["dia"].isoformat(), "valor": round(v["valor"], 2), "operador_cod": c["op"]["codigo"],
                     "operador_nome": c["op"]["nome"], "cotacao": c["cotacao"], "cotacao_dia": c["data"].isoformat(),
                     "cotacao_os": str(info.get("cot") or "") or None})
    return pend, resol, dict(cont)


def cruzar_codigo(ant: dict, genericos: set, os_info: dict, notas: list, ini_v: date, fim_v: date):
    """ant = {código do cliente: [{dia, op, os, loja, loja_nome, nota}]} (vendas com operador do televendas desde o início da janela)
    → (pendentes, resolvidas, contagens) da validação pelo código do cliente. Uma linha por (loja, O.S.)."""
    cont = defaultdict(int)
    vendas = {}
    for n in notas:
        if not (ini_v <= n["dia"] <= fim_v) or n.get("tipo") not in TIPOS_VAREJO or not n.get("os"):
            continue
        k = (n["loja"], n["os"])
        v = vendas.setdefault(k, dict(n, valor=0.0))
        v["valor"] += float(n["valor"] or 0)
        v["dia"] = min(v["dia"], n["dia"])
    pend, resol = [], []
    for k, v in vendas.items():
        cod = str(v.get("cli") or "").strip()
        if not cod or cod in genericos:
            continue
        refs = [a for a in ant.get(cod, []) if a["dia"] <= v["dia"] and (a["loja"], a["os"]) != k]
        if not refs:
            continue
        cont["batem"] += 1
        if str((os_info.get(k) or {}).get("op") or "").strip() not in ("", "0", "None"):
            cont["ja_tem_operador"] += 1
            resol.append({"loja_cod": k[0], "os": k[1]})
            continue
<<<<<<< HEAD
        a = max(refs, key=lambda a: (a["dia"], a["os"]))
=======
        a = min(refs, key=lambda a: (a["dia"], a["os"]))      # quem vendeu PRIMEIRO no período (TI, 08/12/2026)
>>>>>>> origin/main
        cont["sem_operador"] += 1
        pend.append({"loja_cod": k[0], "os": k[1], "loja": v.get("loja_nome") or k[0], "nota": v.get("nota"), "dia": v["dia"].isoformat(),
                     "valor": round(v["valor"], 2), "operador_cod": a["op"]["codigo"], "operador_nome": a["op"]["nome"],
                     "validacao": "codigo", "ref_os": a["os"], "ref_nota": a.get("nota") or None, "ref_dia": a["dia"].isoformat(),
                     "ref_loja": a.get("loja_nome") or a["loja"], "cotacao_os": str((os_info.get(k) or {}).get("cot") or "") or None})
    return pend, resol, dict(cont)


def juntar(pend_tel: list, pend_cod: list) -> list:
<<<<<<< HEAD
    """A mesma venda nas duas validações: fica a da cotação (prova mais forte), marcada "ambos", com a venda anterior junto."""
=======
    """A mesma venda nas duas validações ("ambos"): vale a operadora que VENDEU primeiro para o cliente (TI, 08/12/2026), com a cotação junto."""
>>>>>>> origin/main
    por = {(p["loja_cod"], p["os"]): dict(p, validacao="telefone") for p in pend_tel}
    for p in pend_cod:
        k = (p["loja_cod"], p["os"])
        if k in por:
<<<<<<< HEAD
            por[k].update(validacao="ambos", ref_os=p["ref_os"], ref_nota=p["ref_nota"], ref_dia=p["ref_dia"], ref_loja=p["ref_loja"])
=======
            por[k].update(validacao="ambos", operador_cod=p["operador_cod"], operador_nome=p["operador_nome"],
                          ref_os=p["ref_os"], ref_nota=p["ref_nota"], ref_dia=p["ref_dia"], ref_loja=p["ref_loja"])
>>>>>>> origin/main
        else:
            por[k] = p
    return list(por.values())


# ── Leitura ────────────────────────────────────────────────────────────────────────────────────────────────────────
def ler_cotacoes(cli, seg, ini: date, fim: date, operadores: list) -> list:
    import ligacoes_lojas as ll
    import inteligencia_mercado as im
    out = {}
    for a, b in im._pedacos(ini, fim):
        tt = cv.login_analytics(cli, seg["ANALYTICS_LOGIN"], seg["ANALYTICS_SENHA"])
        els = im._filtro(cli, tt, a, b)
        if not els:
            continue
        for c in ll.cotacoes(cv.relatorio(cli, tt, REL_COT, DASH_COT, ll.filtro_dias(els))):
            out[str(c["cotacao"])] = {"cotacao": str(c["cotacao"]), "data": c["data"], "tels": tels8(c["telefone"]),
                                      "op": operador_da_cotacao(c.get("operador"), operadores)}
        print(f"📄 Cotações do televendas {a:%d/%m} a {b:%d/%m}: {len(out)} até agora")
    return list(out.values())


def ler_movere(ini_os: date, ini_v: date, fim_v: date, operadores: list = ()):
    import movere_api as ma
    import inteligencia_mercado as im
    convertidas, os_info, notas = set(), {}, []
    ops = {o["codigo"]: o for o in operadores}
    ant, tel_por_cod = defaultdict(list), defaultdict(set)
    with httpx.Client(timeout=180) as c:
        tok = ma.login(c)
        lojas = ma.lojas(c, tok)
        nomes = im.nomes_lojas(ma, c, tok)
        for st in (2, 1):
            for x in ma.buscar_paralelo(c, tok, "/api/ConsultaOrcamentos", ini_os, fim_v, {"status": st}, lojas_=lojas):
                o = x.get("orcamento") or x
                if o.get("idcotacao"):
                    convertidas.add(str(o["idcotacao"]))
                if o.get("idorcamento"):
                    lj, op = str(x.get("_loja") or ""), str((o.get("comercial") or {}).get("idoperador") or "")
                    os_info[(lj, str(o["idorcamento"]))] = {"op": op, "cot": str(o.get("idcotacao") or "")}
                    cl = o.get("cliente") or {}
                    cod = str(cl.get("idclifor") or "").strip()
                    if cod:
                        tel_por_cod[cod] |= tels8(cl.get("fonecelular"), cl.get("fonecom"))
                    d = ma._dia(o.get("dataemissaonf")) if st == 2 else None
                    if st == 2 and cod and op in ops and d:          # 🪪 venda anterior com operador do televendas
                        ant[cod].append({"dia": d, "op": ops[op], "os": str(o["idorcamento"]), "loja": lj, "loja_nome": nomes.get(lj, lj),
                                         "nota": str(o.get("idnotafiscal") or o.get("numeronf") or "") or None})
        for x in ma.buscar_paralelo(c, tok, "/api/NotasFiscaisEmitidas", ini_v, fim_v, lojas_=lojas):
            nf = x.get("NF") or x
            if ma.tipo_nota(nf) != "venda":
                continue
            cm, cl = nf.get("Comercial") or {}, nf.get("Cliente") or {}
            lj = str(x.get("_loja") or "")
            try:
                tipo = int(cm.get("tipopreco") or 0)
            except (TypeError, ValueError):
                tipo = 0
            notas.append({"loja": lj, "loja_nome": nomes.get(lj, lj), "os": str(cm.get("idorcamento") or ""),
                          "nota": str(nf.get("idnotafiscal") or ""), "dia": ma._dia(nf.get("dtaemissao")),
                          "valor": float(nf.get("valortotalnota") or 0), "tels": tels8(cl.get("fonecelular"), cl.get("fonecom")),
                          "tipo": tipo, "cli": str(cl.get("idclifor") or "").strip()})
            if str(cl.get("idclifor") or "").strip():
                tel_por_cod[str(cl.get("idclifor")).strip()] |= tels8(cl.get("fonecelular"), cl.get("fonecom"))
    notas = [n for n in notas if n["dia"]]
    genericos = {c for c, ts in tel_por_cod.items() if len(ts) > 5} | {"0", "1"}   # "consumidor final" e afins
    print(f"🧾 API do Movere: {len(convertidas)} cotações viraram O.S. · {len(os_info)} O.S. · {len(notas)} notas de venda em {DIAS_VENDAS} dias"
          f" · {len(ant)} clientes com venda do televendas · {len(genericos)} códigos genéricos fora")
    return convertidas, os_info, notas, ant, genericos


def gravar(cli, chave, pend, resol):
    r = cli.post(f"{cv.SUPABASE_URL}/rest/v1/rpc/validacao_gravar", headers=cv._sb_headers(chave),
                 json={"p_linhas": pend, "p_resolvidas": resol})
    if r.status_code == 404:
        print("ℹ️ Falta rodar o SQL 52 no Supabase: a lista não foi gravada"); return
    r.raise_for_status()
    print(f"✅ Gravado: {len(pend)} para validar · {len(resol)} já com operador")


def main() -> int:
    import televendas_config as tc
    hoje = datetime.now(cv.TZ_LOJA).date()
    ontem = hoje - timedelta(days=1)
    ini_cot, ini_v = inicio_janela(hoje), ontem - timedelta(days=DIAS_VENDAS - 1)
    seg = {n: os.environ.get(n, "") for n in ("ANALYTICS_LOGIN", "ANALYTICS_SENHA", "SUPABASE_SERVICE_KEY")}
    if any(not v for v in seg.values()):
        print("❌ Faltam segredos"); return 1
    print(f"🔎 Cotações do televendas de {ini_cot:%d/%m/%Y} a {ontem:%d/%m/%Y} × vendas do Varejo de {ini_v:%d/%m} a {ontem:%d/%m}")
    with httpx.Client(timeout=180) as cli:
        cots = ler_cotacoes(cli, seg, ini_cot, ontem, tc.OPERADORES)
        print(f"📄 {len(cots)} cotações do televendas · {sum(1 for c in cots if c['op'])} com operadora reconhecida")
        convertidas, os_info, notas, ant, genericos = ler_movere(ini_cot, ini_v, ontem, tc.OPERADORES)
        p1, r1, c1 = cruzar_validacao(cots, convertidas, os_info, notas, ini_v, ontem)
        p2, r2, c2 = cruzar_codigo(ant, genericos, os_info, notas, ini_v, ontem)
        for nome, p_, c_ in (("📞 8 dígitos (cotação)", p1, c1), ("🪪 código do cliente (venda anterior)", p2, c2)):
            print(f"📊 {nome}: batem {c_.get('batem', 0)} · já com operador {c_.get('ja_tem_operador', 0)} · SEM operador (para validar): "
                  f"{c_.get('sem_operador', 0)} · R$ {sum(p['valor'] for p in p_):,.2f}")
        pend = juntar(p1, p2)
        resol = [r for r in {(x["loja_cod"], x["os"]): x for x in r1 + r2}.values()]
        print(f"📊 lista: {len(pend)} vendas para validar (nas duas: {sum(1 for p in pend if p['validacao'] == 'ambos')}) · "
              f"R$ {sum(p['valor'] for p in pend):,.2f}")
        if DRY:
            print("TESTE: nada foi gravado."); return 0
        gravar(cli, seg["SUPABASE_SERVICE_KEY"], pend, resol)
    return 0


if __name__ == "__main__":
    sys.exit(main())
