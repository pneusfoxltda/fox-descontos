"""SÓ LEITURA: leitura antiga × nova das medidas em conversas reais. Mostra só contagens, medidas e o FORMATO (número = 9, letra = a)."""
import os, re, time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import mercado_conversas as mc
ch = mc.Chats(os.environ["KOMMO_TOKEN_CHATS"]); ch.INTERVALO = 0.3
t0 = time.time()
talks = ch.conversas(int(time.time()) - 86400)[:450]
with ThreadPoolExecutor(4) as ex:
    conv = list(ex.map(lambda t: ch.mensagens(t[0]), talks))
def antiga(t):
    t = mc.RX_EX.sub(" ", t); out = set()
    for rx in mc.RX_MED:
        for m in rx.finditer(t):
            if 135 <= int(m[1]) <= 335 and 25 <= int(m[2]) <= 85 and 12 <= float(m[3].replace(",", ".")) <= 24:
                out.add(f"{int(m[1])}/{int(m[2])}R{m[3].replace(',', '.')}")
    return out
meds, form, ganhou, msgs, com_ia, bate = Counter(), Counter(), 0, 0, 0, 0
for ms in conv:
    cli = [m["texto"] for m in ms if m["cliente"]]; msgs += len(cli)
    velha = set().union(*[antiga(t) for t in cli] or [set()]) | set(mc.medidas_em_partes(ms))
    novas = {}
    for t in cli:
        for v in mc.medidas(t):
            if v not in velha: novas.setdefault(v, t)
    if novas and not velha: ganhou += 1
    ia = {x.split("|")[0] for x in mc.agregar(1, ms)["medidas_ia"]}
    for v, t in novas.items():
        meds[v] += 1
        if ia: com_ia += 1; bate += v in ia
        for rx in [mc.RX_SOLTA, mc.RX_SOLTA_R, mc.RX_POL] + mc.RX_POL_CLI:
            m = rx.search(mc.RX_EX.sub(" ", t))
            if m:
                p = t[max(0, m.start() - 8):m.end() + 8]
                form[re.sub(r"[^\W\d_]", "a", re.sub(r"\d", "9", p)).replace("\n", "⏎")] += 1; break
print(f"RESULTADO {len(conv)} conversas · {msgs} mensagens de clientes · medidas novas {sum(meds.values())} · conversas que não tinham medida e agora têm {ganhou}")
print(f"  a IA também mandou preço em {com_ia} dessas medidas e a medida é igual em {bate}")
print("  medidas:", meds.most_common(40))
for f, n in form.most_common(60): print(f"   {n} × {f!r}")
print(f"FIM {time.time() - t0:.0f}s")
