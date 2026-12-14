"""Diagnóstico 2 (só leitura, TI 14/12/2026): grupos de pneu, segmento e campos da cotação. Só contagens e cadastro de produtos."""
import json, collections, re
from concurrent.futures import ThreadPoolExecutor
import httpx
import movere_api as ma
DIA = "2026-12-08"
def todas(cli, tok, loja, status, ini, fim):
    out = []
    for p in range(1, 400):
        l = ma._lista(ma._get(cli, tok, "/api/ConsultaOrcamentos", {"codigoLoja": loja, "emissaoInicial": ini, "emissaoFinal": fim, "status": status, "pagina": p}))
        out += [x.get("orcamento") or x for x in l]
        if len(l) < ma.POR_PAGINA: break
    return out
with httpx.Client(timeout=300) as cli:
    tok = ma.login(cli)
    est = ma._get(cli, tok, "/api/EstruturasDeItens", {})
    nomes = {}
    for li in est:
        for f in li.get("familiasDeItens") or []:
            for g in f.get("gruposDeItens") or []:
                nomes[str(g["codigoGrupo"])] = (str(f["codigoFamilia"]), f["nomeFamilia"], g["nomeGrupo"])
                if "CAR" in g["nomeGrupo"].upper() or "PNEU" in g["nomeGrupo"].upper() or str(f["codigoFamilia"]) in ("30","31","32","33","34","35","36","17"):
                    print("GRUPO", g["codigoGrupo"], g["nomeGrupo"], "| família", f["codigoFamilia"], f["nomeFamilia"], "| linha", li.get("nomeLinha"))
    # cotações do dia
    lojas = ma.lojas(cli, tok)
    c5, o21 = [], []
    for lj in lojas:
        c5 += todas(cli, tok, lj, 5, DIA, DIA)
        o21 += todas(cli, tok, lj, 2, DIA, "2026-12-14") + todas(cli, tok, lj, 1, DIA, "2026-12-14")
    print("status5 dtcriacaocotacao:", collections.Counter(str(x.get("dtcriacaocotacao"))[:10] for x in c5).most_common(5))
    print("O.S. dtcriacaocotacao (dias):", collections.Counter(str(x.get("dtcriacaocotacao"))[:10] for x in o21).most_common(10))
    for k in ("origem",):
        print("status5", k, collections.Counter(str(x.get(k)) for x in c5).most_common(10))
    print("status5 canal/campanha:", collections.Counter((str((x.get("comercial") or {}).get("canaldevendas")), str((x.get("comercial") or {}).get("campanhadevendas"))) for x in c5).most_common(10))
    print("O.S. com produtos:", sum(1 for x in o21 if x.get("produtos")), "de", len(o21), "| campos produto O.S.:", sorted((o21[0].get("produtos") or [{}])[0].keys()) if o21 else None)
    print("O.S. tipopreco por origem cotação (com idcotacao):", collections.Counter(str((x.get("comercial") or {}).get("tipopreco")) for x in o21 if x.get("idcotacao")).most_common())
    # precotabela x tabela: prints só números
    # cadastro dos itens das cotações (páginas do /api/Itens até achar todos os códigos)
    cods = {str(p.get("codigo")) for x in c5 + o21 for p in (x.get("produtos") or []) if p.get("codigo")}
    print("códigos de produto distintos:", len(cods))
    cad = {}
    def pag(p):
        for t in range(3):
            try: return ma._lista(ma._get(cli, tok, "/api/Itens", {"pagina": p, "somenteModificados": "false"}))
            except Exception: pass
        return []
    p = 1
    with ThreadPoolExecutor(8) as ex:
        while p < 700:
            ls = list(ex.map(pag, range(p, p + 16))); p += 16
            for l in ls:
                for it in l: cad[str(it.get("codigoItem"))] = it
            if not any(ls): break
    print("cadastro lido:", len(cad))
    achou = [cad[c] for c in cods if c in cad]
    print("códigos achados no cadastro:", len(achou))
    g = collections.Counter((str(i.get("codigoGrupoDeItens")), nomes.get(str(i.get("codigoGrupoDeItens")), ("?","?","?"))[2]) for i in achou)
    print("GRUPOS dos produtos cotados:", g.most_common(40))
    med = [i for i in achou if i.get("medidaPneu")]
    print("com medidaPneu:", len(med), "exemplos:", [(i.get("medidaPneu"), i.get("descricao")) for i in med[:15]])
    # palavras de segmento na descrição de pneus dos grupos de carro
    seg = collections.Counter()
    for i in achou:
        d = str(i.get("descricao") or "").upper()
        m = re.match(r"\s*(?:LT)?\d{3}/\d{2}Z?R\d{2}(?:C)?\s+(\S+(?:\s+[A-Z]/[A-Z]\+?)?)", d)
        if m: seg[m.group(1)] += 1
    print("SEGMENTO (palavra depois da medida):", seg.most_common(30))
