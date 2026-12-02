"""Testes do ligacoes_voip.py (sem rede): python tests/test_ligacoes_voip.py"""
import os, sys
from datetime import date
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import ligacoes_voip as lv

T = lambda n: {"name": n}
def c(src, disp, h, tr="6932173040_MATRIZ"):
    return {"source": src, "disposition": disp, "callDate": f"2026-12-01T{h}:00.000Z", "cdrTrunk": T(tr)}

assert lv.loja_do_tronco("6932173030_CENTRO_AUTO_PVH") == "C.AUTO PVH"
assert lv.loja_do_tronco("6933214155_CENTRO_AUTO_VLH") == "C.AUTO VLH"
assert lv.loja_do_tronco("6934222711_JIPARANA") == "JI-PARANA"
assert lv.loja_do_tronco("6932178800_RECAPAGEM_PVH") is None
assert lv.loja_do_tronco("1031_RECAPAGEM_VLH") is None
assert lv.telefone("006931971995") == "6931971995"
assert lv.telefone("+55 69 99963-6519") == "69999636519"

lig = [c("006931971995", "NO ANSWER", "08:15"),                  # entra
       c("69999636519", "IVR", "07:39", "6934412384_CACOAL"),      # URA entra
       c("69911112222", "NO ANSWER", "09:00"), c("69911112222", "ANSWERED", "09:10"),   # atendida depois: fora
       c("69933334444", "NO ANSWER", "10:00"), c("69933334444", "NO ANSWER", "11:30"),  # 2x: entra 1, hora 11:30
       c("69955556666", "NO ANSWER", "10:00", "6932178800_RECAPAGEM_PVH"),            # recapagem: fora
       c("69977778888", "NO ANSWER", "10:00"),                     # já na lista: fora
       c("", "NO ANSWER", "10:00"),                                # sem número: fora
       c("69900001111", "ANSWERED", "12:00")]                      # só atendida
novos, mot, atend = lv.escolher(lig, date(2026, 12, 1), {"77778888"})
por = {n["tel_chave"]: n for n in novos}
assert set(por) == {"31971995", "99636519", "33334444"}, por.keys()
assert por["99636519"]["ligacao_tipo"] == "ura" and por["99636519"]["loja"] == "CACOAL" and por["99636519"]["ligacao_hora"] == "07:39"
assert por["33334444"]["ligacao_hora"] == "11:30" and por["33334444"]["cotacao"] == "LIG-20261201-33334444"
assert por["31971995"]["cliente"] == "Cliente" and por["31971995"]["origem"] == "ligacao"
assert mot["atendida depois"] == 1 and mot["já na lista"] == 1
assert atend == {"11112222", "00001111"}
os.environ.pop("DIAS", None)
assert lv.dias_da_rodada(date(2026, 12, 2)) == [date(2026, 12, 1), date(2026, 12, 2)]
assert lv.dias_da_rodada(date(2026, 12, 9)) == [date(2026, 12, 7), date(2026, 12, 8), date(2026, 12, 9)]
print("✅ test_ligacoes_voip: tudo certo")
