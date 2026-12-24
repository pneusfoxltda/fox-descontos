"""Diagnóstico (só leitura): o que a API /api/Clientes devolve para um cliente cujo Vendedor 1 mudou no Movere.
Só códigos (cliente, vendedor) e nomes de campos: nada de nome, telefone ou endereço (o registro do GitHub é público)."""
import os, time
import httpx
import movere_api as ma
from carteira_truck import Supa

ALVO = int(os.environ.get("ALVO_CLI", "184768"))

def main():
    chave = os.environ["SUPABASE_SERVICE_KEY"].strip()
    with httpx.Client(timeout=180) as cli:
        sb = Supa(cli, chave, True)
        r = sb.get("carteira_truck", f"select=cod_cliente,vendedor_cod,na_carteira,atualizado_em&cod_cliente=eq.{ALVO}")
        print("BANCO:", r)
        est = sb.get("carteira_truck_estado", "select=chave,valor&chave=eq.varredura")
        print("VARREDURA:", est)
        tok = ma.login(cli)
        # 1) filtros diretos pelo código
        for params in ({"codigoCliente": ALVO}, {"codigo": ALVO}, {"idCliente": ALVO}, {"cliente": ALVO}):
            try:
                l = ma._lista(ma._get(cli, tok, "/api/Clientes", {**params, "pagina": 1, "somenteModificados": "false"}))
                achou = [c for c in l if str(c.get("codigoCliente")) == str(ALVO)]
                print(f"FILTRO {list(params)[0]}: {len(l)} registros na página · alvo: {[(c.get('codigoCliente'), c.get('vendedorResponsavel')) for c in achou]}")
            except Exception as e:
                print(f"FILTRO {list(params)[0]}: erro {type(e).__name__}")
        for rota in (f"/api/Clientes/{ALVO}",):
            try:
                x = ma._get(cli, tok, rota, {})
                xs = x if isinstance(x, list) else [x]
                print(f"ROTA {rota}:", [(c.get("codigoCliente"), c.get("vendedorResponsavel")) for c in xs if isinstance(c, dict)][:3])
            except Exception as e:
                print(f"ROTA {rota}: erro {type(e).__name__}")
        # 2) só os modificados
        t0, tot, achou, pags = time.time(), 0, [], 0
        for p in range(1, 400):
            try:
                l = ma._lista(ma._get(cli, tok, "/api/Clientes", {"pagina": p, "somenteModificados": "true"}))
            except Exception as e:
                print(f"MODIFICADOS: erro na página {p}: {type(e).__name__}"); break
            if not l:
                break
            pags += 1; tot += len(l)
            achou += [(p, c.get("codigoCliente"), c.get("vendedorResponsavel")) for c in l if str(c.get("codigoCliente")) == str(ALVO)]
            if p == 1:
                print("CAMPOS de um cliente:", sorted(l[0].keys()))
            if time.time() - t0 > 300:
                print("MODIFICADOS: parei por tempo"); break
        print(f"MODIFICADOS: {pags} páginas · {tot} clientes · alvo: {achou} · {time.time() - t0:.0f}s")
        # 3) lista completa: acha a página do alvo (10 ao mesmo tempo, até 25 min)
        from concurrent.futures import ThreadPoolExecutor
        t0, p, tot, achou, fim = time.time(), 1, 0, [], False
        with ThreadPoolExecutor(10) as ex:
            while time.time() - t0 < 1380 and not fim:
                ps = list(range(p, p + 10))
                lotes = list(ex.map(lambda q: ma._lista(ma._get(cli, tok, "/api/Clientes", {"pagina": q, "somenteModificados": "false"})), ps))
                for q, l in zip(ps, lotes):
                    tot += len(l)
                    achou += [(q, c.get("codigoCliente"), c.get("vendedorResponsavel")) for c in l if str(c.get("codigoCliente")) == str(ALVO)]
                    if not l:
                        fim = True
                p += 10
        print(f"COMPLETA: até a página {p - 1} · {tot} clientes · fim={fim} · alvo: {achou} · {time.time() - t0:.0f}s")

if __name__ == "__main__":
    main()
