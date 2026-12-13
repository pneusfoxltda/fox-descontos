"""Diagnóstico (só leitura): como estão no Kommo os cartões que o robô marcou (etapa, valor, datas de 1ª…6ª Venda). Só números."""
import os, httpx
import inteligencia_mercado as im, kommo_venda_ganha as kv
import conferir_vendas_movere as cv
ch = os.environ["SUPABASE_SERVICE_KEY"]
with httpx.Client(timeout=60) as cli:
    r = cli.get(f"{cv.SUPABASE_URL}/rest/v1/validacao_televendas?select=nota,dia,valor,kommo_lead,kommo_em&kommo_situacao=eq.ganha&order=dia.desc&limit=300",
                headers=cv._sb_headers(ch))
    L = r.json()
    k = im.Kommo(cli, os.environ["KOMMO_TOKEN"])
    cards = {c["id"]: c for c in kv.buscar_cartoes(k, {x["kommo_lead"] for x in L if x.get("kommo_lead")})}
    ok = ruim = 0
    for x in L:
        c = cards.get(x["kommo_lead"])
        if not c:
            print("SEM CARTAO", x["nota"], x["kommo_lead"]); ruim += 1; continue
        datas = sorted(kv.datas_vendas(c).values())
        dia = x["dia"]
        tem_data = any(d.isoformat() == dia for d in datas)
        ganha = c.get("status_id") == kv.GANHA
        if ganha and tem_data:
            ok += 1
        else:
            ruim += 1
            print(f"DIFERENTE nota {x['nota']} · dia {dia} · cartão {c['id']} · etapa {c.get('status_id')} · funil {c.get('pipeline_id')} · valor {c.get('price')} · "
                  f"datas {[d.isoformat() for d in datas]} · fechado em {kv._dia(c.get('closed_at'))}")
    print(f"TOTAL {len(L)} · certos (VENDA GANHA + data da venda) {ok} · diferentes {ruim}")
