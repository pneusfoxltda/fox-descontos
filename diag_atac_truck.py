"""Diag 101: Atacado 01-20/12 por vendedor, separando Passeio x Truck (pela medida e pela família do item). Só totais."""
import time
from datetime import date
from concurrent.futures import ThreadPoolExecutor
import httpx, movere_api as ma
from varejo_filtros import eh_caminhao
from resultados_atacado import apelido
ini, fim = date(2026, 12, 1), date(2026, 12, 20)
PLAN = {"ALYSSANDRA": (396084.01, 20385.91), "CAMILA RAMOS": (597476.37, 19686.84), "NIORRANA": (433774.80, 169775.58),
        "NAYZA": (438825.00, 29616.00), "CAMILA SILVA": (462078.88, 1848.00), "RAFAELA": (189372.35, 0.0)}
with httpx.Client(timeout=240) as cli:
    tok = ma.login(cli)
    ns = ma.buscar_paralelo(cli, tok, "/api/NotasFiscaisEmitidas", ini, fim, trabalhadores=8)
    print("notas", len(ns))
    def pag(p):
        for t in range(3):
            try: return ma._lista(ma._get(cli, tok, "/api/Itens", {"pagina": p, "somenteModificados": "false"}))
            except Exception: time.sleep(10)
        return []
    fam, grp, p, t0 = {}, {}, 1, time.time()
    with ThreadPoolExecutor(8) as ex:
        while p < 3000:
            ls = list(ex.map(pag, range(p, p + 8)))
            for l in ls:
                for x in l:
                    fam[str(x.get("codigoItem"))] = str(x.get("codigoFamiliaDeItens") or "")
                    grp[str(x.get("codigoItem"))] = str(x.get("codigoGrupoDeItens") or "")
            if any(not l for l in ls): break
            p += 8
    print("itens no cadastro", len(fam), "em", int(time.time() - t0), "s")
    try:
        fs = ma._lista(ma._get(cli, tok, "/api/FamiliasDeItens"))
        NF = {str(x.get("codigo") or x.get("codigoFamiliaDeItens") or x.get("id")): str(x.get("descricao") or x.get("nome")) for x in fs}
    except Exception as e:
        NF = {}; print("sem nomes de familia", type(e).__name__)
R = {}
for it in ns:
    nf = it.get("NF") or it
    cm = nf.get("Comercial") or {}
    ap = apelido(cm.get("nomevendedor") or "")
    t = ma.tipo_nota(nf)
    if not ap or t == "outra": continue
    s = 1 if t == "venda" else -1
    v = s * float(nf.get("valortotalnota") or 0)
    prods = nf.get("Produtos") or []
    tot = sum(float(x.get("valortotalitem") or 0) for x in prods) or 1
    r = R.setdefault(ap, {"tot": 0, "med_truck": 0, "fam": {}})
    r["tot"] += v
    for x in prods:
        parte = v * float(x.get("valortotalitem") or 0) / tot
        if eh_caminhao(x.get("descricao")): r["med_truck"] += parte
        f = fam.get(str(x.get("codigo")), "?")
        r["fam"][f] = r["fam"].get(f, 0) + parte
    if not prods: r["fam"]["semitem"] = r["fam"].get("semitem", 0) + v
for ap, r in sorted(R.items()):
    pp, pt = PLAN.get(ap, (0, 0))
    print(f"\n{ap}: total {r['tot']:,.2f} (planilha {pp+pt:,.2f}) · truck pela medida {r['med_truck']:,.2f} (planilha truck {pt:,.2f})")
    for f, v in sorted(r["fam"].items(), key=lambda a: -abs(a[1]))[:10]:
        print(f"    familia {f:>6} {NF.get(f,''):30.30} {v:>14,.2f}")
