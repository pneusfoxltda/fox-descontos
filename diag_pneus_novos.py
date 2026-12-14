"""diag parte 74 (TI, 14/12/2026): pneus vendidos em dezembro nas 8 lojas do Varejo que NÃO estão na lista de pneus de carro guardada
em 01/12 (a API passou a devolver o cadastro inteiro, ~50 mil itens) e quais campos do /api/Itens separam os pneus de carro.
Só leitura. Só código/descrição de produto (nada de cliente)."""
import os, time
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone
import httpx
import movere_api as ma
from varejo_filtros import LOJAS_VAREJO, eh_pneu
from resultados_varejo import cadastro_reserva

res = cadastro_reserva()
print(f"lista guardada (01/12): {len(res)} itens")
hoje = datetime.now(timezone(timedelta(hours=-4))).date()
with httpx.Client(timeout=240) as cli:
    tok = ma.login(cli)
    lojas = [l for l in ma.lojas(cli, tok) if str(l) in LOJAS_VAREJO]
    notas = ma.buscar_paralelo(cli, tok, "/api/NotasFiscaisEmitidas", date(2026, 12, 1), hoje, lojas_=lojas)
    fora = defaultdict(lambda: {"desc": "", "qtd": 0.0, "valor": 0.0, "notas": set(), "lojas": set()})
    dentro, n_var = 0, 0
    for x in notas:
        nf = x.get("NF") or x
        if ma.tipo_nota(nf) != "venda" or str(x.get("_loja")) not in LOJAS_VAREJO:
            continue
        try:
            tp = int((nf.get("Comercial") or {}).get("tipopreco") or 0)
        except Exception:
            tp = 0
        if tp not in (1, 11):
            continue
        n_var += 1
        for p in nf.get("Produtos") or []:
            d = str(p.get("descricao") or "")
            if not eh_pneu(d):
                continue
            c = str(p.get("codigo") or p.get("codigoItem") or "")
            if c in res:
                dentro += 1
                continue
            f = fora[c]
            f["desc"] = d[:70]; f["qtd"] += float(p.get("quantidade") or 0); f["valor"] += float(p.get("valortotalitem") or p.get("valortotal") or 0)
            f["notas"].add(str(nf.get("idnotafiscal"))); f["lojas"].add(LOJAS_VAREJO[str(x.get("_loja"))])
    print(f"notas de venda tipo VAREJO nas 8 lojas desde 01/12: {n_var} · itens de pneu na lista: {dentro} · pneus FORA da lista: {len(fora)} códigos, "
          f"{sum(f['qtd'] for f in fora.values()):.0f} unidades, R$ {sum(f['valor'] for f in fora.values()):,.2f}, {len(set().union(*[f['notas'] for f in fora.values()]) if fora else set())} notas")
    for c, f in sorted(fora.items(), key=lambda kv: -kv[1]["valor"])[:60]:
        print(f"   {c:>7} · {f['desc']} · {f['qtd']:.0f} un · R$ {f['valor']:,.2f} · {len(f['notas'])} notas · {','.join(sorted(f['lojas']))}")

    # /api/Itens: quais campos separam os pneus de carro (os da lista) do resto
    def pagina(p):
        for _ in range(3):
            try:
                return ma._lista(ma._get(cli, tok, "/api/Itens", {"pagina": p, "somenteModificados": "false"}))
            except Exception:
                time.sleep(10)
        return []
    itens, p, t0 = {}, 1, time.time()
    with ThreadPoolExecutor(8) as ex:
        while p < 3000:
            lotes = list(ex.map(pagina, range(p, p + 8)))
            for l in lotes:
                for x in l:
                    if x.get("codigoItem") is not None:
                        itens[str(x["codigoItem"])] = x
            if any(not l for l in lotes):
                break
            p += 8
    print(f"/api/Itens: {len(itens)} itens em {time.time()-t0:.0f}s · campos: {sorted(next(iter(itens.values())).keys()) if itens else []}")
    simples = lambda v: v is None or isinstance(v, (str, int, float, bool))
    for k in sorted(next(iter(itens.values())).keys()) if itens else []:
        vals_res = Counter(str(i.get(k)) for c, i in itens.items() if c in res and simples(i.get(k)))
        if not vals_res or len(vals_res) > 40:
            continue
        vals_out = Counter(str(i.get(k)) for c, i in itens.items() if c not in res and simples(i.get(k)))
        print(f"campo {k}: na lista {dict(vals_res.most_common(12))} · fora da lista (mesmos valores): "
              f"{ {v: vals_out.get(v, 0) for v, _ in vals_res.most_common(12)} }")
    print("itens novos (fora da lista) vendidos em dezembro, campos do cadastro:")
    for c in sorted(fora, key=lambda c: -fora[c]["valor"])[:25]:
        i = itens.get(c) or {}
        print(f"   {c}: " + " · ".join(f"{k}={i.get(k)}" for k in sorted(i) if simples(i.get(k)) and k not in ("descricao",))[:400])
    na_lista_sem_cadastro = [c for c in res if c not in itens]
    print(f"códigos da lista que não existem mais no /api/Itens: {len(na_lista_sem_cadastro)}")
