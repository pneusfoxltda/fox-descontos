"""
resultados_varejo.py · Robô do "Resultado Varejo - Geral" (página /resultados)
=============================================================================
De hora em hora (acordado pelo sync-televendas, seg–sáb), gera a ROTINA 553 do Movere com os filtros do Varejo
(8 lojas, 13 tabelas de preço, 11 famílias, frete compõe os valores) LOJA POR LOJA, no mês e hoje, e grava no
Supabase: venda, clientes, itens e ticket por loja e por vendedor (a soma dos vendedores = a loja).

Conferência (a setinha vermelha da página): compara a 553 até ONTEM (mês menos hoje) com o relatório do Analytics
"Jonathan - Faturamento Varejo" (1111480) por loja, e explica a diferença: vendas e devoluções de segmento REVENDA
(o Analytics tira, a 553 não tem esse filtro), com o código do cliente, a nota, o dia e o vendedor.

O registro do GitHub é PÚBLICO: aqui só aparecem contagens. Nada de valor, nome ou código de cliente no registro.
Segredos: MOVERE_USER, MOVERE_PASS, ANALYTICS_LOGIN, ANALYTICS_SENHA, SUPABASE_SERVICE_KEY.
Rodar sem gravar: DRY_RUN=1.
"""
import asyncio, os, sys, time
from datetime import date, datetime, timedelta, timezone

import httpx

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import conferir_vendas_movere as cv

ROBO = "resultados_varejo"
TZ = timezone(timedelta(hours=-4))          # Porto Velho
SEG_REVENDA = "REVENDA"
M_FAT = f"/gdc/md/{cv.PID}/obj/2160"
A_ESTAB, A_SEGMENTO, A_VENDEDOR = (f"/gdc/md/{cv.PID}/obj/{n}" for n in (1583, 1539, 1669))
A_COD_CLIENTE, A_NOTA = (f"/gdc/md/{cv.PID}/obj/{n}" for n in (1513, 1550))
REL_ANALYTICS = 1111480
DRY = bool(os.environ.get("DRY_RUN"))


# ── Contas (testadas em tests/test_resultados_varejo.py) ──────────────────────
def _n(x):
    try:
        return round(float(x or 0), 2)
    except (TypeError, ValueError):
        return 0.0


def linha_loja(r: dict, loja: str, cod: int) -> dict:
    """Total da loja num relatório da 553 gerado só com ela."""
    e = next((x for x in r.get("estabelecimentos") or []), None)
    if e:
        return {"loja": loja, "cod": cod, "venda": _n(e["venda"]), "clientes": int(e["vendas"] or 0),
                "itens": _n(e["itens"]), "ticket": _n(e["ticket"])}
    t = r.get("totais") or {}
    venda = _n(t.get("Valor Venda Líquida (Venda - Devolução)"))
    cli = int(t.get("Quantidade Clientes Atendidos") or 0)
    return {"loja": loja, "cod": cod, "venda": venda, "clientes": cli,
            "itens": _n(t.get("Quantidade Itens Atendidos")), "ticket": round(venda / cli, 2) if cli else 0.0}


def linhas_vendedores(r: dict, loja: str) -> list:
    out = {}
    for v in r.get("vendedores") or []:
        cod = str(v["cod"]).strip()
        if cod in out:
            continue
        out[cod] = {"loja": loja, "cod": cod, "nome": " ".join(str(v["nome"]).split()).title(), "venda": _n(v["venda"]),
                    "clientes": int(v["vendas"] or 0), "itens": _n(v["itens"]), "ticket": _n(v["ticket"])}
    return list(out.values())


def juntar_pneus(mes: dict, loja: str, lj_pneus: dict, vd_pneus: list):
    """Põe nas linhas do mês a quantidade de pneus (itens) e em quantas vendas, da loja e de cada vendedor."""
    for l in mes["lojas"]:
        if l["loja"] == loja:
            l["pneus"], l["pneus_vendas"] = lj_pneus["itens"], lj_pneus["clientes"]
    pv = {v["cod"]: v for v in vd_pneus}
    for v in mes["vend"]:
        if v["loja"] == loja:
            x = pv.get(v["cod"])
            v["pneus"], v["pneus_vendas"] = (x["itens"], x["clientes"]) if x else (0.0, 0)


def iso_analytics(d: str) -> str:
    """'11/13/2026' (Analytics) → '2026-11-13'."""
    try:
        m, dd, a = d.split("/")
        return f"{a}-{int(m):02d}-{int(dd):02d}"
    except Exception:
        return d


def conferir(v553_ate_ontem: dict, analytics: dict, revenda: list) -> dict:
    """Por loja: diferença 553 − Analytics e os motivos (REVENDA + o que sobrar sem explicação)."""
    out = {}
    for loja in sorted(set(v553_ate_ontem) | set(analytics)):
        a, b = _n(v553_ate_ontem.get(loja)), _n(analytics.get(loja))
        dif = round(a - b, 2)
        motivos = []
        for x in (x for x in revenda if x["loja"] == loja):
            motivos.append({"motivo": "Venda de REVENDA" if x["valor"] >= 0 else "Devolução de REVENDA",
                            "explica": "O Analytics tira o segmento REVENDA; a rotina 553 não tem esse filtro.",
                            "cod_cliente": x["cod_cliente"], "vendedor": x["vendedor"], "dia": x["dia"],
                            "nota": x["nota"], "valor": x["valor"]})
        sobra = round(dif - sum(m["valor"] for m in motivos), 2)
        if abs(sobra) >= 0.05:
            motivos.append({"motivo": "Diferença sem explicação automática",
                            "explica": "Pode ser venda lançada, cancelada ou alterada depois que o Analytics atualizou "
                                       "(ele atualiza de madrugada), ou um filtro diferente. Conferir no Movere.",
                            "valor": sobra})
        out[loja] = {"v553": a, "analytics": b, "diferenca": dif, "motivos": motivos}
    return out


# ── Rotina 553 ────────────────────────────────────────────────────────────────
# Horários (decisão do TI, 25/11/2026): de dia (7h45, 10h45, 13h45, 15h45, 17h45) só o "hoje" das 8 lojas (rápido);
# às 19h o COMPLETO: mês + pneus + conferência com o Analytics. A página soma "mês (retrato das 19h) + hoje".
# Se o retrato do mês ficou velho (a rodada das 19h não aconteceu), a próxima rodada faz o completo.
HORA_COMPLETO = 18


def dia_util_anterior(d: date) -> date:
    d -= timedelta(days=1)
    return d - timedelta(days=1) if d.weekday() == 6 else d


def decidir_modo(hoje: date, hora: int, ultimo_mes) -> str:
    """'completo' (mês + pneus + conferência) ou 'hoje' (só o dia). ultimo_mes = dia do último retrato do mês."""
    m = os.environ.get("MODO", "").strip().lower()
    if m in ("completo", "hoje"):
        return m
    if hora >= HORA_COMPLETO or ultimo_mes is None or ultimo_mes < dia_util_anterior(hoje):
        return "completo"
    return "hoje"


def situacao(res: dict, modo: str, hora: int) -> tuple:
    """(ok, problemas). Amarelo no Monitor: ok com problemas (até 2). Vermelho: mais de 2 ou nada veio.
    'hoje' sem relatório só conta depois das 10h (antes disso a loja pode não ter vendido ainda)."""
    probs = list(res["erros"]) + ([f"hoje {l} (sem relatório)" for l in res["sem_hoje"]] if hora >= 10 else [])
    veio = len(res["hoje"]["lojas"]) + len(res["mes"]["lojas"])
    return (veio > 0 or (modo == "hoje" and hora < 10)) and len(probs) <= 2, probs


def separar_por_loja(r: dict, mapa: dict) -> dict:
    """Relatório da 553 com as 8 lojas juntas → {loja: (linha da loja, vendedores, bate)}.
    O total de cada loja vem do quadro "Resumo por Estabelecimento"; os vendedores vão para a loja do retrato do mês
    (mapa = {cod do vendedor: loja}). bate = a soma dos vendedores dá o total da loja (senão, a loja é lida sozinha)."""
    from varejo_filtros import LOJAS_VAREJO
    vend = linhas_vendedores(r, "")
    out = {}
    for e in r.get("estabelecimentos") or []:
        loja = LOJAS_VAREJO.get(str(e.get("cod")).strip())
        if not loja:
            continue
        lj = {"loja": loja, "cod": int(str(e["cod"]).strip()), "venda": _n(e["venda"]), "clientes": int(e["vendas"] or 0),
              "itens": _n(e["itens"]), "ticket": _n(e["ticket"])}
        vd = [dict(v, loja=loja) for v in vend if mapa.get(v["cod"]) == loja]
        bate = abs(round(sum(v["venda"] for v in vd), 2) - lj["venda"]) < 0.05 and abs(sum(v["itens"] for v in vd) - lj["itens"]) < 0.01
        out[loja] = (lj, vd, bate)
    return out


async def ler_553(hoje: date, modo: str = "completo", ao_ler=None, mapa=None) -> dict:
    """ao_ler(periodo, lj, vd) é chamado assim que cada loja chega (grava na hora).
    No modo "hoje", com o mapa dos vendedores (retrato do mês), lê as 8 lojas num relatório só (e os pneus em outro):
    ≈ 2 relatórios em vez de 16 (cada relatório leva ≈ 45 s só para marcar os filtros). Loja que não bate é lida sozinha."""
    from playwright.async_api import async_playwright
    from sync_televendas import login
    from varejo_teste import gerar
    from varejo_filtros import LOJAS_VAREJO, TABELAS_VAREJO, FAMILIAS_VAREJO, FAMILIAS_PNEUS
    os.environ["FRETE"] = "1"   # "Frete compõe valores totais" (assim bate com o Analytics)
    ini, fim = hoje.replace(day=1).strftime("%d/%m/%Y"), hoje.strftime("%d/%m/%Y")
    res = {"mes": {"lojas": [], "vend": []}, "hoje": {"lojas": [], "vend": []}, "erros": [], "sem_hoje": [], "repescados": 0}
    async with async_playwright() as pw:
        b = await pw.chromium.launch(headless=True)
        page = await (await b.new_context(locale="pt-BR", timezone_id="America/Sao_Paulo",
                                          viewport={"width": 1400, "height": 2400})).new_page()
        await login(page)

        async def tentar(pg, di, familias, loja, tentativas):
            r = None
            for t in tentativas:
                if t > 1:
                    await pg.wait_for_timeout(20000)   # dá um respiro ao Movere antes de pedir de novo
                try:
                    r = await gerar(pg, di, fim, TABELAS_VAREJO, familias, [loja], espera_max=60 if di == fim else 120)
                    if "erro" not in r:
                        return r
                except Exception as e:
                    r = {"erro": type(e).__name__}
                print(f"   ⚠️ tentativa {t} sem relatório")
            return r

        def aplicar(tipo, cod, loja, r):
            """Guarda o relatório lido. Devolve False se ele não veio."""
            if not r or "erro" in r:
                return False
            if tipo == "pneus":
                juntar_pneus(res["mes"], loja, linha_loja(r, loja, cod), linhas_vendedores(r, loja))
                print("   pneus lidos")
                return True
            if tipo == "pneus_hoje":
                # pneus vendidos HOJE (TI, 27/11/2026: os pneus sobem durante o dia): grava a linha do "hoje" de novo, com eles
                lj = next((l for l in res["hoje"]["lojas"] if l["loja"] == loja), None)
                if lj is None:
                    return True          # sem o "hoje" da loja não há onde pôr (a página fica com o mês até ontem)
                juntar_pneus(res["hoje"], loja, linha_loja(r, loja, cod), linhas_vendedores(r, loja))
                print("   pneus de hoje lidos")
                if ao_ler:
                    ao_ler("hoje", lj, [v for v in res["hoje"]["vend"] if v["loja"] == loja])
                return True
            lj, vd = linha_loja(r, loja, cod), linhas_vendedores(r, loja)
            if tipo == "hoje":           # pneus de hoje chegam no relatório seguinte; até lá, vazio (nunca o número de outro dia)
                lj["pneus"] = lj["pneus_vendas"] = None
                for v in vd:
                    v["pneus"] = v["pneus_vendas"] = None
            soma = round(sum(v["venda"] for v in vd), 2)
            ok = abs(soma - lj["venda"]) < 0.05
            print(f"   vendedores: {len(vd)} · soma dos vendedores = loja: {'sim' if ok else 'NÃO'}")
            if not ok:
                res["erros"].append(f"{tipo} {loja}: soma dos vendedores diferente")
            res[tipo]["lojas"].append(lj)
            res[tipo]["vend"].extend(vd)
            if ao_ler:
                ao_ler(tipo, lj, vd)
            return True

        # 1ª volta: mês e hoje de cada loja, depois os pneus do mês. No modo "hoje": o dia e os pneus do dia, loja por loja.
        if modo == "completo":
            pedidos = [(p, cod, loja) for p in ("mes", "hoje", "pneus") for cod, loja in LOJAS_VAREJO.items()]
        else:
            pedidos = [(p, cod, loja) for cod, loja in LOJAS_VAREJO.items() for p in ("hoje", "pneus_hoje")]
            if mapa:
                # Rápido (TI, 28/11/2026): as 8 lojas juntas num relatório; só as que não baterem vão loja por loja
                faltam = []
                for tipo, fam in (("hoje", FAMILIAS_VAREJO), ("pneus_hoje", FAMILIAS_PNEUS)):
                    print(f"▶ {tipo} · 8 lojas juntas")
                    try:
                        r = await gerar(page, fim, fim, TABELAS_VAREJO, fam, list(LOJAS_VAREJO.values()), espera_max=90)
                    except Exception as e:
                        r = {"erro": type(e).__name__}
                    sep = separar_por_loja(r, mapa) if r and "erro" not in r else {}
                    for cod, loja in LOJAS_VAREJO.items():
                        x = sep.get(loja)
                        if not x or not x[2]:
                            faltam.append((tipo, cod, loja))
                            continue
                        lj, vd, _ = x
                        if tipo == "hoje":
                            for o in [lj] + vd:
                                o["pneus"] = o["pneus_vendas"] = None
                            res["hoje"]["lojas"].append(lj); res["hoje"]["vend"].extend(vd)
                            if ao_ler:
                                ao_ler("hoje", lj, vd)
                        else:
                            if not any(l["loja"] == loja for l in res["hoje"]["lojas"]):
                                faltam.append((tipo, cod, loja))
                                continue
                            juntar_pneus(res["hoje"], loja, lj, vd)
                            if ao_ler:
                                ao_ler("hoje", next(l for l in res["hoje"]["lojas"] if l["loja"] == loja),
                                       [v for v in res["hoje"]["vend"] if v["loja"] == loja])
                    print(f"   juntas: {sum(1 for x in sep.values() if x[2])} de 8 lojas batendo")
                res["juntas"] = 16 - len(faltam)
                pedidos = faltam
        di_de = {"mes": ini, "hoje": fim, "pneus": ini, "pneus_hoje": fim}
        fam_de = {"mes": FAMILIAS_VAREJO, "hoje": FAMILIAS_VAREJO, "pneus": FAMILIAS_PNEUS, "pneus_hoje": FAMILIAS_PNEUS}
        falhou = []
        for tipo, cod, loja in pedidos:
            print(f"▶ {tipo} · {loja}")
            r = await tentar(page, di_de[tipo], fam_de[tipo], loja, (1, 2) if tipo not in ("hoje", "pneus_hoje") else (1,))
            if not aplicar(tipo, cod, loja, r):
                falhou.append((tipo, cod, loja))

        # 2ª volta: só o que falhou, entrando no Movere de novo do zero (ele às vezes engasga por alguns minutos)
        if falhou:
            print(f"🔁 2ª volta para {len(falhou)} relatório(s): {', '.join(f'{t} {l}' for t, _, l in falhou)}")
            await page.context.close()
            await asyncio.sleep(60)
            page = await (await b.new_context(locale="pt-BR", timezone_id="America/Sao_Paulo",
                                              viewport={"width": 1400, "height": 2400})).new_page()
            await login(page)
            for tipo, cod, loja in falhou:
                print(f"▶ {tipo} · {loja} (2ª volta)")
                r = await tentar(page, di_de[tipo], fam_de[tipo], loja, (1,) if tipo in ("hoje", "pneus_hoje") else (1, 2))
                if aplicar(tipo, cod, loja, r):
                    res["repescados"] += 1
                    continue
                if tipo == "pneus_hoje":   # sem pneu vendido hoje o Movere não monta o relatório: a página fica com o mês até ontem
                    print("   sem pneus de hoje")
                    continue
                if tipo == "hoje":   # sem venda hoje o Movere não monta o relatório; ou ele falhou: NÃO grava zero, fica o último número
                    print("   sem relatório hoje: fica o último número")
                    res["sem_hoje"].append(loja)
                else:
                    res["erros"].append(f"{tipo} {loja}")
        await b.close()
    return res


# ── API do Movere (desde 29/11/2026; a 553 fica de reserva) ───────────────────────────────────────────────────
CACHE_CAD = os.path.join(".cache", "cadastro_carro.json")


def cadastro_carro(cli, tok) -> set:
    """Códigos dos itens que a API mostra no cadastro = pneus de carro (os "Itens Participantes" da R1210).
    Guardado em .cache (actions/cache) e relido da API 1x por dia: são ~32 páginas a cada leitura (TI, 30/11/2026)."""
    import json
    guardada = set()
    try:
        with open(CACHE_CAD) as f:
            c = json.load(f)
        if c.get("itens"):
            guardada = set(c["itens"])
            if c.get("dia") == datetime.now(TZ).date().isoformat():
                return guardada
    except Exception:
        pass
    reserva = cadastro_reserva()
    try:
        cods = _cadastro_api(cli, tok)
    except Exception as e:
        # 09/12/2026: o Movere caiu e a API respondeu 400/503 no meio do cadastro (página 41, 109, 201…); a Validação parou inteira.
        # O cadastro muda pouco: segue com a última lista guardada (cache de outro dia) ou a do repositório, sem gravar por cima.
        uso = guardada or reserva
        print(f"⚠️ Não li o cadastro de pneus de carro na API ({type(e).__name__}): sigo com a lista "
              f"{'guardada da última rodada' if guardada else 'do repositório'} ({len(uso)} itens)")
        if not uso:
            raise
        return uso
    # 01/12/2026: a API passou a devolver 49.912 itens (eram ~3.100): com isso tudo virava "pneu de carro". Se vier muito
    # maior que a lista guardada, usa a guardada (varejo_cadastro_carro.json) e avisa.
    if reserva and len(cods) > 2 * len(reserva):
        carro = pelo_cadastro(cods, reserva)
        if carro is not None:
            novos = len(carro - reserva)
            print(f"🛞 Cadastro de pneus de carro: a API devolveu {len(cods)} itens; pelas famílias de pneu de carro ficam {len(carro)} "
                  f"({novos} novo(s) desde a lista de 01/12)")
            cods = carro
        else:
            print(f"⚠️ Cadastro de pneus de carro da API com {len(cods)} itens (o normal é ~{len(reserva)}): uso a lista guardada. "
                  "Confira os Itens Participantes da R1210.")
            cods = reserva
    cods = set(cods)
    try:
        os.makedirs(".cache", exist_ok=True)
        with open(CACHE_CAD, "w") as f:
            json.dump({"dia": datetime.now(TZ).date().isoformat(), "itens": sorted(cods)}, f)
    except Exception:
        pass
    return cods


def cadastro_reserva() -> set:
    """Lista guardada no repositório (só códigos de item) com os pneus de carro de 01/12/2026."""
    import json
    try:
        with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "varejo_cadastro_carro.json")) as f:
            return set(json.load(f)["itens"])
    except Exception:
        return set()


def _cadastro_api(cli, tok) -> dict:
    """{código do item: código da família} de todo o cadastro que a API devolve (~500 páginas: 8 ao mesmo tempo, ~4 min).
    Também guarda em .cache os itens das famílias de CAMINHÃO (Resultado Atacado: Passeio × Truck, TI 22/12/2026)."""
    import movere_api as ma
    from concurrent.futures import ThreadPoolExecutor
    cods, p = {}, 1

    def pagina(n):
        return ma._lista(ma._get(cli, tok, "/api/Itens", {"pagina": n, "somenteModificados": "false"}))
    with ThreadPoolExecutor(8) as ex:
        while p < 3000:
            lotes = list(ex.map(pagina, range(p, p + 8)))
            antes = len(cods)
            for l in lotes:
                cods.update({str(x.get("codigoItem")): str(x.get("codigoFamiliaDeItens") or "") for x in l})
            if any(not l for l in lotes) or len(cods) == antes:
                break
            p += 8
    guardar_truck(cods)
    return cods


# Famílias de pneu de CAMINHÃO/agrícola (TI, 22/12/2026: a planilha "Objetivo Venda Atacado" separa Passeio × Truck; conferido 01–20/12:
# o Truck de cada vendedora = as vendas das famílias 17 + 31, no centavo). A 35 (agrícola) entra junto.
FAMILIAS_TRUCK = {"17", "31", "35"}
CACHE_TRUCK = os.path.join(".cache", "cadastro_truck.json")


def guardar_truck(cods: dict):
    import json
    truck = sorted(c for c, f in cods.items() if f in FAMILIAS_TRUCK)
    if not truck:
        return
    try:
        os.makedirs(".cache", exist_ok=True)
        with open(CACHE_TRUCK, "w") as f:
            json.dump({"dia": datetime.now(TZ).date().isoformat(), "itens": truck}, f)
    except Exception:
        pass


def cadastro_truck(cli=None, tok=None):
    """Códigos dos itens de caminhão (famílias 17/31/35). Usa o guardado em .cache (o cadastro muda pouco; o Varejo relê 1x por dia);
    sem nada guardado e com a API, lê o cadastro agora (~4 min). None = não deu para saber (a tela não separa Passeio × Truck)."""
    import json
    try:
        with open(CACHE_TRUCK) as f:
            c = json.load(f)
        if c.get("itens"):
            return set(c["itens"])
    except Exception:
        pass
    if cli is None:
        return None
    try:
        cods = _cadastro_api(cli, tok)
    except Exception as e:
        print(f"⚠️ Não li o cadastro de itens na API ({type(e).__name__}): sem Passeio × Truck nesta rodada")
        return None
    return {c for c, f in cods.items() if f in FAMILIAS_TRUCK} or None


# As 5 famílias de pneu de carro do Varejo (= os "Itens Participantes" da R1210): conferido em 14/12/2026 no /api/Itens, as 3.123 da
# lista de 01/12 estão TODAS nelas (33: 1.505 · 32: 849 · 30: 461 · 34: 214 · 36: 94); caminhão/agrícola/importado de caminhão ficam nas
# famílias 31, 35 e 17. Não mexer na R1210: aqui só se lê.
FAMILIAS_CARRO = {"30", "32", "33", "34", "36"}


def pelo_cadastro(cods, reserva: set):
    """A API devolve o cadastro inteiro (~50 mil itens, desde 01/12/2026): fica com os das famílias de pneu de carro + a lista guardada
    (nunca perde um item que já era de carro). Sem a família (ou poucos itens) → None (usar a lista guardada)."""
    if not isinstance(cods, dict):
        return None
    carro = {c for c, f in cods.items() if f in FAMILIAS_CARRO}
    if len(carro) < 0.9 * len(reserva):
        return None
    return carro | reserva


def montar_varejo(notas: list, cad: set, ini: date, fim: date) -> tuple:
    """(lojas, vendedores) do Varejo no período, a partir das notas da API (mesmos campos que a 553 grava).
    Venda = valor da nota × parte dos itens que são do varejo (frete e descontos acompanham); devolução entra negativa.
    Clientes = vendas (notas); itens = quantidades; pneus = itens do cadastro de pneus de carro (as 5 famílias de pneu)."""
    from varejo_filtros import LOJAS_VAREJO, TIPOS_VAREJO, fora_do_varejo, vendedor_do_atacado
    from movere_api import tipo_nota, _dia
    lojas, vend, do_atacado = {}, {}, []
    for x in notas:
        nf = x.get("NF") or x
        cm = nf.get("Comercial") or {}
        loja = LOJAS_VAREJO.get(str(x.get("_loja", nf.get("codigoLoja", "")) or ""))
        if not loja:
            em = nf.get("Emissor") or nf.get("emissor") or {}
            loja = LOJAS_VAREJO.get(str(em.get("idestab") or em.get("codigoEstabelecimento") or ""))
        tipo = tipo_nota(nf)
        d = _dia(nf.get("dtaemissao"))
        if not loja or tipo == "outra" or cm.get("tipopreco") not in TIPOS_VAREJO or not d or not (ini <= d <= fim):
            continue
        if vendedor_do_atacado(cm.get("nomevendedor"), cm.get("idvendedor")):    # equipe do Atacado: só no Resultado Atacado
            do_atacado.append(f"{loja} {d:%d/%m} nota {nf.get('idnotafiscal') or '?'} "
                              f"{' '.join(str(cm.get('nomevendedor') or '').split()).title()}")
            continue
        prods = nf.get("Produtos") or []
        tot = sum(float(p.get("valortotalitem") or 0) for p in prods)
        dentro = [p for p in prods if not fora_do_varejo(p.get("codigo"), p.get("descricao"), cad)]
        parte = (sum(float(p.get("valortotalitem") or 0) for p in dentro) / tot) if tot else 1.0
        if not dentro and prods:
            continue
        s = 1 if tipo == "venda" else -1
        valor = s * float(nf.get("valortotalnota") or 0) * parte
        itens = s * sum(float(p.get("quantidade") or 0) for p in dentro)
        pneus = s * sum(float(p.get("quantidade") or 0) for p in dentro if str(p.get("codigo")) in cad)
        cod_v = str(cm.get("idvendedor") or "")
        for alvo, chave, base in ((lojas, loja, {"loja": loja, "cod": int(next(k for k, v in LOJAS_VAREJO.items() if v == loja))}),
                                  (vend, (loja, cod_v), {"loja": loja, "cod": cod_v,
                                                        "nome": " ".join(str(cm.get("nomevendedor") or cod_v).split()).title()})):
            r = alvo.setdefault(chave, dict(base, venda=0.0, clientes=0, itens=0.0, pneus=0.0, pneus_vendas=0))
            r["venda"] += valor
            r["clientes"] += s
            r["itens"] += itens
            r["pneus"] += pneus
            r["pneus_vendas"] += s if pneus else 0
    fim_ = lambda r: dict(r, venda=_n(r["venda"]), itens=_n(r["itens"]), pneus=_n(r["pneus"]),
                          ticket=_n(r["venda"] / r["clientes"]) if r["clientes"] else 0.0)
    if do_atacado:    # registro público: só loja, dia, nº da nota e o nome do vendedor (funcionário)
        print(f"   equipe do Atacado fora do Varejo (vai só para o Resultado Atacado): {len(do_atacado)} nota(s): "
              + "; ".join(do_atacado[:20]))
    return [fim_(r) for r in lojas.values()], [fim_(r) for r in vend.values()]


def comparar_com_banco(res: dict, hoje: date):
    """No modo teste: o mês da API × o que está gravado no banco (a 553), por loja, só em % (registro público)."""
    chave = os.environ.get("SUPABASE_SERVICE_KEY", "").strip()
    if not DRY or not chave:
        return
    try:
        with httpx.Client(timeout=30) as cli:
            r = cli.get(f"{cv.SUPABASE_URL}/rest/v1/varejo_lojas?select=loja,venda,dia&periodo=eq.mes&mes=eq.{hoje.replace(day=1)}",
                        headers=cv._sb_headers(chave))
            banco = {x["loja"]: float(x["venda"] or 0) for x in r.json()}
        api = {l["loja"]: l["venda"] for l in res["mes"]["lojas"]}
        print("⚖️ Mês pela API × banco (553):")
        for loja in sorted(banco):
            b = banco[loja]
            print(f"   {loja:11} {((api.get(loja, 0) - b) / b * 100 if b else 0):+.2f}%")
        tb = sum(banco.values())
        print(f"   {'TOTAL':11} {((sum(api.values()) - tb) / tb * 100 if tb else 0):+.2f}%")
    except Exception as e:
        print(f"⚠️ Não comparei com o banco ({type(e).__name__})")


def ler_api(hoje: date, modo: str, ao_ler=None) -> dict:
    """Mesmo resultado do ler_553(), pela API. Horário (TI, 30/11/2026): modo 'completo' (7h45 e a última do dia) lê o mês
    inteiro; modo 'hoje' (as outras horas) lê só as notas de hoje, e a página soma o mês (retrato) + hoje. O retrato da manhã
    vai até ONTEM (a página soma o hoje de hora em hora); o da última rodada vai até hoje."""
    import movere_api as ma
    from varejo_filtros import LOJAS_VAREJO
    t0 = time.monotonic()
    ontem = dia_util_anterior(hoje)    # "Vendido ontem" (TI, 05/12/2026): o dia útil anterior (segunda → sábado)
    ini = hoje if modo == "hoje" else min(hoje.replace(day=1), ontem)   # dia 1º: o "ontem" é do mês anterior
    with httpx.Client(timeout=120) as cli:
        tok = ma.login(cli)
        cad = cadastro_carro(cli, tok)
        notas = []
        for cod in LOJAS_VAREJO:                       # só as 8 lojas do varejo (Guajará-Mirim e as outras ficam fora)
            for x in ma.buscar_paralelo(cli, tok, "/api/NotasFiscaisEmitidas", ini, hoje, lojas_=[cod]):
                x["_loja"] = cod
                notas.append(x)
    print(f"🛰️ API do Movere ({modo}): {len(notas)} notas das 8 lojas ({ini:%d/%m} a {hoje:%d/%m}) · cadastro de pneus de carro: "
          f"{len(cad)} itens ({time.monotonic() - t0:.0f}s)")
    res = {"mes": {"lojas": [], "vend": []}, "hoje": {"lojas": [], "vend": []}, "ontem": {"lojas": [], "vend": []}, "erros": [],
           "sem_hoje": [], "repescados": 0, "juntas": None, "fonte": "api", "_notas": notas, "_cad": cad}
    # Retrato do mês até ONTEM em toda rodada completa, menos a última do dia (seg-sex 17h45, sáb 11h45): assim as rodadas de
    # "só hoje" somam certinho na página. (30/11/2026: a rodada das 8h45 gravou o mês até hoje e o mês/pneus ficaram parados.)
    _ag = datetime.now(TZ)
    manha = not (_ag.hour >= 17 or (_ag.weekday() == 5 and _ag.hour >= 11)) and hoje.day > 1 and hoje == _ag.date()   # mês fechado: até o fim
    fim_mes = hoje - timedelta(days=1) if manha else hoje
    periodos = [("hoje", hoje, hoje)] + ([] if modo == "hoje" else [("mes", hoje.replace(day=1), fim_mes), ("ontem", ontem, ontem)])
    for periodo, a, b in periodos:
        lj, vd = montar_varejo(notas, cad, a, b)
        res[periodo]["lojas"], res[periodo]["vend"] = lj, vd
        if periodo == "mes":
            res["mes"]["dia"] = b
        if periodo == "ontem":           # loja sem venda ontem: zero (sem nota = sem venda)
            for loja in set(LOJAS_VAREJO.values()) - {l["loja"] for l in lj}:
                lj.append({"loja": loja, "cod": int(next(k for k, v in LOJAS_VAREJO.items() if v == loja)), "venda": 0.0,
                           "clientes": 0, "itens": 0.0, "ticket": 0.0, "pneus": 0.0, "pneus_vendas": 0})
        for l in lj:
            if ao_ler:
                ao_ler(periodo, l, [v for v in vd if v["loja"] == l["loja"]], b)
    lidas = {l["loja"] for l in res["hoje"]["lojas"]}
    for loja in LOJAS_VAREJO.values():          # loja sem venda hoje: zero (a API não esconde: sem nota = sem venda)
        if loja not in lidas:
            z = {"loja": loja, "cod": int(next(k for k, v in LOJAS_VAREJO.items() if v == loja)), "venda": 0.0, "clientes": 0,
                 "itens": 0.0, "ticket": 0.0, "pneus": 0.0, "pneus_vendas": 0}
            res["hoje"]["lojas"].append(z)
            if ao_ler:
                ao_ler("hoje", z, [], hoje)
    print(f"▶ mês: {len(res['mes']['lojas'])} lojas, {len(res['mes']['vend'])} vendedores · hoje: "
          f"{sum(1 for l in res['hoje']['lojas'] if l['venda'])} loja(s) com venda")
    comparar_com_banco(res, hoje)
    return res


# ── Analytics (conferência até ontem) ─────────────────────────────────────────
def ler_analytics(hoje: date) -> tuple:
    from analytics_varejo_diag import executar, df, q
    ontem = hoje - timedelta(days=1)
    with httpx.Client(timeout=180) as cli:
        tt = cv.login_analytics(cli, os.environ["ANALYTICS_LOGIN"], os.environ["ANALYTICS_SENHA"])
        rep = q(cli, tt, f"/gdc/md/{cv.PID}/obj/{REL_ANALYTICS}")["report"]
        base = q(cli, tt, rep["content"]["definitions"][-1])["reportDefinition"]["content"]
        dias = [cv.elemento_dia(cli, tt, hoje.replace(day=1) + timedelta(days=i)) for i in range(ontem.day)]
        dias = [u for u in dias if u]
        if not dias:
            return {}, []
        fdia = f"[/gdc/md/{cv.PID}/obj/{cv.ATTR_DIA}] IN ({', '.join('[' + u + ']' for u in dias)})"
        E = df(cli, tt, A_ESTAB)
        por_loja = executar(cli, tt, base, [E], [M_FAT], (), (fdia,))
        if not isinstance(por_loja, list):
            raise RuntimeError(f"Analytics por loja: {por_loja}")
        analytics = {l[0]: _n(l[1]) for l in por_loja[1:] if len(l) >= 2}
        linhas = [E, df(cli, tt, A_VENDEDOR), df(cli, tt, A_SEGMENTO), df(cli, tt, f"/gdc/md/{cv.PID}/obj/{cv.ATTR_DIA}"),
                  df(cli, tt, A_COD_CLIENTE), df(cli, tt, A_NOTA)]
        rv = executar(cli, tt, base, linhas, [M_FAT], ("obj/1539]",), (fdia,))   # sem o filtro de segmento
        revenda = []
        if isinstance(rv, list):
            for l in rv[1:]:
                if len(l) >= 7 and str(l[2]).upper() == SEG_REVENDA and _n(l[6]):
                    revenda.append({"loja": l[0], "vendedor": " ".join(l[1].split()).title(), "dia": iso_analytics(l[3]),
                                    "cod_cliente": l[4], "nota": l[5], "valor": _n(l[6])})
    return analytics, revenda


# ── Supabase ──────────────────────────────────────────────────────────────────
def _post(cli, url, headers, rows):
    """Grava; se o SQL 27 (colunas de pneus) ainda não rodou, grava sem os pneus."""
    chaves = {k for x in rows for k in x}               # o banco exige as mesmas colunas em todas as linhas
    rows = [{k: x.get(k) for k in chaves} for x in rows]
    r = cli.post(url, headers=headers, json=rows)
    if r.status_code == 400 and "pneus" in r.text:
        print("⚠️ Falta rodar o SQL 27 (pneus): gravando sem a coluna Pneus")
        r = cli.post(url, headers=headers, json=[{k: v for k, v in x.items() if not k.startswith("pneus")} for x in rows])
    r.raise_for_status()


def gravar_loja(cli, chave, hoje: date, periodo: str, lj: dict, vd: list, dia: date = None):
    """Grava UMA loja (e os vendedores dela) num período: chamado assim que a loja chega. dia = até que dia vai o retrato."""
    dia = dia or hoje
    H = cv._sb_headers(chave, {"Prefer": "resolution=merge-duplicates,return=minimal"})
    url = f"{cv.SUPABASE_URL}/rest/v1"
    mes, agora = hoje.replace(day=1).isoformat(), datetime.now(timezone.utc).isoformat()
    _post(cli, f"{url}/varejo_lojas?on_conflict=mes,periodo,loja", H, [dict(lj, mes=mes, periodo=periodo, dia=dia.isoformat(), atualizado_em=agora)])
    # vendedores: troca os da loja inteira (quem saiu da lista some)
    cli.delete(f"{url}/varejo_vendedores?mes=eq.{mes}&periodo=eq.{periodo}&loja=eq.{lj['loja']}",
               headers=cv._sb_headers(chave)).raise_for_status()
    if vd:
        _post(cli, f"{url}/varejo_vendedores?on_conflict=mes,periodo,loja,cod", H,
              [dict(v, mes=mes, periodo=periodo, dia=dia.isoformat(), atualizado_em=agora) for v in vd])


def gravar(cli, chave, hoje: date, res: dict, conf: dict):
    """No completo: grava de novo as lojas do mês já com os pneus, e a conferência com o Analytics."""
    for l in res["mes"]["lojas"]:
        gravar_loja(cli, chave, hoje, "mes", l, [v for v in res["mes"]["vend"] if v["loja"] == l["loja"]])
    if conf:
        H = cv._sb_headers(chave, {"Prefer": "resolution=merge-duplicates,return=minimal"})
        mes, agora = hoje.replace(day=1).isoformat(), datetime.now(timezone.utc).isoformat()
        ontem = (hoje - timedelta(days=1)).isoformat()
        rows = [{"mes": mes, "loja": k, "ate": ontem, "atualizado_em": agora, **v} for k, v in conf.items()]
        cli.post(f"{cv.SUPABASE_URL}/rest/v1/varejo_conferencia?on_conflict=mes,loja", headers=H, json=rows).raise_for_status()


def registrar(chave, ok: bool, msg: str, detalhes: dict, inicio: datetime):
    if not chave or DRY:
        return
    corpo = {"robo": ROBO, "ok": ok, "teste": False, "inicio": inicio.isoformat(),
             "fim": datetime.now(timezone.utc).isoformat(), "mensagem": (msg or "")[:300] or None, "detalhes": detalhes}
    try:
        with httpx.Client(timeout=20) as cli:
            r = cli.post(f"{cv.SUPABASE_URL}/rest/v1/robo_execucoes", headers=cv._sb_headers(chave, {"Prefer": "return=minimal"}), json=corpo)
            if r.status_code == 400:
                corpo.pop("detalhes")
                cli.post(f"{cv.SUPABASE_URL}/rest/v1/robo_execucoes", headers=cv._sb_headers(chave, {"Prefer": "return=minimal"}), json=corpo)
    except Exception as e:
        print(f"⚠️ Não consegui registrar a rodada: {type(e).__name__}")


def mapa_vendedores(chave, hoje: date) -> dict:
    """{cod do vendedor: loja} pelo retrato do mês (só quem aparece em UMA loja). Sem banco: {} (lê loja por loja)."""
    if not chave:
        return {}
    try:
        with httpx.Client(timeout=30) as cli:
            r = cli.get(f"{cv.SUPABASE_URL}/rest/v1/varejo_vendedores?select=cod,loja&mes=eq.{hoje.replace(day=1).isoformat()}"
                        f"&periodo=eq.mes", headers=cv._sb_headers(chave))
            r.raise_for_status()
            lojas = {}
            for x in r.json():
                lojas.setdefault(str(x["cod"]).strip(), set()).add(x["loja"])
            return {c: next(iter(l)) for c, l in lojas.items() if len(l) == 1}
    except Exception as e:
        print(f"⚠️ Sem o mapa dos vendedores ({type(e).__name__}): lê loja por loja")
        return {}


def ultimo_retrato_mes(chave, hoje: date):
    """Dia do último retrato do mês (rodada completa) no banco, ou None."""
    if not chave:
        return None
    try:
        with httpx.Client(timeout=30) as cli:
            r = cli.get(f"{cv.SUPABASE_URL}/rest/v1/varejo_lojas?select=dia&mes=eq.{hoje.replace(day=1).isoformat()}"
                        f"&periodo=eq.mes&order=dia.asc&limit=1", headers=cv._sb_headers(chave))
            r.raise_for_status()
            x = r.json()
            return date.fromisoformat(x[0]["dia"]) if x else None
    except Exception as e:
        print(f"⚠️ Não li o último retrato do mês ({type(e).__name__}): faço o completo")
        return None


def mes_para_fechar():
    """MES=2026-11 (à mão): o último dia desse mês, se o mês já acabou; senão None."""
    m = os.environ.get("MES", "").strip()
    if not m:
        return None
    a = date(int(m[:4]), int(m[5:7]), 1)
    fim = (a.replace(day=28) + timedelta(days=4)).replace(day=1) - timedelta(days=1)
    return fim if fim < datetime.now(TZ).date() else None


def main() -> int:
    inicio = datetime.now(timezone.utc)
    agora = datetime.now(TZ)
    hoje = agora.date()
    chave = os.environ.get("SUPABASE_SERVICE_KEY", "").strip()
    fechar = mes_para_fechar()
    if fechar:   # à mão (TI, 01/12/2026): regrava um mês que já acabou, inteiro, como se fosse o último dia dele
        hoje = fechar
        print(f"📅 Fechando o mês {hoje:%m/%Y} (até {hoje:%d/%m}); a conferência com o BI roda na rodada normal")
    ultimo = ultimo_retrato_mes(chave, hoje)
    modo = "completo" if fechar else decidir_modo(hoje, agora.hour, ultimo)
    print(f"📊 Resultado Varejo · {hoje:%d/%m/%Y} · modo {modo.upper()}"
          f" (retrato do mês: {ultimo.strftime('%d/%m') if ultimo else 'nenhum'}){' · TESTE (não grava)' if DRY else ''}")
    if not DRY and not chave:
        print("❌ Falta o segredo SUPABASE_SERVICE_KEY")
        return 1
    cli = None if DRY else httpx.Client(timeout=60)
    falhas_gravar = []

    sem_sql48 = []

    def ao_ler(periodo, lj, vd, dia=None):
        if cli is None or (periodo == "ontem" and sem_sql48):
            return
        try:
            gravar_loja(cli, chave, hoje, periodo, lj, vd, dia)
        except httpx.HTTPStatusError as e:
            if periodo == "ontem" and e.response.status_code == 400:   # sem o SQL 48 o banco não aceita o "ontem": segue sem ele
                sem_sql48.append(1)
                print("⚠️ Falta rodar o SQL 48 (vendido ontem): sigo sem o \"ontem\"")
                return
            falhas_gravar.append(f"{periodo} {lj['loja']} ({e.response.status_code})")

    conf, aviso = {}, ""
    try:
        res = None
        if os.environ.get("FORCAR_553", "") != "1":
            try:
                import movere_api as ma
                if ma.configurada():
                    res = ler_api(hoje, modo, ao_ler)
                    print("✅ Lido pela API do Movere.")
            except Exception as e:
                print(f"⚠️ API do Movere falhou ({type(e).__name__}): sigo pela rotina 553 (reserva).")
                res = None
        if res is None and os.environ.get("SO_API", "") == "1":
            print("⚠️ API não respondeu: o workflow vai instalar o navegador e rodar pela rotina 553.")
            return 3
        if res is None:
            res = asyncio.run(ler_553(hoje, modo, ao_ler, mapa_vendedores(chave, hoje) if modo == "hoje" else None))
        if modo == "completo" and not fechar and hoje.day > 1 and len(res["mes"]["lojas"]) == 8 and len(res["hoje"]["lojas"]) == 8:
            try:
                analytics, revenda = ler_analytics(hoje)
                hj = {l["loja"]: l["venda"] for l in res["hoje"]["lojas"]}
                ja_ate_ontem = res["mes"].get("dia") is not None and res["mes"]["dia"] < hoje   # retrato da manhã já vai até ontem
                ate_ontem = {l["loja"]: round(l["venda"] - (0 if ja_ate_ontem else hj.get(l["loja"], 0)), 2) for l in res["mes"]["lojas"]}
                conf = conferir(ate_ontem, analytics, revenda) if analytics else {}
                print(f"🔎 Conferência com o Analytics: {sum(1 for c in conf.values() if abs(c['diferenca']) >= 0.05)} loja(s) com diferença"
                      f" · {len(revenda)} lançamento(s) de REVENDA")
            except Exception as e:
                aviso = f"conferência com o Analytics não rodou ({type(e).__name__})"
                print("⚠️", aviso)
        notas_api, cad_api = res.pop("_notas", None), res.pop("_cad", None)
        if not fechar and (modo == "completo" or os.environ.get("CONFERIR", "") == "1") and os.environ.get("ANALYTICS_LOGIN"):
            try:   # API × BI nota por nota, com os motivos (conferencia_bi, SQL 36); nunca derruba a rodada
                import conferencia_bi as cb
                cb.conferir_varejo(hoje, notas_api, cad_api, chave, gravar_no_banco=not DRY)
            except Exception as e:
                print(f"⚠️ Conferência nota por nota com o BI não rodou: {type(e).__name__}: {str(e)[:200]}")
        if cli is not None and modo == "completo" and res["mes"]["lojas"]:
            try:
                gravar(cli, chave, hoje, res, conf) if res.get("fonte") != "api" else gravar(cli, chave, hoje, {"mes": {"lojas": [], "vend": []}}, conf)   # o mês de novo, agora com os pneus, e a conferência
            except httpx.HTTPStatusError as e:
                falhas_gravar.append(f"mês com pneus ({e.response.status_code})")
    finally:
        if cli is not None:
            cli.close()
    ok, probs = situacao(res, modo, agora.hour)
    if falhas_gravar:
        ok, probs = False, probs + ["não gravou: " + ", ".join(falhas_gravar) + " (rodou o SQL 26?)"]
    detalhes = {"modo": modo, "fonte": res.get("fonte", "553"), "lojas_mes": len(res["mes"]["lojas"]), "lojas_hoje": len(res["hoje"]["lojas"]),
                "vendedores_mes": len(res["mes"]["vend"]), "repescados": res["repescados"], "sem_hoje": res["sem_hoje"],
                "juntas": res.get("juntas"),
                "erros": probs[:20], "lojas_com_diferenca": sum(1 for c in conf.values() if abs(c["diferenca"]) >= 0.05)}
    print("Resumo:", {k: v for k, v in detalhes.items() if k not in ("erros", "sem_hoje")},
          f"· sem relatório hoje: {len(res['sem_hoje'])} · problemas: {len(probs)}")
    if DRY:
        if os.environ.get("MOSTRAR_TRANCADO"):   # conferência do TI: o resultado sai criptografado no registro público
            from varejo_teste import trancar
            b = trancar({"res": res, "conf": conf})
            for i in range(0, len(b), 900):
                print("TRANCADO:" + b[i:i + 900])
        print("TESTE: nada foi gravado.")
        return 0 if ok else 1
    print("✅ Gravado no banco (loja por loja)." if ok else "⚠️ Rodada com problemas: " + "; ".join(probs)[:300])
    registrar(chave, ok, "; ".join(probs)[:300] if probs else aviso, detalhes, inicio)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
