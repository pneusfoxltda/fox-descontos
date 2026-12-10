"""Diagnóstico (só leitura, TI 10/12/2026): serviços (ex.: TROCA JUNTA HOMOCINETICA, códigos 9885 e 8193) vêm na consulta de produtos?
Mostra só código, descrição do serviço, se tem estoque e se tem preço Varejo (sem valor)."""
import httpx, movere_api as ma
with httpx.Client(timeout=300) as c:
    tok = ma.login(c)
    for termo in ("JUNTA HOMOCINETICA", "TROCA", "SERVICO"):
        r = c.get(f"{ma.BASE}/api/ProdutosConsultaAvancada", headers={"Authorization": f"Bearer {tok}"}, timeout=300,
                  params={"parametro.codigoLoja": 1, "parametro.descricaoItem": termo, "parametro.codigoTabelaPreco": 1, "parametro.limiteDeDados": 2000})
        l = ma._lista(r.json()) if r.status_code == 200 else []
        alvo = [x for x in l if str(x.get("codigoItem")) in ("9885", "8193")]
        pv = lambda x: any(int(p.get("codigoTabelaPreco") or 0) == 1 and float(p.get("precoVenda") or 0) > 0 for p in x.get("precosVendaPorTabela") or [])
        print(f"'{termo}': HTTP {r.status_code} · {len(l)} itens · com preço Varejo {sum(1 for x in l if pv(x))} · 9885/8193: "
              + str([(x.get('codigoItem'), x.get('descricao'), x.get('estoque'), 'tem preço' if pv(x) else 'SEM preço', x.get('unidadeMedida')) for x in alvo]))
    for p in range(1, 600):
        l = ma._lista(ma._get(c, tok, "/api/Itens", {"pagina": p, "somenteModificados": "false"}))
        a = [x for x in l if str(x.get("codigoItem")) in ("9885", "8193")]
        if a:
            print("/api/Itens:", [(x.get("codigoItem"), x.get("descricao"), x.get("tipoDoItem"), x.get("ativo"), x.get("marca")) for x in a])
        if not l: break
