/* pneus-card.js · Cartão "Pneus no mês" do Varejo e do Atacado (TI, 30/11/2026: "deixar mais legal")
   window.cartaoPneus({mes, hoje, vendas, metas: {m, s, g} | null, duPass, duTotal, desejado, classe})
   · com metas (Varejo): barra em 3 zonas (até a Meta, até a Super, até a Mega), marcas com nome e número, ✓ nas já batidas,
     selo da faixa alcançada, "faltam N para a próxima" e o que fecha no ritmo de hoje.
   · sem metas (Atacado): hoje, média por dia útil e quanto fecha no ritmo de hoje.
   Usa as cores da paleta (var(--fx-…)) e ocupa 2 colunas da grade de cartões quando há espaço. */
(function () {
  // Fundo, borda e cor vêm do cartão da própria página (classe "k" no Varejo, "kpi" no Atacado): fica certo no claro e no escuro
  const css = `
  .pc{grid-column:span 2;min-width:0}
  @media(max-width:700px){.pc{grid-column:1/-1}}
  .pc-top{display:flex;align-items:flex-start;gap:10px;flex-wrap:wrap}
  .pc-tit{font-size:11.5px;text-transform:uppercase;letter-spacing:.4px;font-weight:700;opacity:.65}
  .pc-num{font-size:30px;font-weight:900;line-height:1.15}
  .pc-num small{font-size:13px;font-weight:600;opacity:.65;margin-left:4px}
  .pc-selo{margin-left:auto;border-radius:99px;padding:4px 12px;font-size:12.5px;font-weight:800;white-space:nowrap}
  .pc-selo.m{background:#dcfce7;color:#166534}.pc-selo.s{background:#dbeafe;color:#1e3a8a}.pc-selo.g{background:#fef3c7;color:#92400e}.pc-selo.n{background:#fee2e2;color:#991b1b}
  .pc-bar{position:relative;height:14px;border-radius:7px;margin:12px 0 8px;overflow:hidden;display:flex}
  .pc-bar .z{height:100%}.pc-bar .z1{background:rgba(127,127,127,.22)}.pc-bar .z2{background:rgba(59,130,246,.28)}.pc-bar .z3{background:rgba(245,158,11,.32)}
  .pc-fill{position:absolute;left:0;top:0;bottom:0;border-radius:7px;background:linear-gradient(90deg,#22c55e,#16a34a)}
  .pc-fill.vm{background:linear-gradient(90deg,#f87171,#dc2626)}
  .pc-tick{position:absolute;top:0;bottom:0;width:2px;background:rgba(0,0,0,.45)}
  .pc-proj{position:absolute;top:0;bottom:0;width:0;border-left:2px dashed currentColor;opacity:.6}
  .pc-faixas{display:flex;gap:6px;flex-wrap:wrap;margin-bottom:8px}
  .pc-faixas span{font-size:11.5px;font-weight:700;border-radius:8px;padding:3px 9px;background:rgba(127,127,127,.14)}
  .pc-faixas span.ok{background:#dcfce7;color:#166534}
  .pc-falta{font-size:13px;font-weight:700;margin:2px 0 10px}
  .pc .pc-falta b{display:inline;font-size:15px;margin:0}
  .pc .pc-faixas span,.pc .pc-mini span{margin:0}.pc .pc-selo{margin:0 0 0 auto}
  .pc-mini{display:grid;grid-template-columns:repeat(3,1fr);gap:8px;margin-top:10px}
  .pc-mini div{background:rgba(127,127,127,.12);border-radius:10px;padding:8px 10px}
  .pc-mini span{display:block;font-size:10.5px;text-transform:uppercase;letter-spacing:.3px;font-weight:700;opacity:.65}
  .pc-mini b{display:block;font-size:17px;font-weight:800}
  @media(min-width:1000px){.pc-mini b{font-size:24px}.pc-mini span{font-size:11.5px}.pc-mini small{font-size:12px}}
  @keyframes pisca-mega{50%{opacity:.25}}@media (prefers-reduced-motion:reduce){.pc-num.rx,.pc-nv.rx{animation:none!important}}
  .pc-num.vm{color:#DC2626}.pc-num.vd{color:#16A34A}.pc-num.az{color:#2563EB}.pc-num.rx{color:#FF1493;animation:pisca-mega 1s steps(1,end) infinite}
  .pc-nv{font-size:12px;font-weight:800}.pc-nv.vm{color:#DC2626}.pc-nv.vd{color:#16A34A}.pc-nv.az{color:#2563EB}.pc-nv.rx{color:#FF1493;animation:pisca-mega 1s steps(1,end) infinite}
  .pc-mini small{font-size:11px;opacity:.7}`;
  let pronto = false;
  const N = v => Math.round(Number(v || 0)).toLocaleString("pt-BR");

  window.cartaoPneus = function (o) {
    if (!pronto) { const st = document.createElement("style"); st.textContent = css; document.head.appendChild(st); pronto = true; }
    const q = Number(o.mes || 0), mp = o.metas, duP = o.duPass || 0, duT = o.duTotal || 0;
    const media = duP ? q / duP : 0, proj = duP ? Math.round(q / duP * duT) : 0;
    const ic = o.icone || "";
    const mini = `<div class="pc-mini">
      <div><span>Hoje</span><b>${o.hoje == null ? "…" : N(o.hoje)}</b><small>pneus</small></div>
      <div><span>Por dia útil</span><b>${N(media)}</b><small>média do mês</small></div>
      <div><span>No ritmo de hoje</span><b>${N(proj)}</b><small>${mp ? faixaTxt(proj, mp) : "fecha o mês com"}</small></div></div>`;
    if (!mp || !mp.m) {
      return `<div class="pc ${o.classe || ""}"><div class="pc-top"><div><div class="pc-tit">${ic} Pneus no mês</div><div class="pc-num">${N(q)}<small>${o.vendas != null ? "em " + N(o.vendas) + " vendas" : ""}</small></div></div></div>${mini}</div>`;
    }
    const topo = Math.max(mp.g || mp.s || mp.m, q, proj) * 1.02;
    const P = v => Math.min(100, v / topo * 100);
    const pct = q / mp.m * 100, noRitmo = o.desejado == null || Math.round(pct) >= o.desejado;
    const selo = q >= mp.g && mp.g ? ["g", "🏆 Mega batida"] : q >= mp.s && mp.s ? ["s", "⭐ Super batida"] : q >= mp.m ? ["m", "✅ Meta batida"] : [noRitmo ? "m" : "n", Math.round(pct) + "% da Meta" + (o.desejado != null ? " · desejado " + o.desejado + "%" : "")];   // TI, 18/12/2026: verde no ritmo, vermelho abaixo
    const prox = q < mp.m ? ["Meta", mp.m] : q < mp.s ? ["Super", mp.s] : q < mp.g ? ["Mega", mp.g] : null;
    const falta = prox ? `Faltam <b>${N(prox[1] - q)}</b> pneus para a <b>${prox[0]}</b>` + (duT - duP > 0 ? ` · ${N((prox[1] - q) / Math.max(1, duT - duP + (o.hoje != null ? 1 : 0)))} por dia útil` : "") : "Bateu a Mega! 🎉 Tudo o que vier agora é extra.";
    const zonas = `<div class="z z1" style="width:${P(mp.m)}%"></div><div class="z z2" style="width:${P(mp.s) - P(mp.m)}%"></div><div class="z z3" style="width:${100 - P(mp.s)}%"></div>`;
    const F = [["✅ Meta", mp.m], ["⭐ Super", mp.s], ["🏆 Mega", mp.g]].filter(x => x[1]);
    const ticks = F.map(([, v]) => `<i class="pc-tick" style="left:${P(v)}%"></i>`).join("");
    const faixas = F.map(([n, v]) => `<span class="${q >= v ? "ok" : ""}" title="${q >= v ? "já batida" : "faltam " + N(v - q)}">${n} ${N(v)}${q >= v ? " ✓" : ""}</span>`).join("");
    return `<div class="pc ${o.classe || ""}"><div class="pc-top"><div><div class="pc-tit">${ic} Pneus no mês</div>
        <div class="pc-num ${o.nivel || ""}">${N(q)}<small>${o.vendas != null ? "em " + N(o.vendas) + " vendas" : ""}</small></div>${o.nivelTxt ? `<div class="pc-nv ${o.nivel}">● ${o.nivelTxt}</div>` : ""}</div>
        <span class="pc-selo ${selo[0]}">${selo[1]}</span></div>
      <div class="pc-bar" title="Cinza: até a Meta · azul: até a Super · amarelo: até a Mega · tracejado: onde fecha no ritmo de hoje">${zonas}
        <div class="pc-fill ${noRitmo ? "" : "vm"}" style="width:${P(q)}%"></div>${ticks}${proj > q ? `<div class="pc-proj" style="left:${P(proj)}%"></div>` : ""}</div>
      <div class="pc-faixas">${faixas}</div>
      <div class="pc-falta">${falta}</div>${mini}</div>`;
  };
  function faixaTxt(v, mp) { return v >= mp.g && mp.g ? "🏆 fecha na Mega" : v >= mp.s && mp.s ? "⭐ fecha na Super" : v >= mp.m ? "✅ fecha na Meta" : "abaixo da Meta"; }
})();
