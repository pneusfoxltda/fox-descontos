"""Diagnóstico 2 (só leitura): a 185/70R14 no robô (montar) e no banco (conversao_cotacoes). Só contagens e nºs de cotação."""
import os, collections
from datetime import datetime, timedelta, timezone
import httpx
import movere_api as ma
import conversao_cotacoes as cc
from varejo_filtros import LOJAS_VAREJO
from resultados_atacado import da_equipe, CODIGO_553
MED = "185/70R14"
hoje = datetime.now(timezone(timedelta(hours=-4))).date(); ini = hoje.replace(day=1)
cods = {str(v) for v in CODIGO_553.values()}
eh_at = lambda n, c: da_equipe(n or "") or (c not in (None, "") and str(c).strip() in cods)
with httpx.Client(timeout=300) as cli:
    tok = ma.login(cli); cad = cc.cadastro(cli, tok)
    lojas = [lj for lj in ma.lojas(cli, tok) if str(lj) in LOJAS_VAREJO]
    ab = cc.buscar(cli, tok, lojas, [(5, ini, hoje)]); oss = cc.buscar(cli, tok, lojas, [(2, ini, hoje), (1, ini, hoje)])
    cont = {"fora_atacado": 0, "fora_tipo_preco": 0, "sem_pneu": 0}
    out = cc.montar(ab, oss, cad, ini, cont, eh_at)
    c = collections.Counter((l["situacao"], i["s"], i["g"]) for l in out.values() for i in l["itens"] if i["m"] == MED)
    print("ROBÔ (montar agora):", sorted(c.items()))
    vend = [l["cotacao"] for l in out.values() if l["situacao"] != "pendente" and any(i["m"] == MED for i in l["itens"])]
    print("ROBÔ cotações vendidas com a medida:", len(vend), vend[:50])
    # o que está no banco
    k = os.environ["SUPABASE_SERVICE_KEY"]; h = {"apikey": k, "Authorization": f"Bearer {k}"}
    rows, a = [], 0
    while True:
        r = cli.get(f"{cc.SUPABASE_URL}/rest/v1/conversao_cotacoes", params={"select": "cotacao,loja,dia,situacao,itens,atualizado_em", "dia": f"gte.{ini}", "order": "cotacao", "offset": a, "limit": 1000}, headers=h)
        r.raise_for_status(); l = r.json(); rows += l; a += 1000
        if len(l) < 1000: break
    print("BANCO: linhas do mês", len(rows), "· situação:", collections.Counter(x["situacao"] for x in rows))
    cb = collections.Counter((x["situacao"], i["s"], i["g"]) for x in rows for i in (x["itens"] or []) if i["m"] == MED)
    print("BANCO 185/70R14:", sorted(cb.items()))
    noban = [v for v in vend if v not in {x["cotacao"] for x in rows}]
    print("vendidas que NÃO estão no banco:", len(noban), noban[:30])
    sit = {x["cotacao"]: x["situacao"] for x in rows}
    print("vendidas que estão no banco como:", collections.Counter(sit.get(v) for v in vend if v in sit))
    print("últimas atualizações no banco:", sorted({x["atualizado_em"][:16] for x in rows})[-5:])
