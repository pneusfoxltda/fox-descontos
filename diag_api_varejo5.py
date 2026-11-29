"""
diag_api_varejo5.py · Parte 5: brechas para o Varejo pela API + o código do vendedor do Atacado.
================================================================================================
Só LÊ. Registro PÚBLICO: diferenças em %, contagens, nomes de campos e descrições de produtos (catálogo). Nada de cliente/valor.
  1) NotasFiscaisEmitidasPorEstruturaDeItens: campos de cada produto (procura família/linha/grupo).
  2) Itens com nome que não diz o produto ("II E IPI EM GM", "COD FAB ANTIGO..."): estão no cadastro de pneus de CARRO da API?
     Varejo = tipo 1/11 − caminhão (pela medida) − itens desconhecidos que não são pneu de carro → × 553.
  3) Atacado: o código do vendedor na API (idvendedor) é o mesmo da 553 (atacado_vendedores.cod)?
"""
import os, re, time, unicodedata
from datetime import date, datetime, timedelta, timezone

import httpx

import movere_api as ma
import conferir_vendas_movere as cv
from varejo_filtros import LOJAS_VAREJO
from diag_api_varejo4 import caminhao, CARRO, pct, VAREJO

TZ = timezone(timedelta(hours=-4))
ESTRANHO = re.compile(r"^\s*(II E IPI|COD(\s+FAB)?\s+ANTIGO)", re.I)
norm = lambda s: " ".join(unicodedata.normalize("NFD", str(s or "")).encode("ascii", "ignore").decode().upper().split())


def chaves(o, pre="", out=None):
    out = out if out is not None else set()
    if isinstance(o, dict):
        for k, v in o.items():
            c = f"{pre}.{k}" if pre else k
            out.add(c)
            chaves(v, c, out)
    elif isinstance(o, list) and o:
        chaves(o[0], pre + "[]", out)
    return out


def main():
    hoje = datetime.now(TZ).date()
    mes_ini = hoje.replace(day=1)
    chave = os.environ.get("SUPABASE_SERVICE_KEY", "").strip()
    with httpx.Client(timeout=120) as cli:
        H = cv._sb_headers(chave)
        l553 = {x["loja"]: x for x in cli.get(f"{cv.SUPABASE_URL}/rest/v1/varejo_lojas?select=loja,venda,dia&periodo=eq.mes&mes=eq.{mes_ini}", headers=H).json()}
        ate = max((date.fromisoformat(str(x["dia"])[:10]) for x in l553.values() if x.get("dia")), default=hoje - timedelta(days=1))
        atac = cli.get(f"{cv.SUPABASE_URL}/rest/v1/atacado_vendedores?select=nome,cod&periodo=eq.mes&mes=eq.{mes_ini}", headers=H).json()
        tok = ma.login(cli)

        # 1) Notas com a estrutura dos itens (1 loja, 1 dia)
        dia = ate
        for cod in ("5", "6"):
            try:
                l = ma._lista(ma._get(cli, tok, "/api/NotasFiscaisEmitidasPorEstruturaDeItens",
                                      {"codigoLoja": cod, "emissaoInicial": dia.isoformat(), "emissaoFinal": dia.isoformat(), "pagina": 1}))
                ks = set()
                for x in l[:50]:
                    ks |= chaves(x)
                print(f"\n🧩 NotasFiscaisEmitidasPorEstruturaDeItens (loja {cod}, {dia:%d/%m}): {len(l)} notas · campos:")
                print("   " + ", ".join(sorted(k for k in ks if "produto" in k.lower() or "famil" in k.lower() or "linha" in k.lower() or "grupo" in k.lower())))
                fam = {}
                for x in l:
                    for p in x.get("produtosDaNota") or []:
                        for k, v in p.items():
                            if re.search("famil|linha|grupo|estrut", k, re.I) and v:
                                fam.setdefault(k, {}).setdefault(str(v)[:40], 0)
                                fam[k][str(v)[:40]] += 1
                for k, vals in fam.items():
                    print(f"   🏷️ {k}: {dict(sorted(vals.items(), key=lambda y: -y[1])[:20])}")
                if l:
                    break
            except Exception as e:
                print(f"⚠️ PorEstrutura loja {cod}: {type(e).__name__} {str(e)[:100]}")

        # 2) Cadastro de itens (pneus de carro que a API mostra)
        cad = {}
        for p in range(1, 3000):
            l = ma._lista(ma._get(cli, tok, "/api/Itens", {"pagina": p, "somenteModificados": "false"}))
            antes = len(cad)
            for x in l:
                cad[str(x.get("codigoItem"))] = {"medida": x.get("medidaPneu"), "fam": x.get("codigoFamiliaDeItens")}
            if not l or len(cad) == antes:
                break
        print(f"\n📦 Cadastro de itens da API: {len(cad)} itens")

        t0, notas = time.monotonic(), []
        lojas = {str(c): LOJAS_VAREJO.get(str(c), f"loja {c}") for c in ma.lojas(cli, tok)}
        for cod, loja in lojas.items():
            for p in range(1, 400):
                l = ma._lista(ma._get(cli, tok, "/api/NotasFiscaisEmitidas",
                                      {"codigoLoja": cod, "emissaoInicial": mes_ini.isoformat(), "emissaoFinal": ate.isoformat(), "pagina": p}))
                for x in l:
                    nf = x.get("NF") or x
                    cm = nf.get("Comercial") or {}
                    notas.append({"loja": loja, "tipo": ma.tipo_nota(nf), "tp": cm.get("tipopreco"), "vend": cm.get("nomevendedor"),
                                  "idv": cm.get("idvendedor"), "valor": float(nf.get("valortotalnota") or 0),
                                  "itens": [(str(i.get("codigo")), str(i.get("descricao") or ""), str(i.get("codFabricacao") or ""),
                                             float(i.get("valortotalitem") or 0)) for i in (nf.get("Produtos") or [])]})
                if len(l) < ma.POR_PAGINA:
                    break
        print(f"⏱️ Notas do mês: {len(notas)} em {time.monotonic() - t0:.0f}s")
        estranhos = [(c, d, f, v) for n in notas if n["tp"] in VAREJO and n["tipo"] == "venda" for c, d, f, v in n["itens"] if ESTRANHO.search(d)]
        no_cad = sum(1 for c, *_ in estranhos if c in cad)
        com_med = sum(1 for c, *_ in estranhos if (cad.get(c) or {}).get("medida"))
        print(f"\n❓ Itens com nome estranho (tipo 1/11): {len(estranhos)} · no cadastro de pneus de carro: {no_cad} · com medida no cadastro: {com_med}")
        print(f"   exemplos de código de fabricação desses itens: {sorted({f for _, _, f, _ in estranhos if f})[:15]}")

        sinal = lambda n: 1 if n["tipo"] == "venda" else -1 if n["tipo"] == "devolucao" else 0
        def varejo(regra):
            s = {}
            for n in notas:
                if not sinal(n) or n["tp"] not in VAREJO:
                    continue
                v = n["valor"]
                tot = sum(x[3] for x in n["itens"]) or 1
                fora = sum(x[3] for x in n["itens"] if regra(*x))
                s[n["loja"]] = s.get(n["loja"], 0.0) + sinal(n) * v * (1 - fora / tot)
            return s
        r1 = varejo(lambda c, d, f, v: caminhao(d))
        r2 = varejo(lambda c, d, f, v: caminhao(d) or (ESTRANHO.search(d) and c not in cad))
        r3 = varejo(lambda c, d, f, v: caminhao(d) or (c not in cad and (caminhao(f) or ESTRANHO.search(d))))
        r4 = varejo(lambda c, d, f, v: caminhao(d) or caminhao(f) or ((cad.get(c) or {}).get("medida") and caminhao(str(cad[c]["medida"]))))
        print("\n⚖️ VAREJO × 553:  só caminhão  ·  + estranhos fora do cadastro  ·  + cód. fabricação  ·  + medida do cadastro")
        for loja in LOJAS_VAREJO.values():
            b = float((l553.get(loja) or {}).get("venda") or 0)
            print(f"   {loja:11} {pct(r1.get(loja, 0), b):>9} · {pct(r2.get(loja, 0), b):>9} · {pct(r3.get(loja, 0), b):>9} · {pct(r4.get(loja, 0), b):>9}")
        tv = sum(float(x.get("venda") or 0) for x in l553.values())
        print(f"   {'TOTAL':11} " + " · ".join(f"{pct(sum(r.get(l, 0) for l in LOJAS_VAREJO.values()), tv):>9}" for r in (r1, r2, r3, r4)))

        # 2b) ProdutosConsultaAvancada: devolve a família de itens que NÃO estão na lista "Itens Participantes" (R1210)?
        # Famílias do Varejo pelos códigos da R1210 (prints do TI): 29 PEÇAS FDL, 5 PEÇAS REPOSIÇÃO, 22 LUBRIFICANTES REPOSIÇÃO,
        # 23 MERCADORIAS FDL, 27 MERCADORIAS REPOSIÇÃO, 4 SERVIÇOS PRESTADOS, 30 PIRELLI, 32 IMPORTADOS CAR, 36 DUNLOP,
        # 33 MULTIMARCAS CAR, 34 PASSEIO BRIDGESTONE
        FAM_VAREJO = {"29", "5", "22", "23", "27", "4", "30", "32", "36", "33", "34"}
        fora_cad = {}
        for n in notas:
            if n["loja"] in ("JI-PARANA", "CACOAL", "ARIQUEMES") and n["tp"] in VAREJO and n["tipo"] == "venda":
                for c, d, f, v in n["itens"]:
                    if c not in cad:
                        fora_cad[c] = fora_cad.get(c, 0.0) + v
        cods = [c for c, _ in sorted(fora_cad.items(), key=lambda x: -x[1])[:40]]
        print(f"\n🔎 ProdutosConsultaAvancada · {len(fora_cad)} itens vendidos fora do cadastro da API (3 lojas); testando os 40 de mais peso:")
        fam_av, campos_av, erros_av = {}, set(), 0
        for c in cods:
            for params in ({"parametro.codigoLoja": 5, "parametro.descricaoItem": "", "parametro.codigoItem": c},
                           {"parametro.codigoLoja": 1, "parametro.descricaoItem": "%", "parametro.codigoItem": c}):
                try:
                    l = ma._lista(ma._get(cli, tok, "/api/ProdutosConsultaAvancada", params))
                except Exception as e:
                    erros_av += 1
                    if erros_av <= 2:
                        print(f"   ⚠️ {type(e).__name__} {str(e)[:120]}")
                    continue
                for x in l:
                    campos_av |= set(x)
                    if str(x.get("codigoItem")) == c:
                        fam_av[c] = str(x.get("codigoFamiliaItens"))
                if c in fam_av:
                    break
        print(f"   campos: {sorted(campos_av)[:40]}")
        print(f"   família achada para {len(fam_av)} de {len(cods)} · famílias: {dict(sorted({f: list(fam_av.values()).count(f) for f in set(fam_av.values())}.items()))}")
        if fam_av:
            peso = sum(fora_cad[c] for c in cods) or 1
            print(f"   desses 40, estão nas 11 famílias do Varejo: {sum(fora_cad[c] for c in cods if fam_av.get(c) in FAM_VAREJO) / peso * 100:.1f}% do peso")

        # 3) Atacado: código do vendedor API × 553
        from resultados_atacado import apelido
        api_cod = {}
        for n in notas:
            k = apelido(n.get("vend") or "")
            if k and n.get("idv") is not None:
                api_cod.setdefault(k, set()).add(str(n["idv"]))
        print("\n🔑 Atacado · código do vendedor (API × 553):")
        for x in atac:
            print(f"   {x['nome']:13} igual: {'sim' if str(x['cod']) in api_cod.get(x['nome'], set()) else 'NÃO'} "
                  f"(API tem {len(api_cod.get(x['nome'], set()))} código(s))")
    print("\n✅ Fim (nada foi gravado).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
