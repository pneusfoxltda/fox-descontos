import sys, httpx, urllib.parse as up
import os; sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import funil_televendas as ft
ft.time.sleep = lambda s: None
LIN = [{"id": i} for i in range(1, 2501)]
falhou = {"n": 0}
def h(req):
    q = dict(up.parse_qsl(req.url.query.decode()))
    if "funil_estado" in req.url.path:
        return httpx.Response(200, json=[{"chave": "a", "valor": "1"}])
    if q.get("id") == "gt.1000" and falhou["n"] < 2:
        falhou["n"] += 1; return httpx.Response(500, json={})
    ult = int(q["id"][3:]) if "id" in q else 0
    return httpx.Response(200, json=[x for x in LIN if x["id"] > ult][: int(q["limit"])])
cli = httpx.Client(transport=httpx.MockTransport(h))
out = ft.sb_todas(cli, "k", "funil_leads")
assert [x["id"] for x in out] == list(range(1, 2501)), len(out)
assert falhou["n"] == 2
assert ft.ler_estado(cli, "k") == {"a": "1"}
def h2(req): return httpx.Response(500, json={})
try:
    ft.sb_todas(httpx.Client(transport=httpx.MockTransport(h2)), "k", "funil_leads"); assert False
except RuntimeError as e: print("erro esperado:", e)
print("ok: 2500 linhas, 2 erros 500 superados")
