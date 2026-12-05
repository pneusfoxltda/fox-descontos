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
