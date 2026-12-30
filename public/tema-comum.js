/* ═════════════════════════════════════════════════════════════════════════
   Paleta de cores ÚNICA para todos os sistemas (FOXNET, Ligações e os próximos).
   · Quem nunca escolheu: cada página fica com a cara de sempre (o seu padrão).
   · Escolheu em qualquer página: vale em todas (decisão do TI).
   Guardado no navegador (localStorage "fox_tema"): {modo, cor, em} ou {padrao: true, em}.
   O FOXNET (foxnet-intranet.vercel.app) e os sistemas (fox-descontos.vercel.app) são endereços
   diferentes e o navegador não deixa um ler a memória do outro: por isso, ao passar de um para o
   outro, a escolha vai junto no endereço (?tema=...) e a mais nova vale.
   Abas abertas ao mesmo tempo se atualizam sozinhas.
   ═════════════════════════════════════════════════════════════════════════ */
(function () {
  "use strict";
  const CHAVE = "fox_tema";
  const MODOS = /^(claro|escuro|dispositivo)$/;
  const valido = t => !!t && (t.padrao === true || (MODOS.test(t.modo) && /^#[0-9A-F]{6}$/i.test(t.cor || "")));
  const guardar = t => { try { localStorage.setItem(CHAVE, JSON.stringify(t)); } catch (e) {} };

  function lerBruto() {
    try { const t = JSON.parse(localStorage.getItem(CHAVE) || "null"); if (valido(t)) return t; } catch (e) {}
    // Escolha feita antes de a paleta ser única (só nas Ligações ou só no FOXNET): aproveita
    for (const k of ["lig_tema", "foxnet_tema"]) {
      try { const t = JSON.parse(localStorage.getItem(k) || "null"); if (valido(t)) { const n = {modo: t.modo, cor: t.cor.toUpperCase(), em: 1}; guardar(n); return n; } } catch (e) {}
    }
    return null;
  }

  // Veio do outro endereço com ?tema=escuro.CC1F1F.1732400000000 (ou ?tema=padrao.1732400000000)
  try {
    const u = new URL(location.href), p = u.searchParams.get("tema");
    if (p !== null) {
      const [a, b, c] = p.split(".");
      const recebido = a === "padrao" ? {padrao: true, em: Number(b) || 0} : {modo: a, cor: "#" + String(b || "").toUpperCase(), em: Number(c) || 0};
      const atual = lerBruto();
      if (valido(recebido) && (!atual || (recebido.em || 0) > (atual.em || 0))) guardar(recebido);
      u.searchParams.delete("tema");
      history.replaceState(history.state, "", u.pathname + (u.searchParams.toString() ? "?" + u.searchParams : "") + u.hash);
    }
  } catch (e) {}

  const ouvintes = [];
  const avisar = () => { const t = FoxTema.get(); ouvintes.forEach(f => { try { f(t); } catch (e) {} }); };
  window.FoxTema = {
    // Escolha da pessoa ({modo, cor}) ou null = "use o padrão desta página"
    get() { const t = lerBruto(); return t && !t.padrao ? {modo: t.modo, cor: t.cor} : null; },
    set(modo, cor) { guardar({modo, cor: String(cor).toUpperCase(), em: Date.now()}); avisar(); },
    padrao() { guardar({padrao: true, em: Date.now()}); avisar(); },
    onChange(f) { ouvintes.push(f); },
    // Endereço para o outro domínio levando a escolha junto
    link(url) {
      const t = lerBruto(); if (!t) return url;
      const v = t.padrao ? "padrao." + (t.em || 0) : t.modo + "." + t.cor.replace("#", "") + "." + (t.em || 0);
      return url + (url.includes("?") ? "&" : "?") + "tema=" + v;
    },
    // O FOXNET roda no endereço da intranet: os sistemas abrem no outro endereço
    noDominioIntranet: () => /^foxnet[.-]/i.test(location.hostname),
    // Quem entrou como admin em qualquer sistema: o FOXNET deste navegador mostra o botão 🩺 Monitor.
    // A intranet é outro endereço: a marca vai junto no link da raposa (?monitor=1).
    admin() { try { localStorage.setItem("fox_monitor", "1"); } catch (e) {} },
    ehAdminAqui() { try { return localStorage.getItem("fox_monitor") === "1"; } catch (e) { return false; } },
  };
  window.addEventListener("storage", e => { if (e.key === CHAVE) avisar(); });

  // ── Limite de tentativas de login (todas as telas de login) — decisão do TI ──
  // 5 senhas erradas seguidas no mesmo e-mail → espera de 5 min; se errar de novo: 15 min, depois 30 min.
  // Guardado neste navegador. No servidor, o Supabase também limita as tentativas por internet
  // (todos de uma loja saem pela mesma internet, por isso lá o limite não é baixo).
  const TENT = "fox_login_tentativas", MAX = 5, ESPERA = [5, 15, 30];
  const lerT = () => { try { return JSON.parse(localStorage.getItem(TENT) || "{}"); } catch (e) { return {}; } };
  const gravarT = t => { try { localStorage.setItem(TENT, JSON.stringify(t)); } catch (e) {} };
  // ── Senha provisória → a pessoa cria a própria senha (TI, 02/12/2026; SQL 43) ──
  // Quando o admin define uma senha com "pedir para trocar", perfis.trocar_senha = true: logo depois de entrar, em QUALQUER
  // tela de login, aparece esta janela. Só fecha depois de criar a senha nova (8 letras ou mais, diferente da provisória e do e-mail).
  function janelaTroca(cli, email, provisoria) {
    return new Promise(resolve => {
      const css = `.fxt-f{position:fixed;inset:0;background:rgba(0,0,0,.62);z-index:9999;display:flex;align-items:center;justify-content:center;padding:16px}
      .fxt-c{background:#fff;color:#111827;border-radius:14px;max-width:400px;width:100%;padding:24px 22px;font-family:'Inter',system-ui,sans-serif;box-shadow:0 18px 50px rgba(0,0,0,.35)}
      .fxt-c h3{margin:0 0 6px;font-size:18px}.fxt-c p{margin:0 0 14px;font-size:13px;color:#4b5563;line-height:1.45}
      .fxt-c label{display:block;font-size:12px;font-weight:700;margin:10px 0 4px;color:#374151}
      .fxt-c input{width:100%;box-sizing:border-box;border:1px solid #d1d5db;border-radius:8px;padding:10px 11px;font-size:14px}
      .fxt-c .fxt-v{font-size:12px;color:#6b7280;margin-top:6px;cursor:pointer;user-select:none}
      .fxt-c button{margin-top:16px;width:100%;background:#CC1F1F;color:#fff;border:0;border-radius:9px;padding:11px;font-size:14px;font-weight:700;cursor:pointer}
      .fxt-c button:disabled{opacity:.6;cursor:wait}.fxt-e{color:#b91c1c;font-size:13px;margin-top:10px;min-height:18px}`;
      const st = document.createElement("style"); st.textContent = css; document.head.appendChild(st);
      const f = document.createElement("div"); f.className = "fxt-f";
      f.innerHTML = `<div class="fxt-c" role="dialog" aria-modal="true">
        <h3>🔐 Crie a sua senha</h3>
        <p>Você entrou com uma <b>senha provisória</b>. Crie agora a sua senha pessoal: é ela que você vai usar daqui para frente em todos os sistemas da Fox.</p>
        <label>Senha nova (8 letras ou números, ou mais)</label><input type="password" id="fxt-a" autocomplete="new-password">
        <label>Repita a senha nova</label><input type="password" id="fxt-b" autocomplete="new-password">
        <div class="fxt-v" id="fxt-ver">👁 mostrar a senha</div>
        <div class="fxt-e" id="fxt-e"></div>
        <button id="fxt-ok">Salvar minha senha</button></div>`;
      document.body.appendChild(f);
      const $ = id => f.querySelector("#" + id), err = m => { $("fxt-e").textContent = m; };
      setTimeout(() => $("fxt-a").focus(), 50);
      $("fxt-ver").onclick = () => { const t = $("fxt-a").type === "password" ? "text" : "password"; $("fxt-a").type = t; $("fxt-b").type = t;
        $("fxt-ver").textContent = t === "text" ? "🙈 esconder a senha" : "👁 mostrar a senha"; };
      const salvar = async () => {
        const a = $("fxt-a").value, b = $("fxt-b").value;
        if (a.length < 8) return err("A senha precisa ter pelo menos 8 letras ou números.");
        if (a !== b) return err("As duas senhas não são iguais.");
        if (a === provisoria) return err("Use uma senha diferente da provisória.");
        if (email && a.toLowerCase() === email.toLowerCase()) return err("A senha não pode ser o seu e-mail.");
        $("fxt-ok").disabled = true; err("");
        const { error } = await cli.auth.updateUser({ password: a });
        if (error) { $("fxt-ok").disabled = false; return err("Não consegui salvar: " + (error.message || "tente de novo")); }
        try { await cli.rpc("senha_trocada"); } catch (e) {}
        f.remove(); st.remove(); resolve(true);
      };
      $("fxt-ok").onclick = salvar;
      f.addEventListener("keydown", e => { if (e.key === "Enter") salvar(); });
    });
  }

  window.FoxLogin = {
    async exigirTroca(cli, user, provisoria) {
      if (!user || !cli || !cli.from) return false;
      const { data } = await cli.from("perfis").select("trocar_senha,email").eq("id", user.id).maybeSingle();
      if (!data || !data.trocar_senha) return false;
      return janelaTroca(cli, data.email || user.email, provisoria);
    },
    // Igual a cli.auth.signInWithPassword({email, password}); o erro traz "mensagem" pronta para a tela
    async entrar(cli, cred) {
      const email = String((cred && cred.email) || "").trim().toLowerCase(), t = lerT(), e = t[email] || {n: 0, b: 0, ate: 0};
      if (e.ate > Date.now()) {
        const min = Math.ceil((e.ate - Date.now()) / 60000);
        return {data: {}, error: {message: "travado", travado: true,
          mensagem: `Muitas tentativas erradas. Por segurança, espere ${min} minuto${min > 1 ? "s" : ""} e tente de novo. Esqueceu a senha? Fale com o TI.`}};
      }
      const r = await cli.auth.signInWithPassword(cred);
      if (!r.error) {
        delete t[email]; gravarT(t);
        // Senha provisória (definida pelo admin no /admin, SQL 43): cria a própria senha antes de entrar
        try { await this.exigirTroca(cli, r.data && r.data.user, String(cred.password || "")); } catch (e) {}
        return r;
      }
      const st = r.error.status, msg = String(r.error.message || "");
      if (st === 429 || /rate limit|too many/i.test(msg)) {
        r.error.mensagem = "Muitas tentativas nesta internet. Espere alguns minutos e tente de novo.";
        return r;
      }
      if (st === 400 || /invalid login|credentials/i.test(msg)) {
        e.n++;
        if (e.n >= MAX) { e.ate = Date.now() + ESPERA[Math.min(e.b, ESPERA.length - 1)] * 60000; e.b++; e.n = 0;
          r.error.mensagem = `Senha errada ${MAX} vezes. Por segurança, este e-mail ficou travado por ${ESPERA[Math.min(e.b - 1, ESPERA.length - 1)]} minutos. Esqueceu a senha? Fale com o TI.`; }
        else r.error.mensagem = "E-mail ou senha incorretos." + (MAX - e.n <= 2 ? ` Atenção: mais ${MAX - e.n} tentativa${MAX - e.n > 1 ? "s" : ""} errada${MAX - e.n > 1 ? "s" : ""} e o acesso fica travado por alguns minutos.` : "");
        t[email] = e; gravarT(t);
      }
      return r;
    },
  };

  // ── A raposa (logo) de qualquer sistema volta para a intranet (FOXNET) — decisão do TI ──
  // Vale em todas as telas que carregam este arquivo, inclusive nas telas de login. No próprio FOXNET a
  // raposa já leva ao início, então ali não muda nada. Leva a cor escolhida junto (endereços diferentes).
  const noFoxnet = /^foxnet[.-]/i.test(location.hostname) || /^\/foxnet(\/|$)/.test(location.pathname);
  if (!noFoxnet) {
    const RAPOSA = 'img[src$="/logo-fox.png"], .header .logo';
    const destino = () => (location.hostname === "fox-descontos.vercel.app" || /^(carteira-fox-truck|carteira-fox-atacado|fox-resultados)[.-]/i.test(location.hostname))
      ? FoxTema.link("https://foxnet-intranet.vercel.app/" + (FoxTema.ehAdminAqui() ? "?monitor=1" : ""))
      : "/foxnet/";                                      // links de teste e computador local: o FOXNET do mesmo endereço
    const st = document.createElement("style");
    st.textContent = `${RAPOSA}{cursor:pointer}`;
    (document.head || document.documentElement).appendChild(st);
    document.addEventListener("click", e => {
      const r = e.target && e.target.closest && e.target.closest(RAPOSA);
      if (!r) return;
      e.preventDefault(); e.stopPropagation();
      if (e.ctrlKey || e.metaKey) window.open(destino(), "_blank"); else location.href = destino();
    }, true);
    const titulo = () => document.querySelectorAll(RAPOSA).forEach(el => { if (!el.title) el.title = "Voltar para a intranet (FOXNET)"; });
    if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", titulo); else titulo();
    setTimeout(titulo, 2500);                              // telas que aparecem depois (App, login)
  }
  // ── 🟢 Último uso e online (TI, 20/12/2026; SQL 78) ──
  // Com a pessoa logada e a tela à vista, avisa o banco a cada 1 minuto: quem, a hora e o nome da tela (nada de cliente).
  // O admin vê em /admin/acessos: "Último uso" e 🟢 online (aviso há menos de 3 minutos). Sem o SQL 78, para sozinho.
  (function () {
    const URL_SB = "https://dxwkiaxpygibzmwzvcuz.supabase.co";
    const CHAVE_PUB = "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJzdXBhYmFzZSIsInJlZiI6ImR4d2tpYXhweWdpYnptd3p2Y3V6Iiwicm9sZSI6ImFub24iLCJpYXQiOjE3NzczMTE3NzcsImV4cCI6MjA5Mjg4Nzc3N30.mVbUlLaRCI5OMf539Ehjt-XpfAY-wjr7_WCzPsgVvp0";   // chave pública (anon), a mesma das páginas
    const TELAS = [[/^\/(descontos)?$|index\.html/, "App de descontos"], [/cadastrardescontos/, "Cadastrar desconto"], [/consulta/, "Consulta"],
      [/ligacoes/, "Ligações das lojas"], [/carteira-truck/, "Carteira Truck"], [/carteira-atacado/, "Carteira Atacado"], [/televendas/, "Televendas"], [/resultados/, "Resultados"],
      [/atacado/, "Atacado"], [/cotacao/, "Cotação rápida"], [/precos/, "Preços e estoque"], [/mercado/, "Análise de mercado"],
      [/monitor/, "Monitor"], [/acessos/, "Acessos"], [/admin/, "Administração"], [/foxnet/, "FOXNET"]];
    const tela = () => { const c = location.pathname; if (/^foxnet[.-]/i.test(location.hostname) && !/admin/.test(c)) return "FOXNET"; if (/^carteira-fox-truck[.-]/i.test(location.hostname)) return "Carteira Truck"; if (/^carteira-fox-atacado[.-]/i.test(location.hostname)) return "Carteira Atacado"; if (/^fox-resultados[.-]/i.test(location.hostname) && c === "/") return "Resultados"; const t = TELAS.find(x => x[0].test(c)); return t ? t[1] : (document.title || c).slice(0, 60); };
    const token = () => {
      try { const s = JSON.parse(localStorage.getItem("foxnet-auth") || "null");
        if (s && s.access_token && (!s.expires_at || s.expires_at * 1000 > Date.now() + 5000)) return s.access_token; } catch (e) {}
      return null;
    };
    let ult = 0, parado = false;
    async function sinal() {
      if (parado || document.hidden) return;
      const t = token(); if (!t || Date.now() - ult < 50000) return;
      ult = Date.now();
      try {
        const r = await fetch(URL_SB + "/rest/v1/rpc/registrar_uso", {method: "POST",
          headers: {apikey: CHAVE_PUB, Authorization: "Bearer " + t, "Content-Type": "application/json"}, body: JSON.stringify({p_tela: tela()})});
        if (r.status === 404) parado = true;   // SQL 78 ainda não rodou
      } catch (e) {}
    }
    setInterval(sinal, 60000);
    document.addEventListener("visibilitychange", () => { if (!document.hidden) sinal(); });
    setTimeout(sinal, 4000);
  })();
})();
