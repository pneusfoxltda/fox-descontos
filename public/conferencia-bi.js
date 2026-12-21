/* conferencia-bi.js · "Por que a API não bate com o BI?" no fim da página (TI, 29/11/2026)
   Lê conferencia_bi (SQL 36), gravada pelos robôs uma vez por dia: API do Movere × BI (Analytics), do dia 1º até ONTEM
   (o BI só tem até ontem). Por grupo (operadora, loja ou vendedor): valor na API, no BI e a diferença; clicando, os motivos
   cliente por cliente (cancelada no Movere e ainda no BI, venda que não foi para o BI, frete, valor diferente...).
   Só aparece com login (a tabela só responde a quem está logado e ativo).
   Uso: <script src="/conferencia-bi.js" data-sistema="televendas" data-depois="#tabela-wrap" defer></script> */
(function () {
  const eu = document.currentScript;
  const SISTEMA = (eu && eu.dataset.sistema) || "televendas";
  const DEPOIS = (eu && eu.dataset.depois) || "";
  // data-rota="varejo": só aparece na aba com esse #endereço (TI, 30/11/2026: aparecia também no Início do /resultados)
  const ROTA = (eu && eu.dataset.rota) || "";
  // no endereço fox-resultados a página vem pelo caminho (/varejo), sem o #
  const naRota = () => !ROTA || ((location.hash || "").replace("#", "") || ({"/varejo": "varejo"})[location.pathname.replace(/\/+$/, "")] || "") === ROTA;
  function mostrar() { const b = document.getElementById("conf-bi"); if (b) b.style.display = naRota() ? "" : "none"; }
  window.addEventListener("hashchange", mostrar);
  const ROTULO = {televendas: "Operadora", varejo: "Loja", atacado: "Vendedor"}[SISTEMA] || "Grupo";
  const E = s => String(s ?? "").replace(/[&<>"']/g, c => ({"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"}[c]));
  const brl = v => Number(v || 0).toLocaleString("pt-BR", {style: "currency", currency: "BRL"});
  const dd = iso => iso ? iso.slice(8, 10) + "/" + iso.slice(5, 7) : "";
  const MESES = ["janeiro", "fevereiro", "março", "abril", "maio", "junho", "julho", "agosto", "setembro", "outubro", "novembro", "dezembro"];
  const COR = {"Cancelada no Movere e ainda no BI": "#b45309", "Venda no Movere que não foi para o BI": "#1d4ed8",
               "No BI e não na API": "#7c3aed", "No BI com outro operador": "#be185d", "No BI sem operador": "#9333ea", "Frete": "#0f766e", "Devolução": "#0369a1", "Cliente REVENDA": "#c2410c", "Loja fora do Varejo": "#64748b", "Tipo de preço não é ATACADO": "#a16207", "Outro tipo de preço (conta)": "#a16207", "Venda da equipe do Atacado (não conta no Varejo)": "#64748b", "Devolução emitida pelo cliente (desconta)": "#0369a1", "Valor diferente": "#475569"};
  const URL_ = typeof SB_URL !== "undefined" ? SB_URL : (typeof SUPA_URL !== "undefined" ? SUPA_URL : "");
  const KEY_ = typeof SB_KEY !== "undefined" ? SB_KEY : (typeof SUPA_KEY !== "undefined" ? SUPA_KEY : "");
  let LINHAS = [], mesSel = "", aberto = "";

  const css = `
  #conf-bi{margin-top:28px}
  #conf-bi details{background:var(--fx-s1,#fff);color:var(--fx-tx,#1a2332);border:1px solid var(--fx-bd,#e2e8f0);border-radius:12px;padding:14px 18px;box-shadow:0 1px 3px #0001}
  #conf-bi summary{cursor:pointer;font-size:16px;font-weight:800;color:var(--fx-tx0,#0f1f3d)}
  #conf-bi .cb-sub{font-size:12px;color:var(--fx-tx3,#7a8ba0);margin:8px 0 12px;line-height:1.5}
  #conf-bi .cb-tw{overflow-x:auto}
  #conf-bi table{width:100%;border-collapse:collapse;font-size:13px}
  #conf-bi th{background:var(--fx-hd,#0F1F3D);color:#fff;font-size:11px;padding:8px;text-align:left;white-space:nowrap}
  #conf-bi td{padding:8px;border-top:1px solid var(--fx-bd,#eef2f7);color:var(--fx-tx,#1a2332)}
  #conf-bi .cb-tab td,#conf-bi .cb-tab th{white-space:normal;vertical-align:top;text-align:left}
  #conf-bi .cb-tab td.n,#conf-bi .cb-tab th.n{text-align:right;white-space:nowrap}
  #conf-bi .cb-mt{white-space:nowrap!important;width:1%}
  #conf-bi .cb-cl{min-width:240px}
  #conf-bi .cb-det{font-size:11px;opacity:.7;margin-top:3px;line-height:1.35}
  #conf-bi .cb-leg{display:flex;gap:8px;align-items:flex-start;margin-bottom:6px;font-size:12px;line-height:1.4}
  #conf-bi .cb-leg .cb-tag{flex:none}
  #conf-bi td.n,#conf-bi th.n{text-align:right;white-space:nowrap}
  #conf-bi tr.cb-g{cursor:pointer}#conf-bi tr.cb-g:hover{background:var(--fx-s2,#f5f8fc)}
  #conf-bi .ok{color:var(--fx-oktx,#15803d);font-weight:700}#conf-bi .ruim{color:var(--fx-ertx,#b91c1c);font-weight:700}
  #conf-bi .cb-tag{display:inline-block;border-radius:99px;padding:2px 9px;font-size:11px;font-weight:700;color:#fff;white-space:nowrap}
  #conf-bi .cb-mot td{background:var(--fx-s2,#f8fafc);font-size:12px}
  #conf-bi .cb-bar{display:flex;gap:8px;align-items:center;flex-wrap:wrap;margin-bottom:10px;font-size:12px}
  #conf-bi select{border:1px solid var(--fx-bd,#e2e8f0);background:var(--fx-s1,#fff);color:var(--fx-tx,#1a2332);border-radius:8px;padding:5px 10px;font-weight:700}`;

  async function ler() {
    const url = `${URL_}/rest/v1/conferencia_bi?sistema=eq.${SISTEMA}&select=*&order=mes.desc`;
    const r = typeof lerTV === "function" ? await lerTV(url) : await fetch(url, {headers: {apikey: KEY_, Authorization: `Bearer ${token()}`}});
    if (!r.ok) return [];
    return r.json();
  }
  function token() {
    try { const s = JSON.parse(localStorage.getItem("foxnet-auth") || "null"); return (s && s.access_token) || KEY_; } catch (e) { return KEY_; }
  }

  function pct(api, bi) { return bi ? ((api / bi - 1) * 100) : 0; }

  // Layout (TI, 30/11/2026: "ficou meio desconfigurado"): a explicação de cada motivo aparece UMA vez, na legenda de cima;
  // na linha fica só a etiqueta e, quando muda de linha para linha (devolução, outro operador), o detalhe embaixo do cliente.
  const GERAL = {"Devolução": "Nota de devolução: o painel e a rotina 553 descontam; o BI não desconta deste grupo.",
                 "No BI com outro operador": "O BI pôs a venda em outra pessoa; no Movere a O.S. é desta operadora.",
                 "No BI sem operador": "O BI tem a venda sem operador (Não informado); no Movere a O.S. é desta operadora.",
                 "Venda da equipe do Atacado (não conta no Varejo)": "Quem vendeu é da equipe do Atacado: a venda conta só no Resultado Atacado. Se a O.S. tiver operador do televendas, o nome aparece embaixo do cliente.",
                 "Devolução emitida pelo cliente (desconta)": "O cliente (empresa) devolveu com a nota dele; a API não traz notas de entrada, então o painel pega a devolução do BI e desconta de quem vendeu."};
  const primeiraFrase = t => String(t || "").split(/(?<=\.)\s/)[0];
  function tabelaMotivos(g) {
    if (!g.motivos || !g.motivos.length) return `<tr class="cb-mot"><td colspan="5">Tudo bate com o BI.</td></tr>`;
    const detalhe = m => (m.motivo in GERAL) ? `<div class="cb-det">${E(primeiraFrase(m.explica))}</div>` : m.motivo === "Loja fora do Varejo" ? `<div class="cb-det">${E(m.explica)}</div>` : "";
    const linhas = g.motivos.map(m => `<tr>
      <td class="cb-mt"><span class="cb-tag" style="background:${COR[m.motivo] || "#475569"}">${E(m.motivo)}</span></td>
      <td class="cb-cl">${E(m.cliente)}${m.nome ? " · " + E(m.nome) : ""}${m.vendedor ? `<div class="cb-det">vendedor: ${E(m.vendedor)}</div>` : ""}${m.operador ? `<div class="cb-det">📞 operador do televendas na O.S.: <b>${E(m.operador)}</b></div>` : ""}${detalhe(m)}</td>
      <td>${dd(m.dia)}</td><td>${E(m.nota)}</td><td>${E(m.os)}</td>
      <td class="n">${brl(m.api)}</td><td class="n">${brl(m.bi)}</td><td class="n ${m.diferenca < 0 ? "ruim" : ""}">${brl(m.diferenca)}</td></tr>`).join("");
    const conta = {};
    g.motivos.forEach(m => { const c = conta[m.motivo] || (conta[m.motivo] = {n: 0, v: 0, ex: m.explica}); c.n++; c.v += m.diferenca; });
    const legenda = Object.entries(conta).map(([k, c]) => `<div class="cb-leg"><span class="cb-tag" style="background:${COR[k] || "#475569"}">${E(k)}: ${c.n} · ${brl(c.v)}</span>
      <span>${E(GERAL[k] || c.ex || "")}</span></div>`).join("");
    return `<tr class="cb-mot"><td colspan="5"><div style="margin:4px 0 10px">${legenda}</div>
      <div class="cb-tw"><table class="cb-tab"><thead><tr><th>Motivo</th><th>Cliente</th><th>Dia</th><th>Nota</th><th>O.S.</th><th class="n">API</th><th class="n">BI</th><th class="n">Diferença</th></tr></thead>
      <tbody>${linhas}</tbody></table></div>
      <div class="cb-sub">Diferença = API menos BI. Valor negativo na API = devolução.</div></td></tr>`;
  }

  function desenhar() {
    const box = document.getElementById("conf-bi");
    const meses = [...new Set(LINHAS.map(l => l.mes))];
    if (!mesSel || !meses.includes(mesSel)) mesSel = meses[0];
    const gs = LINHAS.filter(l => l.mes === mesSel).sort((a, b) => Math.abs(b.diferenca) - Math.abs(a.diferenca));
    const ate = gs[0] ? gs[0].ate : "", quando = gs[0] ? new Date(gs[0].atualizado_em).toLocaleString("pt-BR", {dateStyle: "short", timeStyle: "short"}) : "";
    const tot = gs.reduce((s, g) => ({api: s.api + Number(g.api), bi: s.bi + Number(g.bi)}), {api: 0, bi: 0});
    const nomeMes = m => MESES[Number(m.slice(5, 7)) - 1] + "/" + m.slice(0, 4);
    const corpo = gs.map(g => {
      const p = pct(g.api, g.bi), bate = Math.abs(g.diferenca) < 1, fora = / \(fora do Varejo\)$/.test(g.grupo);
      return `<tr class="cb-g" data-g="${E(g.grupo)}"><td><b>${aberto === g.grupo ? "▾" : "▸"} ${E(g.grupo)}</b></td>
        <td class="n">${brl(g.api)}</td><td class="n">${brl(g.bi)}</td>
        <td class="n ${fora ? "" : bate ? "ok" : "ruim"}">${fora ? "não conta: " + brl((g.motivos[0] || {}).bi) : bate ? "✅ bate" : brl(g.diferenca) + " (" + (p >= 0 ? "+" : "") + p.toFixed(2).replace(".", ",") + "%)"}</td>
        <td class="n">${(g.motivos || []).length}</td></tr>` + (aberto === g.grupo ? tabelaMotivos(g) : "");
    }).join("");
    const pT = pct(tot.api, tot.bi);
    box.innerHTML = `<details ${box.dataset.aberto ? "open" : ""}><summary>🔎 Por que a API não bate com o BI? (até ${dd(ate)})</summary>
      <div class="cb-sub">O BI (Analytics) só tem até <b>ontem</b>: a venda de hoje entra na conferência amanhã. No dia 1º aparece o mês anterior inteiro.
        Comparado cliente por cliente e dia por dia. Conferido em ${E(quando)}.</div>
      <div class="cb-bar">Mês: <select id="cb-mes">${meses.map(m => `<option value="${m}" ${m === mesSel ? "selected" : ""}>${nomeMes(m)}</option>`).join("")}</select>
        <span>Clique na linha para ver os motivos.</span></div>
      <div class="cb-tw"><table><thead><tr><th>${ROTULO}</th><th class="n">API (Movere)</th><th class="n">BI (Analytics)</th><th class="n">Diferença</th><th class="n">Motivos</th></tr></thead>
      <tbody>${corpo}</tbody>
      <tfoot><tr><td><b>TOTAL</b></td><td class="n"><b>${brl(tot.api)}</b></td><td class="n"><b>${brl(tot.bi)}</b></td>
        <td class="n"><b>${brl(tot.api - tot.bi)} (${(pT >= 0 ? "+" : "") + pT.toFixed(2).replace(".", ",")}%)</b></td><td></td></tr></tfoot></table></div></details>`;
    const det = box.querySelector("details");
    det.addEventListener("toggle", () => { box.dataset.aberto = det.open ? "1" : ""; });
    box.querySelector("#cb-mes").addEventListener("change", e => { mesSel = e.target.value; aberto = ""; desenhar(); });
    box.querySelectorAll("tr.cb-g").forEach(tr => tr.addEventListener("click", () => {
      aberto = aberto === tr.dataset.g ? "" : tr.dataset.g; desenhar();
    }));
  }

  async function iniciar() {
    try { LINHAS = await ler(); } catch (e) { LINHAS = []; }
    if (!Array.isArray(LINHAS) || !LINHAS.length) return;   // sem login ou ainda sem conferência: não mostra nada
    if (!document.getElementById("conf-bi")) {
      const st = document.createElement("style"); st.textContent = css; document.head.appendChild(st);
      const box = document.createElement("div"); box.id = "conf-bi";
      const ref = DEPOIS && document.querySelector(DEPOIS);
      if (ref) ref.insertAdjacentElement("afterend", box); else (document.querySelector(".container") || document.body).appendChild(box);
    }
    desenhar();
    mostrar();
  }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", iniciar); else iniciar();
  // entrou depois de abrir a página: tenta de novo
  window.addEventListener("storage", e => { if (e.key === "foxnet-auth") iniciar(); });
  setTimeout(iniciar, 4000);
})();
