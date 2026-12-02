/* atualizacao.js · Linha no topo dos painéis (Televendas, Varejo, Atacado) com a situação das atualizações (TI, 02/12/2026):
     🕒 Última atualização: hoje às 10:52 · ⏭ Próxima: por volta de 11:55 · ✅ Atualizado | 🔄 Atualizando agora… | ⚠️ Atualização com problema
   Os robôs anotam começo, fim e se deu certo em paginas_atualizacao (SQL 41; marcar_atualizacao.py no sync-televendas.yml).
   Sem o SQL 41, usa só o horário dos dados da página. Se der problema, a página continua com os números de antes.
   Quando uma rodada nova termina, a página busca os números sozinha (sem F5).
   Uso: <script src="/atualizacao.js" data-sistema="televendas" data-depois="#page-meta" data-recarregar="carregar" defer>
   (data-dentro="#abas-resultados" põe à direita das abas; data-rota="varejo" mostra só em /resultados#varejo)
   e, ao desenhar os dados, window.FOX_ATU_ULTIMA = iso (o horário mais novo dos dados) + window.FoxAtu && FoxAtu.marcar(). */
(function () {
  const PVH = -4;   // Porto Velho, sem horário de verão
  const css = `
  .fxa{display:flex;flex-wrap:wrap;align-items:center;gap:6px 12px;margin:6px 0 2px;font-size:12.5px;color:var(--fx-tx2,#4b5563)}
  .fxa b{color:var(--fx-tx,#111827);font-weight:700}
  .fxa .sl{border-radius:99px;padding:2px 10px;font-weight:700;font-size:12px;white-space:nowrap}
  .fxa .ok{background:var(--fx-okbg,#dcfce7);color:var(--fx-oktx,#166534)}
  .fxa .and{background:var(--fx-inbg,#dbeafe);color:var(--fx-intx,#1e40af)}
  .fxa .pb{background:var(--fx-avbg,#fef3c7);color:var(--fx-avtx,#92400e)}
  .fxa.dentro{margin:0 0 0 auto;flex-direction:column;align-items:flex-end;gap:3px;font-size:12px;font-family:'Inter',system-ui,sans-serif}
  #abas-resultados .fxa span{background:none;border:0;padding:0;opacity:1;cursor:auto;font-size:12px;font-weight:500;border-radius:0;color:inherit}
  #abas-resultados .fxa .linha1{display:flex;gap:10px;flex-wrap:wrap;justify-content:flex-end}
  #abas-resultados .fxa span.sl{border-radius:99px;padding:2px 10px;font-weight:700}
  #abas-resultados .fxa span.ok{background:var(--fx-okbg,#dcfce7);color:var(--fx-oktx,#166534)}
  #abas-resultados .fxa span.and{background:var(--fx-inbg,#dbeafe);color:var(--fx-intx,#1e40af)}
  #abas-resultados .fxa span.pb{background:var(--fx-avbg,#fef3c7);color:var(--fx-avtx,#92400e)}
  .fxa .and i{display:inline-block;animation:fxa-gira 1.2s linear infinite;font-style:normal}
  @keyframes fxa-gira{to{transform:rotate(360deg)}}`;
  let cfg = null, ultimaPagina = "", linha = null, visto = null, carregando = false, ultimoR = null;

  // ── horário (sempre em Porto Velho) ──
  const pvh = ms => new Date(ms + PVH * 36e5);                    // usar getUTC* no resultado
  const hm = d => String(d.getUTCHours()).padStart(2, "0") + ":" + String(d.getUTCMinutes()).padStart(2, "0");
  const diaKey = d => d.toISOString().slice(0, 10);
  function quando(iso) {
    if (!iso) return "";
    const d = pvh(new Date(iso).getTime()), h = pvh(Date.now());
    const ontem = pvh(Date.now() - 864e5);
    if (diaKey(d) === diaKey(h)) return "hoje às " + hm(d);
    if (diaKey(d) === diaKey(ontem)) return "ontem às " + hm(d);
    return String(d.getUTCDate()).padStart(2, "0") + "/" + String(d.getUTCMonth() + 1).padStart(2, "0") + " às " + hm(d);
  }
  // Rodadas: seg–sex 7h45 … 17h45, sáb 7h45 … 11h45 (disparo aos :45). Pronta ≈ :55 (a das 7h45 lê o mês inteiro: ≈ 8h05).
  function rodadasDoDia(base) {                                   // base = meia-noite PVH (em ms UTC "deslocado")
    const dow = new Date(base).getUTCDay(), out = [];
    const ult = dow >= 1 && dow <= 5 ? 17 : dow === 6 ? 11 : -1;
    for (let h = 7; h <= ult; h++) out.push({inicio: base + (h * 60 + 45) * 6e4, pronta: base + (h * 60 + 45 + (h === 7 ? 20 : 10)) * 6e4});
    return out;
  }
  function rodadas() {                                            // de ontem até daqui a 3 dias, em ms "PVH deslocado"
    const agora = pvh(Date.now()), m0 = Date.UTC(agora.getUTCFullYear(), agora.getUTCMonth(), agora.getUTCDate());
    let out = [];
    for (let i = -1; i <= 3; i++) out = out.concat(rodadasDoDia(m0 + i * 864e5));
    return out;
  }
  const real = msPvh => msPvh - PVH * 36e5;                       // "PVH deslocado" → instante real

  function textoProxima() {
    const agora = Date.now(), r = rodadas().find(x => real(x.pronta) > agora);
    if (!r) return "";
    const d = new Date(r.pronta), hoje = pvh(agora);
    const dia = diaKey(d) === diaKey(hoje) ? "" : diaKey(d) === diaKey(pvh(agora + 864e5)) ? "amanhã " : ["domingo", "segunda", "terça", "quarta", "quinta", "sexta", "sábado"][d.getUTCDay()] + " ";
    return `${dia}por volta de ${hm(d)}`;
  }
  // Última rodada que já devia ter terminado (com 25 min de folga), para ver se atrasou
  function rodadaEsperada() {
    const agora = Date.now();
    return rodadas().filter(x => real(x.inicio) + 25 * 6e4 < agora && agora - real(x.inicio) < 3 * 36e5).pop() || null;
  }

  function estado(r) {
    const ultima = [r && r.ultima_ok, ultimaPagina].filter(Boolean).sort().pop() || "";
    const agora = Date.now();
    if (r && r.inicio && (!r.fim || r.inicio > r.fim) && agora - new Date(r.inicio).getTime() < 45 * 6e4)
      return {ultima, cls: "and", txt: '<i>🔄</i> Atualizando agora… os números mudam sozinhos ao terminar'};
    if (r && r.ok === false && (!r.ultima_ok || r.fim > r.ultima_ok))
      return {ultima, cls: "pb", txt: "⚠️ Atualização com problema · mostrando os números da última que deu certo"};
    const esp = rodadaEsperada();
    const ref = r ? (r.inicio || "") : "";   // sem o SQL 41 não dá para saber se atrasou
    if (esp && ref && new Date(ref).getTime() < real(esp.inicio) - 5 * 6e4)
      return {ultima, cls: "pb", txt: `⚠️ Atualização atrasada (a das ${hm(new Date(esp.inicio))} não chegou) · mostrando os números de antes`};
    return {ultima, cls: "ok", txt: "✅ Atualizado"};
  }

  function desenhar(r) {
    if (!linha) return;
    const e = estado(r), prox = textoProxima();
    const a = `<span>🕒 Última atualização: <b>${e.ultima ? quando(e.ultima) : "aguardando"}</b></span>` +
      (prox ? `<span>⏭ Próxima: <b>${prox}</b></span>` : "");
    linha.innerHTML = (linha.classList.contains("dentro") ? `<div class="linha1">${a}</div>` : a) + `<span class="sl ${e.cls}">${e.txt}</span>`;
  }

  async function lerSituacao() {
    const URL_ = typeof SB_URL !== "undefined" ? SB_URL : (typeof SUPA_URL !== "undefined" ? SUPA_URL : "");
    const KEY_ = typeof SB_KEY !== "undefined" ? SB_KEY : (typeof SUPA_KEY !== "undefined" ? SUPA_KEY : "");
    if (!URL_ || !KEY_) return null;
    try {
      const r = await fetch(`${URL_}/rest/v1/paginas_atualizacao?select=*&sistema=eq.${encodeURIComponent(cfg.sistema)}`,
                            {headers: {apikey: KEY_, Authorization: `Bearer ${KEY_}`}});
      if (!r.ok) return null;                                     // sem o SQL 41: só o horário da página
      return (await r.json())[0] || null;
    } catch (e) { return null; }
  }

  async function ciclo() {
    const r = await lerSituacao();
    if (r && r.ultima_ok) {
      if (visto && r.ultima_ok > visto && cfg.recarregar && !carregando) {   // rodada nova terminou: busca os números
        carregando = true;
        try { await cfg.recarregar(); } catch (e) {} finally { carregando = false; }
      }
      visto = r.ultima_ok;
    }
    ultimoR = r;
    desenhar(r);
  }

  window.FoxAtu = {
    iniciar(o) {
      if (cfg) return;
      cfg = o;
      const st = document.createElement("style"); st.textContent = css; document.head.appendChild(st);
      linha = document.createElement("div"); linha.className = "fxa"; linha.id = "fx-atualizacao";
      if (o.dentro) { linha.classList.add("dentro"); o.dentro.appendChild(linha); }
      else if (o.depoisDe && o.depoisDe.parentNode) o.depoisDe.parentNode.insertBefore(linha, o.depoisDe.nextSibling);
      if (o.rota) {   // só numa aba da página (ex.: /resultados#varejo)
        const ver = () => { linha.style.display = location.hash.replace("#", "") === o.rota ? "" : "none"; };
        window.addEventListener("hashchange", ver); ver();
      }
      if (window.FOX_ATU_ULTIMA) ultimaPagina = window.FOX_ATU_ULTIMA;
      ciclo();
      setInterval(ciclo, 60 * 1000);                              // a cada minuto (só uma linha pequena do banco)
    },
    marcar(iso) {
      iso = iso || window.FOX_ATU_ULTIMA || "";
      if (iso && iso > ultimaPagina) ultimaPagina = iso;
      desenhar(ultimoR);
    },
    _t: {estado, textoProxima, rodadas, quando}
  };
  // Liga sozinho pelos data- do próprio <script>
  const eu = document.currentScript;
  function ligar() {
    if (!eu || !eu.dataset.sistema) return;
    const dentro = eu.dataset.dentro && document.querySelector(eu.dataset.dentro);
    const alvo = document.querySelector(eu.dataset.depois || "h1");
    const fn = eu.dataset.recarregar;
    window.FoxAtu.iniciar({sistema: eu.dataset.sistema, depoisDe: alvo, dentro, rota: eu.dataset.rota,
                           recarregar: fn ? () => (typeof window[fn] === "function" ? window[fn](true) : null) : null});
  }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", ligar); else ligar();
})();
