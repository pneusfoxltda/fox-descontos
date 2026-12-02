"""Diagnóstico (só leitura, sem login): o que a Directcall publica sobre API e relatório de chamadas."""
import re, httpx
URLS = ["https://www.directcall.com.br", "https://directcall.com.br", "https://www.directcall.com.br/api",
        "https://www.directcall.com.br/desenvolvedores", "https://docs.directcallsoft.com", "https://api.directcallsoft.com",
        "https://api.directcall.com.br", "https://developers.directcall.com.br", "https://ajuda.directcall.com.br"]
links = set()
for u in URLS:
    try:
        r = httpx.get(u, timeout=25, follow_redirects=True, headers={"user-agent": "Mozilla/5.0"})
        t = re.sub(r"<script.*?</script>|<style.*?</style>", " ", r.text, flags=re.S)
        titulo = (re.search(r"<title>(.*?)</title>", r.text, re.S | re.I) or [None, ""])[1].strip()[:100]
        txt = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", t))
        print(f"\n== {u} → {r.status_code} {r.url} · {titulo}")
        for m in re.finditer(r"[^.]{0,120}(API|api|CDR|relat[óo]rio de chamadas|hist[óo]rico de chamadas|webhook|integra[çc][ãa]o)[^.]{0,120}", txt):
            print("   ·", m.group(0).strip()[:240])
            if len(links) > 60: break
        for h in re.findall(r'href="([^"]+)"', r.text):
            if re.search(r"api|dev|doc|integra|swagger|ajuda|help", h, re.I):
                links.add(h)
    except Exception as e:
        print(f"\n== {u} → falhou: {type(e).__name__}")
print("\nLINKS:", "\n".join(sorted(links))[:3000])
