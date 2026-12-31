/* rede-imagem.js · 📤 Imagem "Faturamento dia Rede Fox" para enviar aos vendedores (TI, 31/12/2026)
   Botão ao lado do − na visão do dia do Resultado Geral Rede Fox Pneus. Desenha num canvas (980 px, exportado em 2x) com os
   MESMOS números da tabela do dia (resultados.html manda por RedeImagem.abrir). Nada sai do computador: a pessoa copia ou baixa.
   Cores do modelo (só na imagem): fundo #121214 · linha #222226 · vermelho #E2141E · verde #16AA46 · amarelo #FAC828. */
(function () {
  const L = 980, COR = {fundo: "#121214", linha: "#222226", num: "#3A3A40", trilho: "#3A3A40", vm: "#E2141E", vd: "#16AA46", am: "#FAC828", br: "#FFFFFF", div: "#3F3F46"};
  const r2 = v => "R$ " + Number(v || 0).toLocaleString("pt-BR", {minimumFractionDigits: 2, maximumFractionDigits: 2});
  const r0 = v => "R$ " + Math.round(Number(v || 0)).toLocaleString("pt-BR");
  const pct = p => Math.ceil(p - 1e-9);   // para cima, igual à tabela
  const corPct = p => pct(p) >= 100 ? COR.vd : pct(p) >= 50 ? COR.am : COR.vm;
  let D = null, meta = 0, tela = null;

  // Ordem: meta do mês batida (na ordem do ranking) → % do dia, do maior para o menor → sem meta
  const tipo = x => !x.objetivo ? 2 : x.meta > 0 ? 1 : 0;
  const ordenar = ls => ls.map((x, i) => ({...x, i})).sort((a, b) => tipo(a) - tipo(b) || (tipo(a) === 1 ? b.venda / b.meta - a.venda / a.meta : 0) || a.i - b.i);

  const fontes = () => {
    if (!fontes.p) fontes.p = Promise.all([["normal", "/vendor/poppins-latin-700-normal.woff2"], ["italic", "/vendor/poppins-latin-700-italic.woff2"]]
      .map(([style, u]) => new FontFace("PoppinsFox", `url(${u})`, {weight: "700", style}).load().then(f => document.fonts.add(f)))).catch(() => {});
    return fontes.p;
  };
  const logo = () => logo.p || (logo.p = new Promise(ok => { const i = new Image(); i.onload = () => ok(i); i.onerror = () => ok(null); i.src = "/logo-fox.png"; }));

  async function desenhar() {
    await fontes(); const img = await logo();
    const ls = ordenar(D.lojas), Y0 = 118, PASSO = 58, H = Y0 + ls.length * PASSO + 212, c = document.createElement("canvas");
    c.width = L * 2; c.height = H * 2;
    const g = c.getContext("2d"); g.scale(2, 2); g.textBaseline = "middle";
    const cx = (x, y, w, h, r, cor) => { g.fillStyle = cor; g.beginPath(); g.roundRect(x, y, w, h, r); g.fill(); };
    const tx = (t, x, y, tam, cor, al = "left", it = false, max) => {
      const f = n => { g.font = `${it ? "italic " : ""}700 ${n}px PoppinsFox, Arial, sans-serif`; };
      f(tam); while (max && tam > 8 && g.measureText(t).width > max) f(--tam);
      g.fillStyle = cor; g.textAlign = al; g.fillText(t, x, y + tam * .06);
    };
    g.fillStyle = COR.fundo; g.fillRect(0, 0, L, H);
    // cabeçalho
    if (img) g.drawImage(img, 28, 10, 58, 58);
    tx(D.periodo ? "FATURAMENTO PERÍODO REDE FOX" : "FATURAMENTO DIA REDE FOX", 106, 40, 27, COR.br, "left", true);
    g.font = "italic 700 15px PoppinsFox, Arial, sans-serif"; const ws = g.measureText(D.selo).width + 26;
    cx(L - 24 - ws, 24, ws, 31, 6, COR.vm); tx(D.selo, L - 24 - ws / 2, 40, 15, COR.br, "center", true);
    // títulos das colunas
    const X = {num: 24, loja: 80, bar: 298, barW: 112, venda: 544, meta: 676, falta: 808, p: 890}, d = D.periodo ? "PERÍODO" : "DIA";
    tx("LOJA", X.loja, 98, 14, COR.br); tx("VENDA DO " + d, X.venda, 98, 14, COR.br, "right", false, 124); tx("META DO " + d, X.meta, 98, 14, COR.br, "right", false, 116);
    tx("FALTA P/ META", X.falta, 98, 14, COR.br, "right"); tx("%", X.p, 89, 13, COR.br, "center"); tx("ATINGIDO", X.p, 103, 10, COR.br, "center");
    // lojas
    ls.forEach((x, i) => {
      const y = Y0 + i * PASSO, m = y + 26, t = tipo(x), p = t === 1 ? x.venda / x.meta * 100 : null;
      cx(24, y, L - 48, 52, 7, COR.linha);
      g.fillStyle = COR.num; g.beginPath(); g.roundRect(24, y, 42, 52, [7, 0, 0, 7]); g.fill();
      tx(String(i + 1), 45, m, 19, COR.br, "center", true);
      tx(x.loja, X.loja, m, 16, COR.br, "left", false, 205);
      cx(X.bar, m - 6, X.barW, 12, 6, COR.trilho);
      const f = t === 0 ? 1 : t === 1 ? Math.max(0, Math.min(1, p / 100)) : 0;
      if (f > 0) cx(X.bar, m - 6, Math.max(12, X.barW * f), 12, 6, t === 0 || pct(p) >= 100 ? COR.vd : COR.vm);
      tx(r2(x.venda), X.venda, m, 15.5, COR.br, "right");
      g.fillStyle = COR.div; g.fillRect(556, y + 9, 1, 34);
      if (t !== 1) return tx(t === 0 ? (D.diaUtil ? "META DO MÊS BATIDA" : "NÃO É DIA ÚTIL") : "SEM META", 752, m, 14.5, t === 0 && D.diaUtil ? COR.vd : "#A1A1AA", "center");
      g.fillRect(688, y + 9, 1, 34); g.fillRect(824, y + 9, 1, 34);
      tx(r0(x.meta), X.meta, m, 15.5, COR.am, "right");
      const falta = x.meta - x.venda; tx(falta > 0 ? r0(falta) : "+" + r0(-falta), X.falta, m, 15.5, falta > 0 ? COR.br : COR.vd, "right");
      const cp = corPct(p); cx(X.p - 40, m - 15, 80, 30, 15, cp); tx(pct(p) + "%", X.p, m, 14.5, cp === COR.am ? "#121214" : COR.br, "center");
    });
    // quadros venda × meta
    let y = Y0 + ls.length * PASSO + 16; const meio = (L - 48 - 14) / 2, venda = ls.reduce((s, x) => s + x.venda, 0);
    g.strokeStyle = COR.br; g.lineWidth = 2; g.beginPath(); g.roundRect(25, y + 1, meio - 2, 62, 9); g.stroke();
    tx("VENDA DO " + d, 24 + meio / 2, y + 19, 14, "#D4D4D8", "center", true); tx(r2(venda), 24 + meio / 2, y + 43, 25, COR.br, "center", true);
    cx(38 + meio, y, meio, 64, 9, COR.vm);
    tx("META DO " + d, 38 + meio * 1.5, y + 19, 14, "#FFE4E6", "center", true); tx(meta > 0 ? r2(meta) : "SEM META", 38 + meio * 1.5, y + 43, 25, COR.br, "center", true);
    // barra com o pneu
    y += 78; const p = meta > 0 ? venda / meta * 100 : 0, W = L - 48, xp = 24 + Math.max(22, Math.min(W - 118, W * Math.min(1, Math.max(0, p / 100))));
    cx(24, y, W, 36, 18, COR.trilho); cx(24, y, xp - 24 + 6, 36, 18, meta > 0 && pct(p) >= 100 ? COR.vd : COR.vm);
    const roda = (r, cor) => { g.fillStyle = cor; g.beginPath(); g.arc(xp, y + 18, r, 0, 7); g.fill(); };
    roda(23, "#0A0A0B"); g.strokeStyle = "#0A0A0B"; g.lineWidth = 5;
    for (let a = 0; a < 18; a++) { const k = a * Math.PI / 9; g.beginPath(); g.moveTo(xp + Math.cos(k) * 21, y + 18 + Math.sin(k) * 21); g.lineTo(xp + Math.cos(k) * 25, y + 18 + Math.sin(k) * 25); g.stroke(); }
    roda(14, "#D4D4D8"); roda(11.5, "#52525B"); g.strokeStyle = "#E4E4E7"; g.lineWidth = 3;
    for (let a = 0; a < 5; a++) { const k = a * Math.PI * .4 - Math.PI / 2; g.beginPath(); g.moveTo(xp, y + 18); g.lineTo(xp + Math.cos(k) * 12, y + 18 + Math.sin(k) * 12); g.stroke(); }
    roda(4.5, COR.vm);
    if (meta > 0) tx(pct(p) + "%", xp + 33, y + 18, 18, COR.br, "left", true);
    for (let a = 0; a < 5; a++) for (let b = 0; b < 3; b++) { g.fillStyle = (a + b) % 2 ? "#121214" : COR.br; g.fillRect(L - 60 + a * 4.6, y + 11 + b * 4.6, 4.6, 4.6); }
    // faixa final
    y += 50; const bat = meta > 0 && venda >= meta; g.fillStyle = bat ? COR.vd : COR.vm;
    g.beginPath(); g.moveTo(36, y); g.lineTo(L - 24, y); g.lineTo(L - 36, y + 46); g.lineTo(24, y + 46); g.closePath(); g.fill();
    tx(!(meta > 0) ? "BORA VENDER!" : bat ? (venda - meta >= .005 ? `META BATIDA! ${r2(venda - meta)} ACIMA!` : "META BATIDA!") : `FALTAM ${r2(meta - venda)} PARA A META!`, L / 2, y + 23, 23, COR.br, "center", true);
    return c;
  }

  const CSS = `#ri{position:fixed;inset:0;z-index:90;background:rgba(0,0,0,.72);overflow:auto;padding:18px}
  #ri .cx{max-width:760px;margin:0 auto;background:var(--fx-s1,#1A1A1A);color:var(--fx-tx,#fff);border:1px solid var(--fx-bd,#3A3A3A);border-radius:14px;padding:16px}
  #ri h3{font-size:16px;margin:0 0 10px}#ri img{width:100%;display:block;border-radius:8px}
  #ri .ln{display:flex;gap:8px;flex-wrap:wrap;align-items:center;margin:0 0 12px;font-size:13px}
  #ri .msg{font-size:13px;color:var(--fx-tx2,#ccc)}`;
  const $ = id => document.getElementById(id);
  const blob = () => new Promise(ok => tela.toBlob(ok, "image/png"));
  const nome = () => "faturamento-rede-fox-" + D.id + ".png";
  async function refazer() { const n = ++refazer.n, c = await desenhar(); if (n !== refazer.n || !$("ri")) return; tela = c; $("ri-img").src = c.toDataURL("image/png"); }
  refazer.n = 0;
  function fechar() { const e = $("ri"); if (e) e.remove(); document.removeEventListener("keydown", tecla); }
  function tecla(e) { if (e.key === "Escape") fechar(); }
  async function baixar() { const a = document.createElement("a"), u = URL.createObjectURL(await blob()); a.href = u; a.download = nome(); a.click(); setTimeout(() => URL.revokeObjectURL(u), 5000); }

  // dados = {id, selo, periodo, diaUtil, lojas: [{loja, venda, meta, objetivo}]}
  async function abrir(dados) {
    fechar(); D = dados;
    meta = D.lojas.reduce((t, x) => t + (x.meta || 0), 0);   // a mesma do TOTAL da tabela
    if (!$("ri-css")) { const s = document.createElement("style"); s.id = "ri-css"; s.textContent = CSS; document.head.appendChild(s); }
    const el = document.createElement("div"); el.id = "ri"; el.setAttribute("role", "dialog"); el.setAttribute("aria-modal", "true"); el.setAttribute("aria-label", "Resultado para enviar aos vendedores");
    el.innerHTML = `<div class="cx"><h3>📤 Resultado para enviar aos vendedores</h3>
      <img id="ri-img" alt="Faturamento da Rede Fox">
      <div class="ln" style="margin:12px 0 0"><button class="btn" id="ri-cop">📋 Copiar imagem</button><button class="btn cz" id="ri-bx">⬇ Baixar</button>
        <button class="btn cz" id="ri-env" style="display:none">📤 Enviar</button><button class="btn cz" id="ri-fe">Fechar</button><span class="msg" id="ri-msg" role="status"></span></div></div>`;
    document.body.appendChild(el); document.addEventListener("keydown", tecla);
    const msg = t => { $("ri-msg").textContent = t; };
    el.onclick = e => { if (e.target === el) fechar(); };
    $("ri-fe").onclick = fechar; $("ri-bx").onclick = async () => { if (!tela) return; await baixar(); msg("Imagem baixada."); };
    $("ri-cop").onclick = async () => {
      if (!tela) return;
      msg("Copiando…");
      try { await navigator.clipboard.write([new ClipboardItem({"image/png": blob()})]); msg("Copiada! Cole no WhatsApp com Ctrl + V."); }
      catch (e) { await baixar(); msg("Este navegador não copia imagem: baixei o arquivo."); }
    };
    try {   // celular: abre direto a lista de aplicativos (WhatsApp)
      if (matchMedia("(pointer:coarse)").matches && navigator.canShare && navigator.canShare({files: [new File([""], "a.png", {type: "image/png"})]})) {
        $("ri-env").style.display = "";
        $("ri-env").onclick = async () => { try { await navigator.share({files: [new File([await blob()], nome(), {type: "image/png"})]}); } catch (e) {} };
      }
    } catch (e) {}
    await refazer();
  }
  window.RedeImagem = {abrir};
})();
