"""Diag 96 (só leitura): Atacado da NIORRANA em dez/2026: painel (banco) × conta refeita com a regra nova × BI do Kleber (até ontem).
Lista as notas que mudaram de conta e as diferenças com o BI (só nº da nota, dia e valor)."""
import os, httpx
from collections import defaultdict
from datetime import date, timedelta, datetime, timezone
import movere_api as ma, resultados_atacado as ra, conferencia_bi as cb, conferir_vendas_movere as cv
TZ = timezone(timedelta(hours=-4)); hoje = datetime.now(TZ).date(); ini = hoje.replace(day=1); ontem = hoje - timedelta(days=1)
COD = ra.CODIGO_553["NIORRANA"]
with httpx.Client(timeout=180) as cli:
    h = cv._sb_headers(os.environ["SUPABASE_SERVICE_KEY"])
    rows = cli.get(f"{cv.SUPABASE_URL}/rest/v1/atacado_vendedores?select=periodo,dia,cod,nome,venda,pneus,atualizado_em&mes=eq.{ini}&cod=eq.{COD}", headers=h).json()
    for r in sorted(rows, key=lambda x: (x["periodo"], x["dia"])):
        if r["periodo"] == "mes":
            print(f"🗄️ Painel (banco) mês: R$ {float(r['venda']):,.2f} · pneus {r['pneus']} · retrato até {r['dia']} · gravado {r['atualizado_em'][:16]}")
    dias_banco = {r["dia"]: float(r["venda"]) for r in rows if r["periodo"] == "dia"}
    tok = ma.login(cli)
    notas = ma.buscar_paralelo(cli, tok, "/api/NotasFiscaisEmitidas", ini, hoje)
notas += ra.devolucoes_do_cliente(notas, ini, hoje)
def da_nio(lst, a, b):
    eq, _ = ra.montar_api(lst, a, b)
    return next((x for x in eq if str(x.get("cod")) == COD), {"venda": 0, "pneus": 0})
m1, m2 = da_nio(notas, ini, ontem), da_nio(notas, ini, hoje)
print(f"🧮 Regra nova: até ontem R$ {m1['venda']:,.2f} (pneus {m1.get('pneus')}) · até hoje R$ {m2['venda']:,.2f} (pneus {m2.get('pneus')})")
# notas da Niorrana que são remessa (agora fora)
for x in notas:
    nf = x.get("NF") or x
    cm = nf.get("Comercial") or {}
    if str(cm.get("idvendedor")) == COD and "REMESSA" in str(nf.get("descricaoentradaesaida") or "").upper():
        print(f"   ↪ remessa fora da conta: nota {nf.get('idnotafiscal')} · loja {x.get('_loja')} · {str(nf.get('dtaemissao'))[:10]} · R$ {float(nf.get('valortotalnota') or 0):,.2f} · {nf.get('descricaoentradaesaida')}")
bi = [b for b in cb.bi_atacado(ini, ontem, print) if b["grupo"] == "NIORRANA"]
tb = sum(float(b["valor"]) for b in bi)
print(f"📊 BI do Kleber (Faturamento LOJAS) até ontem: R$ {tb:,.2f} · diferença regra nova − BI: R$ {m1['venda'] - tb:,.2f}")
# por dia: API × BI
api_d = defaultdict(float)
for x in notas:
    nf = x.get("NF") or x
    if str((nf.get("Comercial") or {}).get("idvendedor")) != COD: continue
    t = ma.tipo_nota(nf); d = ma._dia(nf.get("dtaemissao"))
    if t == "outra" or not d or d > ontem: continue
    api_d[d] += (1 if t == "venda" else -1) * float(nf.get("valortotalnota") or 0)
bi_d = defaultdict(float)
for b in bi: bi_d[b["dia"] if isinstance(b["dia"], date) else date.fromisoformat(str(b["dia"])[:10])] += float(b["valor"])
for d in sorted(set(api_d) | set(bi_d)):
    a, b_ = api_d.get(d, 0), bi_d.get(d, 0)
    print(f"   {d:%d/%m} API R$ {a:>11,.2f} · BI R$ {b_:>11,.2f}{'  ⚠️ ' + format(a - b_, ',.2f') if abs(a - b_) > 0.05 else ''}")
