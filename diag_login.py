"""Diagnóstico (só leitura): por que o login da API do Movere responde 400. Mostra só a mensagem de erro (sem usuário nem senha)."""
import os, httpx, movere_api as ma
amb, usu, sen = (os.environ.get(k, "").strip() for k in ("MOVERE_API_AMBIENTE", "MOVERE_API_USUARIO", "MOVERE_API_SENHA"))
print("segredos:", "ambiente ok" if amb else "FALTA ambiente", "·", "usuário ok" if usu else "FALTA usuário", "·", "senha ok" if sen else "FALTA senha")
r = httpx.post(f"{ma.BASE}/api/LoginComAmbiente", json={"ambiente": amb, "usuario": usu, "senha": sen}, timeout=60)
t = r.text
for s in (amb, usu, sen):
    if s: t = t.replace(s, "***")
print("HTTP", r.status_code, "·", t[:400])
