/* Carga única das conversas antigas do Kommo → Supabase (Inteligência de mercado, seção 12) · TI Fox Pneus, 06/12/2026
   COMO USAR: abra o Kommo (foxpneusltda.kommo.com) logado no Chrome → F12 → aba Console → cole TODO este texto → Enter.
   (Ou peça ao Claude for Chrome para rodar este script na aba do Kommo.)
   Ele pede o segredo da função kommo-mensagens (o mesmo cadastrado no Supabase) e quantos cartões ler (vazio = todos desde 01/09/2026).
   Lê a conversa de cada cartão (o mesmo que aparece na tela do Kommo) e manda em lotes para a função, que guarda só o resumo
   (medidas, segmento, preço, datas, tipo de frase). Pode fechar e rodar de novo: continua de onde parou. Nada fica neste arquivo. */
(async () => {
  const FUNC = "https://dxwkiaxpygibzmwzvcuz.supabase.co/functions/v1/kommo-mensagens";
  const DESDE = Math.floor(new Date("2026-09-01T00:00:00-04:00").getTime() / 1000);
  const LOTE = 20, JUNTOS = 4, CHAVE_POS = "fox_mercado_pos";
  if (!/kommo\.com$/.test(location.hostname)) { alert("Abra o Kommo (foxpneusltda.kommo.com) e rode o script na aba dele."); return; }
  const segredo = prompt("Segredo da função kommo-mensagens (o mesmo cadastrado no Supabase):");
  if (!segredo) return;
  const limite = parseInt(prompt("Quantos cartões ler? (vazio = todos desde 01/09/2026; para testar, ponha 5)") || "0", 10) || 0;
  let pos = {pagina: 1, feitos: 0};
  try { pos = JSON.parse(localStorage.getItem(CHAVE_POS)) || pos; } catch (e) {}
  if (limite || (pos.feitos && !confirm(`Continuar de onde parou (página ${pos.pagina}, ${pos.feitos} cartões)? Cancelar = começar do zero.`))) pos = {pagina: 1, feitos: 0};

  // Painel de progresso no canto da tela
  const painel = document.createElement("div");
  painel.style.cssText = "position:fixed;right:16px;bottom:16px;z-index:999999;background:#111;color:#fff;font:13px sans-serif;padding:12px 14px;border-radius:10px;max-width:360px;box-shadow:0 4px 18px #0006";
  painel.innerHTML = '<b>🦊 Carga das conversas (Fox)</b><div id="fx-st" style="margin:6px 0">Começando…</div><button id="fx-parar">Parar</button>';
  document.body.appendChild(painel);
  let parar = false;
  painel.querySelector("#fx-parar").onclick = () => { parar = true; };
  const st = t => { painel.querySelector("#fx-st").textContent = t; };
  const dorme = ms => new Promise(r => setTimeout(r, ms));
  const tsDe = it => {
    for (const v of [it.created_at, it.date_create, it.timestamp, it.date, it.data && it.data.created_at, it.data && it.data.message && it.data.message.created_at]) {
      if (typeof v === "number" && v > 1e9) return v > 1e12 ? Math.floor(v / 1000) : v;
      if (typeof v === "string" && /^\d{10,13}$/.test(v)) return +v > 1e12 ? Math.floor(+v / 1000) : +v;
      if (typeof v === "string" && !isNaN(Date.parse(v))) return Math.floor(Date.parse(v) / 1000);
    }
    return 0;
  };
  async function pegar(url, tent = 4) {
    for (let t = 0; t < tent; t++) {
      try {
        const r = await fetch(url, {credentials: "include", headers: {"X-Requested-With": "XMLHttpRequest", Accept: "application/json"}});
        if (r.status === 204) return null;
        if (r.ok) return await r.json();
        if (r.status === 401 || r.status === 403) throw new Error("sem acesso (" + r.status + "): entre no Kommo de novo");
      } catch (e) { if (String(e).includes("sem acesso")) throw e; }
      await dorme(1500 * (t + 1));
    }
    return null;
  }
  async function conversa(id) {
    const j = await pegar(`/ajax/v3/leads/${id}/events_timeline?limit=41`);
    const itens = (j && ((j._embedded && (j._embedded.items || j._embedded.events)) || j.items || j.data)) || [];
    return itens.filter(it => (it.type === 89 || it.type === 90 || it.type === "89" || it.type === "90") && it.data && it.data.message && it.data.message.text)
      .map(it => ({cliente: +it.type === 89, em: tsDe(it), texto: String(it.data.message.text).slice(0, 4000)}));
  }
  async function enviar(leads) {
    for (let t = 0; t < 4; t++) {
      try {
        const r = await fetch(FUNC + "?k=" + encodeURIComponent(segredo), {method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify({leads})});
        if (r.status === 403) throw new Error("segredo errado (403)");
        if (r.ok) return (await r.json()).cartoes || 0;
      } catch (e) { if (String(e).includes("segredo")) throw e; }
      await dorme(2000 * (t + 1));
    }
    throw new Error("a função kommo-mensagens não respondeu");
  }

  let comMsg = 0, semTempo = 0, erros = 0, enviados = 0;
  try {
    while (!parar) {
      const j = await pegar(`/api/v4/leads?filter[created_at][from]=${DESDE}&limit=250&page=${pos.pagina}&order[id]=asc`);
      const ids = ((j && j._embedded && j._embedded.leads) || []).map(l => l.id);
      if (!ids.length) break;
      for (let i = 0; i < ids.length && !parar; i += LOTE) {
        const parte = ids.slice(i, i + LOTE);
        const lote = [];
        for (let a = 0; a < parte.length; a += JUNTOS) {
          const res = await Promise.all(parte.slice(a, a + JUNTOS).map(id => conversa(id).then(msgs => ({lead_id: id, msgs})).catch(e => { if (String(e).includes("sem acesso")) throw e; erros++; return null; })));
          for (const r of res) if (r && r.msgs.length) { lote.push(r); comMsg++; semTempo += r.msgs.filter(m => !m.em).length ? 1 : 0; }
        }
        if (lote.length) enviados += await enviar(lote);
        pos.feitos += parte.length;
        st(`Página ${pos.pagina} · ${pos.feitos} cartões lidos · ${comMsg} com conversa · ${enviados} gravados${erros ? " · " + erros + " com erro" : ""}${semTempo ? " · " + semTempo + " sem hora" : ""}`);
        if (limite && pos.feitos >= limite) { parar = true; break; }
      }
      if (!limite) { pos.pagina++; localStorage.setItem(CHAVE_POS, JSON.stringify(pos)); }
    }
    st((limite ? "Teste pronto: " : parar ? "Parado: " : "✅ Terminou: ") + `${pos.feitos} cartões lidos · ${comMsg} com conversa · ${enviados} gravados` +
       (erros ? ` · ${erros} com erro` : "") + (semTempo ? ` · ⚠️ ${semTempo} sem hora (avise o TI)` : ""));
    if (!parar && !limite) localStorage.removeItem(CHAVE_POS);
  } catch (e) {
    localStorage.setItem(CHAVE_POS, JSON.stringify(pos));
    st("❌ " + e.message + ` (parou na página ${pos.pagina}; rode de novo para continuar)`);
  }
})();
