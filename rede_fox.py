"""🌐 Resultado Geral Rede Fox Pneus (TI, 21/12/2026). Por estabelecimento, TODAS as vendas do mês ATÉ HOJE pela API do Movere
(TI: "tudo pela API, o BI só para validação"):
  · Loja = notas de venda − devoluções do estabelecimento (canceladas, remessas e transferências fora; sem o Segmento Venda INTERNO =
    tipo de preço 7, o mesmo filtro NOT do relatório "Faturamento LOJAS" 1186672 do BI);
  · Guajará-Mirim = vendas da FOX-GM repartidas pelas regiões dos relatórios "Vendas Guajará Região …" do painel do Kleber (vendedor +
    cidade do cliente, igual à Venda GM, conferido no centavo com o BI).
Conferência (até ONTEM, o BI só tem até ontem): API × BI por estabelecimento, nota por nota (cliente × dia), gravada em conferencia_bi
(sistema 'rede', SQL 83). Grava em rede_resultado (SQL 82). Registro público só com totais por loja (nada de cliente). DRY_RUN=1 não grava."""
import os, re, sys, unicodedata
from datetime import date, datetime, timedelta, timezone
import httpx
import movere_api as ma
import conferir_vendas_movere as cv
import ligacoes_lojas as ll

TZ = timezone(timedelta(hours=-4))
REL_LOJAS, DASH_KLEBER = 1186672, 1186670
DRY = os.environ.get("DRY_RUN") == "1"
ESTAB = ["MATRIZ", "C.AUTO PVH", "JI-PARANA", "CACOAL", "ARIQUEMES", "C.AUTO VLH", "PARINTINS", "XAPURI", "MANAUS", "ATACADO",
         "RECAP-PVH", "RECAP-VLH"]   # FOX-GM não entra: as vendas dela vão para a coluna "Guajará-Mirim" de cada loja (pelas regiões)


def _sem_acento(t: str) -> str:
    return unicodedata.normalize("NFKD", str(t or "")).encode("ascii", "ignore").decode().upper()


def loja_da_regiao(titulo: str):
    """"Vendas Guajará Região Vilhena - Auto Center VLH" → "C.AUTO VLH" (None = região desconhecida)."""
    t = re.sub(r"[^A-Z0-9 ]", " ", _sem_acento(titulo))
    t = " ".join(t.split())
    if "RECAP" in t:
        return "RECAP-VLH" if ("VLH" in t or "VILHENA" in t) else "RECAP-PVH" if ("PVH" in t or "PORTO VELHO" in t) else None
    if "AUTO CENTER" in t or "C AUTO" in t:
        return "C.AUTO VLH" if ("VLH" in t or "VILHENA" in t) else "C.AUTO PVH" if ("PVH" in t or "PORTO VELHO" in t) else None
    if "ATACADO" in t:
        return "ATACADO"
    for nome, loja in (("CACOAL", "CACOAL"), ("JI PARANA", "JI-PARANA"), ("ARIQUEMES", "ARIQUEMES"), ("XAPURI", "XAPURI"),
                       ("RIO BRANCO", "XAPURI"), ("PARINTINS", "PARINTINS"), ("MANAUS", "MANAUS"), ("MATRIZ", "MATRIZ")):
        if nome in t:
            return loja
    return None


def periodo(hoje: date) -> tuple:
    """(mês, início, fim): do dia 1º até ontem; no dia 1º, o mês anterior inteiro."""
    if hoje.day == 1:
        fim = hoje - timedelta(days=1)
        return fim.replace(day=1), fim.replace(day=1), fim
    return hoje.replace(day=1), hoje.replace(day=1), hoje - timedelta(days=1)


def numero(v) -> float:
    try:
        return float(str(v).replace(",", "")) if v not in (None, "") else 0.0
    except ValueError:
        return 0.0


def somar_por_loja(linhas: list) -> dict:
    """CSV do Faturamento LOJAS (Nome Estabelecimento, Faturamento) → {loja: valor}."""
    out = {}
    for r in (linhas or [])[1:]:
        if len(r) >= 2 and r[0].strip():
            out[r[0].strip().upper()] = out.get(r[0].strip().upper(), 0.0) + numero(r[-1])
    return out


def total(linhas: list) -> float:
    return sum(numero(r[-1]) for r in (linhas or [])[1:] if r)


def ler_bi(ini: date, fim: date) -> tuple:
    with httpx.Client(timeout=180) as cli:
        tt = cv.login_analytics(cli, os.environ["ANALYTICS_LOGIN"], os.environ["ANALYTICS_SENHA"])
        dias = [u for u in (cv.elemento_dia(cli, tt, ini + timedelta(days=i)) for i in range((fim - ini).days + 1)) if u]
        filtro = ll.filtro_dias(dias)
        lojas = somar_por_loja(cv.relatorio(cli, tt, REL_LOJAS, DASH_KLEBER, filtro))
        print(f"📊 Faturamento LOJAS: {len(lojas)} estabelecimentos")
        md = f"/gdc/md/{cv.PID}"
        pd = cv._gd_json(cli, tt, f"{md}/obj/{DASH_KLEBER}")["projectDashboard"]
        rels = [it["reportItem"]["obj"] for tab in pd["content"].get("tabs") or [] for it in tab.get("items") or [] if it.get("reportItem")]
        gm = {}
        for r in rels:
            tit = cv._gd_json(cli, tt, r)["report"]["meta"]["title"]
            if "GUAJAR" not in _sem_acento(tit):
                continue
            loja = loja_da_regiao(tit)
            rel_id = int(r.rstrip("/").split("/")[-1])
            v = total(cv.relatorio(cli, tt, rel_id, None, filtro))
            print(f"   {tit}: R$ {v:,.2f} → {loja or '⚠️ região sem loja'}")
            if loja:
                gm[loja] = gm.get(loja, 0.0) + v
    return lojas, gm


TIPO_INTERNO = 7   # Segmento Venda "INTERNO" (o "Faturamento LOJAS" do BI tira: NOT obj/1539 = 251465)


def conta_nota(nf: dict) -> int:
    """+1 venda, −1 devolução, 0 não conta (cancelada, remessa, transferência, INTERNO)."""
    t = ma.tipo_nota(nf)
    if t == "outra" or (nf.get("Comercial") or {}).get("tipopreco") == TIPO_INTERNO:
        return 0
    return 1 if t == "venda" else -1


def somar_api(notas: list, nomes: dict, ini: date, fim: date) -> dict:
    """{estabelecimento: valor} das notas de ini a fim (FOX-GM fica de fora: vai pelas regiões)."""
    out = {}
    for x in notas:
        nf = x.get("NF") or x
        d = ma._dia(nf.get("dtaemissao"))
        s = conta_nota(nf)
        loja = nomes.get(str(x.get("_loja")))
        if not s or not d or not (ini <= d <= fim) or not loja or loja not in ESTAB:
            continue
        out[loja] = out.get(loja, 0.0) + s * float(nf.get("valortotalnota") or 0)
    return out


def gm_por_loja(notas: list, cod_gm: str, ini: date, fim: date, regioes: list) -> dict:
    """{loja: valor} das vendas da FOX-GM pelas regiões (uma venda pode estar em 2 regiões, como no BI)."""
    from resultados_atacado import montar_regioes
    out = {}
    for r in montar_regioes(notas, cod_gm, ini, fim, regioes):
        loja = loja_da_regiao(r["regiao"])
        if loja:
            out[loja] = out.get(loja, 0.0) + r["venda"]
    return out


def por_dia(notas: list, nomes: dict, cod_gm: str, ini: date, fim: date, regioes: list) -> list:
    """TI, 29/12/2026 (SQL 106): a venda de cada dia de cada estabelecimento (Loja e Guajará-Mirim), com as mesmas regras do mês.
    Uma linha por dia × estabelecimento (zero quando não vendeu), para as colunas "Loja Hoje" e "GM Hoje" e o filtro de data."""
    agora, out, d = datetime.now(timezone.utc).isoformat(), [], ini
    while d <= fim:
        lj, gm = somar_api(notas, nomes, d, d), gm_por_loja(notas, cod_gm, d, d, regioes)
        out += [{"dia": d.isoformat(), "loja": l, "loja_valor": round(lj.get(l, 0.0), 2), "gm_valor": round(gm.get(l, 0.0), 2),
                 "atualizado_em": agora} for l in ESTAB]
        d += timedelta(days=1)
    return out


def notas_conferir(notas: list, nomes: dict, ini: date, fim: date) -> tuple:
    """(notas no formato da conferência, notas INTERNO informativas): grupo = estabelecimento, canceladas marcadas."""
    api, interno = [], []
    for x in notas:
        nf = x.get("NF") or x
        cm, cl = nf.get("Comercial") or {}, nf.get("Cliente") or {}
        loja = nomes.get(str(x.get("_loja")))
        d = ma._dia(nf.get("dtaemissao"))
        if not loja or loja not in ESTAB or not d or not (ini <= d <= fim):
            continue
        t = ma.tipo_nota({k: v for k, v in nf.items() if k not in ("Cancelamento", "NFe")})
        if t == "outra":
            continue
        s = 1 if t == "venda" else -1
        reg = {"grupo": loja, "cliente": str(cl.get("idclifor") or "").strip(), "nome": str(cl.get("razaosocial") or cl.get("nome") or "").strip(),
               "dia": d.isoformat(), "nota": str(nf.get("idnotafiscal") or "").strip(), "os": str(cm.get("idorcamento") or ""),
               "vendedor": " ".join(str(cm.get("nomevendedor") or "").split()).title(),
               "valor": round(s * float(nf.get("valortotalnota") or 0), 2), "frete": float((nf.get("Frete") or {}).get("valorfrete") or 0),
               "cancelada": ma.cancelada(nf)}
        (interno if cm.get("tipopreco") == TIPO_INTERNO else api).append(reg)
    return api, interno


def conferir(notas: list, nomes: dict, cod_gm: str, regioes: list, ini: date, fim: date) -> dict:
    """API × BI de ini a fim por estabelecimento: Loja nota por nota (cliente × dia) e Guajará-Mirim pelo total das regiões."""
    import conferencia_bi as cb
    lojas_bi, gm_bi = ler_bi(ini, fim)
    api, interno = notas_conferir(notas, nomes, ini, fim)
    with httpx.Client(timeout=180) as cli:
        tt = cv.login_analytics(cli, os.environ["ANALYTICS_LOGIN"], os.environ["ANALYTICS_SENHA"])
        bi = cb.bi_por_cliente_dia(cli, tt, REL_LOJAS, ini, fim, attr_grupo=cb.A_ESTAB)
    bi = [dict(b, grupo=b["grupo"].upper()) for b in bi if b["grupo"].upper() in ESTAB and abs(b["valor"]) >= 0.005]
    conf = {}
    for loja in ESTAB:   # loja por loja: o mesmo cliente pode comprar em 2 lojas no mesmo dia (cliente × dia não pode misturar)
        conf.update(cb.comparar([x for x in api if x["grupo"] == loja], [b for b in bi if b["grupo"] == loja]))
    gm_api = gm_por_loja(notas, cod_gm, ini, fim, regioes)
    for loja in ESTAB:
        c = conf.setdefault(loja, {"api": 0.0, "bi": 0.0, "diferenca": 0.0, "motivos": []})
        c["bi_total"] = round(lojas_bi.get(loja, 0.0), 2)   # o total do relatório (sem a quebra por cliente)
        ga, gb = round(gm_api.get(loja, 0.0), 2), round(gm_bi.get(loja, 0.0), 2)
        c["api"], c["bi"] = round(c["api"] + ga, 2), round(c["bi"] + gb, 2)
        c["diferenca"] = round(c["api"] - c["bi"], 2)
        if abs(ga - gb) >= 0.05:
            c["motivos"].append({"motivo": "Guajará-Mirim diferente", "cliente": "", "nome": "", "dia": "", "nota": "", "os": "",
                                 "api": ga, "bi": gb, "diferenca": round(ga - gb, 2),
                                 "explica": "As vendas da FOX-GM nesta região não batem com o relatório \"Vendas Guajará Região\" do BI "
                                            "(vendedor ou cidade do cliente fora da lista da região, ou nota cancelada/lançada depois)."})
    for x in interno:
        if not x["cancelada"]:
            conf[x["grupo"]]["motivos"].append({
                "motivo": "Venda INTERNO (não conta)", "cliente": x["cliente"], "nome": x["nome"], "dia": x["dia"], "nota": x["nota"],
                "os": x["os"], "vendedor": x["vendedor"], "api": x["valor"], "bi": x["valor"], "diferenca": 0.0,
                "explica": "Nota com o tipo de preço INTERNO (uso da própria Fox): o BI e o painel não contam."})
    return conf


def main() -> int:
    hoje = datetime.now(TZ).date()
    mes = hoje.replace(day=1)
    c_mes, c_ini, c_fim = periodo(hoje)   # conferência: até ontem (no dia 1º, o mês anterior)
    ler_de = min(mes, c_ini)
    print(f"🌐 Resultado Geral Rede Fox Pneus · {mes:%m/%Y} · API de {mes:%d/%m} a {hoje:%d/%m} (até hoje)"
          f"{' · TESTE (não grava)' if DRY else ''}")
    from resultados_atacado import equipe_gm
    _, regioes = equipe_gm()
    with httpx.Client(timeout=240) as cli:
        tok = ma.login(cli)
        est = ma._lista(ma._get(cli, tok, "/api/Estabelecimentos"))
        nomes = {str(x.get("codigoEstabelecimento")): str(x.get("nome") or "").strip().upper() for x in est}
        cod_gm = next((c for c, n in nomes.items() if n == "FOX-GM"), "") or ma.codigo_gm(cli, tok)
        notas = ma.buscar_paralelo(cli, tok, "/api/NotasFiscaisEmitidas", ler_de, hoje, trabalhadores=8)
    print(f"🛰️ API: {len(notas)} notas de {ler_de:%d/%m} a {hoje:%d/%m} · {len(regioes)} região(ões) de Guajará-Mirim")
    if not regioes:
        print("❌ Sem as regiões de Guajará-Mirim (BI do Kleber): não grava para não zerar a coluna."); return 1
    lojas, gm = somar_api(notas, nomes, mes, hoje), gm_por_loja(notas, cod_gm, mes, hoje, regioes)
    lh, gh = somar_api(notas, nomes, hoje, hoje), gm_por_loja(notas, cod_gm, hoje, hoje, regioes)
    agora = datetime.now(timezone.utc).isoformat()
    linhas = [{"mes": mes.isoformat(), "loja": l, "loja_valor": round(lojas.get(l, 0.0), 2), "gm_valor": round(gm.get(l, 0.0), 2),
               "ate": hoje.isoformat(), "atualizado_em": agora} for l in ESTAB]
    for x in linhas:
        print(f"   {x['loja']:11} loja R$ {x['loja_valor']:>14,.2f} · GM R$ {x['gm_valor']:>13,.2f} · hoje R$ "
              f"{lh.get(x['loja'], 0) + gh.get(x['loja'], 0):>12,.2f}")
    print(f"   TOTAL      loja R$ {sum(x['loja_valor'] for x in linhas):>14,.2f} · GM R$ {sum(x['gm_valor'] for x in linhas):>13,.2f}")
    dias = por_dia(notas, nomes, cod_gm, ler_de, hoje, regioes)
    print(f"📅 Venda do dia: {len({x['dia'] for x in dias})} dia(s) de {ler_de:%d/%m} a {hoje:%d/%m}")
    conf = None
    if c_fim >= c_ini:
        try:
            conf = conferir(notas, nomes, cod_gm, regioes, c_ini, c_fim)
            print(f"🔎 Conferência API × BI de {c_ini:%d/%m} a {c_fim:%d/%m}:")
            for g in ESTAB:
                v = conf[g]
                cont = {}
                for m in v["motivos"]:
                    cont[m["motivo"]] = cont.get(m["motivo"], 0) + 1
                print(f"   {g:11} API R$ {v['api']:>14,.2f} · BI R$ {v['bi']:>14,.2f} · dif R$ {v['diferenca']:>11,.2f} · "
                      + (", ".join(f"{k}: {n}" for k, n in cont.items()) or "bate"))
        except Exception as e:
            print(f"⚠️ Conferência com o BI não rodou ({type(e).__name__}: {e}); o painel segue pela API.")
    if DRY:
        return 0
    chave = os.environ["SUPABASE_SERVICE_KEY"]
    with httpx.Client(timeout=60) as cli:
        r = cli.post(f"{cv.SUPABASE_URL}/rest/v1/rede_resultado?on_conflict=mes,loja",
                     headers=cv._sb_headers(chave, {"Prefer": "resolution=merge-duplicates,return=minimal"}), json=linhas)
        if r.status_code == 404 or "rede_resultado" in r.text and r.status_code >= 400:
            print("❌ Falta rodar o SQL 82 no Supabase."); return 1
        r.raise_for_status()
        print("✅ Gravado.")
        r = cli.post(f"{cv.SUPABASE_URL}/rest/v1/rede_dias?on_conflict=dia,loja",
                     headers=cv._sb_headers(chave, {"Prefer": "resolution=merge-duplicates,return=minimal"}), json=dias)
        if r.status_code >= 400:
            print(f"⚠️ Venda do dia não gravou ({r.status_code}): falta rodar o SQL 106?")
        else:
            print(f"✅ Venda do dia gravada ({len(dias)} linhas).")
        if conf is not None:
            import conferencia_bi as cb
            try:
                cb.gravar(cli, chave, "rede", c_ini, c_fim, conf)
                print("✅ Conferência gravada (conferencia_bi, sistema rede).")
            except httpx.HTTPStatusError as e:
                print(f"⚠️ Conferência não gravou ({e.response.status_code}): falta rodar o SQL 83?")
    return 0


if __name__ == "__main__":
    sys.exit(main())
