"""
ligacoes_voip.py · Ligações NÃO ATENDIDAS das lojas → lista das Ligações (TI, 02/12/2026)
=========================================================================================
O telefone das lojas é da Brasil Digital (painel newave). O painel não responde fora do Brasil, então quem busca é a
Edge Function `ligacoes-voip` do Supabase, que roda em São Paulo (supabase/functions/ligacoes-voip). Este robô chama a
função com a chave de serviço e recebe as ligações RECEBIDAS do dia.

Etapa 1 (agora): DIAG=1 só mostra os NOMES dos campos e as contagens por tronco e situação (o registro do GitHub é
público: nenhum telefone é impresso).
"""
import os, sys
from collections import Counter
from datetime import datetime, timedelta, timezone

import httpx

SUPABASE_URL = "https://dxwkiaxpygibzmwzvcuz.supabase.co"
TZ = timezone(timedelta(hours=-4))


def buscar_dia(cli: httpx.Client, chave: str, dia: str, **extra) -> dict:
    r = cli.get(f"{SUPABASE_URL}/functions/v1/ligacoes-voip", params={"dia": dia, **extra},
                headers={"Authorization": f"Bearer {chave}", "apikey": chave, "x-region": "sa-east-1"}, timeout=120)
    try:
        j = r.json()
    except Exception:
        j = {"erro": f"resposta {r.status_code} sem JSON"}
    if r.status_code >= 300 and "erro" not in j:
        j["erro"] = f"resposta {r.status_code}"
    return j


def campos(o, pre=""):
    out = []
    if isinstance(o, dict):
        for k, v in o.items():
            out.append(pre + k + (" {}" if isinstance(v, dict) else " []" if isinstance(v, list) else f" ({type(v).__name__})"))
            if isinstance(v, dict):
                out += campos(v, pre + k + ".")
    return out


def main() -> int:
    chave = os.environ.get("SUPABASE_SERVICE_KEY", "").strip()
    if not chave:
        print("❌ Falta SUPABASE_SERVICE_KEY"); return 1
    dias = [d.strip() for d in (os.environ.get("DIAS") or "").split(",") if d.strip()] or [datetime.now(TZ).date().isoformat()]
    with httpx.Client() as cli:
        if os.environ.get("SONDAR"):
            # Acha o jeito certo de pedir o relatório (só status, nada de telefone)
            for caminho in ("/cdrs/3/incoming", "/cdrs/incoming/3", "/cdrs/3", "/cdrs", "/cdrs/incoming", "/reports/cdrs/3/incoming"):
                for metodo, forma in (("GET", "query"), ("POST", "query"), ("POST", "corpo"), ("GET", "iso")):
                    j = buscar_dia(cli, chave, dias[0], caminho=caminho, metodo=metodo, forma=forma)
                    ok = "erro" not in j
                    print(f"{'✅' if ok else '·'} {metodo} {caminho} ({forma}): " + (f"{j.get('total')} ligações · resposta {j.get('chaves_resposta')}" if ok else j['erro'][:120]))
                    if ok:
                        lig = j.get("ligacoes") or []
                        if lig:
                            print("   campos:", campos(lig[0]))
                        return 0
            return 0
        for dia in dias:
            j = buscar_dia(cli, chave, dia, metodo="POST")
            if j.get("erro"):
                print(f"❌ {dia}: {j['erro']} · login: {j.get('rota_login')}"); continue
            lig = j.get("ligacoes") or []
            print(f"📞 {dia}: {len(lig)} ligações recebidas · login pelo painel em {j.get('rota_login')}")
            if lig:
                print("   campos:", campos(lig[0]))
                tr = lambda x: (x.get("cdrTrunk") or {}).get("name")
                print("   por tronco:", dict(Counter(str(tr(x)) for x in lig).most_common(30)))
                print("   por situação:", dict(Counter(str(x.get("disposition")) for x in lig).most_common(20)))
                print("   tronco × situação:", dict(Counter(f"{tr(x)} | {x.get('disposition')}" for x in lig).most_common(40)))
                print("   destino × situação:", dict(Counter(f"{x.get('destiny')} | {x.get('disposition')} | billsec {'0' if not x.get('billsec') else '>0'}" for x in lig).most_common(40)))
                print("   endChannel (início):", dict(Counter(str(x.get("endChannel") or "")[:12] for x in lig).most_common(20)))
                for x in sorted(lig, key=lambda x: x.get("callDate") or ""):
                    if x.get("disposition") != "ANSWERED":
                        print("   ", x.get("callDate"), x.get("answer"), tr(x), x.get("disposition"), x.get("destiny"), x.get("duration"), x.get("billsec"))
                print("   exemplo de datas:", {k: lig[0].get(k) for k in ("callDate", "start", "answer")})
    return 0


if __name__ == "__main__":
    sys.exit(main())
