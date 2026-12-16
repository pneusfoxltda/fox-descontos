"""Diagnóstico SÓ LEITURA: em qual grupo do Movere está um produto (ITENS=71081,...). Mostra o cadastro do item (sem custo)."""
import os, time
import httpx
from concurrent.futures import ThreadPoolExecutor
import movere_api as ma
import conversao_cotacoes as cc

ITENS = {x.strip() for x in os.environ.get("ITENS", "71081,71829,71828").split(",") if x.strip()}


def main():
    with httpx.Client(timeout=180) as cli:
        tok = ma.login(cli)
        grupos = {}
        for li in ma._lista(ma._get(cli, tok, "/api/EstruturasDeItens", {})) or []:
            for f in li.get("familiasDeItens") or []:
                for g in f.get("gruposDeItens") or []:
                    grupos[str(g["codigoGrupo"])] = (str(f.get("codigoFamilia")), str(f.get("nomeFamilia") or "").strip(), str(g.get("nomeGrupo") or "").strip())
        print(f"📚 {len(grupos)} grupos no Movere · grupos de carro na Análise de mercado: {sorted(cc.FAMILIAS_CARRO)} (famílias)")

        def pagina(p):
            for _ in range(3):
                try:
                    return ma._lista(ma._get(cli, tok, "/api/Itens", {"pagina": p, "somenteModificados": "false"}))
                except Exception:
                    time.sleep(10)
            return []
        achou, p, t0 = {}, 1, time.time()
        with ThreadPoolExecutor(8) as ex:
            while p < 3000 and len(achou) < len(ITENS):
                lotes = list(ex.map(pagina, range(p, p + 8)))
                for l in lotes:
                    for x in l:
                        if str(x.get("codigoItem")) in ITENS:
                            achou[str(x["codigoItem"])] = x
                if any(not l for l in lotes):
                    break
                p += 8
        print(f"⏱️ {p} páginas em {(time.time() - t0) / 60:.1f} min")
        for cod in sorted(ITENS):
            x = achou.get(cod)
            if not x:
                print(f"\n❌ {cod}: não achei no /api/Itens"); continue
            g = str(x.get("codigoGrupoDeItens") or "")
            fam, nfam, ng = grupos.get(g, ("?", "?", "?"))
            print(f"\n🛞 Item {cod}: {x.get('descricao') or x.get('descricaoItem') or ''}")
            print(f"   marca: {x.get('marca')} · cód. fabricação: {x.get('codigoDeFabricacao')} · ativo: {x.get('ativo')}")
            print(f"   família: {x.get('codigoFamiliaDeItens')} ({nfam}) · GRUPO: {g} = {ng}")
            print(f"   entra na Análise de mercado (pneu de carro)? {'SIM' if str(x.get('codigoFamiliaDeItens')) in cc.FAMILIAS_CARRO else 'NÃO'}")
            print(f"   campos do cadastro: {', '.join(k for k in sorted(x) if 'custo' not in k.lower())}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
