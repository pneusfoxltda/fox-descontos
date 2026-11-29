"""
diag_api_varejo4.py · Parte 4: Varejo pela API SEM os pneus de caminhão (pela medida no nome do produto) e a diferença da Rafaela.
=================================================================================================================================
Só LÊ. Registro PÚBLICO: diferenças em %, contagens e DESCRIÇÕES DE PRODUTOS (catálogo, não é dado de cliente). Nada de valor,
cliente ou telefone.
"""
import os, re, time
from datetime import date, datetime, timedelta, timezone

import httpx

import movere_api as ma
import conferir_vendas_movere as cv
from varejo_filtros import LOJAS_VAREJO

TZ = timezone(timedelta(hours=-4))
VAREJO = {1, 11}
RUINS = {"JI-PARANA", "CACOAL", "ARIQUEMES", "XAPURI"}
# Pneu/câmara/protetor de CAMINHÃO, ônibus, agrícola e OTR pela medida (a 553 tira essas famílias do Varejo)
CAMINHAO = [
    re.compile(r"\b\d{3}/\d{2}\s*Z?R?\s*(17[.,]5|19[.,]5|22[.,]5|24[.,]5)\b", re.I),     # 295/80R22.5, 215/75R17.5
    re.compile(r"\b(17[.,]5|19[.,]5|22[.,]5|24[.,]5)\b"),                                  # aro de caminhão em qualquer lugar
    re.compile(r"\b(\d{3,4}|1[0-4][.,]00)\s*[-R/ ]\s*(20|22|24)\b", re.I),                # 1000R20, 900-20, 11.00R22, 1100-22
    re.compile(r"\b\d{1,2}[.,]\d{1,2}\s*-\s*(24|26|28|30|32|34|36|38|42)\b"),              # agrícola 18.4-34, 12.4-24
    re.compile(r"\b(TRUCK|CAMINH|AGRICOLA|AGRO\b|TRATOR|OTR|BORRACHAO|PROMETEON)", re.I),
]
CARRO = re.compile(r"\b(LT)?\d{3}/\d{2}\s*Z?R\s*\d{2}\b|\b\d{2}X\d{1,2}[.,]\d{2}\s*R\s*\d{2}\b", re.I)


def caminhao(desc: str) -> bool:
    d = str(desc or "")
    return any(r.search(d) for r in CAMINHAO)


def pct(a, b):
    if not b:
        return "sem 553" if a else "0 e 0"
    return f"{(a - b) / abs(b) * 100:+.2f}%"


def main():
    hoje = datetime.now(TZ).date()
    mes_ini = hoje.replace(day=1)
    chave = os.environ.get("SUPABASE_SERVICE_KEY", "").strip()
    with httpx.Client(timeout=120) as cli:
        H = cv._sb_headers(chave)
        l553 = {x["loja"]: x for x in cli.get(f"{cv.SUPABASE_URL}/rest/v1/varejo_lojas?select=loja,venda,dia&periodo=eq.mes&mes=eq.{mes_ini}", headers=H).json()}
        ate = max((date.fromisoformat(str(x["dia"])[:10]) for x in l553.values() if x.get("dia")), default=hoje - timedelta(days=1))
        a553 = {x["nome"]: float(x["venda"] or 0) for x in
                cli.get(f"{cv.SUPABASE_URL}/rest/v1/atacado_vendedores?select=nome,venda&periodo=eq.mes&mes=eq.{mes_ini}", headers=H).json()}
        print(f"📸 553 no banco: mês até {ate:%d/%m}")
        tok = ma.login(cli)
        t0, notas = time.monotonic(), []
        lojas = {str(c): LOJAS_VAREJO.get(str(c), f"loja {c}") for c in ma.lojas(cli, tok)}
        for cod, loja in lojas.items():
            for p in range(1, 400):
                l = ma._lista(ma._get(cli, tok, "/api/NotasFiscaisEmitidas",
                                      {"codigoLoja": cod, "emissaoInicial": mes_ini.isoformat(), "emissaoFinal": ate.isoformat(), "pagina": p}))
                for x in l:
                    nf = x.get("NF") or x
                    cm = nf.get("Comercial") or {}
                    itens = [(str(i.get("descricao") or ""), float(i.get("valortotalitem") or 0)) for i in (nf.get("Produtos") or [])]
                    notas.append({"loja": loja, "tipo": ma.tipo_nota(nf), "tp": cm.get("tipopreco"), "vend": cm.get("nomevendedor"),
                                  "valor": float(nf.get("valortotalnota") or 0), "itens": itens, "dia": ma._dia(nf.get("dtaemissao")),
                                  "frete": float((nf.get("Frete") or {}).get("valorfrete") or 0) if isinstance(nf.get("Frete"), dict) else 0.0})
                if len(l) < ma.POR_PAGINA:
                    break
        print(f"⏱️ Notas do mês (01 a {ate:%d/%m}): {len(notas)} em {time.monotonic() - t0:.0f}s")
        sinal = lambda n: 1 if n["tipo"] == "venda" else -1 if n["tipo"] == "devolucao" else 0

        # VAREJO: tipo 1/11 menos os itens de caminhão (a nota inteira, proporcional aos itens: frete e desconto acompanham)
        def varejo(sem_caminhao=True):
            s = {}
            for n in notas:
                if not sinal(n) or n["tp"] not in VAREJO:
                    continue
                v = n["valor"]
                if sem_caminhao and n["itens"]:
                    tot = sum(val for _, val in n["itens"]) or 1
                    cam = sum(val for d, val in n["itens"] if caminhao(d))
                    v = v * (1 - cam / tot)
                s[n["loja"]] = s.get(n["loja"], 0.0) + sinal(n) * v
            return s
        a, b = varejo(False), varejo(True)
        print("\n⚖️ VAREJO × 553 (diferença):   tipo 1/11   ·   tipo 1/11 SEM pneu de caminhão")
        for loja in LOJAS_VAREJO.values():
            v = float((l553.get(loja) or {}).get("venda") or 0)
            print(f"   {loja:11} {pct(a.get(loja, 0), v):>9}   ·   {pct(b.get(loja, 0), v):>9}")
        tv = sum(float(x.get("venda") or 0) for x in l553.values())
        print(f"   {'TOTAL':11} {pct(sum(a.get(l, 0) for l in LOJAS_VAREJO.values()), tv):>9}   ·   {pct(sum(b.get(l, 0) for l in LOJAS_VAREJO.values()), tv):>9}")

        # O que ainda sobra nas 4 lojas que não batiam: produtos (descrição) de tipo 1/11 que não são pneu de carro nem de caminhão,
        # ordenados pela participação no total da loja (só %, sem valor)
        for loja in sorted(RUINS):
            tot, por = 0.0, {}
            for n in notas:
                if n["loja"] != loja or n["tp"] not in VAREJO or n["tipo"] != "venda":
                    continue
                for d, val in n["itens"]:
                    tot += val
                    if caminhao(d):
                        k = "🚚 " + re.sub(r"\s+", " ", d)[:60]
                    else:
                        continue
                    por[k] = por.get(k, 0.0) + val
            cam = sum(por.values())
            print(f"\n🚚 {loja}: itens de caminhão = {cam / tot * 100 if tot else 0:.1f}% das vendas tipo 1/11 · os 12 maiores:")
            for k, val in sorted(por.items(), key=lambda x: -x[1])[:12]:
                print(f"   {val / tot * 100:5.1f}%  {k}")
        # Itens grandes que NÃO bateram em nenhuma regra (para ajustar): descrições com mais peso nas 4 lojas
        resto = {}
        for n in notas:
            if n["loja"] in RUINS and n["tp"] in VAREJO and n["tipo"] == "venda":
                for d, val in n["itens"]:
                    if not caminhao(d) and not CARRO.search(d):
                        k = re.sub(r"\s+", " ", d)[:60]
                        resto[k] = resto.get(k, 0.0) + val
        tot4 = sum(val for n in notas if n["loja"] in RUINS and n["tp"] in VAREJO and n["tipo"] == "venda" for _, val in n["itens"]) or 1
        print(f"\n❓ Nas 4 lojas, itens que não são pneu de carro nem de caminhão (os 25 de mais peso, % do total):")
        for k, val in sorted(resto.items(), key=lambda x: -x[1])[:25]:
            print(f"   {val / tot4 * 100:5.2f}%  {k}")

        # RAFAELA: de onde vem a diferença
        from resultados_atacado import apelido
        rn = [n for n in notas if apelido(n.get("vend") or "") == "RAFAELA" and n["tp"] == 4]
        v553 = a553.get("RAFAELA", 0)
        vend = sum(n["valor"] for n in rn if n["tipo"] == "venda")
        dev = sum(n["valor"] for n in rn if n["tipo"] == "devolucao")
        outras = sum(n["valor"] for n in rn if n["tipo"] == "outra")
        print(f"\n🔍 RAFAELA (tipo 4): {len(rn)} notas · vendas {sum(1 for n in rn if n['tipo'] == 'venda')} · devoluções "
              f"{sum(1 for n in rn if n['tipo'] == 'devolucao')} · outras {sum(1 for n in rn if n['tipo'] == 'outra')}")
        print(f"   venda − devolução × 553: {pct(vend - dev, v553)} · só vendas × 553: {pct(vend, v553)} · "
              f"devoluções = {dev / v553 * 100 if v553 else 0:.1f}% da 553 · outras = {outras / v553 * 100 if v553 else 0:.1f}%")
        por_loja = {}
        for n in rn:
            por_loja[n["loja"]] = por_loja.get(n["loja"], 0) + 1
        print(f"   notas por loja: {por_loja}")
        cam_r = sum(val for n in rn if n["tipo"] == "venda" for d, val in n["itens"] if caminhao(d))
        print(f"   itens de caminhão nas vendas dela: {cam_r / vend * 100 if vend else 0:.1f}% · "
              f"frete nas notas: {sum(n['frete'] for n in rn) / v553 * 100 if v553 else 0:.1f}% da 553")
        maiores = sorted((n for n in rn if n["tipo"] == "venda"), key=lambda n: -n["valor"])[:5]
        print(f"   as 5 maiores notas = {sum(n['valor'] for n in maiores) / v553 * 100 if v553 else 0:.1f}% da 553 "
              f"(dias: {', '.join(n['dia'].strftime('%d/%m') for n in maiores if n['dia'])})")
    print("\n✅ Fim (nada foi gravado).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
