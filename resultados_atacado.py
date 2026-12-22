"""
resultados_atacado.py · Robô do "Resultado Atacado" (página /atacado, no modelo do painel do Televendas)
======================================================================================================
Duas vezes por dia (seg–sáb, 8h e 17h30 de Porto Velho), gera a ROTINA 553 do Movere com a Tabela de Preço 2 ATACADO + 5 ATACADO PREMIUM,
todas as lojas, todas as famílias, frete compondo os valores (igual ao relatório que o TI usa), e grava no Supabase:
  · o MÊS até hoje, por vendedor (venda, clientes, itens) + os PNEUS do mês (famílias de pneu);
  · cada um dos ÚLTIMOS 5 DIAS ÚTEIS (seg–sáb, menos feriados), por vendedor: as colunas do painel
    (passando o mouse no valor do dia aparecem os clientes e os itens).
Só a EQUIPE DO ATACADO (EQUIPE_ATACADO, 7 funcionários) entra; o TOTAL SETOR é a soma dela e não há mais
"por loja" (o Movere soma todos os vendedores na loja). Decisão do TI, 26/11/2026.
Hoje e o dia útil anterior são sempre refeitos; os outros dias só se ainda não estiverem no banco.
Nos 3 primeiros dias do mês também fecha o mês anterior.
O registro do GitHub é PÚBLICO: aqui só aparecem contagens (nada de valor nem de cliente).
Segredos: MOVERE_USER, MOVERE_PASS, SUPABASE_SERVICE_KEY. Rodar sem gravar: DRY_RUN=1.
"""
import asyncio, os, re, sys, time
from datetime import date, datetime, timedelta, timezone

import httpx

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import conferir_vendas_movere as cv
from resultados_varejo import _n, _post, linhas_vendedores
from movere_api import tipo_nota, _dia as ma_dia

ROBO = "resultados_atacado"
TZ = timezone(timedelta(hours=-4))
DRY = bool(os.environ.get("DRY_RUN"))
TOTAL = "TOTAL"     # linha com o total do setor em atacado_lojas (também marca que o dia já foi lido)


# ── Contas (testadas em tests/test_resultados_atacado.py) ─────────────────────
def dias_uteis(ate: date, feriados: set, n: int = 5) -> list:
    """Os n últimos dias úteis (seg–sáb, sem feriados) até 'ate' (inclusive), do mais antigo para o mais novo."""
    out, d = [], ate
    while len(out) < n:
        if d.weekday() != 6 and d not in feriados:
            out.append(d)
        d -= timedelta(days=1)
    return sorted(out)


def lojas_e_total(r: dict) -> tuple:
    """Linhas por loja e a linha TOTAL de um relatório da 553."""
    lojas = [{"loja": " ".join(str(e["nome"]).split()), "cod": int(e["cod"]) if str(e["cod"]).lstrip("-").isdigit() else None,
              "venda": _n(e["venda"]), "clientes": int(e["vendas"] or 0), "itens": _n(e["itens"])} for e in r.get("estabelecimentos") or []]
    t = r.get("totais") or {}
    venda = _n(t.get("Valor Venda Líquida (Venda - Devolução)")) if t.get("Valor Venda Líquida (Venda - Devolução)") is not None \
        else round(sum(l["venda"] for l in lojas), 2)
    cli = int(t.get("Quantidade Clientes Atendidos") or 0) or sum(l["clientes"] for l in lojas)
    total = {"loja": TOTAL, "cod": None, "venda": venda, "clientes": cli, "itens": round(sum(l["itens"] for l in lojas), 2)}
    return lojas, total


# Equipe do Atacado (decisão do TI, 26/11/2026): só estes funcionários entram na página e no TOTAL SETOR.
EQUIPE_ATACADO = {   # nome no Movere → nome curto na página (decisão do TI: primeiro nome, ou nome + sobrenome)
    "RAFAELA FERNANDES DA SILVA": "RAFAELA",
    "NIORRANA CARRIÇO GHISLERI": "NIORRANA",
    "CAMILA DA SILVA FEITOZA": "CAMILA SILVA",
    "ALYSSANDRA SALES MARINHO": "ALYSSANDRA",
    "CAMILA RAMOS BRILHANTE": "CAMILA RAMOS",
    "NAYZA MINELLI PEREIRA OLIVEIRA": "NAYZA",
    "KLEBER CAZUZA SILVA": "KLEBER",
}


def _nome(s) -> str:
    import unicodedata
    s = unicodedata.normalize("NFD", str(s or "")).encode("ascii", "ignore").decode()
    return " ".join(s.upper().split())


def apelido(nome: str):
    """Nome curto se for alguém da equipe; None se não for. Aceita nome cortado pelo Movere ("NAYZA MINELLI PEREIRA OLIV")."""
    n = _nome(nome)
    if len(n) < 5:
        return None
    for completo, curto in EQUIPE_ATACADO.items():
        e = _nome(completo)
        if n == e or (len(n) >= 12 and e.startswith(n)) or n.startswith(e):
            return curto
    return None


def da_equipe(nome: str) -> bool:
    return apelido(nome) is not None


def so_equipe(vend: list) -> tuple:
    """Fica só com a equipe e monta a linha TOTAL com a soma dela (vendas, clientes, itens e pneus)."""
    eq = [dict(v, nome=apelido(v.get("nome"))) for v in vend if da_equipe(v.get("nome"))]
    soma = lambda k: round(sum(float(v.get(k) or 0) for v in eq), 2)
    total = {"loja": TOTAL, "cod": None, "venda": soma("venda"), "clientes": int(soma("clientes")), "itens": soma("itens")}
    if any("pneus" in v for v in vend):
        total["pneus"], total["pneus_vendas"] = soma("pneus"), int(soma("pneus_vendas"))
    return eq, total


# Código de cada vendedora na 553 (as metas da página são gravadas por ele: atacado_metas "v:COD", SQL 30/32)
CODIGO_553 = {"NAYZA": "303101", "CAMILA SILVA": "309110", "CAMILA RAMOS": "318707", "NIORRANA": "291608",
              "ALYSSANDRA": "322540", "RAFAELA": "324865", "KLEBER": "107560"}
TIPO_ATACADO = 4    # tipo de preço 4 = ATACADO (rotina 440); conferido 29/11/2026: equipe +0,9% da 553 no mês
_PNEU = [re.compile(r"\b(LT)?\d{3}/\d{2}\s*Z?R\s*\d{2}([.,]5)?\b", re.I), re.compile(r"\b\d{2}X\d{1,2}[.,]\d{2}\s*R\s*\d{2}\b", re.I),
         re.compile(r"\b(\d{3,4}|\d{1,2}[.,]\d{2})\s*[-R]\s*(15|16|17|20|22|24)\b", re.I), re.compile(r"\b\d{1,2}[.,]\d{1,2}\s*-\s*(24|25|26|28|30|32|34|36|38|42)\b")]


def eh_pneu(desc: str) -> bool:
    """Item de pneu pela medida no nome (carro, caminhonete, caminhão, agrícola)."""
    d = str(desc or "")
    return not re.match(r"\s*(CAMARA|CÂMARA|PROTETOR|BICO|VALVULA|VÁLVULA)", d, re.I) and any(r.search(d) for r in _PNEU)


TRUCK = None   # itens de pneu de caminhão (famílias 17/31/35); None = não deu para ler: a tela não separa Passeio × Truck


def montar_api(notas: list, ini: date, fim: date) -> tuple:
    """Linhas da equipe (tipo de preço ATACADO) e a linha TOTAL de um período, a partir das notas da API.
    "truck" = parte da nota nos itens das famílias de caminhão (TI, 22/12/2026; o resto é Passeio)."""
    v = {}
    for x in notas:
        nf = x.get("NF") or x
        cm = nf.get("Comercial") or {}
        # Todos os tipos de preço da equipe contam (TI, 29/11/2026: "pode contar"); os que não são 4 ATACADO aparecem
        # explicados na conferência com o BI ("Outro tipo de preço").
        nome = apelido(cm.get("nomevendedor") or "")
        d = ma_dia(nf.get("dtaemissao"))
        tipo = tipo_nota(nf)
        if not nome or tipo == "outra" or not d or not (ini <= d <= fim):
            continue
        s = 1 if tipo == "venda" else -1
        r = v.setdefault(nome, {"cod": CODIGO_553.get(nome, str(cm.get("idvendedor") or "")), "nome": nome, "venda": 0.0,
                                "clientes": 0, "itens": 0.0, "pneus": 0.0, "pneus_vendas": 0})
        prods = nf.get("Produtos") or []
        r["venda"] += s * float(nf.get("valortotalnota") or 0)
        if TRUCK is not None:
            tot = sum(float(p.get("valortotalitem") or 0) for p in prods)
            tr = sum(float(p.get("valortotalitem") or 0) for p in prods if str(p.get("codigo")) in TRUCK)
            r["truck"] = r.get("truck", 0.0) + (s * float(nf.get("valortotalnota") or 0) * tr / tot if tot else 0.0)
        r["clientes"] += s
        r["itens"] += s * sum(float(p.get("quantidade") or 0) for p in prods)
        pn = sum(float(p.get("quantidade") or 0) for p in prods if eh_pneu(p.get("descricao")))
        r["pneus"] += s * pn
        r["pneus_vendas"] += s * (1 if pn else 0)
    eq = [dict(x, venda=round(x["venda"], 2), itens=round(x["itens"], 2), pneus=round(x["pneus"], 2)) for x in v.values()]
    if TRUCK is not None:
        for x in eq:
            x["truck"] = round(x.get("truck", 0.0), 2)
    soma = lambda k: sum(x[k] for x in eq)
    total = {"loja": TOTAL, "cod": None, "venda": round(soma("venda"), 2), "clientes": int(soma("clientes")), "itens": round(soma("itens"), 2),
             "pneus": round(soma("pneus"), 2), "pneus_vendas": int(soma("pneus_vendas"))}
    if TRUCK is not None:
        total["truck"] = round(sum(x["truck"] for x in eq), 2)
    return eq, total


# ── Venda GM (Guajará-Mirim), TI 29/11/2026: todas as vendas da loja, por vendedor, sem meta ──
DASH_KLEBER = 1186670   # "Kleber - Faturamento Geral Lojas": relatórios "Vendas Guajará Região …" (um por região)


def _cidade(c) -> str:
    """Cidade comparável: sem acento/pontuação, "D'OESTE"/"D OESTE"/"DOESTE" = "DO OESTE", só a parte antes de "(" ."""
    import re
    t = _nome(str(c or "").split("(")[0]).replace("?", " ").replace("'", " ").replace("-", " ")
    t = re.sub(r"\bD\s*OESTE\b|\bDOESTE\b", "DO OESTE", t)
    t = re.sub(r"\bJIPARANA\b", "JI PARANA", t)
    return " ".join(t.split())


def equipe_gm(log=print) -> tuple:
    """Quem trabalha no posto de Guajará-Mirim e as regiões (TI, 30/11/2026), dos relatórios "Vendas Guajará Região …" do painel
    do Kleber no BI: (nomes de todos, [{"nome": região, "vend": {nomes}, "cid": {cidades} | None, "pneu_carro": bool}]).
    ({}, []) se o BI falhar. Os valores são calculados pela API (venda_gm)."""
    import re
    try:
        with httpx.Client(timeout=120) as cli:
            tt = cv.login_analytics(cli, os.environ["ANALYTICS_LOGIN"], os.environ["ANALYTICS_SENHA"])
            md = f"/gdc/md/{cv.PID}"
            pd = cv._gd_json(cli, tt, f"{md}/obj/{DASH_KLEBER}")["projectDashboard"]
            rels = [it["reportItem"]["obj"] for tab in pd["content"].get("tabs") or [] for it in tab.get("items") or [] if it.get("reportItem")]
            dfs, cache = {}, {}

            def titulos(attr, ids):
                if attr not in dfs:
                    dfs[attr] = cv._gd_json(cli, tt, f"{md}/obj/{attr}")["attribute"]["content"]["displayForms"][0]["meta"]["uri"]
                out = set()
                for x in ids:   # um por um: o BI devolve só o 1º quando se pede vários ids juntos
                    if (attr, x) not in cache:
                        j = cv._gd_json(cli, tt, f"{dfs[attr]}/elements?id={x}")
                        cache[(attr, x)] = [e["title"] for e in (j.get("attributeElements") or {}).get("elements") or [] if e.get("title")]
                    out |= set(cache[(attr, x)])
                return out
            regioes, nomes = [], set()
            for r in rels:
                rep = cv._gd_json(cli, tt, r)["report"]
                tit = rep["meta"]["title"]
                if "GUAJAR" not in _nome(tit):
                    continue
                base = cv._gd_json(cli, tt, rep["content"]["definitions"][-1])["reportDefinition"]["content"]
                reg = {"nome": re.sub(r"(?i)^\s*vendas\s+guajar.\s+regi.o\s+", "", tit).strip(" -"), "vend": set(), "cid": None, "pneu_carro": False}
                for f in base.get("filters") or []:
                    e = f.get("expression", "")
                    if e.strip().upper().startswith("NOT"):
                        continue
                    if "/obj/1669]" in e:
                        reg["vend"] |= {_nome(t) for t in titulos("1669", re.findall(r"obj/1669/elements\?id=(\d+)", e))}
                    if "/obj/1527]" in e:
                        reg["cid"] = {_cidade(t) for t in titulos("1527", re.findall(r"obj/1527/elements\?id=(\d+)", e))}
                    # Filtro de família (Auto Center VLH: MULTIMARCAS CAR/TRUCK, PASSEIO BRIDGESTONE, IMPORTADOS CAR/TRUCK): NÃO aplicado.
                    # A API não traz a família dos itens de caminhão; sem o filtro a região bate com o BI no centavo (nov/2026).
                if reg["vend"]:
                    regioes.append(reg)
                    nomes |= reg["vend"]
        regioes.sort(key=lambda g: g["nome"])
        log(f"🏭 Equipe do posto de Guajará-Mirim (BI do Kleber): {len(nomes)} vendedor(es) em {len(regioes)} região(ões)")
        return nomes, regioes
    except Exception as e:
        log(f"⚠️ Não li a equipe do posto no BI ({type(e).__name__}): a Venda GM mostra todos os vendedores da loja")
        return set(), []


def montar_regioes(notas: list, cod_gm: str, ini: date, fim: date, regioes: list, cad: set = None) -> list:
    """Uma linha por região × vendedor (igual às planilhas "Vendas Guajará Região …"): vendedor da região E cidade do cliente
    na lista da região (sem lista = qualquer cidade). Região com filtro de família (pneu de carro) conta só a parte da nota dos
    itens do cadastro de pneus de carro da API. Uma venda pode entrar em 2 regiões, como no BI."""
    out = {}
    for x in notas:
        nf = x.get("NF") or x
        if str(x.get("_loja", "")) != str(cod_gm):
            continue
        cm, cl = nf.get("Comercial") or {}, nf.get("Cliente") or {}
        d = ma_dia(nf.get("dtaemissao"))
        tipo = tipo_nota(nf)
        if tipo == "outra" or not d or not (ini <= d <= fim):
            continue
        v, cid = _nome(cm.get("nomevendedor") or ""), _cidade(cl.get("cidade"))
        s = 1 if tipo == "venda" else -1
        prods = nf.get("Produtos") or []
        for g in regioes:
            if v not in g["vend"] or (g["cid"] is not None and cid not in g["cid"]):
                continue
            valor, pn = s * float(nf.get("valortotalnota") or 0), [p for p in prods if eh_pneu(p.get("descricao"))]
            if g["pneu_carro"] and cad is not None:
                tot = sum(float(p.get("valortotalitem") or 0) for p in prods)
                dentro = [p for p in prods if str(p.get("codigo")) in cad]
                if not dentro:
                    continue
                valor *= (sum(float(p.get("valortotalitem") or 0) for p in dentro) / tot) if tot else 1
                pn = dentro
            cod = str(cm.get("idvendedor") or "0")
            r = out.setdefault((g["nome"], cod), {"regiao": g["nome"], "cod": cod,
                                                   "nome": " ".join(str(cm.get("nomevendedor") or "").split()).title(),
                                                   "venda": 0.0, "vendas": 0, "pneus": 0.0, "pneus_vendas": 0})
            q = sum(float(p.get("quantidade") or 0) for p in pn)
            r["venda"] += valor
            r["vendas"] += s
            r["pneus"] += s * q
            r["pneus_vendas"] += s * (1 if q else 0)
    return [dict(x, venda=round(x["venda"], 2), pneus=round(x["pneus"], 2)) for x in out.values()]


def montar_gm(notas: list, cod_gm: str, ini: date, fim: date, equipe: set = None) -> list:
    """Linhas por vendedor das notas da loja de Guajará-Mirim no período (vendas − devoluções, canceladas fora).
    equipe = nomes de quem trabalha no posto (equipe_gm); vazio/None = todos."""
    v = {}
    for x in notas:
        nf = x.get("NF") or x
        if str(x.get("_loja", "")) != str(cod_gm):
            continue
        cm = nf.get("Comercial") or {}
        d = ma_dia(nf.get("dtaemissao"))
        tipo = tipo_nota(nf)
        if tipo == "outra" or not d or not (ini <= d <= fim):
            continue
        s = 1 if tipo == "venda" else -1
        if equipe and _nome(cm.get("nomevendedor") or "") not in equipe:
            continue
        cod = str(cm.get("idvendedor") or "0")
        r = v.setdefault(cod, {"cod": cod, "nome": " ".join(str(cm.get("nomevendedor") or "Sem vendedor").split()).title(),
                               "venda": 0.0, "vendas": 0, "pneus": 0.0, "pneus_vendas": 0})
        pn = sum(float(p.get("quantidade") or 0) for p in nf.get("Produtos") or [] if eh_pneu(p.get("descricao")))
        r["venda"] += s * float(nf.get("valortotalnota") or 0)
        r["vendas"] += s
        r["pneus"] += s * pn
        r["pneus_vendas"] += s * (1 if pn else 0)
    return [dict(x, venda=round(x["venda"], 2), pneus=round(x["pneus"], 2)) for x in v.values()]


def gravar_gm(cli, chave, notas: list, cod_gm: str, hoje: date, meses: list, equipe: set = None, regioes: list = None, cad: set = None):
    """Grava o mês e cada dia do mês (até hoje) em gm_vendedores (SQL 37)."""
    H = cv._sb_headers(chave, {"Prefer": "resolution=merge-duplicates,return=minimal"})
    url, agora = f"{cv.SUPABASE_URL}/rest/v1/gm_vendedores", datetime.now(timezone.utc).isoformat()
    for m_ini, m_fim in meses:
        mes = m_ini.isoformat()
        cli.delete(f"{url}?mes=eq.{mes}", headers=cv._sb_headers(chave)).raise_for_status()
        linhas = [dict(x, mes=mes, periodo="mes", dia=m_fim.isoformat(), atualizado_em=agora) for x in montar_gm(notas, cod_gm, m_ini, m_fim, equipe)]
        d, ate_dia = m_ini, (hoje if m_ini <= hoje and hoje.replace(day=1) == m_ini else m_fim)
        while d <= ate_dia:
            linhas += [dict(x, mes=mes, periodo="dia", dia=d.isoformat(), atualizado_em=agora) for x in montar_gm(notas, cod_gm, d, d, equipe)]
            d += timedelta(days=1)
        if regioes:   # SQL 38: periodo 'regiao' (mês) e 'regiao_hoje', cod = "região|código"
            for l in linhas:              # o banco exige as mesmas colunas em todas as linhas enviadas juntas
                l.setdefault("regiao", "")
            for per, a, b in (("regiao", m_ini, m_fim), ("regiao_hoje", max(m_ini, min(hoje, ate_dia)), min(hoje, ate_dia))):
                linhas += [dict(x, cod=f"{x['regiao']}|{x['cod']}", mes=mes, periodo=per, dia=b.isoformat(), atualizado_em=agora)
                           for x in montar_regioes(notas, cod_gm, a, b, regioes, cad)]
        try:
            _post(cli, f"{url}?on_conflict=mes,periodo,dia,cod", H, linhas)
        except httpx.HTTPStatusError:
            if not regioes:
                raise
            print("⚠️ Regiões não gravaram (falta o SQL 38?): grava só o geral")
            _post(cli, f"{url}?on_conflict=mes,periodo,dia,cod", H,
                  [{k: v for k, v in l.items() if k != "regiao"} for l in linhas if not l["periodo"].startswith("regiao")])
        print(f"🏭 Venda GM {m_ini:%m/%Y}: {sum(1 for l in linhas if l['periodo'] == 'mes')} vendedor(es) · {len(linhas)} linha(s) gravadas")


def gravar_gm_hoje(cli, chave, notas: list, cod_gm: str, hoje: date, equipe: set, regioes: list, cad: set = None):
    """Rodadas do dia (RODADA=hoje): troca só as linhas de hoje (dia de hoje e regiao_hoje); o retrato do mês fica o da manhã."""
    H = cv._sb_headers(chave, {"Prefer": "resolution=merge-duplicates,return=minimal"})
    url, agora, mes = f"{cv.SUPABASE_URL}/rest/v1/gm_vendedores", datetime.now(timezone.utc).isoformat(), hoje.replace(day=1).isoformat()
    cli.delete(f"{url}?mes=eq.{mes}&periodo=eq.dia&dia=eq.{hoje.isoformat()}", headers=cv._sb_headers(chave)).raise_for_status()
    linhas = [dict(x, mes=mes, periodo="dia", dia=hoje.isoformat(), atualizado_em=agora, regiao="") for x in montar_gm(notas, cod_gm, hoje, hoje, equipe)]
    if regioes:
        cli.delete(f"{url}?mes=eq.{mes}&periodo=eq.regiao_hoje", headers=cv._sb_headers(chave)).raise_for_status()
        linhas += [dict(x, cod=f"{x['regiao']}|{x['cod']}", mes=mes, periodo="regiao_hoje", dia=hoje.isoformat(), atualizado_em=agora)
                   for x in montar_regioes(notas, cod_gm, hoje, hoje, regioes, cad)]
    if linhas:
        _post(cli, f"{url}?on_conflict=mes,periodo,dia,cod", H, linhas)
    print(f"🏭 Venda GM hoje: {len(linhas)} linha(s) gravadas")


def venda_gm(notas, hoje: date, meses: list, chave: str, so_hoje: bool = False):
    """Nunca derruba a rodada do Atacado. Sem as notas (rodada pela 553), busca só a loja de Guajará-Mirim."""
    import movere_api as ma
    try:
        with httpx.Client(timeout=120) as cli:
            tok = ma.login(cli)
            cod = ma.codigo_gm(cli, tok)
            if not cod:
                print("⚠️ Venda GM: não achei a loja de Guajará-Mirim na API")
                return
            if notas is None:
                notas = ma.buscar_paralelo(cli, tok, "/api/NotasFiscaisEmitidas", hoje if so_hoje else min(m[0] for m in meses), hoje, lojas_=[cod])
        print(f"🏭 Venda GM: loja {cod} · {sum(1 for x in notas if str(x.get('_loja')) == cod)} notas")
        equipe, regioes = equipe_gm() if os.environ.get("ANALYTICS_LOGIN") else (set(), [])
        cad = None
        if any(g["pneu_carro"] for g in regioes):
            try:
                from resultados_varejo import cadastro_carro
                with httpx.Client(timeout=120) as cli:
                    cad = cadastro_carro(cli, ma.login(cli))
            except Exception as e:
                print(f"⚠️ Cadastro de pneus de carro não lido ({type(e).__name__})")
        if DRY or not chave:
            for m_ini, m_fim in meses:
                todos = montar_gm(notas, cod, m_ini, m_fim)
                so = montar_gm(notas, cod, m_ini, m_fim, equipe)
                print(f"   {m_ini:%m/%Y}: loja inteira R$ {sum(x['venda'] for x in todos):,.2f} ({len(todos)} vendedores) · "
                      f"só a equipe do posto R$ {sum(x['venda'] for x in so):,.2f} ({len(so)} vendedores)")
                rg = montar_regioes(notas, cod, m_ini, m_fim, regioes, cad)
                for g in regioes:
                    print(f"      região {g['nome']:28} R$ {sum(x['venda'] for x in rg if x['regiao'] == g['nome']):>12,.2f}"
                          f" ({sum(1 for x in rg if x['regiao'] == g['nome'])} vendedores com venda)")
            return
        with httpx.Client(timeout=60) as cli:
            if so_hoje:
                gravar_gm_hoje(cli, chave, notas, cod, hoje, equipe, regioes, cad)
            else:
                gravar_gm(cli, chave, notas, cod, hoje, meses, equipe, regioes, cad)
    except httpx.HTTPStatusError as e:
        print(f"⚠️ Venda GM não gravou ({e.response.status_code}): rodou o SQL 37?")
    except Exception as e:
        print(f"⚠️ Venda GM não rodou: {type(e).__name__}: {str(e)[:200]}")


def ler_api(hoje: date, dias: list, meses: list) -> dict:
    """Mesmo resultado do ler() (rotina 553), mas pela API oficial do Movere: notas do tipo de preço ATACADO da equipe."""
    import movere_api as ma
    ini = min([m[0] for m in meses] + list(dias))
    out = {"meses": {}, "dias": {}, "erros": []}
    t0 = time.monotonic()
    global TRUCK
    with httpx.Client(timeout=120) as cli:
        tok = ma.login(cli)
        notas = ma.buscar_paralelo(cli, tok, "/api/NotasFiscaisEmitidas", ini, hoje)   # pedaços ao mesmo tempo (~12 min → poucos)
        from resultados_varejo import cadastro_truck
        TRUCK = cadastro_truck(cli, tok)
        print(f"🚛 Passeio × Truck: {f'{len(TRUCK)} itens de caminhão no cadastro' if TRUCK else 'cadastro indisponível (sem separar)'}")
    print(f"🛰️ API do Movere: {len(notas)} notas de {ini:%d/%m} a {hoje:%d/%m} ({time.monotonic() - t0:.0f}s)")
    notas += devolucoes_do_cliente(notas, ini, hoje) if meses else []
    for m_ini, m_fim in meses:
        eq, total = montar_api(notas, m_ini, m_fim)
        out["meses"][m_ini] = {"fim": m_fim, "lojas": [total], "vend": eq}
        print(f"▶ mês {m_ini:%m/%Y}: equipe com venda {len(eq)} de {len(EQUIPE_ATACADO)}")
    for d in dias:
        eq, total = montar_api(notas, d, d)
        out["dias"][d] = {"lojas": [total], "vend": eq}
        print(f"▶ dia {d:%d/%m}: equipe com venda {len(eq)}")
    out["_notas"] = notas
    return out


def devolucoes_do_cliente(notas: list, ini: date, hoje: date) -> list:
    """Devoluções que o cliente (empresa) emitiu com a nota dele: a API não traz notas de entrada, então vêm do BI do Kleber
    (até ontem; a de hoje entra amanhã). TI, 30/11/2026: notas 7480 (−R$ 4.152) e 10040 (−R$ 572) da Alyssandra.
    Se o BI falhar, segue sem elas (a conferência mostra a diferença)."""
    if not os.environ.get("ANALYTICS_LOGIN") or ini >= hoje:
        return []
    try:
        import conferencia_bi as cb
        devs = cb.devolucoes_do_cliente(notas, cb.bi_atacado(ini, hoje - timedelta(days=1), print))
        print(f"↩️ Devoluções emitidas pelo cliente (do BI): {len(devs)} · R$ {sum(x['NF']['valortotalnota'] for x in devs):,.2f}")
        return devs
    except Exception as e:
        print(f"⚠️ Não li as devoluções emitidas pelo cliente no BI ({type(e).__name__}: {str(e)[:150]})")
        return []


def vendedores(r: dict) -> list:
    return [{k: v[k] for k in ("cod", "nome", "venda", "clientes", "itens")} for v in linhas_vendedores(r, "")]


def juntar_pneus(linhas: list, pneus: list, chave: str):
    """Põe nas linhas (do mês) os pneus vendidos e em quantas vendas; quem não vendeu pneu fica com 0."""
    p = {x[chave]: x for x in pneus}
    for l in linhas:
        x = p.get(l[chave])
        l["pneus"], l["pneus_vendas"] = (x["itens"], x["clientes"]) if x else (0.0, 0)


def dias_a_ler(ultimos: list, hoje: date, ja_lidos: set) -> list:
    """Hoje e o dia útil anterior sempre; os outros só se ainda não estão no banco. Os dias SEM expediente do meio (domingo,
    feriado; TI, 21/12/2026: o cliente compra na loja e conta para o setor) entram do mesmo jeito; a página só mostra os que
    tiveram venda."""
    if not ultimos:
        return [hoje]
    todos = [ultimos[0] + timedelta(days=i) for i in range((hoje - ultimos[0]).days + 1)]
    sempre = {d for d in todos if d >= ultimos[-2]} | {hoje} if len(ultimos) > 1 else {hoje}
    return [d for d in todos if d in sempre or d not in ja_lidos]


# ── Rotina 553 ────────────────────────────────────────────────────────────────
async def gerar_553(page, ini: date, fim: date, familias: list, tentativas=(1, 2)):
    from varejo_teste import gerar
    from varejo_filtros import TABELAS_ATACADO
    r = None
    for t in tentativas:
        if t > 1:
            await page.wait_for_timeout(20000)   # dá um respiro ao Movere antes de pedir de novo
        try:
            r = await gerar(page, ini.strftime("%d/%m/%Y"), fim.strftime("%d/%m/%Y"), TABELAS_ATACADO, familias, [],
                            espera_max=60 if ini == fim else 120)
            if "erro" not in r:
                return r
        except Exception as e:
            r = {"erro": type(e).__name__}
        print(f"   ⚠️ tentativa {t} sem relatório")
    return r


async def ler(hoje: date, dias: list, meses: list) -> dict:
    from playwright.async_api import async_playwright
    from sync_televendas import login
    from varejo_filtros import FAMILIAS_PNEUS_ATACADO
    os.environ["FRETE"] = "1"   # "Frete compõe valores totais: Sim" (igual ao relatório do TI)
    out = {"meses": {}, "dias": {}, "erros": []}
    async with async_playwright() as pw:
        b = await pw.chromium.launch(headless=True)
        page = await (await b.new_context(locale="pt-BR", timezone_id="America/Sao_Paulo", viewport={"width": 1400, "height": 2400})).new_page()
        await login(page)

        async def mes(pg, ini, fim, tentativas):
            r = await gerar_553(pg, ini, fim, [], tentativas)
            if "erro" in r:
                return False
            vend = vendedores(r)
            print(f"▶ pneus do mês {ini:%m/%Y}")
            rp = await gerar_553(pg, ini, fim, FAMILIAS_PNEUS_ATACADO)
            if "erro" in rp:   # sem venda de pneu também cai aqui: fica zerado
                rp = {}
            juntar_pneus(vend, vendedores(rp) if rp else [], "cod")
            eq, total = so_equipe(vend)
            print(f"   equipe do Atacado com venda no mês: {len(eq)} de {len(EQUIPE_ATACADO)}")
            out["meses"][ini] = {"fim": fim, "lojas": [total], "vend": eq}   # sem "por loja": o Movere soma todo mundo na loja
            return True

        async def dia(pg, d):
            r = await gerar_553(pg, d, d, [], tentativas=(1,))
            if "erro" in r:
                return False
            eq, total = so_equipe(vendedores(r))
            out["dias"][d] = {"lojas": [total], "vend": eq}
            print(f"   equipe com venda no dia: {len(eq)}")
            return True

        falhou = []
        for ini, fim in meses:
            print(f"▶ mês {ini:%m/%Y} até {fim:%d/%m}")
            if not await mes(page, ini, fim, (1, 2)):
                falhou.append(("mes", ini, fim))
        for d in dias:
            print(f"▶ dia {d:%d/%m}")
            if not await dia(page, d):
                falhou.append(("dia", d, d))

        # 2ª volta: só o que falhou, entrando no Movere de novo do zero (ele às vezes engasga por alguns minutos)
        if falhou:
            print(f"🔁 2ª volta para {len(falhou)} relatório(s)")
            await page.context.close()
            await asyncio.sleep(60)
            page = await (await b.new_context(locale="pt-BR", timezone_id="America/Sao_Paulo", viewport={"width": 1400, "height": 2400})).new_page()
            await login(page)
            for tipo, ini, fim in falhou:
                if tipo == "mes":
                    print(f"▶ mês {ini:%m/%Y} até {fim:%d/%m} (2ª volta)")
                    if not await mes(page, ini, fim, (1, 2)):
                        out["erros"].append(f"mês {ini:%m/%Y}")
                else:
                    print(f"▶ dia {ini:%d/%m} (2ª volta)")
                    if not await dia(page, ini):   # sem venda no dia o Movere não monta o relatório: dia zerado
                        print("   sem relatório: dia zerado")
                        out["dias"][ini] = {"lojas": [{"loja": TOTAL, "cod": None, "venda": 0.0, "clientes": 0, "itens": 0.0}], "vend": []}
        await b.close()
    return out


# ── Supabase ──────────────────────────────────────────────────────────────────
def sb_get(cli, chave, caminho):
    r = cli.get(f"{cv.SUPABASE_URL}/rest/v1/{caminho}", headers=cv._sb_headers(chave))
    r.raise_for_status()
    return r.json()


def gravar(cli, chave, res: dict):
    H = cv._sb_headers(chave, {"Prefer": "resolution=merge-duplicates,return=minimal"})
    url, agora = f"{cv.SUPABASE_URL}/rest/v1", datetime.now(timezone.utc).isoformat()
    def trocar(periodo, mes, dia, lojas, vend):
        filtro = f"mes=eq.{mes}&periodo=eq.{periodo}" + (f"&dia=eq.{dia}" if periodo == "dia" else "")
        for t in ("atacado_lojas", "atacado_vendedores"):
            cli.delete(f"{url}/{t}?{filtro}", headers=cv._sb_headers(chave)).raise_for_status()
        base = {"mes": mes, "periodo": periodo, "dia": dia, "atualizado_em": agora}
        for tab, conf, linhas in (("atacado_lojas", "loja", lojas), ("atacado_vendedores", "cod", vend)):
            if not linhas:
                continue
            ls = [dict(l, **base) for l in linhas]
            if any("truck" in l for l in ls):
                for l in ls:
                    l.setdefault("truck", None)   # o banco exige as mesmas colunas em todas as linhas
            try:
                _post(cli, f"{url}/{tab}?on_conflict=mes,periodo,dia,{conf}", H, ls)
            except httpx.HTTPStatusError as e:
                if "truck" not in (e.response.text or ""):
                    raise
                print("⚠️ Falta o SQL 84 (coluna truck): grava sem Passeio × Truck")
                _post(cli, f"{url}/{tab}?on_conflict=mes,periodo,dia,{conf}", H, [{k: v for k, v in l.items() if k != "truck"} for l in ls])
    for ini, m in res["meses"].items():
        trocar("mes", ini.isoformat(), m["fim"].isoformat(), m["lojas"], m["vend"])
    for d, x in res["dias"].items():
        trocar("dia", d.replace(day=1).isoformat(), d.isoformat(), x["lojas"], x["vend"])


def registrar(chave, ok, msg, detalhes, inicio):
    if not chave or DRY:
        return
    corpo = {"robo": ROBO, "ok": ok, "teste": False, "inicio": inicio.isoformat(), "fim": datetime.now(timezone.utc).isoformat(),
             "mensagem": (msg or "")[:300] or None, "detalhes": detalhes}
    try:
        with httpx.Client(timeout=20) as cli:
            r = cli.post(f"{cv.SUPABASE_URL}/rest/v1/robo_execucoes", headers=cv._sb_headers(chave, {"Prefer": "return=minimal"}), json=corpo)
            if r.status_code == 400:
                corpo.pop("detalhes")
                cli.post(f"{cv.SUPABASE_URL}/rest/v1/robo_execucoes", headers=cv._sb_headers(chave, {"Prefer": "return=minimal"}), json=corpo)
    except Exception as e:
        print(f"⚠️ Não consegui registrar a rodada: {type(e).__name__}")


def main() -> int:
    inicio = datetime.now(timezone.utc)
    hoje = datetime.now(TZ).date()
    chave = os.environ.get("SUPABASE_SERVICE_KEY", "").strip()
    print(f"📦 Resultado Atacado · {hoje:%d/%m/%Y}{' · TESTE (não grava)' if DRY else ''}")
    feriados, ja_lidos = set(), set()
    if chave:
        try:
            with httpx.Client(timeout=30) as cli:
                ini_busca = (hoje.replace(day=1) - timedelta(days=1)).replace(day=1).isoformat()
                for x in sb_get(cli, chave, f"atacado_metas?select=mes,chave&chave=like.feriado_*&mes=gte.{ini_busca}"):
                    feriados.add(date.fromisoformat(x["mes"]).replace(day=int(x["chave"][8:])))
                for x in sb_get(cli, chave, f"atacado_lojas?select=dia&periodo=eq.dia&loja=eq.{TOTAL}&dia=gte.{(hoje - timedelta(days=15)).isoformat()}"):
                    ja_lidos.add(date.fromisoformat(x["dia"]))
        except httpx.HTTPStatusError as e:
            print(f"⚠️ Não li feriados/dias já lidos ({e.response.status_code}). Rodou o SQL 30?")
    ultimos = dias_uteis(hoje, feriados)
    dias = dias_a_ler(ultimos, hoje, ja_lidos)
    # Horário (TI, 30/11/2026): RODADA=completo (7h45 e a última do dia) lê o mês; RODADA=hoje (as outras horas) só hoje, e a
    # página soma o mês (retrato) + hoje. O retrato da manhã vai até ONTEM; o da última rodada até hoje.
    rodada = os.environ.get("RODADA", "").strip() or "completo"
    # Retrato do mês até ONTEM em toda rodada completa, menos a última do dia (seg-sex 17h45, sáb 11h45): assim as rodadas de
    # "só hoje" somam certinho na página. (30/11/2026: a rodada das 8h45 gravou o mês até hoje e o mês/pneus ficaram parados.)
    _ag = datetime.now(TZ)
    manha = not (_ag.hour >= 17 or (_ag.weekday() == 5 and _ag.hour >= 11)) and hoje.day > 1
    meses = [(hoje.replace(day=1), hoje - timedelta(days=1) if manha else hoje)]
    if hoje.day <= 3:   # fecha o mês anterior com o último dia
        fim_ant = hoje.replace(day=1) - timedelta(days=1)
        meses.append((fim_ant.replace(day=1), fim_ant))
    if rodada == "hoje":
        dias, meses = [hoje], []
    print(f"Rodada: {rodada}{' (retrato do mês até ontem)' if manha and rodada != 'hoje' else ''}")
    print(f"Dias úteis no painel: {[d.strftime('%d/%m') for d in ultimos]} · a ler: {[d.strftime('%d/%m') for d in dias]}")
    res = None
    if os.environ.get("FORCAR_553", "") != "1":
        try:
            import movere_api as ma
            if ma.configurada():
                res = ler_api(hoje, dias, meses)
                print("✅ Lido pela API do Movere.")
        except Exception as e:
            print(f"⚠️ API do Movere falhou ({type(e).__name__}): sigo pela rotina 553.")
            res = None
    if res is None and os.environ.get("SO_API", "") == "1":
        print("⚠️ API não respondeu: o workflow vai instalar o navegador e rodar pela rotina 553.")
        return 3
    if res is None:
        res = asyncio.run(ler(hoje, dias, meses))
    notas_api = res.pop("_notas", None)

    def depois():   # Venda GM e conferência com o BI DEPOIS de gravar o Atacado (a página do Atacado fica pronta antes)
        venda_gm(notas_api, hoje, meses, chave, so_hoje=(rodada == "hoje"))
        hora = datetime.now(TZ).hour
        # Conferência 1x por dia, na rodada das 7h45 (o BI atualiza de madrugada; TI 30/11/2026), ou com CONFERIR=1
        if os.environ.get("ANALYTICS_LOGIN") and (hora == 7 or os.environ.get("CONFERIR", "") == "1"):
            try:   # API × BI do Kleber, até ontem, com os motivos (conferencia_bi, SQL 36); nunca derruba a rodada
                import conferencia_bi as cb
                cb.conferir_atacado(hoje, notas_api, chave, gravar_no_banco=not DRY)
            except Exception as e:
                print(f"⚠️ Conferência com o BI não rodou: {type(e).__name__}: {str(e)[:200]}")
    detalhes = {"meses": len(res["meses"]), "dias": len(res["dias"]), "erros": res["erros"][:20],
                "vendedores_mes": sum(len(m["vend"]) for m in res["meses"].values())}
    print("Resumo:", {k: v for k, v in detalhes.items() if k != "erros"}, "· erros:", len(res["erros"]))
    if DRY:
        if os.environ.get("MOSTRAR_TRANCADO"):
            from varejo_teste import trancar
            b = trancar({"meses": {k.isoformat(): dict(v, fim=v["fim"].isoformat()) for k, v in res["meses"].items()},
                         "dias": {k.isoformat(): v for k, v in res["dias"].items()}})
            for i in range(0, len(b), 900):
                print("TRANCADO:" + b[i:i + 900])
        depois()
        print("TESTE: nada foi gravado.")
        return 0 if not res["erros"] else 1
    if not chave:
        print("❌ Falta o segredo SUPABASE_SERVICE_KEY")
        return 1
    try:
        with httpx.Client(timeout=60) as cli:
            gravar(cli, chave, res)
        print("✅ Gravado no banco.")
        depois()
    except httpx.HTTPStatusError as e:
        msg = f"Não gravou no banco ({e.response.status_code}). Rodou o SQL 30?"
        print("❌", msg)
        registrar(chave, False, msg, detalhes, inicio)
        return 1
    ok = not res["erros"]
    registrar(chave, ok, "; ".join(res["erros"])[:300], detalhes, inicio)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
