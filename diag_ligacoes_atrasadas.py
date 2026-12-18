"""Diagnóstico (só leitura, TI 18/12/2026): por que aparecem pendentes de dias anteriores nas Ligações?
Mostra quando cada cliente ENTROU na lista e foi DIVIDIDO, comparado com o dia da cotação/ligação, e o que os robôs mexeram depois.
Só nº da cotação, loja, datas, origem, responsável (equipe) e quem mexeu. Nunca nome nem telefone de cliente."""
import os, collections, httpx
from datetime import datetime, timedelta, timezone, date
SU = "https://dxwkiaxpygibzmwzvcuz.supabase.co"; k = os.environ["SUPABASE_SERVICE_KEY"]; h = {"apikey": k, "Authorization": f"Bearer {k}"}
PVH = timezone(timedelta(hours=-4))
def pvh(s):
    return datetime.fromisoformat(s.replace("Z", "+00:00")).astimezone(PVH) if s else None
def todas(cli, tab, params):
    out, a = [], 0
    while True:
        r = cli.get(f"{SU}/rest/v1/{tab}", params={**params, "offset": a, "limit": 1000}, headers=h); r.raise_for_status()
        l = r.json(); out += l; a += 1000
        if len(l) < 1000: return out
with httpx.Client(timeout=120) as cli:
    L = todas(cli, "ligacoes", {"select": "id,cotacao,loja,origem,data_cotacao,criado_em,distribuido_em,status,status_por,status_em,responsavel_nome,fora_controle,ligacao_hora", "data_cotacao": "gte.2026-12-08", "order": "id"})
    print("linhas desde 08/12:", len(L), "· fora da lista:", sum(1 for x in L if x["fora_controle"]))
    L = [x for x in L if not x["fora_controle"]]
    # A) atraso de entrada: dia em que entrou na lista - dia da cotação
    atraso = collections.Counter(); exA = []
    for x in L:
        d0 = date.fromisoformat(x["data_cotacao"]); ent = pvh(x["criado_em"])
        dd = (ent.date() - d0).days
        atraso[(x["origem"], dd)] += 1
        if dd >= 2: exA.append((x["cotacao"], x["loja"], x["origem"], x["data_cotacao"], ent.strftime("%d/%m %H:%M"), x["status"], x["responsavel_nome"]))
    print("A) ENTRADA (origem, dias depois do dia da cotação): ", sorted(atraso.items()))
    print("A) entraram 2+ dias depois (", len(exA), "):")
    for e in exA[-60:]: print("   ", e)
    # B) dividido muito depois de entrar
    exB = []
    for x in L:
        ent, dv = pvh(x["criado_em"]), pvh(x["distribuido_em"])
        if dv and (dv - ent) > timedelta(hours=12):
            exB.append((x["cotacao"], x["loja"], x["origem"], x["data_cotacao"], ent.strftime("%d/%m %H:%M"), dv.strftime("%d/%m %H:%M"), x["status"], x["responsavel_nome"]))
    print("B) DIVIDIDOS 12h+ depois de entrar (", len(exB), "):")
    for e in exB[-60:]: print("   ", e)
    # C) histórico dos pendentes dos dias anteriores
    hoje = datetime.now(PVH).date()
    pend = [x for x in L if x["status"] in ("pendente", "nao_atende", "retornar", "aguardando_wa") and x["data_cotacao"] < (hoje - timedelta(days=1)).isoformat()]
    print("C) em aberto de dias anteriores (antes de ontem):", len(pend), "· por origem:", collections.Counter(x["origem"] for x in pend), "· por dia:", sorted(collections.Counter(x["data_cotacao"] for x in pend).items()))
    ids = [x["id"] for x in pend]
    H = []
    for i in range(0, len(ids), 150):
        H += todas(cli, "ligacoes_historico", {"select": "ligacao_id,quando,quem,status,obs", "ligacao_id": "in.(" + ",".join(map(str, ids[i:i+150])) + ")", "order": "quando"})
    porid = collections.defaultdict(list)
    for e in H: porid[e["ligacao_id"]].append(e)
    quem = collections.Counter(); voltou = []
    for x in pend:
        hs = porid.get(x["id"], [])
        for e in hs: quem[(e["quem"][:30], e["status"])] += 1
        # voltou para pendente depois de outro status?
        st = [e["status"] for e in hs]
        if any(s not in ("pendente",) for s in st[:-1]) and st and st[-1] == "pendente":
            voltou.append((x["cotacao"], x["loja"], x["data_cotacao"], " → ".join(f"{pvh(e['quando']).strftime('%d/%m %H:%M')} {e['quem'][:18]}:{e['status']}{'('+(e['obs'] or '')[:40]+')' if e['obs'] else ''}" for e in hs[-5:])))
    print("C) quem mexeu nesses (quem, status):", quem.most_common(25))
    print("C) VOLTARAM para pendente depois de outro status (", len(voltou), "):")
    for v in voltou[:40]: print("   ", v)
    # D) linha do tempo dos 15 mais recentes que entraram 2+ dias depois
    print("D) exemplos de histórico completo:")
    alvo = {e[0] for e in exA[-8:]} | {e[0] for e in exB[-8:]}
    for x in L:
        if x["cotacao"] in alvo:
            print("   ", x["cotacao"], x["loja"], x["origem"], x["data_cotacao"], "|", " → ".join(f"{pvh(e['quando']).strftime('%d/%m %H:%M')} {e['quem'][:22]}:{e['status']}{' ('+(e['obs'] or '')[:50]+')' if e['obs'] else ''}" for e in todas(cli, "ligacoes_historico", {"select": "quando,quem,status,obs", "ligacao_id": f"eq.{x['id']}", "order": "quando"})))
