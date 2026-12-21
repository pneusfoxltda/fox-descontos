"""Diag 90 (só leitura, NÃO grava no Kommo): quantos cartões ganhariam Produtos/Segmento pela cotação do televendas.
Mostra só números, nº do cartão, medida e segmento (nada de nome, telefone ou mensagem)."""
import os, time, httpx
from collections import Counter
from datetime import date, timedelta
import conferir_vendas_movere as cv, ligacoes_lojas as ll, inteligencia_mercado as im

hoje = date.today()
with httpx.Client(timeout=120) as cli:
    chave = os.environ["SUPABASE_SERVICE_KEY"]
    conv = im.ler_conversas(cli, chave)
    k = im.Kommo(cli, os.environ["KOMMO_TOKEN"])
    t0 = time.time()
    brutos = k.todas(f"/leads?filter%5Bcreated_at%5D%5Bfrom%5D={im._ts(im.INICIO)}&with=contacts", "leads")
    print(f"📥 Kommo: {len(brutos)} cartões desde {im.INICIO:%d/%m} ({time.time()-t0:.0f}s)")
    leads, vazios, so_um = [], 0, 0
    for l in brutos:
        prod, segc = im._campo(l, im.C_PRODUTOS), im._campo(l, im.C_SEGMENTO)
        v = not str(prod or "").strip() and not str(segc or "").strip()
        vazios += v
        so_um += (not v) and not (str(prod or "").strip() and str(segc or "").strip())
        leads.append({"id": l["id"], "entrou": im._dia(l.get("created_at")), "vazio": v,
                      "_cids": [x["id"] for x in (l.get("_embedded") or {}).get("contacts") or []]})
    tel = im.telefones(k, {c for l in leads for c in l["_cids"]})
    for l in leads:
        l["tels"] = set().union(*[tel.get(c, set()) for c in l.pop("_cids")] or [set()])
    print(f"📋 Produtos E Segmento vazios: {vazios} · só um dos dois preenchido (não mexe): {so_um}")
    cot_tel = {}
    sem_seg = Counter()
    for a, b in im._pedacos(im.COT_DESDE, hoje):
        tt = cv.login_analytics(cli, os.environ["ANALYTICS_LOGIN"], os.environ["ANALYTICS_SENHA"])
        els = im._filtro(cli, tt, a, b)
        if not els:
            continue
        linhas = cv.relatorio(cli, tt, im.REL_COT, im.DASH_COT, ll.filtro_dias(els))
        for r in (linhas or [])[1:]:
            if len(r) >= 8 and r[0].strip():
                it = im.item_da_cotacao(r[7])
                if it and it not in im.COT_ITENS.setdefault(r[0].strip(), []):
                    im.COT_ITENS[r[0].strip()].append(it)
                if it and not it[1]:
                    sem_seg[" ".join(r[7].split()[:6])] += 1
        for c in ll.cotacoes(linhas):
            for kk in im.tels_validos(c["telefone"]):
                cot_tel.setdefault(kk, []).append((c["data"], str(c["cotacao"])))
        print(f"📄 Cotações {a:%d/%m} a {b:%d/%m}: {len(linhas or []) - 1} linhas")
    print(f"🧾 Cotações do televendas desde {im.COT_DESDE:%d/%m}: {len(im.COT_ITENS)} · com medida: {sum(1 for v in im.COT_ITENS.values() if v)}")
    prox = im.proximo_cartao(leads)
    pela_cot, pela_conv, nada = {}, 0, 0
    for l in leads:
        if not l["vazio"]:
            continue
        p = im.preenchimento_cotacao(l["entrou"], l["tels"], cot_tel, im.COT_ITENS, prox.get(l["id"]))
        if p:
            pela_cot[l["id"]] = (l["entrou"], p)
        elif im.preenchimento(None, None, conv.get(l["id"])):
            pela_conv += 1
        else:
            nada += 1
    segs = Counter(p["segmento"] or "(sem segmento)" for _, p in pela_cot.values())
    print(f"\n✅ RESULTADO (teste, nada gravado): {len(pela_cot)} cartões vazios ganhariam Produtos pela cotação · "
          f"{pela_conv} só pela conversa (sem cotação) · {nada} continuariam vazios")
    print(f"   desses pela cotação, entraram desde 01/10: {sum(1 for d, _ in pela_cot.values() if d and d >= im.COT_DESDE)}")
    print(f"   segmentos: {dict(segs.most_common())}")
    print("   itens orçados sem segmento reconhecido (nome do produto, mais comuns):")
    for n, q in sem_seg.most_common(10):
        print(f"     {q}× {n}")
    print("   exemplos para conferir no Kommo (os mais recentes):")
    for lid, (d, p) in sorted(pela_cot.items(), key=lambda x: x[1][0] or date.min, reverse=True)[:30]:
        print(f"     cartão {lid} · entrou {d:%d/%m} · {p['produtos']} · {p['segmento'] or '(sem segmento)'}")
