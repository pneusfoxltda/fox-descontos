"""Diagnóstico (só leitura, TI 05/12/2026): a API da Directcall entrega as ligações recebidas e NÃO atendidas de Rio Branco?
Entra com DIRECTCALL_USUARIO/DIRECTCALL_SENHA (/request_token) e lista /extrato/list (tipoFiltro 3 = não atendidas, 2 = atendidas).
O registro é PÚBLICO: só quantidades, nomes dos campos, motivos e horas. Nunca o número de quem ligou."""
import os, json, collections, httpx
from datetime import datetime, timedelta, timezone

U, S = os.environ.get("DIRECTCALL_USUARIO", "").strip(), os.environ.get("DIRECTCALL_SENHA", "").strip()
print("segredos:", "DIRECTCALL_USUARIO", "ok" if U else "FALTA", "·", "DIRECTCALL_SENHA", "ok" if S else "FALTA")
if not (U and S):
    raise SystemExit(1)
API = "https://api.directcallsoft.com"
c = httpx.Client(timeout=60)
r = c.post(f"{API}/request_token", data={"client_id": U, "client_secret": S, "format": "json"})
print("request_token →", r.status_code, "· campos:", list(r.json().keys()) if r.headers.get("content-type", "").startswith("application/json") else r.text[:120].replace(U, "***"))
tok = (r.json() if r.status_code == 200 else {}).get("access_token")
if not tok:
    j = r.json() if "json" in r.headers.get("content-type", "") else {}
    print("sem token · status:", j.get("status"), "· codigo:", j.get("codigo"), "· msg:", str(j.get("msg"))[:200])
    raise SystemExit(1)
print("token recebido (não mostrado)")
hoje = datetime.now(timezone(timedelta(hours=-5))).date()          # Rio Branco = UTC-5
ini = hoje - timedelta(days=2)

def mascara(v):
    s = "".join(ch for ch in str(v) if ch.isdigit())
    return f"<{len(s)} dígitos>" if len(s) >= 8 else v

for tipo, nome in ((3, "recebidas NÃO atendidas"), (2, "recebidas atendidas")):
    linhas, pag, paginas = [], 1, 1
    while pag <= paginas and pag <= 30:
        r = c.post(f"{API}/extrato/list", data={"access_token": tok, "dataInicial": ini.strftime("%Y%m%d000000"),
                                                "dataFinal": hoje.strftime("%Y%m%d235959"), "tipoFiltro": tipo,
                                                "getAllPins": "true", "formato": "json", "pagina": pag})
        try:
            j = r.json()
        except Exception:
            print(f"tipo {tipo}: resposta não é JSON ({r.status_code}) {r.text[:150]}"); break
        if pag == 1:
            print(f"\n== tipo {tipo} ({nome}) · {ini:%d/%m} a {hoje:%d/%m} → HTTP {r.status_code} · status: {j.get('status')} · "
                  f"codigo: {j.get('codigo')} · paginas: {j.get('paginas')} · chaves: {list(j.keys())}")
        msg = j.get("msg")
        if not isinstance(msg, (list, dict)):
            print("   msg:", str(msg)[:300]); break
        itens = msg if isinstance(msg, list) else (msg.get("chamadas") or msg.get("registros") or list(msg.values()))
        if itens and isinstance(itens[0], dict):
            linhas += itens
        paginas = int(j.get("paginas") or 1)
        pag += 1
    print(f"   total: {len(linhas)}")
    if linhas:
        ex = linhas[0]
        print("   campos de uma linha:", {k: (mascara(v) if isinstance(v, (str, int)) else type(v).__name__) for k, v in ex.items()})
        for campo in ("motivo_desligamento", "motivoDesligamento", "motivo", "status", "disposition", "tipo", "login", "pin", "servico"):
            vals = [str(x.get(campo)) for x in linhas if campo in x]
            if vals:
                cont = collections.Counter(vals)
                print(f"   {campo}:", dict((k if not any(ch.isdigit() for ch in k) or len(k) < 8 else "<número>", v) for k, v in cont.most_common(8)))
        for campo in ("data_inicio", "dataInicio", "data", "inicio", "data_hora"):
            vals = sorted(str(x.get(campo)) for x in linhas if x.get(campo))
            if vals:
                print(f"   {campo}: de {vals[0]} a {vals[-1]} · por dia:", dict(collections.Counter(v[:10] for v in vals)))
                break

# ── Pelo HELPER do painel (documentado: /consumivel/relatorio/<rel>/access_token/<tok>/dataInicio/.../dataFim/...) ──
import re, html as H
def celulas(tr):
    return [re.sub(r"\s+", " ", H.unescape(re.sub(r"<[^>]+>", " ", td))).strip() for td in re.findall(r"<t[dh][^>]*>(.*?)</t[dh]>", tr, re.S)]
for rel in ("ligacoes-recebidas-nao-atendidas", "ligacoes-recebidas"):
    url = (f"https://painel.directcallsoft.com/consumivel/relatorio/{rel}/access_token/{tok}"
           f"/dataInicio/{ini:%Y-%m-%d}_00-00-00/dataFim/{hoje:%Y-%m-%d}_23-59-59/qtd_por_pagina/500")
    try:
        r = c.get(url, follow_redirects=True, headers={"user-agent": "Mozilla/5.0"})
    except Exception as e:
        print(f"\n== HELPER {rel}: falhou {type(e).__name__}"); continue
    t = r.text
    titulo = (re.search(r"<title>(.*?)</title>", t, re.S) or [None, ""])[1].strip()[:80]
    tot = re.search(r"Total de Registros:\s*([\d.]+)", t)
    print(f"\n== HELPER {rel} → HTTP {r.status_code} · {len(t)} letras · título: {titulo} · Total de Registros: {tot.group(1) if tot else '?'}"
          f" · login? {'sim' if re.search(r'type=.password', t) else 'não'} · 'contratar'? {'sim' if re.search(r'contrat', t, re.I) else 'não'}")
    trs = re.findall(r"<tr[^>]*>(.*?)</tr>", t, re.S)
    cab = next((celulas(x) for x in trs if "Origem" in x and "<th" in x), None)
    print("   colunas:", cab)
    linhas = [celulas(x) for x in trs if "<td" in x]
    linhas = [l for l in linhas if cab and len(l) >= len(cab) - 1]
    print("   linhas:", len(linhas))
    if cab and linhas:
        idx = {n: i for i, n in enumerate(cab)}
        for col in ("Motivo Desligamento", "Origem Localidade", "Serviço"):
            if col in idx:
                print(f"   {col}:", dict(collections.Counter(l[idx[col]] for l in linhas if len(l) > idx[col]).most_common(6)))
        if "Data Inicio" in idx:
            print("   por dia:", dict(collections.Counter(l[idx["Data Inicio"]][:10] for l in linhas if len(l) > idx["Data Inicio"])))
    for m in re.findall(r'href="([^"]*(?:csv|export|excel)[^"]*)"', t, re.I)[:5]:
        print("   link exportar:", re.sub(r"access_token/[^/\"]+", "access_token/***", m))
