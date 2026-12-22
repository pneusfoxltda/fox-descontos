// Validação do televendas (TI Fox Pneus, 08/12/2026) · botão "✅ Validação" ao lado de "📈 Estatísticas", só para o admin.
// Venda do Varejo (últimos 7 dias, todas as lojas) de cliente que cotou com o televendas e a loja fez outra cotação: a O.S. saiu sem
// operador. A lista mostra a operadora a colocar na rotina 348 e a situação (pendente · lançado pelo robô · resolvido · erro).
// Dados: tabela validacao_televendas (SQL 52), gravada pelo robô validacao_televendas.py. Nada de nome nem telefone.
(function () {
  const E = s => String(s ?? "").replace(/[&<>"']/g, c => ({"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"}[c]));
  const brl = v => Number(v || 0).toLocaleString("pt-BR", {style: "currency", currency: "BRL"});
  const dm = s => s ? String(s).slice(0, 10).split("-").reverse().slice(0, 2).join("/") : "";
  const SIT = {pendente: ["⏳ Para lançar na 348", "#b45309"], erro: ["🔴 Erro ao lançar", "#b91c1c"],
               lancado: ["✅ Lançado pelo robô", "#15803d"], resolvido: ["✅ Já tem operador", "#15803d"],
               proibido: ["🚫 Proibido incluir", "#64748b"]};
  let L = null, filtro = "", aba = "telefone", diaF = "";
  // data e hora de Porto Velho (TI, 08/12/2026: acompanhar quando o cliente entrou na lista e quando foi incluído)
  const dh = t => t ? new Date(t).toLocaleString("pt-BR", {timeZone: "America/Porto_Velho", day: "2-digit", month: "2-digit", hour: "2-digit", minute: "2-digit"}).replace(",", "") : "";
  const ABAS = {telefone: ["📞 Validação 8 dígitos (cotação)", "Cliente cotou com o televendas e a loja fez outra cotação: liga pela cotação do televendas que não virou venda, pelos 8 últimos dígitos do telefone. Operadora = a da 1ª cotação no período (quem atendeu primeiro)."],
                codigo: ["🪪 Validação código do cliente (venda anterior)", "Cliente que já comprou com o televendas (a cotação já virou venda) e voltou a comprar na loja: liga pelo código do cliente. Operadora = a que vendeu PRIMEIRO para ele no período (já passou por ela). Código de consumidor final fica fora."],
                kommo: ["💬 Validação via sistema Kommo (atendimento → venda concluída na loja)", "Cliente que entrou no Kommo (Funil Principal) e comprou na loja em até 60 dias depois: liga pelos 8 últimos dígitos do telefone do cartão. Operadora = a responsável pelo cartão (quem atendeu). Duas operadoras: vale a que fez o orçamento para o cliente; sem orçamento, a que recebeu o cliente primeiro (o cartão que entrou primeiro). Só entra aqui a venda que as outras duas validações não acharam; se acharam, a linha delas ganha o link do Kommo. Clique em 🔗 para ver o atendimento."]};
  // 💬 link do cartão no Kommo (TI, 11/12/2026: "clica e vai para o kommo para ver o atendimento")
  const KOMMO = "https://foxpneusltda.kommo.com/leads/detail/";
  const lk = x => x.lead_id ? `<a href="${KOMMO}${encodeURIComponent(x.lead_id)}" target="_blank" rel="noopener" title="Abrir o atendimento no Kommo">🔗 cartão ${E(x.lead_id)}</a>` : "";
  // o mesmo visual das Estatísticas (copiado do funil-televendas.js, só trocando o #funil-tv)
  const CSS = `
  #valid-tv{margin-top:28px}#valid-tv[hidden]{display:none}
  #valid-tv h2{font-size:20px;font-weight:800;color:var(--fx-tx0,#0f1f3d);margin:0 0 4px}
  #valid-tv .sub{font-size:12px;color:var(--fx-tx3,#7a8ba0);margin-bottom:14px}
  #valid-tv .ft-bar{display:flex;gap:8px;flex-wrap:wrap;align-items:center;margin-bottom:14px}
  #valid-tv .ft-bar button,#valid-tv .ft-bar select{border:1px solid var(--fx-bd,#e2e8f0);background:var(--fx-s1,#fff);color:var(--fx-tx,#1a2332);border-radius:8px;padding:7px 12px;font-weight:700;font-size:12px;cursor:pointer}
  #valid-tv .ft-bar button.on{background:var(--fx-hd,#0F1F3D);color:#fff;border-color:var(--fx-hd,#0F1F3D)}
  #valid-tv .ft-sec{background:var(--fx-s1,#fff);border:1px solid var(--fx-bd,#e2e8f0);border-radius:12px;padding:16px 18px;margin-bottom:14px;box-shadow:0 1px 3px #0001}
  #valid-tv .ft-sec h3{font-size:14px;font-weight:800;margin:0 0 4px;color:var(--fx-tx0,#0f1f3d)}
  #valid-tv .ft-sec .ex{font-size:11px;color:var(--fx-tx3,#7a8ba0);margin-bottom:10px}
  #valid-tv .ft-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:10px;margin-bottom:14px}
  #valid-tv .ft-k{background:var(--fx-s1,#fff);border:1px solid var(--fx-bd,#e2e8f0);border-radius:10px;padding:12px 14px}
  #valid-tv .ft-k b{display:block;font-size:20px;font-weight:800;color:var(--fx-tx0,#0f1f3d)}
  #valid-tv .ft-k span{font-size:10px;text-transform:uppercase;letter-spacing:.5px;font-weight:700;color:var(--fx-tx3,#7a8ba0)}
  #valid-tv .ft-k small{display:block;font-size:11px;color:var(--fx-tx3,#7a8ba0);margin-top:2px}
  #valid-tv table{font-size:12px}#valid-tv th{font-size:11px;padding:8px 6px;background:var(--fx-hd,#0F1F3D);color:#fff}
  #valid-tv td{padding:7px 6px;border-top:1px solid var(--fx-bd,#eef2f7)}
  #valid-tv .ft-tw{overflow-x:auto}
  #valid-tv .ft-bad{background:var(--fx-erbg,#fde8e8)}#valid-tv .ft-bad td{color:var(--fx-ertx,#b91c1c)}
  #valid-tv .ft-tag{display:inline-block;border-radius:99px;padding:2px 9px;font-size:11px;font-weight:700;color:#fff}
  #valid-tv .ft-alerta{background:var(--fx-avbg,#fff8e7);border:1px solid #fde68a;color:var(--fx-avtx,#92400e);border-radius:10px;padding:10px 14px;margin-bottom:14px;font-size:13px}
  #valid-tv .ft-leitura p{font-size:13px;line-height:1.6;margin:0 0 10px;color:var(--fx-tx,#1a2332)}
  #valid-tv .ft-leitura h4{font-size:13px;margin:14px 0 4px;color:var(--fx-tx0,#0f1f3d)}
  #valid-tv .ft-2{display:grid;grid-template-columns:1fr 1fr;gap:14px}@media(max-width:900px){#valid-tv .ft-2{grid-template-columns:1fr}}
  #valid-tv svg text{font-family:inherit}`;

  // Desde o dia 1º do mês (TI, 11/12/2026: conferência do mês todo) ou os últimos 7 dias, o que vier antes
  function inicioLista() {
    const sete = new Date(Date.now() - 7 * 864e5).toISOString().slice(0, 10);
    const mes = new Date().toLocaleDateString("sv-SE", {timeZone: "America/Porto_Velho"}).slice(0, 8) + "01";
    return mes < sete ? mes : sete;
  }

  // 🟢 Venda ganha no Kommo (TI, 11/12/2026; kommo_venda_ganha.py, SQL 62): o que o robô fez em cada venda e quem está ⏳ esperando
  // resposta (o cliente mandou mensagem e ninguém respondeu: o cartão NÃO foi fechado, a operadora recebeu uma tarefa no Kommo)
  const KSIT = {ganha: ["🟢 Venda ganha no Kommo", "#15803d"], aguardando: ["⏳ Cliente sem resposta no Kommo", "#b45309"], aviso: ["🔴 Kommo", "#b91c1c"]};
  const kommoCel = x => {
    if (!x.kommo_situacao) return "";
    const [t, c] = KSIT[x.kommo_situacao] || [x.kommo_situacao, "#475569"];
    const lead = x.kommo_lead ? ` <a href="${KOMMO}${encodeURIComponent(x.kommo_lead)}" target="_blank" rel="noopener">🔗</a>` : "";
    return `<br><small style="color:${c};font-weight:700">${t}${x.kommo_situacao === "ganha" && x.kommo_em ? " em " + E(dh(x.kommo_em)) : ""}${x.kommo_erro ? ": " + E(x.kommo_erro) : ""}${lead}</small>`;
  };
  const fechaEm = d => { const t = new Date(d + "T12:00:00"); t.setDate(t.getDate() + 2); return t.toLocaleDateString("pt-BR", {day: "2-digit", month: "2-digit"}); };
  function kommoResumo(R) {
    const K = R.filter(x => x.kommo_situacao);
    if (!K.length) return "";
    const n = k => K.filter(x => x.kommo_situacao === k).length;
    const ag = K.filter(x => x.kommo_situacao === "aguardando").sort((a, b) => (a.dia || "").localeCompare(b.dia || ""));
    const av = K.filter(x => x.kommo_situacao === "aviso");
    const lin = x => `<tr><td>${dm(x.dia)}</td><td style="text-align:left">${E(x.cliente || "")}</td><td style="text-align:left">${E(x.loja)}</td><td>${E(x.nota)}</td><td>${brl(x.valor)}</td><td style="text-align:left"><b>${E(x.operador_nome)}</b></td><td>${x.kommo_lead ? `<a href="${KOMMO}${encodeURIComponent(x.kommo_lead)}" target="_blank" rel="noopener">🔗 cartão ${E(x.kommo_lead)}</a>` : ""}</td><td style="text-align:left">${x.kommo_situacao === "aguardando" ? `fecha sozinho em ${fechaEm(x.dia)} se ninguém responder` : E(x.kommo_erro || "")}</td></tr>`;
    const tab = (L2, tit) => L2.length ? `<h3 style="margin-top:10px">${tit}</h3><div class="ft-tw"><table><tr><th>Dia da venda</th><th style="text-align:left">Cliente</th><th style="text-align:left">Loja</th><th>Nota</th><th>Valor</th><th style="text-align:left">Operadora</th><th>Kommo</th><th style="text-align:left">Situação</th></tr>${L2.map(lin).join("")}</table></div>` : "";
    return `<div class="ft-sec"><h3>🟢 Vendas no Kommo</h3><div class="ex">O robô marca no Kommo como <b>VENDA GANHA</b> cada venda que recebeu a operadora: data da compra na 1ª, 2ª… Venda e o valor (sem centavos) no campo Venda.
      Se o cliente mandou mensagem e está <b>sem resposta</b>, o cartão <b>não é fechado</b> (para não sumir da tela da operadora): ela recebe uma <b>tarefa no Kommo</b> e o robô fecha depois da resposta, ou 2 dias depois da compra.</div>
      <div class="ft-grid"><div class="ft-k"><span>🟢 Venda ganha no Kommo</span><b>${n("ganha")}</b></div><div class="ft-k"><span>⏳ Cliente sem resposta</span><b>${n("aguardando")}</b><small>tarefa para a operadora</small></div><div class="ft-k"><span>🔴 Avisos</span><b>${n("aviso")}</b><small>cliente não achado, 6 vendas cheias…</small></div></div>
      ${tab(ag, "⏳ Clientes sem resposta (o cartão ainda não foi fechado)")}${tab(av, "🔴 Avisos do Kommo")}</div>`;
  }

  // ⚠️ Operador trocado depois (TI, 13/12/2026; SQL 64): o robô colocou a operadora na 348 e depois alguém trocou ou tirou o operador da
  // O.S. no Movere. Não é para acontecer: fica aqui em vermelho ATÉ O ADMIN DAR "OK" (ele corrige à mão na 348; o robô nunca mexe).
  // Se voltou para a operadora certa, mostra "✅ voltou", mas continua até o OK.
  const trocado = x => x.trocado_em && !x.trocado_ok_em;
  function trocadosResumo(R) {
    const T = R.filter(trocado).sort((a, b) => (b.trocado_em || "").localeCompare(a.trocado_em || ""));
    if (!T.length) return "";
    const agora = x => x.trocado_voltou_em
      ? `<span style="color:#15803d;font-weight:700">✅ voltou para ${E(x.operador_nome)}</span><br><small>era ${E(x.trocado_nome || "SEM operador")}</small>`
      : `<span style="color:#b91c1c;font-weight:700">${E(x.trocado_nome || "SEM operador")}</span>`;
    return `<div class="ft-sec" style="border:2px solid #dc2626;background:rgba(220,38,38,.06)"><h3 style="color:#b91c1c">⚠️ Operador trocado depois que o robô lançou (${T.length})</h3>
      <div class="ex">O robô colocou a operadora na rotina 348 e, depois, alguém <b>trocou ou tirou</b> o operador dessa venda no Movere. Isso não era para acontecer.
      Confira de quem é a venda e, se precisar, corrija na 348. A venda fica aqui até você clicar em <b>✔ OK</b>. O robô não mexe no operador.</div>
      <div class="ft-tw"><table><tr><th>Dia da venda</th><th style="text-align:left">Cliente</th><th style="text-align:left">Loja</th><th>Nota</th><th>O.S.</th><th>Valor</th><th style="text-align:left">O robô colocou</th><th style="text-align:left">Está agora</th><th>Visto em</th><th></th></tr>
      ${T.map(x => `<tr><td>${dm(x.dia)}</td><td style="text-align:left">${E(x.cliente || "")}</td><td style="text-align:left">${E(x.loja)}</td><td>${E(x.nota)}</td><td>${E(x.os)}</td><td>${brl(x.valor)}</td><td style="text-align:left"><b>${E(x.operador_nome)}</b></td><td style="text-align:left">${agora(x)}</td><td style="white-space:nowrap">${E(dh(x.trocado_em))}</td>
        <td><button type="button" class="ft-botao" data-tok="${E(x.loja_cod)}|${E(x.os)}" title="Já conferi / já corrigi na 348: tirar daqui">✔ OK</button></td></tr>`).join("")}</table></div></div>`;
  }
  async function darOk(chave, bot) {
    const [lj, os] = chave.split("|");
    bot.disabled = true; bot.textContent = "…";
    try {
      await renovarTokenTV();
      const r = await fetch(`${SB_URL}/rest/v1/rpc/validacao_trocado_ok`, {method: "POST",
        headers: {apikey: SB_KEY, Authorization: `Bearer ${tokTV()}`, "Content-Type": "application/json"},
        body: JSON.stringify({p_loja_cod: lj, p_os: os})});
      if (!r.ok) throw new Error(r.status === 404 ? "falta rodar o passo 64 no Supabase" : "erro " + r.status);
      const x = (L || []).find(y => y.loja_cod === lj && y.os === os);
      if (x) x.trocado_ok_em = new Date().toISOString();
      return true;
    } catch (e) { alert("Não consegui marcar o OK: " + e.message); bot.disabled = false; bot.textContent = "✔ OK"; return false; }
  }

  function html() {
    let h = `<h2>✅ Validação do televendas</h2><div class="sub">Vendas do Varejo <b>do mês</b> (ou dos últimos 7 dias, no começo do mês; todas as lojas) que saíram <b>sem operador</b>, de clientes
      do televendas desde o dia 1º de dois meses atrás (ou que entraram no Kommo até 60 dias antes da compra). Mostra a operadora a colocar na rotina 348. Venda que já tem operador fica como está. Atualiza 3 vezes por dia (6h, 12h e 17h45, de segunda a sábado). "Achado em" = quando o robô viu a venda sem operador · "Incluído em" = quando o operador foi colocado (pelo robô ou por alguém).</div>`;
    if (L === null) return h + `<div class="ft-sec">Carregando…</div>`;
    if (L.erro) return h + `<div class="ft-sec">${E(L.erro)}</div>`;
    const ini = inicioLista();
    const naAba = (x, k) => (x.validacao === "ambos" && k !== "kommo") || (x.validacao || "telefone") === k;
    const R = L.filter(x => (x.dia || "") >= ini && naAba(x, aba));
    const qt = k => L.filter(x => (x.dia || "") >= ini && naAba(x, k)).length;
    h += trocadosResumo(L);
    h += kommoResumo(L.filter(x => (x.dia || "") >= ini));
    h += `<div class="ft-bar" style="margin-bottom:6px">${Object.entries(ABAS).map(([k, [t]]) => `<button type="button" data-vaba="${k}" class="ft-botao ${aba === k ? "on" : ""}" style="margin:0 8px 6px 0;font-weight:800">${t} (${qt(k)})</button>`).join("")}</div>
      <div style="font-size:12px;color:var(--fx-tx2,#475569);margin-bottom:8px">${E(ABAS[aba][1])}</div>`;
    const n = k => R.filter(x => x.situacao === k).length;
    const btn = (k, t) => `<button type="button" data-vsit="${k}" class="ft-botao ${filtro === k ? "on" : ""}" style="margin:0 6px 6px 0">${t}</button>`;
    h += `<div class="ft-bar">${btn("", `Todas (${R.length})`)}${btn("pendente", `⏳ Para lançar (${n("pendente")})`)}${btn("erro", `🔴 Com erro (${n("erro")})`)}${btn("lancado", `✅ Lançadas pelo robô (${n("lancado")})`)}${btn("resolvido", `✅ Já com operador (${n("resolvido")})`)}${btn("proibido", `🚫 Proibido incluir (${n("proibido")})`)}</div>`;
    // "Proibido incluir" (TI, 08/12/2026): venda que não conta no Varejo do Jonathan (RECAP-PVH, RECAP-VLH, FOX-GM, equipe do Atacado…):
    // aparece no fim da lista, nunca recebe operador e não entra nos totais por operadora
    const dias = [...new Set(R.map(x => x.dia))].sort().reverse();
    if (diaF && !dias.includes(diaF)) diaF = "";
    h += `<div class="ft-bar" style="margin-bottom:6px"><span style="font-size:12px;margin-right:6px">Dia da venda:</span>${["", ...dias].map(d => `<button type="button" data-vdia="${d}" class="ft-botao ${diaF === d ? "on" : ""}" style="margin:0 6px 6px 0;font-size:11.5px">${d ? dm(d) + ` (${R.filter(x => x.dia === d).length})` : "Todos"}</button>`).join("")}</div>`;
    const S = R.filter(x => (!filtro || x.situacao === filtro) && (!diaF || x.dia === diaF));
    const op = {}; S.filter(x => x.situacao !== "proibido").forEach(x => { const o = op[x.operador_nome || x.operador_cod] ||= {n: 0, v: 0}; o.n++; o.v += Number(x.valor || 0); });
    if (Object.keys(op).length) h += `<div style="font-size:12.5px;margin:4px 0 10px">${Object.entries(op).sort((a, b) => b[1].v - a[1].v).map(([k, o]) => `<b>${E(k)}</b>: ${o.n} · ${brl(o.v)}`).join(" &nbsp;·&nbsp; ")}</div>`;
    if (!S.length) return h + `<div class="ft-sec">Nenhuma venda com esse filtro no período.</div>`;
    const ref = x => aba === "kommo"
      ? `<td>${dm(x.lead_dia)}</td><td>${lk(x)}</td>`
      : aba === "telefone"
      ? `<td>${E(x.cotacao)} <small style="color:#64748b">${dm(x.cotacao_dia)}</small>${x.validacao === "ambos" ? `<br><small>🪪 já comprou com o televendas em ${dm(x.ref_dia)}: vale quem vendeu primeiro</small>` : ""}${x.lead_id ? `<br><small>💬 ${lk(x)}</small>` : ""}</td><td>${E(x.cotacao_os || "")}</td>`
      : `<td>${dm(x.ref_dia)} · ${E(x.ref_loja || "")}<br><small style="color:#64748b">O.S. ${E(x.ref_os || "")}${x.ref_nota ? " · nota " + E(x.ref_nota) : ""}</small>${x.validacao === "ambos" ? `<br><small>📞 também pela cotação ${E(x.cotacao || "")}</small>` : ""}${x.lead_id ? `<br><small>💬 ${lk(x)}</small>` : ""}</td>`;
    h += `<div class="ft-tw"><table><tr><th>Dia da venda</th><th style="text-align:left">Cliente</th><th style="text-align:left">Loja</th><th>Nota</th><th>O.S.</th><th>Valor</th><th style="text-align:left">Operadora a colocar</th>${aba === "kommo" ? "<th>Entrou no Kommo</th><th>Atendimento no Kommo</th>" : aba === "telefone" ? "<th>Cotação do televendas</th><th>Cotação da loja</th>" : "<th>Venda anterior com o televendas</th>"}<th style="text-align:left">Situação</th><th>Achado em</th><th>Incluído em</th></tr>` +
      S.sort((a, b) => (a.situacao === "proibido") - (b.situacao === "proibido") || (b.dia || "").localeCompare(a.dia || "") || Number(b.valor) - Number(a.valor)).map(x => {
        const [t, cor] = SIT[x.situacao] || [x.situacao, "#475569"];
        const pr = x.situacao === "proibido";
        return `<tr${pr ? ` style="opacity:.6;background:var(--fx-s2,#f1f5f9)"` : ""}><td>${dm(x.dia)}</td><td style="text-align:left">${E(x.cliente || "")}</td><td style="text-align:left">${E(x.loja)}</td><td>${E(x.nota)}</td><td>${E(x.os)}</td><td>${brl(x.valor)}</td>
          <td style="text-align:left">${pr ? `<s>${E(x.operador_nome)}</s> <small>não incluir</small>` : `<b>${E(x.operador_nome)}</b> <small style="color:#64748b">${E(x.operador_cod)}</small>`}</td>
          ${ref(x)}
          <td style="text-align:left;color:${cor};font-weight:700">${E(t)}${x.situacao === "erro" && x.erro ? `<br><small style="font-weight:400">${E(x.erro)} · ${x.tentativas} tentativa(s)</small>` : ""}${pr && x.motivo_proibido ? `<br><small style="font-weight:400">${E(x.motivo_proibido)}: não conta no Varejo do Jonathan</small>` : ""}${trocado(x) ? `<br><small style="color:#b91c1c;font-weight:700">⚠️ trocado depois: ${x.trocado_voltou_em ? "já voltou, falta o OK" : "agora " + E(x.trocado_nome || "SEM operador")}</small>` : ""}${kommoCel(x)}</td>
          <td style="white-space:nowrap">${E(dh(x.achado_em))}</td><td style="white-space:nowrap">${["lancado", "resolvido"].includes(x.situacao) ? E(dh(x.atualizado_em)) : ""}</td></tr>`;
      }).join("") + `</table></div>`;
    h += `<div style="font-size:11px;color:var(--fx-tx3,#7a8ba0);margin-top:6px">Na rotina 348: Estabelecimento + nota → <b>Destino Op. Pré-Venda</b> = código da operadora → Adicionar → salvar. Depois disso a venda entra no painel do Televendas na próxima atualização e aqui aparece "Já com operador".</div>`;
    return h;
  }

  async function carregar(box) {
    const corpo = box.querySelector(".vt-corpo");
    const pinta = () => { corpo.innerHTML = html(); corpo.querySelectorAll("[data-vsit]").forEach(b => b.onclick = () => { filtro = b.dataset.vsit; pinta(); });
      corpo.querySelectorAll("[data-vaba]").forEach(b => b.onclick = () => { aba = b.dataset.vaba; filtro = ""; pinta(); });
      corpo.querySelectorAll("[data-vdia]").forEach(b => b.onclick = () => { diaF = b.dataset.vdia; pinta(); });
      corpo.querySelectorAll("[data-tok]").forEach(b => b.onclick = async () => { if (await darOk(b.dataset.tok, b)) pinta(); }); };
    L = null; pinta();
    try {
      const desde = inicioLista();
      const r = await lerTV(`${SB_URL}/rest/v1/validacao_televendas?select=*&dia=gte.${desde}&order=dia.desc&limit=2000`);
      if (!r.ok) throw new Error(r.status === 404 ? "A lista ainda não existe: falta rodar o passo 52 no Supabase." : "erro " + r.status);
      L = await r.json();
    } catch (e) { L = {erro: "Não consegui carregar: " + e.message}; }
    pinta();
  }

  function montar() {
    if (document.getElementById("valid-tv")) return;
    const ref = document.getElementById("ft-abrir");
    if (!ref) return setTimeout(montar, 500);                     // espera o botão "📈 Estatísticas"
    const st = document.createElement("style"); st.textContent = CSS; document.head.appendChild(st);
    const box = document.createElement("div"); box.id = "valid-tv"; box.hidden = true;
    box.style.cssText = "margin:16px 0";
    box.innerHTML = `<div class="vt-corpo"></div>`;
    const funil = document.getElementById("funil-tv");
    (funil || document.getElementById("tabela-wrap") || document.body).insertAdjacentElement(funil ? "beforebegin" : "afterend", box);
    const PAINEL = new URLSearchParams(location.search).get("painel");
    const bot = document.createElement(PAINEL === "validacao" ? "button" : "a");   // link fora da página própria (TI, 22/12/2026)
    bot.className = "ft-botao"; bot.id = "vt-abrir"; bot.textContent = "✅ Validação ↗"; bot.hidden = true;
    if (PAINEL === "validacao") bot.type = "button"; else { bot.href = location.pathname + "?painel=validacao"; bot.target = "_blank"; }
    bot.title = "Vendas de clientes do televendas que saíram sem operador (para colocar na rotina 348)";
    const linha = document.createElement("div"); linha.style.cssText = "display:flex;gap:8px;justify-content:flex-end";
    ref.parentNode.insertBefore(linha, ref); linha.appendChild(ref); linha.appendChild(bot);
    const adm = () => { const a = typeof isAdmin === "function" && isAdmin(); bot.hidden = !a; if (!a) box.hidden = true; return a; };
    let t = 0; const iv = setInterval(() => { if (adm() || ++t > 20) clearInterval(iv); }, 1000); adm();
    // Página própria (TI, 22/12/2026): o link abre a Validação numa ABA NOVA (televendas.html?painel=validacao), que abre sozinha.
    if (PAINEL === "validacao") {
      let n = 0; const esp = setInterval(() => {
        if (adm()) { clearInterval(esp); const vai = () => { box.hidden = false; bot.classList.add("on"); carregar(box); };
          if (typeof isAutenticado === "function" && !isAutenticado()) exigirAcesso(vai); else vai(); }
        else if (++n > 20) clearInterval(esp);
      }, 1000);
    }
    bot.onclick = () => {
      if (!adm()) return;
      if (PAINEL !== "validacao") return;   // é um link: o navegador abre a aba nova
      const abrir = box.hidden;
      const vai = () => { box.hidden = false; bot.classList.add("on"); bot.textContent = "✕ Fechar validação"; carregar(box); box.scrollIntoView({behavior: "smooth"}); };
      if (abrir && typeof isAutenticado === "function" && !isAutenticado()) { exigirAcesso(vai); return; }
      if (abrir) vai(); else { box.hidden = true; bot.classList.remove("on"); bot.textContent = "✅ Validação"; }
    };
  }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", montar); else montar();
})();
