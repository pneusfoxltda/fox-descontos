"""🌐 Resultado Geral Rede Fox Pneus (TI, 21/12/2026): por estabelecimento, o "Faturamento LOJAS" (relatório 1186672) e a soma das regiões de
Guajará-Mirim ("Vendas Guajará Região …") do painel do Kleber (1186670) no BI, do dia 1º até ONTEM (o BI atualiza de madrugada; no dia 1º
o mês anterior inteiro). Grava em rede_resultado (SQL 82). Registro público só com totais por loja (nada de cliente).
DRY_RUN=1 mostra sem gravar."""
import os, re, sys, unicodedata
from datetime import date, datetime, timedelta, timezone
import httpx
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


def main() -> int:
    hoje = datetime.now(TZ).date()
    mes, ini, fim = periodo(hoje)
    print(f"🌐 Resultado Geral Rede Fox Pneus · {mes:%m/%Y} · BI de {ini:%d/%m} a {fim:%d/%m}{' · TESTE (não grava)' if DRY else ''}")
    if fim < ini:
        print("Ainda não há dia fechado neste mês."); return 0
    lojas, gm = ler_bi(ini, fim)
    agora = datetime.now(timezone.utc).isoformat()
    linhas = [{"mes": mes.isoformat(), "loja": l, "loja_valor": round(lojas.get(l, 0.0), 2), "gm_valor": round(gm.get(l, 0.0), 2),
               "ate": fim.isoformat(), "atualizado_em": agora} for l in ESTAB]
    for x in linhas:
        print(f"   {x['loja']:11} loja R$ {x['loja_valor']:>14,.2f} · GM R$ {x['gm_valor']:>13,.2f}")
    fora = sorted(set(lojas) - set(ESTAB) - {"FOX-GM"})
    if fora:
        print("⚠️ Estabelecimentos do BI fora da tabela:", fora)
    print(f"   TOTAL      loja R$ {sum(x['loja_valor'] for x in linhas):>14,.2f} · GM R$ {sum(x['gm_valor'] for x in linhas):>13,.2f}")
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
    return 0


if __name__ == "__main__":
    sys.exit(main())
