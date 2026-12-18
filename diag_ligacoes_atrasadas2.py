"""Diagnóstico 2 (só leitura): as cotações que entraram 2+ dias depois tinham OUTRA linha do mesmo telefone na lista? E o que o robô
registrou nas rodadas (plano B, dias revisados, motivos). Não imprime telefone nem nome: só nº da cotação, datas e status."""
import os, collections, json, httpx
from datetime import datetime, timedelta, timezone, date
SU = "https://dxwkiaxpygibzmwzvcuz.supabase.co"; k = os.environ["SUPABASE_SERVICE_KEY"]; h = {"apikey": k, "Authorization": f"Bearer {k}"}
PVH = timezone(timedelta(hours=-4))
pvh = lambda s: datetime.fromisoformat(s.replace("Z", "+00:00")).astimezone(PVH) if s else None
def todas(cli, tab, params):
    out, a = [], 0
    while True:
        r = cli.get(f"{SU}/rest/v1/{tab}", params={**params, "offset": a, "limit": 1000}, headers=h); r.raise_for_status()
        l = r.json(); out += l; a += 1000
        if len(l) < 1000: return out
with httpx.Client(timeout=120) as cli:
    L = todas(cli, "ligacoes", {"select": "id,cotacao,loja,origem,data_cotacao,criado_em,status,status_em,status_por,tel_chave,fora_controle", "data_cotacao": "gte.2026-11-25", "order": "id"})
    porTel = collections.defaultdict(list)
    for x in L:
        if x["tel_chave"]: porTel[x["tel_chave"]].append(x)
    tard = [x for x in L if x["origem"] == "loja" and x["data_cotacao"] >= "2026-12-08" and (pvh(x["criado_em"]).date() - date.fromisoformat(x["data_cotacao"])).days >= 2]
    cat = collections.Counter(); ex = collections.defaultdict(list)
    for x in tard:
        ent = pvh(x["criado_em"])
        outros = [o for o in porTel.get(x["tel_chave"], []) if o["id"] != x["id"] and pvh(o["criado_em"]) < ent]
        fechou_antes = [o for o in outros if o["status_em"] and pvh(o["status_em"]) < ent and o["status"] not in ("pendente",)]
        if fechou_antes: c = "mesmo telefone: outra linha mudou de status antes (era 'telefone repetido')"
        elif outros: c = "mesmo telefone já na lista (sem mudança antes)"
        else: c = "sem outra linha do mesmo telefone"
        cat[c] += 1
        if len(ex[c]) < 12:
            ex[c].append((x["cotacao"], x["loja"], x["data_cotacao"], ent.strftime("%d/%m %H:%M"), x["status"],
                          [(o["cotacao"], o["data_cotacao"], o["status"], pvh(o["status_em"]).strftime("%d/%m %H:%M") if o["status_em"] else "") for o in outros][:3]))
    print("TARDIAS (loja, 2+ dias):", len(tard))
    for c, n in cat.most_common():
        print(f"CAT {n} · {c}")
        for e in ex[c]: print("    ", e)
    # rodadas do robô das ligações nos últimos dias
    R = todas(cli, "robo_execucoes", {"select": "robo,inicio,ok,detalhes", "robo": "ilike.*ligac*", "inicio": "gte.2026-12-15", "order": "inicio"})
    for r in R:
        d = r.get("detalhes") or {}
        print("RODADA", pvh(r["inicio"]).strftime("%d/%m %H:%M"), r["robo"], "ok" if r["ok"] else "ERRO",
              "· prontos", [x[5:] for x in d.get("dias_prontos") or []], "· revisar", [x[5:] for x in d.get("dias_revisar") or []],
              "· novas", d.get("novas"), d.get("novas_por_loja"), "· fora", d.get("fora"),
              "· plano_b", json.dumps(d.get("plano_b"), ensure_ascii=False)[:300] if d.get("plano_b") else None,
              "· cot/dia", d.get("cotacoes_por_dia"))
