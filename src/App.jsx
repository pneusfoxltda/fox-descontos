import { useState, useEffect, useMemo, useRef } from "react";
import { sb, tokenAtual, clienteAvulso, papelLegado, carregarPerfil, NIVEIS } from "./supabase.js";
// ── Supabase Client ──────────────────────────────────────────────
const SUPA_URL = "https://dxwkiaxpygibzmwzvcuz.supabase.co";
const SUPA_KEY = "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJzdXBhYmFzZSIsInJlZiI6ImR4d2tpYXhweWdpYnptd3p2Y3V6Iiwicm9sZSI6ImFub24iLCJpYXQiOjE3NzczMTE3NzcsImV4cCI6MjA5Mjg4Nzc3N30.mVbUlLaRCI5OMf539Ehjt-XpfAY-wjr7_WCzPsgVvp0";
const supa = {
  async from(table) {
    const base = SUPA_URL + "/rest/v1/" + table;
    const headers = {
      "apikey": SUPA_KEY,
      "Authorization": "Bearer " + tokenAtual(),
      "Content-Type": "application/json",
      "Prefer": "return=representation"
    };
    return {
      async select(cols="*") {
        // O banco entrega no máximo 1000 linhas por vez: busca em partes até acabar
        // (sem isso, passando de 1000 descontos o App mostraria só os 1000 primeiros, sem avisar).
        const ordem = /(^|,)\s*id\s*(,|$)/.test(cols) ? "&order=id.asc" : "";
        const linhas = [];
        for (let de = 0; ; de += 1000) {
          const r = await fetch(base + "?select=" + cols + ordem + "&limit=1000&offset=" + de, { headers });
          if (!r.ok) return { data: linhas.length ? linhas : null, error: "erro" };
          const parte = await r.json();
          linhas.push(...parte);
          if (parte.length < 1000) break;
        }
        return { data: linhas, error: null };
      },
      async insert(obj) {
        const h = {...headers, "Prefer":"return=minimal"};
        const r = await fetch(base, { method:"POST", headers:h, body: JSON.stringify(obj) });
        if(!r.ok){ const e=await r.text(); return {data:null,error:e}; }
        return { data:null, error:null };
      },
      async update(obj, match) {
        // Use RPC instead of PATCH to avoid CORS preflight issues
        const table = base.split("/").pop();
        const rpcName = table==="descontos"?"update_desconto":table==="usuarios"?"update_usuario":null;
        if(rpcName){
          const body = table==="descontos"
            ? {p_numero:match.numero,p_tipo:match.tipo,p_fields:obj}
            : {p_email:match.email,p_fields:obj};
          const rpcHeaders={"apikey":SUPA_KEY,"Authorization":"Bearer "+tokenAtual(),"Content-Type":"application/json"};
          const r = await fetch(SUPA_URL+"/rest/v1/rpc/"+rpcName,{method:"POST",headers:rpcHeaders,body:JSON.stringify(body)});
          if(!r.ok){const e=await r.text();return{data:null,error:e};}
          return{data:null,error:null};
        }
        // fallback para PATCH
        const q = Object.entries(match).map(([k,v])=>k+"=eq."+encodeURIComponent(v)).join("&");
        const r = await fetch(base+"?"+q, { method:"PATCH", headers, body: JSON.stringify(obj) });
        if(!r.ok){ const e=await r.text(); return {data:null,error:e}; }
        const txt=await r.text();
        return { data:txt?JSON.parse(txt):null, error:null };
      },
      async delete(match) {
        const q = Object.entries(match).map(([k,v])=>k+"=eq."+encodeURIComponent(v)).join("&");
        const r = await fetch(base+"?"+q, { method:"DELETE", headers });
        return { error: r.ok ? null : "erro" };
      }
    };
  }
};
const LOJAS=["CAUTO/MATRIZ PVH","CAUTO ARIQUEMES","CAUTO JIPARANA","CAUTO CACOAL","CAUTO VILHENA","PARINTINS - MANAUS","XAPURI - RIO BRANCO"];
// Lojas das "Ligações das lojas" (nomes iguais ao Estabelecimento do Movere/Analytics)
const LOJAS_LIGACOES=["MATRIZ","C.AUTO PVH","ARIQUEMES","JI-PARANA","CACOAL","C.AUTO VLH","PARINTINS","XAPURI"];
const SEGS=["Liso","A/T","A/T+","T/A","CARGA","LISO MISTO"];
const VENDEDORES=["Clebe Higa","Kessya Marques","Ana Clara","Sabrina Duarte"];
const PGTO=["À vista","2x no cartão","3x no cartão","4x no cartão","5x no cartão","6x no cartão","7x no cartão","8x no cartão","9x no cartão","10x no cartão","11x no cartão","12x no cartão","13x no cartão","14x no cartão"];
const FOTOS_VENDEDORES={
  "Ana Clara":"data:image/jpeg;base64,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",
  "Kessya Marques":"data:image/jpeg;base64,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",
  "Clebe Higa":"data:image/jpeg;base64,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",
  "Sabrina Duarte":"data:image/jpeg;base64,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",
};
const CONCORRENTES_PADRAO=["Atacado Pneus","GBIM Pneus","Bono Pneus","Camargo Pneus","Espantalho","GP Pneus","Iccap Randon","JK Pneus","Japurá","Morena Pneus","Muniz","Pemaza","Pneu Fácil","Pneu Paulista","Queiroz Pneus","Rei dos Pneus","Rondobras","Shopping dos Pneus","Toyota","Vip Pneus"];
// Cores do App: variáveis da paleta (🎨, public/paleta.js) com a cor de sempre como padrão.
const RED="var(--fx-ac,#CC1F1F)",CARD="var(--fx-s1,#1C1C1C)",TEXT="var(--fx-tx,#F0F0F0)",MUTED="var(--fx-tx3,#888)",BORDER="var(--fx-bd,#2E2E2E)",AMBER="#E0A820",BLUE="#6090E0",GREEN="#4CAF50";
// Vermelho transparente (antes RED22 e RED44)
const RED22="color-mix(in srgb, var(--fx-ac,#CC1F1F) 13.3%, transparent)",RED44="color-mix(in srgb, var(--fx-ac,#CC1F1F) 26.7%, transparent)";
const CC=["#CC1F1F","#E02020","#A01515","#FF4444","#880E0E","#FF7070","#CC5555","#991111"];
function isExp(v){if(!v)return false;return new Date(v+"T23:59:59")<new Date();}
// Situação de uma negociação para a conversão (igual às abas do Consultar)
function situacaoNeg(q){
  if(q.liberado||q.vendaMovere)return "fechou";
  if(q.perdida&&!/^validade expirada/i.test(q.motivoPerda||""))return "perdida";   // marcada como perdida pela equipe
  if(isExp(q.validade))return "vencida";                                          // passou da validade (o sistema marca sozinho)
  return "pendente";
}
function contarNeg(lista){const c={total:lista.length,fechou:0,perdida:0,vencida:0,pendente:0};lista.forEach(q=>c[situacaoNeg(q)]++);c.conv=c.total?Math.round(c.fechou/c.total*100):0;return c;}
function fmtVal(v){const n=parseFloat(v);return isNaN(n)?v:"R$ "+n.toLocaleString("pt-BR",{minimumFractionDigits:2,maximumFractionDigits:2});}
function parseConcObs(obs){
  if(!obs)return[];
  const marker="CONCORRENTES:";
  const idx=obs.indexOf(marker);
  if(idx===-1)return[];
  const block=obs.slice(idx+marker.length).trim();
  return block.split("\n").filter(l=>l.trim().startsWith("•")||l.trim().startsWith("\u2022")).map(l=>{
    const sem=l.trim().replace(/^[•\u2022]\s*/,"");
    const ci=sem.indexOf(":");if(ci===-1)return null;
    const empresa=sem.slice(0,ci).trim();
    const resto=sem.slice(ci+1).trim();
    const mVal=resto.match(/R\$\s*([\d.,]+)/);
    const mPgto=resto.match(/\(([^)]+)\)/);
    const valor=mVal?parseFloat(mVal[1].replace(/\./g,"").replace(",",".")):0;
    const pgto=mPgto?mPgto[1]:"";
    return empresa?{empresa,valor,pgto}:null;
  }).filter(Boolean);
}
const semAcento=x=>String(x||"").normalize("NFD").replace(/[\u0300-\u036f]/g,"").toLowerCase().trim(); // busca de concorrente sem ligar para acento
const vendeuSemLib=q=>!!(q&&q.vendaMovere&&!q.liberado); // venda no Movere de desconto ainda pendente de liberação
function fmtDate(d){if(!d)return"-";const[y,m,dd]=d.split("-");return dd+"/"+m+"/"+y;}
function hasRole(session,role){
  if(!session)return false;
  if(session.role==="admin")return true;
  const roles=(session.role||"").split(",");
  return roles.includes(role);
}
function roleName(r){
  if(!r)return"";
  const map={admin:"Admin",televendas:"Cadastrar",comercial:"Consultar",cadastrar1:"Inteligência",cadastrar2:"Cad.+Cons.",gerente:"Gerente"};
  return r.split(",").map(x=>map[x]||x).join(" + ");
}
function roleColor(r){return{admin:RED,televendas:BLUE,comercial:AMBER,cadastrar1:"#9B59B6",cadastrar2:"#1ABC9C",gerente:"#E67E22"}[r]||MUTED;}
const css=`
@import url('https://fonts.googleapis.com/css2?family=Bebas+Neue&family=Inter:wght@400;500;600;700&display=swap');
*,*::before,*::after{box-sizing:border-box;margin:0;padding:0;}
body{background:var(--fx-bg,#0A0A0A);font-family:'Inter',sans-serif;color:var(--fx-tx,#F0F0F0);}
.wrap{height:100vh;width:100vw;background:var(--fx-bg,#0A0A0A);display:flex;overflow:hidden;position:fixed;top:0;left:0;}
.sidebar{width:180px;min-height:100vh;background:var(--fx-bg,#111);border-right:1px solid var(--fx-bd,#1E1E1E);display:flex;flex-direction:column;flex-shrink:0;position:sticky;top:0;height:100vh;}
.sb-brand{padding:14px 14px 12px;border-bottom:1px solid var(--fx-bd,#1E1E1E);}
.brand-icon{width:40px;height:40px;background:transparent;border-radius:8px;display:flex;align-items:center;justify-content:center;}
.brand-name{font-family:'Bebas Neue',sans-serif;font-size:16px;letter-spacing:2px;color:var(--fx-tx0,#fff);margin-top:8px;}
.brand-sub{font-size:9px;color:var(--fx-tx4,#555);letter-spacing:1.5px;text-transform:uppercase;}
.sb-nav{flex:1;padding:12px 0;}
.tab{display:flex;align-items:center;gap:8px;padding:9px 14px;font-size:12px;font-weight:600;cursor:pointer;color:var(--fx-tx4,#666);transition:all .15s;border-left:3px solid transparent;white-space:nowrap;}
.tab:hover{color:var(--fx-tx,#F0F0F0);background:var(--fx-s1,#1A1A1A);}
.tab.active{color:var(--fx-tx0,#fff);border-left-color:var(--fx-ac,#CC1F1F);background:var(--fx-s1,#1A1A1A);}
.tab-dot{width:7px;height:7px;border-radius:50%;background:var(--fx-s2,#333);flex-shrink:0;}.tab.active .tab-dot{background:var(--fx-ac,#CC1F1F);}
.sb-footer{padding:10px 14px;border-top:1px solid var(--fx-bd,#1E1E1E);}
.chip{display:flex;align-items:center;gap:8px;background:var(--fx-s1,#161616);border:1px solid var(--fx-bd,#222);border-radius:8px;padding:8px 10px;font-size:12px;margin-bottom:8px;}
.logout{background:transparent;border:1px solid var(--fx-bd,#333);color:var(--fx-tx3,#888);border-radius:6px;padding:7px 14px;font-family:'Inter',sans-serif;font-size:12px;cursor:pointer;transition:all .15s;width:100%;justify-content:center;display:flex;align-items:center;gap:6px;}
.logout:hover{border-color:var(--fx-ac,#CC1F1F);color:var(--fx-ac,#CC1F1F);}
.content-wrap{flex:1;min-width:0;display:flex;flex-direction:column;overflow-y:auto;overflow-x:hidden;height:100vh;}
.main{padding:14px 18px;width:100%;box-sizing:border-box;}
.topo-acoes{display:flex;justify-content:flex-end;align-items:center;gap:8px;min-height:30px;margin:-6px 0 6px;}
.ph{display:flex;align-items:center;gap:16px;margin-bottom:24px;}
.ph-icon{width:56px;height:56px;border-radius:10px;display:flex;align-items:center;justify-content:center;flex-shrink:0;}
.ph-t{font-family:'Bebas Neue',sans-serif;font-size:24px;letter-spacing:2px;color:var(--fx-tx0,#fff);}
.ph-s{font-size:13px;color:var(--fx-tx3,#888);margin-top:3px;line-height:1.5;}
.sec-t{font-family:'Bebas Neue',sans-serif;font-size:18px;letter-spacing:2px;color:var(--fx-tx0,#fff);margin-bottom:4px;}
.sec-s{font-size:12px;color:var(--fx-tx3,#888);margin-bottom:16px;}
.card{background:var(--fx-s1,#1C1C1C);border:1px solid var(--fx-bd,#2E2E2E);border-radius:10px;padding:22px;margin-bottom:18px;}
.card-np{background:var(--fx-s1,#1C1C1C);border:1px solid var(--fx-bd,#2E2E2E);border-radius:10px;overflow:hidden;margin-bottom:18px;}
.fg2{display:grid;grid-template-columns:1fr 1fr;gap:14px;margin-bottom:14px;}
.fg3{display:grid;grid-template-columns:1fr 1fr 1fr;gap:14px;margin-bottom:14px;}
.field{display:flex;flex-direction:column;gap:5px;}
.field.mb{margin-bottom:14px;}
label{font-size:11px;font-weight:700;color:var(--fx-tx3,#888);letter-spacing:1px;text-transform:uppercase;}
input,select{background:var(--fx-s1,#161616);border:1px solid var(--fx-bd,#3A3A3A);border-radius:7px;color:var(--fx-tx,#F0F0F0);font-family:'Inter',sans-serif;font-size:14px;padding:10px 13px;outline:none;transition:border-color .15s;width:100%;}
input:focus,select:focus{border-color:var(--fx-ac,#CC1F1F);}input::placeholder{color:var(--fx-tx4,#444);}select option{background:var(--fx-s1,#1C1C1C);}
.tipo-row{display:flex;gap:10px;margin-bottom:14px;}
.tipo-btn{flex:1;background:var(--fx-s1,#161616);border:1px solid var(--fx-bd,#3A3A3A);border-radius:8px;color:var(--fx-tx3,#888);font-family:'Inter',sans-serif;font-size:13px;font-weight:600;padding:11px;cursor:pointer;transition:all .15s;text-align:center;}
.tipo-btn.sel{background:var(--fx-erbg,#2E1A1A);border-color:var(--fx-ac,#CC1F1F);color:#fff;}
.btn-red{background:var(--fx-ac,#CC1F1F);color:#fff;border:none;border-radius:8px;font-family:'Inter',sans-serif;font-size:14px;font-weight:700;padding:12px 24px;cursor:pointer;transition:background .15s;width:100%;}
.btn-red:hover{background:var(--fx-ac2,#E02020);}
.btn-out{background:transparent;border:1px solid var(--fx-bd,#3A3A3A);color:var(--fx-tx3,#888);border-radius:7px;font-family:'Inter',sans-serif;font-size:13px;font-weight:600;padding:9px 16px;cursor:pointer;transition:all .15s;display:flex;align-items:center;gap:6px;}
.btn-out:hover{border-color:var(--fx-ac,#CC1F1F);color:var(--fx-ac,#CC1F1F);}
.btn-sm{background:transparent;color:var(--fx-tx3,#888);border:1px solid var(--fx-bd,#333);border-radius:5px;font-family:'Inter',sans-serif;font-size:12px;padding:5px 11px;cursor:pointer;transition:all .15s;}
.btn-sm:hover{border-color:var(--fx-ac,#CC1F1F);color:var(--fx-ac,#CC1F1F);}
.s-wrap{position:relative;}
.s-in{font-size:17px;padding:14px 130px 14px 18px;letter-spacing:2px;font-weight:700;}
.s-btn{position:absolute;right:8px;top:50%;transform:translateY(-50%);background:var(--fx-ac,#CC1F1F);color:#fff;border:none;border-radius:6px;padding:9px 20px;font-weight:700;font-size:14px;cursor:pointer;font-family:'Inter',sans-serif;}
.s-btn:hover{background:var(--fx-ac2,#E02020);}
.list-row{display:flex;align-items:center;padding:12px 18px;border-bottom:1px solid var(--fx-bd,#2E2E2E);transition:background .12s;gap:10px;}
.list-row:last-child{border-bottom:none;}.list-row:hover{background:var(--fx-s2,#222);}.list-row.cl{cursor:pointer;}
.list-num{font-family:'Bebas Neue',sans-serif;font-size:15px;color:var(--fx-ac,#CC1F1F);min-width:88px;letter-spacing:1px;}
.list-d{font-size:13px;color:var(--fx-tx,#F0F0F0);flex:1;}.list-m{font-size:11px;color:var(--fx-tx3,#888);}
.list-val{font-size:13px;font-weight:700;color:var(--fx-tx0,#fff);min-width:88px;text-align:right;}
.badge{font-size:10px;font-weight:700;padding:3px 9px;border-radius:3px;letter-spacing:1px;}
.b-valid{background:var(--fx-okbg,#1A2E1A);color:#4CAF50;border:1px solid #2E4A2E;}.b-exp{background:var(--fx-erbg,#2E1A1A);color:var(--fx-ac,#CC1F1F);border:1px solid #4A2E2E;}
.b-tv{background:var(--fx-inbg,#1A1E2E);color:#6090E0;border:1px solid #2A3A60;}.b-com{background:#2E2A1A;color:#E0A820;border:1px solid #504020;}
.b-os{background:#1E2A1E;color:#60C060;border:1px solid #2A4A2A;}.b-orc{background:#1E1E2E;color:#8080E0;border:1px solid #2A2A50;}
.b-lib{background:var(--fx-okbg,#1A2E1A);color:#4CAF50;border:1px solid #2E4A2E;}.b-pend{background:var(--fx-avbg,#2A2000);color:#E0A820;border:1px solid #504020;}
.rc{background:var(--fx-s1,#1C1C1C);border:1px solid var(--fx-bd,#2E2E2E);border-radius:10px;overflow:hidden;margin-bottom:18px;}
.rh{background:var(--fx-ac,#CC1F1F);padding:18px 22px;display:flex;align-items:center;justify-content:space-between;}
.rn{font-family:'Bebas Neue',sans-serif;font-size:28px;letter-spacing:3px;color:var(--fx-tx0,#fff);}
.rt{background:rgba(0,0,0,.3);color:var(--fx-tx0,#fff);font-size:11px;font-weight:700;padding:5px 12px;border-radius:4px;letter-spacing:1px;}
.rgrid{display:grid;grid-template-columns:1fr 1fr;gap:1px;background:var(--fx-s2,#2E2E2E);}
.rcell{background:var(--fx-s1,#1C1C1C);padding:16px 20px;}.rcell.full{grid-column:1/-1;}
.rl{font-size:10px;font-weight:700;color:var(--fx-tx3,#888);letter-spacing:1px;text-transform:uppercase;margin-bottom:5px;}
.rv{font-size:14px;font-weight:500;color:var(--fx-tx,#F0F0F0);}.rv-big{font-size:20px;font-weight:700;color:var(--fx-ac,#CC1F1F);}
.rv-ok{color:#4CAF50;font-weight:700;font-size:14px;}.rv-exp{color:var(--fx-ac,#CC1F1F);font-weight:700;font-size:14px;}
.warn-bar{background:var(--fx-erbg,#2E1A1A);border-top:1px solid #4A2E2E;padding:12px 20px;color:var(--fx-ertx,#E57373);font-size:13px;font-weight:500;display:flex;align-items:center;gap:8px;}
.stat-grid{display:grid;grid-template-columns:repeat(5,1fr);gap:10px;margin-bottom:12px;}
.stat-card{background:var(--fx-s1,#161616);border:1px solid var(--fx-bd,#252525);border-radius:10px;padding:14px 16px;position:relative;overflow:hidden;}
.stat-lbl{font-size:11px;font-weight:700;color:var(--fx-tx3,#888);letter-spacing:1px;text-transform:uppercase;margin-bottom:6px;display:flex;align-items:center;gap:6px;}
.stat-val{font-family:'Bebas Neue',sans-serif;font-size:34px;letter-spacing:1px;color:var(--fx-tx0,#fff);line-height:1;margin:6px 0 4px;}.stat-sub{font-size:10px;color:var(--fx-tx4,#666);margin-top:2px;letter-spacing:.5px;}
.chart-card{background:var(--fx-s1,#161616);border:1px solid var(--fx-bd,#222);border-radius:10px;padding:14px;margin-bottom:10px;}
.chart-t{display:flex;align-items:center;gap:6px;margin-bottom:10px;font-family:'Bebas Neue',sans-serif;font-size:14px;letter-spacing:1.5px;color:var(--fx-tx0,#fff);}
.filter-row{display:flex;gap:12px;margin-bottom:16px;flex-wrap:wrap;}
.empty{text-align:center;padding:40px 20px;color:var(--fx-tx3,#888);}
.divider{border:none;border-top:1px solid var(--fx-bd,#2E2E2E);margin:16px 0;}
.info-box{background:var(--fx-s1,#1A1A1A);border-left:3px solid var(--fx-ac,#CC1F1F);border-radius:0 6px 6px 0;padding:10px 14px;margin-bottom:16px;font-size:12px;color:var(--fx-tx3,#888);line-height:1.6;}
@keyframes foxUp{0%{opacity:0;transform:translateY(30px)}100%{opacity:1;transform:translateY(0)}}
@keyframes foxIn{0%{opacity:0;transform:translateY(16px)}100%{opacity:1;transform:translateY(0)}}
@keyframes spin{to{transform:rotate(360deg)}}
@keyframes foxLeft{0%{opacity:0;transform:translateX(-20px)}100%{opacity:1;transform:translateX(0)}}
@keyframes foxPop{0%{opacity:0;transform:scale(.4)}60%{transform:scale(1.12)}100%{opacity:1;transform:scale(1)}}
@keyframes foxPulse{0%,100%{box-shadow:0 0 0 0 rgba(204,31,31,.4)}50%{box-shadow:0 0 0 10px rgba(204,31,31,0)}}
.scroll-anim{opacity:0;transform:translateY(28px);transition:opacity .7s cubic-bezier(.25,.46,.45,.94),transform .7s cubic-bezier(.25,.46,.45,.94);}
.scroll-anim.in-view{opacity:1;transform:translateY(0);}
@keyframes foxUp{0%{opacity:0;transform:translateY(40px)}100%{opacity:1;transform:translateY(0)}}
@keyframes foxLeft{0%{opacity:0;transform:translateX(-20px)}100%{opacity:1;transform:translateX(0)}}
@keyframes foxPop{0%{opacity:0;transform:scale(.5)}70%{transform:scale(1.08)}100%{opacity:1;transform:scale(1)}}
.toast{position:fixed;bottom:22px;right:22px;color:var(--fx-tx0,#fff);padding:12px 20px;border-radius:8px;font-weight:700;font-size:14px;z-index:999;animation:pop .25s ease;}
.t-ok{background:#2E7D32;}.t-err{background:var(--fx-ac,#CC1F1F);}
@keyframes pop{from{opacity:0;transform:translateY(12px)}to{opacity:1;transform:translateY(0)}}
.edit-overlay{position:fixed;inset:0;background:rgba(0,0,0,.75);z-index:1001;display:flex;align-items:center;justify-content:center;padding:16px;}
  .edit-modal{background:var(--fx-s1,#1C1C1C);border:1px solid var(--fx-ac,#CC1F1F);border-radius:12px;padding:24px;width:100%;max-width:440px;}
  .edit-title{font-family:'Bebas Neue',sans-serif;font-size:18px;letter-spacing:1.5px;color:var(--fx-tx0,#fff);margin-bottom:18px;}
  .overlay{position:fixed;inset:0;background:rgba(0,0,0,.8);z-index:1000;display:flex;align-items:center;justify-content:center;padding:16px;}
.modal{background:var(--fx-s1,#1C1C1C);border:1px solid var(--fx-ac,#CC1F1F);border-radius:12px;padding:22px;width:100%;max-width:1000px;max-height:88vh;display:flex;flex-direction:column;gap:14px;}
.modal-t{font-family:'Bebas Neue',sans-serif;font-size:20px;letter-spacing:1.5px;color:var(--fx-tx0,#fff);}
.exp-table{overflow-x:auto;overflow-y:auto;max-height:58vh;border-radius:8px;border:1px solid var(--fx-bd,#2E2E2E);}
.exp-table table{width:100%;border-collapse:collapse;font-size:12px;}
.exp-table th{background:var(--fx-ac,#CC1F1F);padding:8px 10px;text-align:left;color:#fff;font-weight:700;font-size:11px;letter-spacing:.5px;white-space:nowrap;position:sticky;top:0;}
.exp-table td{padding:6px 10px;white-space:nowrap;border-bottom:1px solid var(--fx-bd,#333);}
.exp-table tr:nth-child(even) td{background:var(--fx-s2,#222);}
.exp-table tr:nth-child(odd) td{background:var(--fx-s1,#1C1C1C);}
.login-wrap{min-height:100vh;display:flex;align-items:center;justify-content:center;background:var(--fx-bg,#0D0D0D);padding:20px;}
.login-card{background:var(--fx-s1,#161616);border:1px solid var(--fx-bd,#2E2E2E);border-radius:14px;padding:38px 34px;width:100%;max-width:380px;}
.login-logo{display:flex;justify-content:center;margin-bottom:22px;}
.login-t{font-family:'Bebas Neue',sans-serif;font-size:22px;letter-spacing:2px;color:var(--fx-tx0,#fff);text-align:center;margin-bottom:4px;}
.login-s{font-size:12px;color:var(--fx-tx3,#888);text-align:center;margin-bottom:24px;}
.login-err{background:var(--fx-erbg,#2E1A1A);border:1px solid #4A2E2E;color:var(--fx-ertx,#E57373);border-radius:7px;padding:10px 14px;font-size:13px;margin-bottom:14px;}
.login-f{margin-bottom:12px;}
.login-f label{display:block;font-size:11px;font-weight:700;color:var(--fx-tx3,#888);letter-spacing:1px;text-transform:uppercase;margin-bottom:5px;}
.login-f input{background:var(--fx-bg,#0D0D0D);border:1px solid var(--fx-bd,#3A3A3A);border-radius:7px;color:var(--fx-tx,#F0F0F0);font-family:'Inter',sans-serif;font-size:14px;padding:11px 13px;outline:none;transition:border-color .15s;width:100%;}
.login-f input:focus{border-color:var(--fx-ac,#CC1F1F);}
.login-f input::placeholder{color:var(--fx-tx4,#444);}
.btn-login{background:var(--fx-ac,#CC1F1F);color:#fff;border:none;border-radius:8px;font-family:'Inter',sans-serif;font-size:14px;font-weight:700;padding:13px;cursor:pointer;transition:background .15s;width:100%;margin-top:4px;}
.btn-login:hover{background:var(--fx-ac2,#E02020);}
.login-hint{font-size:11px;color:var(--fx-tx4,#555);text-align:center;margin-top:12px;}
`;
function AnimatedNumber({value, duration=1200}){
  const [display, setDisplay] = useState(0);
  const end = parseFloat(value)||0;
  useEffect(()=>{
    let current=0;
    if(end===0){setDisplay(0);return;}
    const totalFrames=Math.max(1,Math.round(duration/16));
    let frame=0;
    const timer=setInterval(()=>{
      frame++;
      const progress=frame/totalFrames;
      const eased=1-Math.pow(1-progress,3);
      current=Math.round(eased*end);
      setDisplay(current);
      if(frame>=totalFrames){setDisplay(end);clearInterval(timer);}
    },16);
    return()=>clearInterval(timer);
  },[end]);
  return <span>{display}</span>;
}
// Fotos (anexo) de vários descontos numa ida só ao banco, em vez de uma ida por foto.
// Devolve um Map id → foto em base64. Quem não tem id cai na busca antiga (por número e tipo).
async function buscarFotos(lista) {
  const headers = {"apikey": SUPA_KEY, "Authorization": "Bearer " + tokenAtual()};
  const mapa = new Map();
  const ids = [...new Set(lista.filter(q => !q.anexoBase64 && q._id != null).map(q => q._id))];
  for (let i = 0; i < ids.length; i += 40) {          // 40 por ida (as fotos são pesadas)
    try {
      const r = await fetch(`${SUPA_URL}/rest/v1/descontos?id=in.(${ids.slice(i, i + 40).join(",")})&select=id,anexo_base64`, {headers});
      if (r.ok) (await r.json()).forEach(d => { if (d.anexo_base64) mapa.set(d.id, d.anexo_base64); });
    } catch (e) {}
  }
  await Promise.all(lista.filter(q => !q.anexoBase64 && q._id == null).map(async q => {
    try {
      const r = await fetch(`${SUPA_URL}/rest/v1/descontos?numero=eq.${encodeURIComponent(q.numero)}&tipo=eq.${q.tipo}&select=anexo_base64`, {headers});
      const d = await r.json(); if (d && d[0] && d[0].anexo_base64) mapa.set("n:" + q.tipo + ":" + q.numero, d[0].anexo_base64);
    } catch (e) {}
  }));
  return mapa;
}
const fotoDe = (mapa, q) => q.anexoBase64 || mapa.get(q._id) || mapa.get("n:" + q.tipo + ":" + q.numero) || null;

export default function App(){
  useEffect(()=>{
    document.title="Descontos Fox Pneus";
    let lk=document.querySelector("link[rel~='icon']");
    if(!lk){lk=document.createElement("link");lk.rel="icon";document.head.appendChild(lk);}
    lk.href="/favicon.png";
  },[]);
  const[session,setSession]=useState(null);
  const[loginForm,setLoginForm]=useState({email:"",pass:""});
  const[loginErr,setLoginErr]=useState("");
  const[showAlterarSenha,setShowAlterarSenha]=useState(false);
  const[alterarForm,setAlterarForm]=useState({email:"",senhaAtual:"",novaSenha:"",confirmar:""});
  const[alterarMsg,setAlterarMsg]=useState({txt:"",ok:true});
  const[logs,setLogs]=useState([]);
  const[adminSenhaModal,setAdminSenhaModal]=useState(null);
  const[adminNovaSenha,setAdminNovaSenha]=useState("");
  const[logsUsuarios,setLogsUsuarios]=useState([]);
  const[recuperando,setRecuperando]=useState(false);
  const[novaSenhaRec,setNovaSenhaRec]=useState({a:"",b:"",msg:""});
  const[vendedores,setVendedores]=useState(["Graziele Garcia","Kessya Marques","Ana Clara","Sabrina Duarte","Sabrina Rocha"]);
  const[novoVendedor,setNovoVendedor]=useState("");
  const[users,setUsers]=useState([]);
  const[tab,setTab]=useState("main");
  const[dashKey,setDashKey]=useState(0);
    const[quotes,setQuotes]=useState([]);
  const[form,setForm]=useState({tipo:"orcamento",numero:"",cba:"",medida:"",segmento:"",loja:"",vendedor:"",valor:"",pgto:"",validade:"",obs:"",telefone:"",erroInterno:false});
  const[search,setSearch]=useState("");
  const[result,setResult]=useState(null);
  const[notFound,setNotFound]=useState(false);
  const[toast,setToast]=useState(null);
  const[newUser,setNewUser]=useState({nome:"",email:"",pass:"",roles:["televendas"],loja:"",foto:null});
  // O Dashboard abre no mês atual (pedido do TI, 27/11/2026); dá para mudar as datas
  const[dash,setDash]=useState(()=>{const h=new Date(Date.now()-4*36e5).toISOString().slice(0,10);return {dataIni:h.slice(0,8)+"01",dataFim:"",loja:"",segmento:"",medida:""};});
  const[filtroStatus,setFiltroStatus]=useState("todos");
  const[roboStatus,setRoboStatus]=useState(null); // última rodada do robô "Conferir vendas Movere" (só admin)
  // Lista do Consultar: mostra aos poucos (60 por vez) para a tela não travar
  const[limiteLista,setLimiteLista]=useState(60);
  useEffect(()=>{setLimiteLista(60);},[filtroStatus]);
  const quotesPorStatus=useMemo(()=>quotes.filter(q=>{
    if(filtroStatus==="todos")return true;
    if(filtroStatus==="liberado")return !!q.liberado;
    if(filtroStatus==="validos")return !isExp(q.validade)&&!q.liberado&&!q.vendaMovere; // no prazo, não liberado e sem venda no Movere
    if(filtroStatus==="vencido")return isExp(q.validade)&&!q.liberado&&!q.vendaMovere; // vencido, não liberado e sem venda no Movere (inclui perdidas)
    if(filtroStatus==="perdida")return !!q.perdida;
    if(filtroStatus==="venda")return vendeuSemLib(q);
    return true;
  }),[quotes,filtroStatus]);
  const[showExport,setShowExport]=useState(false);
  const[anexo,setAnexo]=useState(null);
  const[concAdicionados,setConcAdicionados]=useState([]);
  const[concForm1,setConcForm1]=useState({medida:"",segmento:"",empresa:"",valor:"",pgto:"",anexo:null});
  const[concQuery1,setConcQuery1]=useState("");
  const[concDrop1,setConcDrop1]=useState(false);
  const[concQuery,setConcQuery]=useState("");
  const[concValor,setConcValor]=useState("");
  const[concPgto,setConcPgto]=useState("");
  const[concShowDrop,setConcShowDrop]=useState(false);
  const[concExtras,setConcExtras]=useState(()=>{try{return JSON.parse(localStorage.getItem("fox_concorrentes")||"[]");}catch{return[];}});
  // Todas as concorrentes: as padrão + as adicionadas neste navegador + TODAS as que já estão gravadas nos
  // descontos do banco (assim uma empresa cadastrada uma vez aparece para todos, em qualquer computador).
  // Sem repetir nomes iguais com maiúscula/acento diferente.
  const todasEmpresas=useMemo(()=>{
    const chave=x=>String(x||"").normalize("NFD").replace(/[\u0300-\u036f]/g,"").toLowerCase().replace(/\s+/g," ").trim();
    const vistas=new Map();
    [...CONCORRENTES_PADRAO,...concExtras,...quotes.flatMap(q=>parseConcObs(q.obs).map(c=>c.empresa))]
      .forEach(e=>{const n=String(e||"").trim();if(n&&!vistas.has(chave(n)))vistas.set(chave(n),n);});
    return [...vistas.values()].sort((a,b)=>a.localeCompare(b,"pt-BR"));
  },[concExtras,quotes]);
  const[imgModal,setImgModal]=useState(null); // {src, nome}
  const[editModal,setEditModal]=useState(null);
  const[editForm,setEditForm]=useState({cba:"",medida:"",segmento:"",loja:"",valor:"",pgto:"",validade:"",obs:"",erroInterno:false});
  const[editConcAdicionados,setEditConcAdicionados]=useState([]);
  const[editConcQuery,setEditConcQuery]=useState("");
  const[editConcValor,setEditConcValor]=useState("");
  const[editConcPgto,setEditConcPgto]=useState("");
  const[editConcDrop,setEditConcDrop]=useState(false);
  const[exportRows,setExportRows]=useState([]);
  const[volPeriodo,setVolPeriodo]=useState("semana");
  const[concIntelSel,setConcIntelSel]=useState(null);
  const[copiedNum,setCopiedNum]=useState(null);
  const[showConcAviso,setShowConcAviso]=useState(false);
  const[perdidaModal,setPerdidaModal]=useState(null);
  const[motivoInput,setMotivoInput]=useState("");
  const[galeriaModal,setGaleriaModal]=useState(null);
  const[showExportDateModal,setShowExportDateModal]=useState(false);
  const[exportDateFiltro,setExportDateFiltro]=useState({de:"",ate:""});
  const[exportDataPendente,setExportDataPendente]=useState(null);
  useEffect(()=>{
    if(tab!=="dashboard")return;
    window.scrollTo({top:0,behavior:"instant"});
    const timer=setTimeout(()=>{
      const els=document.querySelectorAll('.scroll-anim');
      els.forEach(el=>el.classList.remove('in-view'));
      const obs=new IntersectionObserver((entries)=>{
        entries.forEach(e=>{if(e.isIntersecting){e.target.classList.add('in-view');}});
      },{threshold:0.05,rootMargin:"0px 0px -40px 0px"});
      els.forEach(el=>obs.observe(el));
    },100);
    return()=>clearTimeout(timer);
  },[tab,dashKey]);
  // Ao mudar os filtros (datas, loja…) quadros novos são montados: mostra na hora (sem esperar a rolagem), senão ficavam invisíveis
  useEffect(()=>{
    if(tab!=="dashboard")return;
    const t=setTimeout(()=>document.querySelectorAll('.scroll-anim:not(.in-view)').forEach(el=>el.classList.add('in-view')),150);
    return()=>clearTimeout(t);
  },[tab,dash,quotes]);
  // ── Login seguro (Supabase Auth): a sessão vem do Supabase e o nível vem da tabela perfis ──
  const destinoInicial=s=>hasRole(s,"admin")||hasRole(s,"gerente")?"dashboard":hasRole(s,"televendas")||hasRole(s,"cadastrar2")||hasRole(s,"cadastrar_full")?"cadastrar":"consultar";
  // TI, 20/12/2026: só quem tem "Liberar" (ou o Comercial antigo) libera, edita e marca perdida; "Consultar" é só ver
  const podeMexer=s=>hasRole(s,"liberar")||hasRole(s,"cadastrar2");
  const soVer=()=>{toast_("Seu acesso no App de descontos é só para consultar. Para liberar ou editar, fale com o TI.",false);};
  const entrarComSessao=async(sess)=>{
    if(!sess){setSession(null);return null;}
    const p=await carregarPerfil(sess.user.id);
    // TI, 21/12/2026: só entra quem tem alguma permissão do App de descontos (antes bastava ter qualquer função, ex.: supervisor do Truck)
    if(!p||!p.ativo||!papelLegado(p.funcoes||[])){
      await sb.auth.signOut();setSession(null);
      setLoginErr(p&&!p.ativo?"Seu acesso está desativado. Fale com o TI.":"Seu acesso não inclui o App de descontos. Fale com o TI.");
      return null;
    }
    const s={username:p.nome||p.email,email:p.email,role:papelLegado(p.funcoes),funcoes:p.funcoes,foto:p.foto||null};
    setSession(s);return s;
  };
  useEffect(()=>{
    localStorage.removeItem("fox_session"); // sessão antiga (sem segurança)
    sb.auth.getSession().then(async({data})=>{
      if(data.session&&!/type=recovery/.test(location.hash)){const s=await entrarComSessao(data.session);if(s)setTab(destinoInicial(s));}
    });
    const {data:sub}=sb.auth.onAuthStateChange((evento)=>{
      if(evento==="PASSWORD_RECOVERY")setRecuperando(true);
      if(evento==="SIGNED_OUT")setSession(null);
    });
    return()=>sub.subscription.unsubscribe();
  },[]);
  const carregarUsuarios=async()=>{
    const {data}=await sb.from("perfis").select("id,nome,email,funcoes,ativo,foto,loja").order("nome");
    if(data)setUsers(data.map(p=>({id:p.id,nome:p.nome,email:p.email,funcoes:p.funcoes||[],ativo:p.ativo,foto:p.foto,loja:p.loja||"",role:papelLegado(p.funcoes||[]),ultimoAcesso:null})));
  };
  useEffect(()=>{if(!session)return;(async()=>{try{
    const db = await supa.from("descontos");
    const {data:qu} = await db.select("id,tipo,numero,cba,medida,segmento,loja,valor,pgto,validade,obs,liberado,negociador_nome,negociador_email,erro_interno,liberador_nome,liberador_email,liberado_em,criado_em,vendedor,perdida,motivo_perda,curtidas,anexo_nome,anexo_tipo,telefone_cliente,venda_movere,venda_movere_em,venda_movere_valor,venda_movere_conferido_em");
    if(qu){setDashKey(k=>k+1);setQuotes(qu.map(q=>({
      tipo:q.tipo||"orcamento",numero:q.numero,cba:q.cba==="—"?"":q.cba,medida:q.medida,segmento:q.segmento,
      loja:q.loja==="—"?"":q.loja,valor:q.valor,pgto:q.pgto==="—"?"":q.pgto,validade:q.validade,obs:q.obs,
      liberado:q.liberado,negociadorNome:q.negociador_nome,negociadorEmail:q.negociador_email,erroInterno:q.erro_interno||false,
      liberadorNome:q.liberador_nome,liberadorEmail:q.liberador_email,
      liberadoEm:q.liberado_em,criadoEm:q.criado_em,_id:q.id,vendedor:q.vendedor,perdida:q.perdida||false,motivoPerda:q.motivo_perda||"",
      anexoBase64:null,anexoTipo:q.anexo_tipo,anexoNome:q.anexo_nome,curtidas:q.curtidas||0,
      telefoneCliente:q.telefone_cliente||null,
      vendaMovere:!!q.venda_movere,vendaMovereEm:q.venda_movere_em||null,vendaMovereValor:q.venda_movere_valor,vendaMovereRegistro:q.venda_movere_conferido_em||null
    })));}
    // Auto-marcar expiradas como perdidas
    const rpcH={"apikey":SUPA_KEY,"Authorization":"Bearer "+tokenAtual(),"Content-Type":"application/json"};
    fetch(SUPA_URL+"/rest/v1/rpc/auto_perdida",{method:"POST",headers:rpcH,body:JSON.stringify({})}).then(()=>{
      setQuotes(prev=>prev.map(q=>(!q.liberado&&!q.perdida&&q.validade&&new Date(q.validade.split("T")[0]+"T23:59:59")<new Date())?{...q,perdida:true,motivoPerda:"Validade expirada automaticamente"}:q));
    }).catch(()=>{});
    if(hasRole(session,"admin")) await carregarUsuarios();
    if(hasRole(session,"admin")){try{
      const hr={"apikey":SUPA_KEY,"Authorization":"Bearer "+tokenAtual()};
      const base=SUPA_URL+"/rest/v1/robo_execucoes?robo=eq.conferir_vendas_movere&order=inicio.desc&limit=1&select=inicio,ok,teste,conferidos,encontrados,mensagem";
      const [r1,r2]=await Promise.all([fetch(base,{headers:hr}),fetch(base+"&ok=is.true&teste=is.false",{headers:hr})]);
      if(r1.ok&&r2.ok){const [a,b]=await Promise.all([r1.json(),r2.json()]);if(a&&a[0])setRoboStatus({ultima:a[0],ultimaCerta:b&&b[0]||null});}
    }catch(e){}}
    // Carrega vendedores do Supabase
    try{
      const hc={"apikey":SUPA_KEY,"Authorization":"Bearer "+tokenAtual()};
      const rc=await fetch(SUPA_URL+"/rest/v1/configuracoes?chave=eq.vendedores&select=valor",{headers:hc});
      const dc=await rc.json();
      if(dc&&dc[0]&&Array.isArray(dc[0].valor)&&dc[0].valor.length>0)setVendedores(dc[0].valor);
    }catch(e){}
  }catch(e){console.log("Erro ao carregar:",e);}})();}, [session?.email]);
  const saveQ=async q=>{setQuotes(q);}; // dados salvos direto no Supabase
  const saveU=async u=>{setUsers(u);}; // dados salvos direto no Supabase
  const toast_=(msg,ok=true)=>{setToast({msg,ok});setTimeout(()=>setToast(null),3200);};
  const handleAnexo=(e)=>{
    const file = e.target.files[0];
    if(!file)return;
    const maxMB = file.type.startsWith("audio") ? 5 : 3;
    if(file.size > maxMB*1024*1024){toast_("Arquivo muito grande. Máx "+maxMB+"MB.",false);return;}
    const reader = new FileReader();
    reader.onload=(ev)=>setAnexo({base64:ev.target.result,tipo:file.type,nome:file.name});
    reader.readAsDataURL(file);
  };
  const doPerdida=async(q,motivo)=>{
    if(!podeMexer(session))return soVer();
    try{
      const db=await supa.from("descontos");
      const {error}=await db.update({perdida:true,motivo_perda:motivo},{numero:q.numero,tipo:q.tipo});
      if(error){toast_("Erro ao marcar perdida.",false);return;}
      setQuotes(prev=>prev.map(x=>(x.numero===q.numero&&x.tipo===q.tipo)?{...x,perdida:true,motivoPerda:motivo}:x));
      if(result&&result.numero===q.numero)setResult(prev=>({...prev,perdida:true,motivoPerda:motivo}));
      setPerdidaModal(null);setMotivoInput("");
      toast_("Negociação marcada como perdida.");
    }catch(e){toast_("Erro.",false);}
  };
  const doAddConc1=async()=>{
    if(!concForm1.medida||!concForm1.empresa||!concForm1.segmento){toast_("Preencha medida, segmento e concorrente.",false);return;}
    try{
      const auto="#CONC"+Date.now().toString().slice(-6);
      const obsVal="📊 CONCORRENTES:\n• "+concForm1.empresa+": "+(concForm1.valor?parseFloat(concForm1.valor).toLocaleString("pt-BR",{style:"currency",currency:"BRL"}):"")+(concForm1.pgto?" ("+concForm1.pgto+")":"");
      const db=await supa.from("descontos");
      const {error}=await db.insert({
        tipo:"conc",numero:auto,cba:"",medida:concForm1.medida,segmento:concForm1.segmento,
        loja:"",valor:concForm1.valor||"0",pgto:concForm1.pgto||"",
        validade:new Date(Date.now()+30*864e5).toISOString().slice(0,10),
        obs:obsVal,liberado:false,
        negociador_nome:session.username,negociador_email:session.email,
        erro_interno:false,
        anexo_base64:concForm1.anexo?concForm1.anexo.base64:null,
        anexo_tipo:concForm1.anexo?concForm1.anexo.tipo:null,
        anexo_nome:concForm1.anexo?concForm1.anexo.nome:null,
      });
      if(error){toast_("Erro ao salvar.",false);return;}
      const novo={tipo:"conc",numero:auto,cba:"",medida:concForm1.medida,segmento:concForm1.segmento,
        loja:"",valor:concForm1.valor||"0",pgto:concForm1.pgto||"",
        validade:new Date(Date.now()+30*864e5).toISOString().slice(0,10),
        obs:obsVal,liberado:false,negociadorNome:session.username,negociadorEmail:session.email,
        criadoEm:new Date().toISOString(),erroInterno:false,perdida:false,motivoPerda:"",
        anexoBase64:concForm1.anexo?concForm1.anexo.base64:null,
        anexoTipo:concForm1.anexo?concForm1.anexo.tipo:null,
        anexoNome:concForm1.anexo?concForm1.anexo.nome:null,
      };
      setQuotes(prev=>[novo,...prev]);
      setConcForm1({medida:"",segmento:"",empresa:"",valor:"",pgto:"",anexo:null});
      setConcQuery1("");
      toast_("Registrado com sucesso!");
    }catch(e){toast_("Erro.",false);}
  };
  const doMudarLoja=async(u,loja)=>{
    const {error}=await sb.from("perfis").update({loja:loja||null}).eq("id",u.id);
    if(error){toast_("Erro ao salvar a loja: "+error.message,false);return;}
    setUsers(prev=>prev.map(x=>x.id===u.id?{...x,loja}:x));
    toast_(loja?u.nome+" agora é da loja "+loja+" (Ligações).":"Loja removida de "+u.nome+".");
  };
  const doToggleRole=async(u,nivel)=>{
    const tem=(u.funcoes||[]).includes(nivel);
    if(tem&&nivel==="admin"&&u.email===session.email){toast_("Você não pode tirar o seu próprio acesso de admin.",false);return;}
    const funcoes=tem?u.funcoes.filter(f=>f!==nivel):[...(u.funcoes||[]),nivel];
    const {error}=await sb.from("perfis").update({funcoes}).eq("id",u.id);
    if(error){toast_("Erro ao atualizar: "+error.message,false);return;}
    setUsers(prev=>prev.map(x=>x.id===u.id?{...x,funcoes,role:papelLegado(funcoes)}:x));
  };
  const doEdit=(q)=>{
    const obsLimpa=(q.obs||"").split("\n\n📊 CONCORRENTES:")[0];
    const concExist=parseConcObs(q.obs||"");
    setEditForm({cba:q.cba||"",medida:q.medida||"",segmento:q.segmento||"",loja:q.loja||"",valor:q.valor||"",pgto:q.pgto||"",validade:q.validade||"",obs:obsLimpa,erroInterno:q.erroInterno||false});
    setEditConcAdicionados(concExist);
    setEditConcQuery("");setEditConcValor("");setEditConcPgto("");
    setEditModal(q);
  };
  const doSaveEdit=async()=>{
    if(!podeMexer(session))return soVer();
    if(!editForm.validade||!editForm.medida||!editForm.valor){toast_("Preencha os campos obrigatórios.",false);return;}
    try{
      const db = await supa.from("descontos");
      const {error:eUpd} = await db.update({
        cba:editForm.cba, medida:editForm.medida, segmento:editForm.segmento,
        loja:editForm.loja, valor:editForm.valor, pgto:editForm.pgto,
        validade:editForm.validade,
        erro_interno:editForm.erroInterno,
        obs:editForm.obs+(editConcAdicionados.length>0?"\n\n📊 CONCORRENTES:\n"+editConcAdicionados.map(x=>`• ${x.empresa}: ${parseFloat(x.valor).toLocaleString("pt-BR",{style:"currency",currency:"BRL"})} (${x.pgto})`).join("\n"):"")
      },{numero:editModal.numero,tipo:editModal.tipo});
      if(eUpd){toast_("Erro ao atualizar: "+eUpd,false);return;}
      const updated={...editForm};
      const obsFinal=editForm.obs+(editConcAdicionados.length>0?"\n\n📊 CONCORRENTES:\n"+editConcAdicionados.map(x=>`• ${x.empresa}: ${parseFloat(x.valor).toLocaleString("pt-BR",{style:"currency",currency:"BRL"})} (${x.pgto})`).join("\n"):"");
      setQuotes(prev=>prev.map(x=>(x.numero===editModal.numero&&x.tipo===editModal.tipo)?{...x,...updated,obs:obsFinal,erroInterno:editForm.erroInterno}:x));
      if(result&&result.numero===editModal.numero&&result.tipo===editModal.tipo)setResult(prev=>({...prev,...updated}));
      setEditModal(null);
      toast_("Desconto atualizado!");
    }catch(e){toast_("Erro ao atualizar.",false);}
  };
  const doExport=(data)=>{
    // Build CSV with BOM - opens perfectly in Excel
    const headers=["Cadastro (Responsável)","Loja","Medida","Segmento","Preço negociado","Forma Pagamento","Liberação","Data Liberação","Número","Tipo","CBA","Validade","Obs"];
    const rows2=data.map(q=>[
      q.negociadorNome||"",
      q.loja||"",
      q.medida||"",
      q.segmento||"",
      (parseFloat(q.valor)||0).toFixed(2),
      q.pgto||"",
      q.liberado?"Liberado":"Pendente",
      q.liberadoEm?new Date(q.liberadoEm).toLocaleString("pt-BR",{day:"2-digit",month:"2-digit",year:"numeric",hour:"2-digit",minute:"2-digit"}):"",
      q.numero||"",
      q.tipo==="os"?"O.S.":"Orçamento",
      q.cba||"",
      q.validade?q.validade.split("-").reverse().join("/"):"",
      (q.obs||"").replace(/"/g,"'")
    ]);
    const csvLines = [headers, ...rows2]
      .map(row => row.map(v => '"'+String(v||"").replace(/"/g,"''")+'"').join(";"))
      .join("\r\n");
    const BOM = "\uFEFF";
    const blob = new Blob([BOM + csvLines], {type:"text/csv;charset=utf-8;"});
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href=url;
    a.download="Fox_Negociacoes_"+new Date().toLocaleDateString("pt-BR").split("/").join("-")+".csv";
    document.body.appendChild(a); a.click(); document.body.removeChild(a);
    URL.revokeObjectURL(url);
    toast_("Planilha gerada! Abra o arquivo .csv no Excel.");
    return;
    const rows=data.map(q=>({
      "Cadastro (Responsável negociação)": q.negociadorNome||"",
      "Loja":        q.loja||"",
      "Medida":      q.medida||"",
      "Segmento":    q.segmento||"",
      "Preço negociado": (parseFloat(q.valor)||0).toFixed(2).replace(".",","),
      "Forma Pagamento": q.pgto||"",
      "Liberação":   q.liberado?"Liberado":"Pendente",
      "Data da liberação": q.liberado&&q.liberadoEm
        ? new Date(q.liberadoEm).toLocaleString("pt-BR",{day:"2-digit",month:"2-digit",year:"numeric",hour:"2-digit",minute:"2-digit"})
        : q.obs||""
    }));
    setExportRows(rows);
    setShowExport(true);
  };
  const exportCSV=(data)=>doExport(data);
  const exportXLS=(data)=>doExport(data);
  const doExportConsultaXLS=(data,statusLabel,dateRange)=>{
    const{de,ate}=dateRange||{de:"",ate:""};
    let dadosFiltrados=data;
    if(de)dadosFiltrados=dadosFiltrados.filter(q=>q.criadoEm&&q.criadoEm.slice(0,10)>=de);
    if(ate)dadosFiltrados=dadosFiltrados.filter(q=>q.criadoEm&&q.criadoEm.slice(0,10)<=ate);
    const fmtValorXLS=v=>{const n=parseFloat(v)||0;return n.toLocaleString("pt-BR",{style:"currency",currency:"BRL"});};
    const fmtValidadeXLS=d=>d?d.split("-").reverse().join("/"):"";
    const fmtDataReg=d=>{if(!d)return"";try{return new Date(d).toLocaleDateString("pt-BR",{day:"2-digit",month:"2-digit",year:"numeric",timeZone:"America/Sao_Paulo"});}catch{return d.slice(0,10).split("-").reverse().join("/");}};
    const escXLS=s=>String(s??"").replace(/&/g,"&amp;").replace(/</g,"&lt;").replace(/>/g,"&gt;").replace(/\n/g," ").replace(/\r/g,"");
    const headersXLS=["Nº do Orçamento","CBA","Valor com Desconto","Forma de Pagamento","Validade","Observações","Concorrência","Valor Concorrência","Pgto Concorrência","Loja","Vendedor Responsável","Data de Registro"];
    const rowsHtmlXLS=dadosFiltrados.map(q=>{
      const concs=parseConcObs(q.obs||"");
      const concNome=concs.length>0?concs.map(c=>c.empresa).join(" | "):"";
      const concValorStr=concs.length>0?concs.map(c=>c.valor?fmtValorXLS(c.valor):"").join(" | "):"";
      const concPgtoStr=concs.length>0?concs.map(c=>c.pgto||"").join(" | "):"";
      const obsLimpa=(q.obs||"").split("\n\n📊 CONCORRENTES:")[0].split("CONCORRENTES:")[0].trim();
      return"<tr>"+
        "<td>"+escXLS(q.numero)+"</td>"+
        "<td>"+escXLS(q.cba)+"</td>"+
        "<td>"+escXLS(fmtValorXLS(q.valor))+"</td>"+
        "<td>"+escXLS(q.pgto)+"</td>"+
        "<td>"+escXLS(fmtValidadeXLS(q.validade))+"</td>"+
        "<td>"+escXLS(obsLimpa)+"</td>"+
        "<td>"+escXLS(concNome)+"</td>"+
        "<td>"+escXLS(concValorStr)+"</td>"+
        "<td>"+escXLS(concPgtoStr)+"</td>"+
        "<td>"+escXLS(q.loja)+"</td>"+
        "<td>"+escXLS(q.vendedor||"")+"</td>"+
        "<td>"+escXLS(fmtDataReg(q.criadoEm))+"</td>"+
        "</tr>";
    }).join("");
    const tableHtmlXLS="<table border=\"1\"><thead><tr>"+headersXLS.map(h=>"<th style=\"background:var(--fx-ac,#CC1F1F);color:#fff;padding:6px 10px;font-weight:bold;\">"+h+"</th>").join("")+"</tr></thead><tbody>"+rowsHtmlXLS+"</tbody></table>";
    const excelHtmlXLS="<html xmlns:o=\"urn:schemas-microsoft-com:office:office\" xmlns:x=\"urn:schemas-microsoft-com:office:excel\" xmlns=\"http://www.w3.org/TR/REC-html40\">"+
      "<head><meta charset=\"utf-8\" />"+
      "<!--[if gte mso 9]><xml><x:ExcelWorkbook><x:ExcelWorksheets><x:ExcelWorksheet>"+
      "<x:Name>Fox Negociações</x:Name>"+
      "<x:WorksheetOptions><x:DisplayGridlines/></x:WorksheetOptions>"+
      "</x:ExcelWorksheet></x:ExcelWorksheets></x:ExcelWorkbook></xml><![endif]-->"+
      "</head><body>"+tableHtmlXLS+"</body></html>";
    const sufixoData=(de||ate)?("_"+(de?de.split("-").reverse().join(""):"")+(de&&ate?"_a_":"")+(ate?ate.split("-").reverse().join(""):"")):"";
    const blob=new Blob(["\ufeff"+excelHtmlXLS],{type:"application/vnd.ms-excel"});
    const url=URL.createObjectURL(blob);
    const a=document.createElement("a");
    a.href=url;
    a.download="Fox_Negociacoes_"+statusLabel.replace(/\s+/g,"_")+sufixoData+".xls";
    document.body.appendChild(a);a.click();document.body.removeChild(a);
    URL.revokeObjectURL(url);
    toast_("✅ Planilha gerada! "+dadosFiltrados.length+" registro(s). Abra o arquivo .xls no Excel.");
  };
  const registrarLogin=async(email,nome)=>{
    try{
      const ip=await fetch("https://api.ipify.org?format=json").then(r=>r.json()).then(d=>d.ip).catch(()=>"");
      const h={"apikey":SUPA_KEY,"Authorization":"Bearer "+tokenAtual(),"Content-Type":"application/json"};
      await fetch(SUPA_URL+"/rest/v1/logs_usuarios",{method:"POST",headers:h,body:JSON.stringify({email,nome,ip,acao:"login"})});
    }catch(e){}
  };
  const doLogin=async()=>{
    const email=loginForm.email.trim().toLowerCase(),senha=loginForm.pass;
    if(!email||!senha){setLoginErr("Informe e-mail e senha.");return;}
    setLoginErr("");
    const {data,error}=await (window.FoxLogin?window.FoxLogin.entrar(sb,{email,password:senha}):sb.auth.signInWithPassword({email,password:senha}));
    if(error){setLoginErr(error.mensagem||"E-mail ou senha incorretos.");return;}
    const s=await entrarComSessao(data.session);if(!s)return;
    setTab(destinoInicial(s));registrarLogin(s.email,s.username);
  };
  const doLogout=()=>{sb.auth.signOut();setSession(null);setLoginForm({email:"",pass:""});setLoginErr("");setResult(null);setNotFound(false);};
  const doAlterarSenha=async()=>{
    const{email,senhaAtual,novaSenha,confirmar}=alterarForm;
    if(!email||!senhaAtual||!novaSenha||!confirmar){setAlterarMsg({txt:"Preencha todos os campos.",ok:false});return;}
    if(novaSenha!==confirmar){setAlterarMsg({txt:"Nova senha e confirmação não coincidem.",ok:false});return;}
    if(novaSenha.length<8){setAlterarMsg({txt:"A nova senha precisa ter pelo menos 8 caracteres.",ok:false});return;}
    const {error}=await sb.auth.signInWithPassword({email:email.trim().toLowerCase(),password:senhaAtual});
    if(error){setAlterarMsg({txt:"E-mail ou senha atual incorretos.",ok:false});return;}
    const {error:e2}=await sb.auth.updateUser({password:novaSenha});
    await sb.auth.signOut();
    if(e2){setAlterarMsg({txt:"Não foi possível trocar a senha: "+e2.message,ok:false});return;}
    setAlterarMsg({txt:"Senha alterada! Faça login com a nova senha.",ok:true});
    setAlterarForm({email:"",senhaAtual:"",novaSenha:"",confirmar:""});
    setTimeout(()=>{setShowAlterarSenha(false);setAlterarMsg({txt:"",ok:true});},2000);
  };
  // Depois de clicar no link do e-mail "criar nova senha"
  const doSalvarSenhaRecuperada=async()=>{
    const{a,b}=novaSenhaRec;
    if(a.length<8){setNovaSenhaRec(x=>({...x,msg:"A senha precisa ter pelo menos 8 caracteres."}));return;}
    if(a!==b){setNovaSenhaRec(x=>({...x,msg:"As duas senhas não são iguais."}));return;}
    const {error}=await sb.auth.updateUser({password:a});
    if(error){setNovaSenhaRec(x=>({...x,msg:"Erro: "+error.message}));return;}
    await sb.auth.signOut();history.replaceState(null,"",location.pathname);
    setRecuperando(false);setNovaSenhaRec({a:"",b:"",msg:""});setLoginErr("");
    setAlterarMsg({txt:"",ok:true});toast_("Senha criada! Agora é só entrar. ✅");
  };
  // Admin define a senha direto (SQL 43): o e-mail do Supabase não chega para a equipe (TI, 02/12/2026)
  const gerarSenhaFox=()=>{const L="ABCDEFGHJKMNPQRSTUVWXYZ",l="abcdefghjkmnpqrstuvwxyz",N="23456789",r=x=>x[crypto.getRandomValues(new Uint32Array(1))[0]%x.length];return "Fox"+r(L)+r(l)+r(l)+r(N)+r(N)+r(N)+r(N);};
  const doAdminAlterarSenha=async()=>{
    const senha=String(adminNovaSenha||"").trim(),trocar=adminSenhaModal.trocar!==false;
    if(senha.length<8){toast_("A senha precisa ter pelo menos 8 letras ou números.",false);return;}
    if(/\s/.test(senha)){toast_("A senha não pode ter espaço.",false);return;}
    const {error}=await sb.rpc("admin_definir_senha",{p_id:adminSenhaModal.id,p_senha:senha,p_trocar:trocar});
    if(error){toast_(/admin_definir_senha|schema cache|function/i.test(error.message||"")?"Falta rodar o passo 43 no Supabase.":"Erro: "+error.message,false);return;}
    const pn=String(adminSenhaModal.nome||"").trim().split(/\s+/)[0];
    setAdminSenhaModal(m=>({...m,pronto:`Olá, ${pn}! Sua senha ${trocar?"provisória ":""}do FOXNET:\n\nE-mail: ${m.email}\nSenha: ${senha}\n\n`+(trocar?"Ao entrar, o sistema vai pedir para você criar a sua senha pessoal (8 letras ou números, ou mais).":"Guarde esta senha.")}));
    toast_("Senha de "+pn+" definida ✅");
  };
  const saveVendedores=async(lista)=>{
    try{
      const h={"apikey":SUPA_KEY,"Authorization":"Bearer "+tokenAtual(),"Content-Type":"application/json","Prefer":"resolution=merge-duplicates"};
      await fetch(SUPA_URL+"/rest/v1/configuracoes",{method:"POST",headers:h,body:JSON.stringify({chave:"vendedores",valor:lista})});
      setVendedores(lista);toast_("Vendedores atualizados! ✅");
    }catch(e){toast_("Erro ao salvar.",false);}
  };
  const doAdd=async(forcar=false)=>{
    if(!form.numero||!form.cba||!form.medida||!form.segmento||!form.loja||!form.vendedor||!form.valor||!form.pgto||!form.validade){toast_("Preencha todos os campos.",false);return;}
    if(quotes.find(q=>q.numero===form.numero.trim()&&q.tipo===form.tipo)){toast_("Número já cadastrado.",false);return;}
    if(!forcar&&concAdicionados.length===0&&!form.erroInterno){setShowConcAviso(true);return;}
    try{
      const db = await supa.from("descontos");
      const {error} = await db.insert({
        tipo:form.tipo, numero:form.numero.trim(), cba:form.cba, medida:form.medida,
        segmento:form.segmento, loja:form.loja, valor:form.valor, pgto:form.pgto,
        validade:form.validade, obs:form.obs+(concAdicionados.length>0?"\n\n📊 CONCORRENTES:\n"+concAdicionados.map(x=>`• ${x.empresa}: ${parseFloat(x.valor).toLocaleString("pt-BR",{style:"currency",currency:"BRL"})} (${x.pgto})`).join("\n"):""), liberado:false,
        negociador_nome:session.username, negociador_email:session.email, vendedor:form.vendedor||null,
        telefone_cliente:(form.telefone||"").trim()||null,
        anexo_base64:anexo?anexo.base64:null,
        anexo_tipo:anexo?anexo.tipo:null,
        anexo_nome:anexo?anexo.nome:null
      });
      if(error){console.error("Supabase error:",error);if(/duplicate|descontos_numero_tipo_unico|23505/i.test(String(error))){toast_("Esse número já está cadastrado.",false);return;}toast_("Erro ao salvar: "+String(error).substring(0,80),false);return;}
      const obsCompleto=form.obs+(concAdicionados.length>0?"\n\n📊 CONCORRENTES:\n"+concAdicionados.map(x=>`• ${x.empresa}: ${parseFloat(x.valor).toLocaleString("pt-BR",{style:"currency",currency:"BRL"})} (${x.pgto})`).join("\n"):"");
      form.medida=form.medida.toUpperCase();const novo={...form,numero:form.numero.trim(),telefoneCliente:(form.telefone||"").trim()||null,criadoEm:new Date().toISOString(),negociadorNome:session.username,negociadorEmail:session.email,liberado:false,obs:obsCompleto,anexoBase64:anexo?anexo.base64:null,anexoTipo:anexo?anexo.tipo:null,anexoNome:anexo?anexo.nome:null,erroInterno:form.erroInterno||false};
      setQuotes(prev=>[novo,...prev]);
      setForm({tipo:"orcamento",numero:"",cba:"",medida:"",segmento:"",loja:"",vendedor:"",valor:"",pgto:"",validade:"",obs:"",telefone:"",erroInterno:false});
      setAnexo(null);
      setConcAdicionados([]);setConcQuery("");setConcValor("");setConcPgto("");
      toast_("Desconto cadastrado!");
    }catch(e){toast_("Erro ao salvar.",false);}
  };
  const doDel=async id=>{
    try{
      const db = await supa.from("descontos");
      await db.delete({numero:id.numero, tipo:id.tipo});
      setQuotes(prev=>prev.filter(q=>!(q.numero===id.numero&&q.tipo===id.tipo)));
      toast_("Removido.");
    }catch(e){toast_("Erro ao remover.",false);}
  };
  const doSearch=async()=>{
    const q=quotes.find(q=>q.numero.toLowerCase()===search.trim().toLowerCase());
    if(q){
      setResult(q);setNotFound(false);
      if(q.anexoNome&&!q.anexoBase64){
        try{
          const headers={"apikey":SUPA_KEY,"Authorization":"Bearer "+tokenAtual()};
          const r=await fetch(`${SUPA_URL}/rest/v1/descontos?numero=eq.${encodeURIComponent(q.numero)}&tipo=eq.${q.tipo}&select=anexo_base64`,{headers});
          const d=await r.json();
          if(d&&d[0]&&d[0].anexo_base64){
            const atualizado={...q,anexoBase64:d[0].anexo_base64};
            setResult(atualizado);
            setQuotes(prev=>prev.map(x=>x.numero===q.numero&&x.tipo===q.tipo?atualizado:x));
          }
        }catch(e){}
      }
    }else{setResult(null);setNotFound(true);}
  };
  const clickRow=q=>{setSearch(q.numero);setResult(q);setNotFound(false);window.scrollTo({top:0,behavior:"smooth"});};
  const doLiberar=async(q,e)=>{
    if(e)e.stopPropagation();
    if(!podeMexer(session))return soVer();
    const nowLib=!q.liberado;
    const ldata=nowLib?{liberadorNome:session.username,liberadorEmail:session.email,liberadoEm:new Date().toISOString()}:{liberadorNome:null,liberadorEmail:null,liberadoEm:null};
    try{
      const db = await supa.from("descontos");
      await db.update({
        liberado:nowLib,
        liberador_nome:ldata.liberadorNome,
        liberador_email:ldata.liberadorEmail,
        liberado_em:ldata.liberadoEm
      },{numero:q.numero,tipo:q.tipo});
      setQuotes(prev=>prev.map(x=>(x.numero===q.numero&&x.tipo===q.tipo)?{...x,liberado:nowLib,...ldata}:x));
      if(result&&result.numero===q.numero&&result.tipo===q.tipo)setResult(prev=>({...prev,liberado:nowLib,...ldata}));
      toast_(nowLib?"Desconto liberado!":"Liberação removida.");
    }catch(e){toast_("Erro.",false);}
  };
  const doAddUser=async()=>{
    const em=newUser.email.trim().toLowerCase(),nome=newUser.nome.trim();
    if(!nome||!em||!newUser.pass){toast_("Preencha nome, e-mail e senha.",false);return;}
    if(newUser.pass.length<8){toast_("A senha precisa ter pelo menos 8 caracteres.",false);return;}
    if(!newUser.roles.length&&!newUser.loja){toast_("Escolha um nível de acesso ou a loja (para as Ligações).",false);return;}
    if(users.find(x=>x.email.toLowerCase()===em)){toast_("E-mail já cadastrado.",false);return;}
    try{
      const {data,error}=await clienteAvulso().auth.signUp({email:em,password:newUser.pass,options:{data:{nome},emailRedirectTo:location.origin+"/descontos"}});
      if(error){toast_("Erro ao criar: "+error.message,false);return;}
      const uid=data.user&&data.user.id;
      if(!uid||(data.user.identities&&data.user.identities.length===0)){toast_("Esse e-mail já tem cadastro. Use \"Ativar\" ou mude o nível na lista.",false);return;}
      const {error:e2}=await sb.from("perfis").upsert({id:uid,nome,email:em,funcoes:newUser.roles,loja:newUser.loja||null,ativo:true});
      if(e2){toast_("Login criado, mas houve erro ao gravar o nível: "+e2.message,false);return;}
      setNewUser({nome:"",email:"",pass:"",roles:["televendas"],loja:"",foto:null});
      toast_("Acesso criado! "+nome+" recebe um e-mail para confirmar o cadastro.");
      carregarUsuarios();
    }catch(e){toast_("Erro ao criar o acesso.",false);}
  };
  const doDelUser=async em=>{
    const u=users.find(x=>x.email===em);if(!u)return;
    if(u.email===session.email){toast_("Você não pode desativar a sua própria conta.",false);return;}
    const ativo=!u.ativo;
    const {error}=await sb.from("perfis").update({ativo}).eq("id",u.id);
    if(error){toast_("Erro: "+error.message,false);return;}
    setUsers(prev=>prev.map(x=>x.id===u.id?{...x,ativo}:x));
    toast_(ativo?"Acesso reativado.":"Acesso desativado. A pessoa não consegue mais entrar.");
  };
  const filtered=useMemo(()=>quotes.filter(q=>{
    if(q.erroInterno)return false;
    if(q.perdida)return false;
    if(dash.loja&&q.loja!==dash.loja)return false;
    if(dash.segmento&&q.segmento!==dash.segmento)return false;
    if(dash.medida&&!q.medida.toLowerCase().includes(dash.medida.toLowerCase().trim()))return false;
    if(dash.dataIni&&q.criadoEm<dash.dataIni)return false;
    if(dash.dataFim&&q.criadoEm>dash.dataFim+"T23:59:59")return false;
    return true;
  }),[quotes,dash]);
  // Negociações para a CONVERSÃO (rankings de loja e de vendedor): as mesmas do Dashboard, mas COM as perdidas e vencidas
  // (antes elas ficavam de fora e a conversão dava perto de 100%). Igual às abas do Consultar (TI, 27/11/2026):
  // Fechou = Liberados + Venda concluída (Movere) · Perdida = marcada à mão · Vencida = passou da validade · Pendente = válida.
  const negociadasTodas=useMemo(()=>quotes.filter(q=>{
    if(dash.loja&&q.loja!==dash.loja)return false;
    if(dash.segmento&&q.segmento!==dash.segmento)return false;
    if(dash.medida&&!q.medida.toLowerCase().includes(dash.medida.toLowerCase().trim()))return false;
    if(dash.dataIni&&q.criadoEm<dash.dataIni)return false;
    if(dash.dataFim&&q.criadoEm>dash.dataFim+"T23:59:59")return false;
    return true;
  }),[quotes,dash]);
  const negociadas=useMemo(()=>negociadasTodas.filter(q=>!q.erroInterno),[negociadasTodas]);
  // "Erro interno" não entra na conversão: aparece só na coluna "Erros"
  const errosPor=(campo,valor)=>negociadasTodas.filter(q=>q.erroInterno&&q[campo]===valor).length;
  const mChart=useMemo(()=>{const c={};filtered.forEach(q=>{c[q.medida]=(c[q.medida]||0)+1;});return Object.entries(c).sort((a,b)=>b[1]-a[1]).slice(0,10).map(([name,value])=>({name,value}));},[filtered]);
  const sChart=useMemo(()=>{const c={};filtered.forEach(q=>{c[q.segmento]=(c[q.segmento]||0)+1;});return Object.entries(c).sort((a,b)=>b[1]-a[1]).map(([name,value])=>({name,value}));},[filtered]);
  const lChart=useMemo(()=>{const c={};filtered.forEach(q=>{c[q.loja]=(c[q.loja]||0)+1;});return Object.entries(c).sort((a,b)=>b[1]-a[1]).map(([name,value])=>({name,value}));},[filtered]);
  const totVal=useMemo(()=>filtered.reduce((s,q)=>s+(parseFloat(q.valor)||0),0),[filtered]);
  const chartColors=["#CC1F1F","#E02020","#A01515","#FF4444","#880E0E","#FF7070","#CC5555","#991111"];
  // Ações das linhas sempre com a versão atual das funções (a lista é memorizada)
  const acoes=useRef({});
  acoes.current={clickRow,doLiberar,doDel};
  const ehAdmin=session?.role==="admin";
  const mexe=podeMexer(session);
  useEffect(()=>{ if(ehAdmin&&window.FoxTema&&window.FoxTema.admin) window.FoxTema.admin(); },[ehAdmin]); // botão 🩺 Monitor no FOXNET
  const listaConsultar=useMemo(()=>quotesPorStatus.slice(0,limiteLista).map(q=>(
          <div className="list-row cl" key={q._id||q.tipo+q.numero} onClick={()=>acoes.current.clickRow(q)}>
            <span className="list-num" style={{background:"var(--fx-ac,#CC1F1F)",color:"#fff",padding:"6px 10px",borderRadius:6,textAlign:"center",minWidth:88,display:"inline-flex",alignItems:"center",justifyContent:"center",flexShrink:0,fontSize:14,letterSpacing:"1.5px"}}>#{q.numero}</span>
            <div style={{flex:1}}>
              <div className="list-d">{q.medida} · {q.segmento}</div>
              <div className="list-m">{q.loja} · {q.pgto} · val. {fmtDate(q.validade)}</div>
            </div>
            <span className={`badge ${q.tipo==="os"?"b-os":"b-orc"}`} style={{marginLeft:6}}>{q.tipo==="os"?"O.S.":"ORC."}</span>
            <span className="list-val">{fmtVal(q.valor)}</span>
            <span className={`badge ${vendeuSemLib(q)?"b-lib":q.perdida?"b-exp":q.liberado?"b-lib":isExp(q.validade)?"b-exp":"b-valid"}`} style={{marginLeft:8}} title={vendeuSemLib(q)?"Cliente comprou (conferido no Movere pelo telefone)":undefined}>{vendeuSemLib(q)?"✅ Vendeu":q.perdida?"Perdida":q.liberado?"Liberado":isExp(q.validade)?"Expirado":"Válido"}</span>
            <div style={{display:"flex",flexDirection:"column",alignItems:"flex-end",gap:2,marginLeft:8,flexShrink:0}}>
              <span className={`badge ${q.liberado?"b-lib":"b-pend"}`}>{q.liberado?"✓ LIB.":"PEND."}</span>
              {q.liberado&&q.liberadorNome&&<span style={{fontSize:9,color:MUTED}}>{q.liberadorNome}</span>}
            </div>
            {mexe&&<button onClick={e=>acoes.current.doLiberar(q,e)} style={{marginLeft:8,background:q.liberado?"var(--fx-okbg,#1A2E1A)":RED,color:"#fff",border:"none",borderRadius:6,padding:"5px 12px",fontFamily:"'Inter',sans-serif",fontWeight:700,fontSize:12,cursor:"pointer",flexShrink:0,whiteSpace:"nowrap"}}>
              {q.liberado?"✓":"Liberar"}
            </button>}
            {ehAdmin&&<button onClick={e=>{e.stopPropagation();if(window.confirm("Excluir esta negociação?"))acoes.current.doDel({numero:q.numero,tipo:q.tipo});}} style={{marginLeft:4,background:"transparent",color:"var(--fx-ertx,#E57373)",border:"1px solid rgba(229,115,115,0.3)",borderRadius:6,padding:"5px 10px",fontFamily:"'Inter',sans-serif",fontSize:12,cursor:"pointer",flexShrink:0}}>🗑</button>}
          </div>
  )),[quotesPorStatus,limiteLista,ehAdmin,mexe]);
  if(!session&&recuperando)return(<><style>{css}</style><div className="login-wrap"><div className="login-card">
    <h1 className="login-t" style={{marginBottom:6}}>Criar nova senha</h1>
    <p style={{fontSize:12,color:MUTED,marginBottom:18,textAlign:"center"}}>Escolha uma senha com pelo menos 8 caracteres.</p>
    {novaSenhaRec.msg&&<div className="login-err">{novaSenhaRec.msg}</div>}
    <div className="login-f"><label>Nova senha</label><input type="password" value={novaSenhaRec.a} onChange={e=>setNovaSenhaRec(x=>({...x,a:e.target.value}))} autoFocus/></div>
    <div className="login-f"><label>Repita a nova senha</label><input type="password" value={novaSenhaRec.b} onChange={e=>setNovaSenhaRec(x=>({...x,b:e.target.value}))} onKeyDown={e=>e.key==="Enter"&&doSalvarSenhaRecuperada()}/></div>
    <button className="btn-login" onClick={doSalvarSenhaRecuperada}>Salvar senha</button>
  </div></div>{toast&&<div className={`toast ${toast.ok?"t-ok":"t-err"}`}>{toast.msg}</div>}</>);
  if(!session)return(<><style>{css}</style><div className="login-wrap"><div className="login-card">
    <div className="login-logo"><img src="/logo-fox.png" alt="Fox Pneus" style={{width:76,height:76,objectFit:"contain"}}/></div>
    <div className="login-t">Sistema de Descontos</div>
    <div className="login-s">Acesso restrito · Fox Pneus</div>
    {loginErr&&<div className="login-err">{loginErr}</div>}
    {!showAlterarSenha&&<>
      <div className="login-f"><label>E-mail</label><input type="email" placeholder="seu@email.com" value={loginForm.email} onChange={e=>setLoginForm(f=>({...f,email:e.target.value}))} onKeyDown={e=>e.key==="Enter"&&doLogin()}/></div>
      <div className="login-f"><label>Senha</label><input type="password" placeholder="Senha" value={loginForm.pass} onChange={e=>setLoginForm(f=>({...f,pass:e.target.value}))} onKeyDown={e=>e.key==="Enter"&&doLogin()}/></div>
      <button className="btn-login" onClick={doLogin}>Entrar</button>
      <div className="login-hint">Somente usuários cadastrados pelo administrador.</div>
      <div style={{textAlign:"center",marginTop:10}}><span onClick={()=>{setShowAlterarSenha(true);setAlterarMsg({txt:"",ok:true});}} style={{color:RED,fontSize:12,fontWeight:700,cursor:"pointer"}}>Alterar senha</span></div>
    </>}
    {showAlterarSenha&&<>
      <div style={{fontSize:13,fontWeight:700,color:"var(--fx-tx3,#888)",marginBottom:14,textAlign:"center",textTransform:"uppercase",letterSpacing:1}}>Alterar Senha</div>
      {alterarMsg.txt&&<div style={{background:alterarMsg.ok?"#0D2010":"#2A0A0A",border:"1px solid "+(alterarMsg.ok?GREEN:RED),borderRadius:8,padding:"10px 14px",fontSize:13,color:alterarMsg.ok?GREEN:RED,marginBottom:12,textAlign:"center"}}>{alterarMsg.txt}</div>}
      <div className="login-f"><label>Seu E-mail</label><input type="email" placeholder="seu@email.com" value={alterarForm.email} onChange={e=>setAlterarForm(f=>({...f,email:e.target.value}))}/></div>
      <div className="login-f"><label>Senha Atual</label><input type="password" placeholder="Senha atual" value={alterarForm.senhaAtual} onChange={e=>setAlterarForm(f=>({...f,senhaAtual:e.target.value}))}/></div>
      <div className="login-f"><label>Nova Senha</label><input type="password" placeholder="Nova senha" value={alterarForm.novaSenha} onChange={e=>setAlterarForm(f=>({...f,novaSenha:e.target.value}))}/></div>
      <div className="login-f"><label>Confirmar Nova Senha</label><input type="password" placeholder="Confirmar" value={alterarForm.confirmar} onChange={e=>setAlterarForm(f=>({...f,confirmar:e.target.value}))} onKeyDown={e=>e.key==="Enter"&&doAlterarSenha()}/></div>
      <button className="btn-login" onClick={doAlterarSenha}>Alterar Senha</button>
      <div style={{textAlign:"center",marginTop:10}}><span onClick={()=>{setShowAlterarSenha(false);setAlterarForm({email:"",senhaAtual:"",novaSenha:"",confirmar:""});setAlterarMsg({txt:"",ok:true});}} style={{color:"var(--fx-tx4,#666)",fontSize:12,cursor:"pointer"}}>← Voltar ao login</span></div>
    </>}
  </div></div>{toast&&<div className={`toast ${toast.ok?"t-ok":"t-err"}`}>{toast.msg}</div>}</>);
  return(<><style>{css}</style><div className="wrap">
    {/* ── SIDEBAR ── */}
    <div className="sidebar">
      <div className="sb-brand">
        <div className="brand-icon"><img src="/logo-fox.png" alt="Fox Pneus" style={{width:40,height:40,objectFit:"contain"}}/></div>
        <div className="brand-name">Fox Pneus</div>
        <div className="brand-sub">Sistema de Descontos</div>
      </div>
      <nav className="sb-nav">
        {(hasRole(session,"admin")||hasRole(session,"gerente"))&&<div className={`tab ${tab==="dashboard"?"active":""}`} onClick={()=>{setTab("dashboard");setDashKey(k=>k+1);}}><span className="tab-dot"/>Dashboard</div>}
        {hasRole(session,"cadastrar1")&&!hasRole(session,"admin")&&<div className={`tab ${tab==="inteldash"?"active":""}`} onClick={()=>setTab("inteldash")}><span className="tab-dot"/>Inteligência</div>}
        {(hasRole(session,"televendas")||hasRole(session,"cadastrar1")||hasRole(session,"cadastrar2")||hasRole(session,"cadastrar_full"))&&<div className={`tab ${tab==="cadastrar"?"active":""}`} onClick={()=>setTab("cadastrar")}><span className="tab-dot"/>Cadastrar</div>}
        {(hasRole(session,"comercial")||hasRole(session,"admin")||hasRole(session,"cadastrar2")||hasRole(session,"consultar"))&&<div className={`tab ${tab==="consultar"?"active":""}`} onClick={()=>{setTab("consultar");setResult(null);setNotFound(false);}}><span className="tab-dot"/>Consultar</div>}
        {hasRole(session,"admin")&&<div className="tab" title="Pessoas e acessos de todos os sistemas (TI, 20/12/2026: a aba Usuários saiu daqui)" onClick={()=>{location.href=location.hostname==="fox-descontos.vercel.app"?"https://foxnet-intranet.vercel.app/admin/acessos":"/admin/acessos";}}><span className="tab-dot"/>🔐 Acessos ↗</div>}
        {hasRole(session,"admin")&&<div className={`tab ${tab==="logs"?"active":""}`} onClick={async()=>{setTab("logs");try{const h={"apikey":SUPA_KEY,"Authorization":"Bearer "+tokenAtual()};const r=await fetch(SUPA_URL+"/rest/v1/logs_consulta?order=created_at.desc&limit=200",{headers:h});const d=await r.json();if(Array.isArray(d))setLogs(d);}catch(e){}}}><span className="tab-dot"/>Logs</div>}
        {hasRole(session,"admin")&&<div className={`tab ${tab==="atividade"?"active":""}`} onClick={async()=>{setTab("atividade");try{const h={"apikey":SUPA_KEY,"Authorization":"Bearer "+tokenAtual()};const [r1,r2]=await Promise.all([fetch(SUPA_URL+"/rest/v1/logs_usuarios?order=created_at.desc&limit=500",{headers:h}),fetch(SUPA_URL+"/rest/v1/logs_consulta?order=created_at.desc&limit=500",{headers:h})]);const [d1,d2]=await Promise.all([r1.json(),r2.json()]);if(Array.isArray(d1))setLogsUsuarios(d1);if(Array.isArray(d2))setLogs(d2);}catch(e){}}}><span className="tab-dot"/>Atividade</div>}
      </nav>
      <div className="sb-footer">
        <div className="chip">
          <span style={{fontSize:16}}>{session.role==="admin"?"🛡️":session.role==="televendas"?"📞":session.role==="cadastrar1"?"🔍":session.role==="cadastrar2"?"✏️":"🤝"}</span>
          <div><div style={{fontSize:12,fontWeight:700,color:"var(--fx-tx,#F0F0F0)"}}>{session.username}</div><div style={{fontSize:10,color:roleColor(session.role)}}>{roleName(session.role)}</div></div>
        </div>
        <button className="logout" onClick={doLogout}>Sair</button>
      </div>
    </div>
    {/* ── CONTEÚDO ── */}
    <div className="content-wrap">
    <div className="main">
    {/* Faixa do topo, à direita: o 🎨 da paleta de cores entra aqui (public/paleta.js) */}
    <div className="topo-acoes" id="topo-acoes"></div>
    {/* DASHBOARD */}
    {tab==="dashboard"&&(session.role==="admin"||hasRole(session,"gerente"))&&(<div key={dashKey}>
        <div style={{display:"flex",alignItems:"center",justifyContent:"space-between",marginBottom:16,flexWrap:"wrap",gap:12,borderBottom:"1px solid var(--fx-bd,#1E1E1E)",paddingBottom:14}}>
          <div style={{display:"flex",alignItems:"center",gap:12}}>
            <div style={{width:4,height:28,background:RED,borderRadius:2}}/>
            <div>
              <div style={{fontFamily:"'Bebas Neue',sans-serif",fontSize:22,letterSpacing:2,color:"var(--fx-tx0,#fff)"}}>INTELIGÊNCIA COMERCIAL</div>
              <div style={{fontSize:11,color:"var(--fx-tx4,#555)",letterSpacing:1}}>FOX PNEUS · SISTEMA DE DESCONTOS</div>
            </div>
          </div>
          <button className="btn-out" onClick={()=>exportXLS(filtered.length>0?filtered:quotes)}>⬇ Exportar ({(filtered.length>0?filtered:quotes).length})</button>
        </div>
        {/* Filtros */}
        <div className="card" style={{marginBottom:10,padding:"12px 16px"}}>
          <div style={{fontSize:11,fontWeight:700,color:MUTED,letterSpacing:1,textTransform:"uppercase",marginBottom:10}}>Filtros</div>
          <div className="filter-row">
            <div className="field" style={{flex:1}}><label>Data inicial</label><input type="date" value={dash.dataIni} onChange={e=>setDash(d=>({...d,dataIni:e.target.value}))}/></div>
            <div className="field" style={{flex:1}}><label>Data final</label><input type="date" value={dash.dataFim} onChange={e=>setDash(d=>({...d,dataFim:e.target.value}))}/></div>
            <div className="field" style={{flex:1}}><label>Loja</label><select value={dash.loja} onChange={e=>setDash(d=>({...d,loja:e.target.value}))}><option value="">Todas</option>{LOJAS.map(l=><option key={l}>{l}</option>)}</select></div>
            <div className="field" style={{flex:1}}><label>Segmento</label><select value={dash.segmento} onChange={e=>setDash(d=>({...d,segmento:e.target.value}))}><option value="">Todos</option>{SEGS.map(s=><option key={s}>{s}</option>)}</select></div>
            <div className="field" style={{flex:1,minWidth:140}}><label>Medida</label><input type="text" placeholder="Ex: 175/75R13" value={dash.medida} onChange={e=>setDash(d=>({...d,medida:e.target.value.toUpperCase()}))}/></div>
            <div style={{display:"flex",alignItems:"flex-end"}}><button className="btn-sm" onClick={()=>setDash({dataIni:"",dataFim:"",loja:"",segmento:"",medida:""})} style={{height:40,padding:"0 14px",borderRadius:7}}>Limpar</button></div>
          </div>
        </div>
        {/* KPIs: mesma conta dos rankings (abas do Consultar), no período escolhido */}
        {(()=>{const K=contarNeg(negociadas);return(
        <div className="stat-grid">
          <div className="stat-card" style={{borderTop:"3px solid "+RED}}>
            <div className="stat-lbl">Total negociações</div>
            <div className="stat-val" style={{color:RED}}><AnimatedNumber value={K.total}/></div>
            <div className="stat-sub">no período (sem erro interno)</div>
          </div>
          <div className="stat-card" style={{borderTop:"3px solid "+GREEN}}>
            <div className="stat-lbl">Fechadas</div>
            <div className="stat-val" style={{color:GREEN}}><AnimatedNumber value={K.fechou}/></div>
            <div className="stat-sub">{K.conv}% de conversão · liberadas + venda no Movere</div>
          </div>
          <div className="stat-card" style={{borderTop:"3px solid "+AMBER}}>
            <div className="stat-lbl">Válidos</div>
            <div className="stat-val" style={{color:AMBER}}><AnimatedNumber value={K.pendente}/></div>
            <div className="stat-sub">no prazo, ainda em negociação</div>
          </div>
          <div className="stat-card" style={{borderTop:"3px solid #888"}}>
            <div className="stat-lbl">Vencidas</div>
            <div className="stat-val" style={{color:MUTED}}><AnimatedNumber value={K.vencida}/></div>
            <div className="stat-sub">não fechadas no prazo</div>
          </div>
          <div className="stat-card" style={{borderTop:"3px solid var(--fx-ac3,#8B0000)",boxShadow:"inset 0 1px 0 #8B000033"}}>
            <div className="stat-lbl" style={{display:"flex",alignItems:"center",gap:4}}>{<svg width="16" height="16" viewBox="0 0 28 28" fill="none" style={{display:"inline-block",verticalAlign:"middle",marginRight:4}}><circle cx="14" cy="14" r="13" fill="#1A0000" stroke="#8B0000" strokeWidth="1.5"/><line x1="8" y1="8" x2="20" y2="20" stroke="#CC2222" strokeWidth="3" strokeLinecap="round"/><line x1="20" y1="8" x2="8" y2="20" stroke="#CC2222" strokeWidth="3" strokeLinecap="round"/><path d="M14 1 L13 5 L15.5 4 L14.5 8" stroke="#8B0000" strokeWidth="1" strokeLinecap="round" fill="none"/><path d="M25 9 L27 13" stroke="#8B0000" strokeWidth="1" strokeLinecap="round" fill="none"/><path d="M1 18 L3 16" stroke="#8B0000" strokeWidth="1" strokeLinecap="round" fill="none"/></svg>}Perdidas</div>
            <div className="stat-val" style={{color:"var(--fx-ertx,#CC4444)"}}><AnimatedNumber value={K.perdida}/></div>
            <div className="stat-sub">marcadas como perdidas pela equipe</div>
          </div>
        </div>);})()}
        {filtered.length===0?(<div className="card"><div className="empty"><div style={{fontSize:36,opacity:.2,marginBottom:12}}>📊</div><p>Nenhum dado para os filtros.</p></div></div>):(<>
        {/* Grid: Medidas + Segmentos */}
        <div className="scroll-anim" style={{display:"grid",gridTemplateColumns:"1.4fr 1fr",gap:10,marginBottom:10}}>
          {/* Ranking Medidas */}
          <div className="scroll-anim" style={{background:"var(--fx-s1,#1C1C1C)",border:"1px solid var(--fx-bd,#2E2E2E)",borderRadius:10,padding:20,marginBottom:0}}>
            <div className="chart-t">🏆 Medidas Mais Negociadas</div>
            <table style={{width:"100%",borderCollapse:"collapse"}}>
              <thead><tr style={{borderBottom:"1px solid var(--fx-bd,#2E2E2E)"}}>
                {["#","Medida","Qtd","Fechou","%",""].map(h=><th key={h} style={{padding:"5px 8px",textAlign:"left",fontSize:10,fontWeight:700,color:MUTED,letterSpacing:1,textTransform:"uppercase"}}>{h}</th>)}
              </tr></thead>
              <tbody>{mChart.map((m,i)=>{
                const pct=filtered.length>0?((m.value/filtered.length)*100).toFixed(1):0;
                const lib=filtered.filter(q=>q.medida===m.name&&q.liberado).length;
                return(<tr key={m.name} style={{borderBottom:"1px solid var(--fx-bd,#1C1C1C)",background:i===0?"var(--fx-erbg,#2E1A1A)":"transparent"}}>
                  <td style={{padding:"8px 8px"}}><span style={{display:"inline-flex",alignItems:"center",justifyContent:"center",width:20,height:20,borderRadius:"50%",background:i<3?[RED,"#888","#663300"][i]:"#2E2E2E",color:"#fff",fontSize:9,fontWeight:700}}>{i+1}</span></td>
                  <td style={{padding:"8px 8px",fontWeight:i===0?700:500,color:i===0?RED:TEXT,fontSize:13}}>{m.name}</td>
                  <td style={{padding:"8px 8px",textAlign:"center"}}><span style={{background:RED22,color:RED,borderRadius:4,padding:"1px 8px",fontWeight:700,fontSize:12}}>{m.value}</span></td>
                  <td style={{padding:"8px 8px",textAlign:"center"}}><span style={{background:GREEN+"22",color:GREEN,borderRadius:4,padding:"1px 8px",fontWeight:700,fontSize:12}}>{lib}</span></td>
                  <td style={{padding:"8px 8px",fontSize:11,color:MUTED}}>{pct}%</td>
                  <td style={{padding:"8px 8px"}}>{(()=>{
  const imgs=filtered.filter(q=>q.medida===m.name&&q.anexoNome&&q.anexoTipo&&q.anexoTipo.startsWith("image"));
  const semFoto=filtered.filter(q=>q.medida===m.name&&!q.anexoNome&&parseConcObs(q.obs).length>0);
  if(imgs.length>0)return(<button onClick={async()=>{
    setGaleriaModal({medida:m.name,imagens:imgs,semFoto});
    const fotos=await buscarFotos(imgs);
    const loaded=imgs.map(q=>({...q,anexoBase64:fotoDe(fotos,q)}));
    if(fotos.size)setQuotes(prev=>prev.map(x=>{const b=fotoDe(fotos,x);return b&&!x.anexoBase64?{...x,anexoBase64:b}:x;}));
    setGaleriaModal(prev=>prev?{...prev,imagens:loaded}:prev);
  }} style={{background:"var(--fx-inbg,#1A1E2E)",border:"1px solid "+BLUE,color:BLUE,borderRadius:6,padding:"4px 10px",fontSize:11,fontWeight:700,cursor:"pointer",whiteSpace:"nowrap"}}>🖼️ {imgs.length} foto{imgs.length!==1?"s":""}</button>);
  if(semFoto.length>0)return(<button onClick={()=>setGaleriaModal({medida:m.name,imagens:[],semFoto})} style={{background:"#1A1E0E",border:"1px solid #4CAF50",color:"#4CAF50",borderRadius:6,padding:"4px 10px",fontSize:11,fontWeight:700,cursor:"pointer",whiteSpace:"nowrap"}}>🏢 {semFoto.length} conc.</button>);
  return(<span style={{color:MUTED,fontSize:11}}></span>);
})()}</td>
                </tr>);})}
              </tbody>
            </table>
          </div>
          {/* Ranking Segmentos */}
          <div className="scroll-anim" style={{background:"var(--fx-s1,#1C1C1C)",border:"1px solid var(--fx-bd,#2E2E2E)",borderRadius:10,padding:20,marginBottom:0}}>
            <div className="chart-t">🔖 Por Segmento</div>
            <table style={{width:"100%",borderCollapse:"collapse"}}>
              <thead><tr style={{borderBottom:"1px solid var(--fx-bd,#2E2E2E)"}}>
                {["#","Segmento","Total","Fechou","Pend."].map(h=><th key={h} style={{padding:"5px 8px",textAlign:"left",fontSize:10,fontWeight:700,color:MUTED,letterSpacing:1,textTransform:"uppercase"}}>{h}</th>)}
              </tr></thead>
              <tbody>{sChart.map((s,i)=>{
                const lib=filtered.filter(q=>q.segmento===s.name&&q.liberado).length;
                const pend=filtered.filter(q=>q.segmento===s.name&&!q.liberado&&!isExp(q.validade)).length;
                return(<tr key={s.name} style={{borderBottom:"1px solid var(--fx-bd,#1C1C1C)"}}>
                  <td style={{padding:"8px 8px"}}><span style={{display:"inline-flex",alignItems:"center",justifyContent:"center",width:20,height:20,borderRadius:"50%",background:CC[i%8]+"44",color:CC[i%8],fontSize:9,fontWeight:700}}>{i+1}</span></td>
                  <td style={{padding:"8px 8px",color:TEXT,fontSize:13}}>{s.name}</td>
                  <td style={{padding:"8px 8px",fontWeight:700,color:TEXT}}>{s.value}</td>
                  <td style={{padding:"8px 8px"}}><span style={{color:GREEN,fontWeight:700,fontSize:12}}>{lib}</span></td>
                  <td style={{padding:"8px 8px"}}><span style={{color:AMBER,fontWeight:700,fontSize:12}}>{pend}</span></td>
                </tr>);})}
              </tbody>
            </table>
          </div>
        </div>
        <div style={{display:"grid",gridTemplateColumns:"1fr 1fr",gap:10,alignItems:"start"}}>
        <div>
        {/* Ranking Lojas */}
        <div style={{background:"var(--fx-s1,#161616)",border:"1px solid var(--fx-bd,#2E2E2E)",borderRadius:10,padding:20,marginBottom:16}}>
          <div className="chart-t">📍 Ranking por Loja</div>
          <table style={{width:"100%",borderCollapse:"collapse"}}>
            <thead><tr style={{borderBottom:"1px solid var(--fx-bd,#2E2E2E)"}}>
              {["#","Loja","Neg.","Fechou","Perdidas","Vencidas","Pend.","Conv.","Erros"].map(h=><th key={h} style={{padding:"6px 10px",textAlign:"left",fontSize:10,fontWeight:700,color:MUTED,letterSpacing:1,textTransform:"uppercase"}}>{h}</th>)}
            </tr></thead>
            <tbody>{Object.entries(negociadas.reduce((m,q)=>{(m[q.loja]=m[q.loja]||[]).push(q);return m;},{})).map(([name,items])=>({name,items,c:contarNeg(items)})).sort((a,b)=>b.c.total-a.c.total).map((l,i)=>{
              const {fechou:lib,perdida:perd,vencida:venc,pendente:pend,conv}=l.c;
              const val=l.items.reduce((s,q)=>s+(parseFloat(q.valor)||0),0);
              return(<tr key={l.name} style={{borderBottom:"1px solid var(--fx-bd,#1C1C1C)",background:i===0?"var(--fx-erbg,#2E1A1A)":"transparent"}}>
                <td style={{padding:"9px 10px"}}><span style={{display:"inline-flex",alignItems:"center",justifyContent:"center",width:20,height:20,borderRadius:"50%",background:i===0?RED:"#2E2E2E",color:"#fff",fontSize:9,fontWeight:700}}>{i+1}</span></td>
                <td style={{padding:"9px 10px",color:i===0?RED:TEXT,fontWeight:i===0?700:500,fontSize:13}}>{l.name}</td>
                <td style={{padding:"9px 10px",fontWeight:700,color:TEXT}}>{l.c.total}</td>
                <td style={{padding:"9px 10px"}}><span style={{color:GREEN,fontWeight:700}}>{lib}</span></td>
                <td style={{padding:"9px 10px"}}><span style={{color:RED,fontWeight:700}}>{perd}</span></td>
                <td style={{padding:"9px 10px"}}><span style={{color:MUTED,fontWeight:700}}>{venc}</span></td>
                <td style={{padding:"9px 10px"}}><span style={{color:AMBER,fontWeight:700}}>{pend}</span></td>
                <td style={{padding:"9px 10px"}}><span style={{background:parseInt(conv)>=50?GREEN+"22":RED22,color:parseInt(conv)>=50?GREEN:RED,borderRadius:4,padding:"2px 8px",fontWeight:700,fontSize:12}}>{conv}%</span></td>
                <td style={{padding:"9px 10px"}}><span style={{color:MUTED,fontSize:12}} title="Marcadas como erro interno: fora da conversão">{errosPor("loja",l.name)||""}</span></td>
              </tr>);})}
            </tbody>
          </table>
        </div>
        </div>
        <div>
        {/* Ranking Vendedores */}
        {(()=>{
          const byV={};
          negociadas.filter(q=>q.vendedor).forEach(q=>{
            if(!byV[q.vendedor])byV[q.vendedor]={nome:q.vendedor,total:0,lib:0,perd:0,pend:0,venc:0,val:0};
            const v=byV[q.vendedor], st=situacaoNeg(q);
            v.total++;
            if(st==="fechou")v.lib++; else if(st==="perdida")v.perd++; else if(st==="vencida")v.venc++; else v.pend++;
            v.val+=(parseFloat(q.valor)||0);
          });
          const vList=Object.values(byV).sort((a,b)=>b.lib-a.lib||b.total-a.total);
          const fotoMap={...FOTOS_VENDEDORES}; users.forEach(u=>{if(u.foto)fotoMap[u.nome]=u.foto;});
          if(!vList.length)return(<div style={{background:"var(--fx-s1,#1C1C1C)",border:"1px solid var(--fx-bd,#2E2E2E)",borderRadius:10,padding:20,marginBottom:16}}><div className="chart-t">👤 Ranking de Vendedores</div><div className="empty" style={{padding:"20px"}}><p style={{color:MUTED}}>Nenhum vendedor registrado ainda. Cadastre descontos com o campo Vendedor preenchido.</p></div></div>);
          return(<div className="scroll-anim" style={{background:"var(--fx-s1,#1C1C1C)",border:"1px solid var(--fx-bd,#2E2E2E)",borderRadius:10,padding:20,marginBottom:16}}>
            <div className="chart-t">👤 Ranking de Vendedores · Negociações e Fechamentos</div>
            <table style={{width:"100%",borderCollapse:"collapse"}}>
              <thead><tr style={{borderBottom:"1px solid var(--fx-bd,#2E2E2E)"}}>
                {["#","Vendedor","Neg.","Fechou","Perd.","Venc.","Pend.","Conv.","Erros"].map(h=><th key={h} style={{padding:"5px 8px",textAlign:"left",fontSize:9,fontWeight:700,color:MUTED,letterSpacing:1,textTransform:"uppercase"}}>{h}</th>)}
              </tr></thead>
              <tbody>{vList.map((v,i)=>{
                const conv=v.total>0?((v.lib/v.total)*100).toFixed(0):0;
                const barW=Math.max(4,parseInt(conv));
                return(<tr key={v.nome} style={{borderBottom:"1px solid var(--fx-bd,#1C1C1C)",background:i===0?"var(--fx-okbg,#1A2E1A)":"transparent",animation:"foxLeft .4s ease "+(0.4+i*0.07)+"s both"}}>
                  <td style={{padding:"8px 10px"}}>
                    {fotoMap[v.nome]
                      ?<img src={fotoMap[v.nome]} alt={v.nome} style={{width:32,height:32,borderRadius:"50%",objectFit:"cover",border:"2px solid "+(i===0?GREEN:i===1?"#888":i===2?"#8B4513":"#2E2E2E"),display:"block",animation:"foxPop .6s ease "+(0.4+i*0.1)+"s both"}}/>
                      :<div style={{width:40,height:40,borderRadius:"50%",background:i===0?GREEN+"33":i===1?"#88888833":"#66330033",border:"2px solid "+(i===0?GREEN:i===1?"#888":"#8B4513"),display:"flex",alignItems:"center",justifyContent:"center",fontSize:15,fontWeight:900,color:i===0?GREEN:i===1?"#888":"#CD853F"}}>
                        {v.nome.charAt(0).toUpperCase()}
                      </div>
                    }
                  </td>
                  <td style={{padding:"10px 10px"}}> 
                    <div style={{fontWeight:700,color:i===0?GREEN:TEXT,fontSize:14}}>{v.nome}</div>
                    <div style={{fontSize:10,color:MUTED,marginTop:2}}>{i===0?"🏆 Líder":i===1?"🥈 2º lugar":i===2?"🥉 3º lugar":"#"+(i+1)}</div>
                  </td>
                  <td style={{padding:"10px 10px"}}><span style={{background:RED22,color:RED,borderRadius:4,padding:"2px 10px",fontWeight:700,fontSize:13}}>{v.total}</span></td>
                  <td style={{padding:"10px 10px"}}><span style={{background:GREEN+"22",color:GREEN,borderRadius:4,padding:"2px 10px",fontWeight:700,fontSize:13}}>{v.lib}</span></td>
                  <td style={{padding:"10px 10px"}}><span style={{color:RED,fontWeight:700,fontSize:13}}>{v.perd}</span></td>
                  <td style={{padding:"10px 10px"}}><span style={{color:MUTED,fontWeight:700,fontSize:13}}>{v.venc}</span></td>
                  <td style={{padding:"10px 10px"}}><span style={{background:AMBER+"22",color:AMBER,borderRadius:4,padding:"2px 10px",fontWeight:700,fontSize:13}}>{v.pend}</span></td>
                  <td style={{padding:"10px 10px",minWidth:120}}>
                    <div style={{display:"flex",alignItems:"center",gap:8}}>
                      <div style={{flex:1,height:8,background:"var(--fx-s2,#2E2E2E)",borderRadius:4,overflow:"hidden"}}>
                        <div style={{width:barW+"%",height:"100%",background:parseInt(conv)>=50?GREEN:parseInt(conv)>=30?AMBER:RED,borderRadius:4,transition:"width .3s"}}/>
                      </div>
                      <span style={{fontSize:12,fontWeight:700,color:parseInt(conv)>=50?GREEN:parseInt(conv)>=30?AMBER:RED,minWidth:35}}>{conv}%</span>
                    </div>
                  </td>
                  <td style={{padding:"10px 10px"}}><span style={{color:MUTED,fontSize:12}} title="Marcadas como erro interno: fora da conversão">{errosPor("vendedor",v.nome)||""}</span></td>
                </tr>);})}
              </tbody>
            </table>
          </div>);
        })()}
        {/* ── INTELIGÊNCIA DE CONCORRÊNCIA ── */}
        {(()=>{
          // collect all concorrentes from filtered quotes
          const allConc=[];
          filtered.forEach(q=>{
            const items=parseConcObs(q.obs);
            items.forEach(item=>{
              allConc.push({...item, medida:q.medida, numero:q.numero, criadoEm:q.criadoEm, loja:q.loja, valorFox:q.valor});
            });
          });
          if(!allConc.length)return null;
          // rank by frequency
          const empMap={};
          allConc.forEach(item=>{
            if(!empMap[item.empresa])empMap[item.empresa]={empresa:item.empresa,count:0,medidas:[]};
            empMap[item.empresa].count++;
            empMap[item.empresa].medidas.push({medida:item.medida,valor:item.valor,pgto:item.pgto,criadoEm:item.criadoEm,loja:item.loja,valorFox:item.valorFox});
          });
          const ranked=Object.values(empMap).sort((a,b)=>b.count-a.count);
          const selEmp=concIntelSel||ranked[0]?.empresa;
          const selData=empMap[selEmp];
          // group medidas for selected competitor · best (lowest) price per medida
          const medMap={};
          (selData?.medidas||[]).forEach(m=>{
            if(!medMap[m.medida])medMap[m.medida]={medida:m.medida,count:0,melhor:null,pgto:"",criadoEm:"",loja:"",valorFox:m.valorFox};
            medMap[m.medida].count++;
            if(m.valor>0&&(medMap[m.medida].melhor===null||m.valor<medMap[m.medida].melhor)){
              medMap[m.medida].melhor=m.valor;
              medMap[m.medida].pgto=m.pgto;
              medMap[m.medida].criadoEm=m.criadoEm;
              medMap[m.medida].loja=m.loja;
              medMap[m.medida].valorFox=m.valorFox;
            }
          });
          const medList=Object.values(medMap).sort((a,b)=>b.count-a.count);
          return(
            <div className="scroll-anim" style={{background:"var(--fx-s1,#1C1C1C)",border:"1px solid var(--fx-bd,#2E2E2E)",borderRadius:10,padding:20,marginBottom:16,marginTop:0}}>
              <div className="chart-t">🏢 Inteligência de Concorrência</div>
              <div style={{display:"grid",gridTemplateColumns:"1fr 1.6fr",gap:16,alignItems:"start"}}>
                {/* LEFT · ranking */}
                <div>
                  <div style={{fontSize:10,color:MUTED,fontWeight:700,letterSpacing:1,textTransform:"uppercase",marginBottom:10}}>Empresas que mais negociamos</div>
                  <div style={{display:"flex",flexDirection:"column",gap:6}}>
                    {ranked.map((emp,i)=>{
                      const isSel=emp.empresa===selEmp;
                      const pct=Math.round((emp.count/ranked[0].count)*100);
                      return(
                        <div key={emp.empresa} onClick={()=>setConcIntelSel(emp.empresa)} style={{background:isSel?"var(--fx-inbg,#1A1E2E)":"#161616",border:"1px solid "+(isSel?BLUE:"#2E2E2E"),borderRadius:8,padding:"10px 12px",cursor:"pointer",transition:"all .15s"}}>
                          <div style={{display:"flex",alignItems:"center",justifyContent:"space-between",marginBottom:isSel?6:0}}>
                            <div style={{display:"flex",alignItems:"center",gap:8}}>
                              <span style={{fontSize:11,fontWeight:800,color:i===0?RED:MUTED,minWidth:18}}>#{i+1}</span>
                              <span style={{fontSize:13,fontWeight:700,color:isSel?"var(--fx-tx0,#fff)":"#C0C0C0"}}>{emp.empresa}</span>
                            </div>
                            <span style={{background:isSel?BLUE+"33":RED22,color:isSel?BLUE:RED,borderRadius:20,padding:"2px 10px",fontSize:11,fontWeight:800}}>{emp.count}x</span>
                          </div>
                          <div style={{height:4,background:"var(--fx-s2,#2E2E2E)",borderRadius:2,overflow:"hidden",marginTop:6}}>
                            <div style={{width:pct+"%",height:"100%",background:i===0?RED:isSel?BLUE:"#3E3E3E",borderRadius:2,transition:"width .4s"}}/>
                          </div>
                        </div>
                      );
                    })}
                  </div>
                </div>
                {/* RIGHT · medidas do selecionado */}
                <div>
                  <div style={{fontSize:10,color:MUTED,fontWeight:700,letterSpacing:1,textTransform:"uppercase",marginBottom:10}}>
                    Melhores preços de <span style={{color:BLUE}}>{selEmp}</span> por medida
                  </div>
                  {medList.length===0?<div style={{color:MUTED,fontSize:13}}>Nenhum dado disponível.</div>:(
                    <div style={{display:"flex",flexDirection:"column",gap:8}}>
                      {medList.map(m=>{
                        const diff=m.valorFox&&m.melhor?m.valorFox-m.melhor:null;
                        return(
                          <div key={m.medida} style={{background:"var(--fx-s1,#161616)",border:"1px solid var(--fx-bd,#2E2E2E)",borderRadius:8,padding:"10px 14px"}}>
                            <div style={{display:"flex",alignItems:"center",justifyContent:"space-between",flexWrap:"wrap",gap:6}}>
                              <div>
                                <div style={{fontFamily:"'Bebas Neue',sans-serif",fontSize:17,color:AMBER,letterSpacing:1}}>{m.medida}</div>
                                <div style={{fontSize:10,color:MUTED,marginTop:1}}>{m.loja} · {m.criadoEm?new Date(m.criadoEm).toLocaleDateString("pt-BR"):""}</div>
                              </div>
                              <div style={{textAlign:"right"}}>
                                <div style={{fontSize:15,fontWeight:800,color:RED}}>{m.melhor?fmtVal(m.melhor):""}</div>
                                {m.pgto&&<div style={{fontSize:10,color:MUTED}}>{m.pgto}</div>}
                              </div>
                            </div>
                            <div style={{display:"flex",alignItems:"center",justifyContent:"space-between",marginTop:8,flexWrap:"wrap",gap:6}}>
                              <div style={{display:"flex",gap:10,alignItems:"center"}}>
                                <span style={{fontSize:10,color:MUTED}}>Nosso preço:</span>
                                <span style={{fontSize:12,fontWeight:700,color:GREEN}}>{m.valorFox?fmtVal(m.valorFox):""}</span>
                                {diff!==null&&<span style={{fontSize:11,fontWeight:700,color:diff<0?GREEN:diff>0?RED:MUTED,background:(diff<0?GREEN:diff>0?RED:MUTED)+"22",borderRadius:4,padding:"1px 7px"}}>{diff<0?"▼ "+fmtVal(Math.abs(diff))+" mais barato":diff>0?"▲ "+fmtVal(diff)+" mais caro":"= Mesmo preço"}</span>}
                              </div>
                              <span style={{background:RED22,color:RED,borderRadius:4,padding:"2px 8px",fontSize:10,fontWeight:700}}>Negociado {m.count}x</span>
                            </div>
                          </div>
                        );
                      })}
                    </div>
                  )}
                </div>
              </div>
            </div>
          );
        })()}
        </div></div>
        {/* ── VOLUME DE NEGOCIAÇÕES POR DIA ── */}
        {(()=>{
          const hoje = new Date();
          const dias = volPeriodo==="semana"?7:30;
          const rows=[];
          for(let i=dias-1;i>=0;i--){
            const d=new Date(hoje);d.setDate(hoje.getDate()-i);
            const key=d.toISOString().slice(0,10);
            const label=d.toLocaleDateString("pt-BR",{day:"2-digit",month:"2-digit"});
            const diaSem=d.toLocaleDateString("pt-BR",{weekday:"short"}).replace(".","").toUpperCase();
            const count=filtered.filter(q=>q.criadoEm&&q.criadoEm.slice(0,10)===key).length;
            rows.push({key,label,diaSem,count});
          }
          const max=Math.max(...rows.map(r=>r.count),1);
          const total=rows.reduce((a,r)=>a+r.count,0);
          const media=total>0?(total/rows.filter(r=>r.count>0).length||1).toFixed(1):0;
          const topDia=rows.reduce((a,r)=>r.count>a.count?r:a,rows[0]);
          const hojeKey=hoje.toISOString().slice(0,10);
          const hojeCount=rows.find(r=>r.key===hojeKey)?.count||0;
          return(
            <div className="scroll-anim" style={{background:"var(--fx-s1,#141414)",border:"1px solid var(--fx-bd,#222)",borderRadius:10,padding:20,marginBottom:16,marginTop:0}}>
              {/* Header */}
              <div style={{display:"flex",alignItems:"center",justifyContent:"space-between",marginBottom:20,flexWrap:"wrap",gap:10}}>
                <div style={{display:"flex",alignItems:"center",gap:10}}>
                  <div style={{width:4,height:22,background:RED,borderRadius:2}}/>
                  <span style={{fontFamily:"'Bebas Neue',sans-serif",fontSize:18,letterSpacing:2,color:"var(--fx-tx0,#fff)"}}>VOLUME DE NEGOCIAÇÕES</span>
                </div>
                <div style={{display:"flex",gap:6,background:"var(--fx-bg,#0D0D0D)",padding:4,borderRadius:8,border:"1px solid var(--fx-bd,#222)"}}>
                  {["semana","mes"].map(p=>(
                    <button key={p} onClick={()=>setVolPeriodo(p)} style={{background:volPeriodo===p?RED:"transparent",color:volPeriodo===p?"#fff":MUTED,border:"none",borderRadius:6,padding:"6px 18px",fontSize:11,fontWeight:800,cursor:"pointer",letterSpacing:1,textTransform:"uppercase",transition:"all .2s"}}>
                      {p==="semana"?"7 DIAS":"30 DIAS"}
                    </button>
                  ))}
                </div>
              </div>
              {/* KPI strip */}
              <div style={{display:"grid",gridTemplateColumns:"repeat(auto-fit,minmax(120px,1fr))",gap:10,marginBottom:24}}>
                {[
                  {label:"Total",val:total,cor:RED,icon:"📊"},
                  {label:"Hoje",val:hojeCount,cor:AMBER,icon:"📅",pulse:true},
                  {label:"Recorde",val:topDia?.count||0,cor:GREEN,icon:"🏆"},
                  {label:"Média/dia",val:media,cor:BLUE,icon:"📈"},
                ].map((k,i)=>(
                  <div key={k.label} style={{background:"var(--fx-bg,#0D0D0D)",borderRadius:10,padding:"12px 16px",border:"1px solid var(--fx-bd,#1E1E1E)",borderTop:"3px solid "+k.cor}}>
                    <div style={{fontSize:10,color:MUTED,fontWeight:700,letterSpacing:1,textTransform:"uppercase",marginBottom:4}}>{k.icon} {k.label}</div>
                    <div style={{fontSize:28,fontWeight:900,color:"var(--fx-tx0,#fff)",lineHeight:1+(.1+i*.12)+"s both"}}>{k.val}</div>
                    {k.label==="Recorde"&&topDia?.count>0&&<div style={{fontSize:10,color:MUTED,marginTop:3}}>{topDia.label} · {topDia.diaSem}</div>}
                  </div>
                ))}
              </div>
              {/* Chart area */}
              <div style={{background:"var(--fx-bg,#0D0D0D)",borderRadius:12,border:"1px solid var(--fx-bd,#1E1E1E)",overflowX:"auto"}}>
                <div style={{minWidth:volPeriodo==="mes"?rows.length*34+20:0,padding:"16px 16px 0"}}>
                  {/* Bars + grid rows stacked */}
                  {(()=>{
                    const BAR_H=180;
                    const GRID=[100,75,50,25];
                    return(
                      <div style={{position:"relative"}}>
                        {/* Grid rows behind bars */}
                        <div style={{position:"absolute",top:0,left:0,right:0,height:BAR_H,pointerEvents:"none"}}>
                          {GRID.map(pct=>(
                            <div key={pct} style={{position:"absolute",left:0,right:0,top:BAR_H-(BAR_H*(pct/100)),borderTop:"1px dashed var(--fx-bd,#1E1E1E)"}}>
                              <span style={{position:"absolute",right:"100%",paddingRight:4,top:-8,fontSize:9,color:"#333",fontWeight:600,whiteSpace:"nowrap"}}>{Math.round(max*(pct/100))}</span>
                            </div>
                          ))}
                        </div>
                        {/* Bars row */}
                        <div style={{display:"flex",alignItems:"flex-end",gap:volPeriodo==="semana"?10:4,height:BAR_H,position:"relative",zIndex:1}}>
                          {rows.map((r)=>{
                            const pct=max>0?(r.count/max):0;
                            const isTop=r.count===max&&r.count>0;
                            const isHoje=r.key===hojeKey;
                            const barH=pct>0?Math.max(Math.round(pct*BAR_H),8):3;
                            const col=isTop?"#22c55e":isHoje?AMBER:r.count===0?"#1C1C1C":"#CC1F1F";
                            const glow=isTop?"rgba(34,197,94,.35)":isHoje?"rgba(245,158,11,.35)":"rgba(204,31,31,.25)";
                            return(
                              <div key={r.key} style={{flex:volPeriodo==="semana"?1:"0 0 28px",minWidth:volPeriodo==="semana"?32:28,display:"flex",flexDirection:"column",alignItems:"center",justifyContent:"flex-end",height:"100%",position:"relative"}}>
                                {r.count>0&&<div style={{fontSize:volPeriodo==="semana"?13:10,fontWeight:900,color:col,marginBottom:5,textShadow:"0 0 8px "+col,whiteSpace:"nowrap"}}>{r.count}</div>}
                                <div style={{width:"100%",height:barH,background:r.count===0?"var(--fx-s1,#181818)":`linear-gradient(180deg,${col} 0%,${col}BB 100%)`,borderRadius:"4px 4px 0 0",boxShadow:r.count>0?"0 0 14px "+glow+",inset 0 1px 0 rgba(255,255,255,0.12)":"none",position:"relative",overflow:"hidden",transition:"height .4s ease"}}>
                                  {r.count>0&&<div style={{position:"absolute",inset:"0 0 60% 0",background:"rgba(255,255,255,0.07)",borderRadius:"4px 4px 0 0"}}/>}
                                </div>
                              </div>
                            );
                          })}
                        </div>
                        {/* Separator line */}
                        <div style={{height:1,background:"var(--fx-s1,#1E1E1E)",margin:"0 0 8px"}}/>
                        {/* Date labels row */}
                        <div style={{display:"flex",gap:volPeriodo==="semana"?10:4,paddingBottom:volPeriodo==="semana"?6:10}}>
                          {rows.map((r)=>{
                            const isHoje=r.key===hojeKey;
                            return(
                              <div key={r.key} style={{flex:volPeriodo==="semana"?1:"0 0 28px",minWidth:volPeriodo==="semana"?32:28,display:"flex",flexDirection:"column",alignItems:"center",gap:2}}>
                                <div style={{fontSize:volPeriodo==="semana"?10:8,color:isHoje?AMBER:"#4A4A4A",fontWeight:isHoje?800:500,whiteSpace:"nowrap"}}>{r.label}</div>
                                {volPeriodo==="semana"&&<div style={{fontSize:9,color:isHoje?AMBER:"#333",fontWeight:isHoje?700:400}}>{r.diaSem}</div>}
                              </div>
                            );
                          })}
                        </div>
                      </div>
                    );
                  })()}
                </div>
              </div>
              {/* Legend */}
              <div style={{display:"flex",gap:20,marginTop:14,flexWrap:"wrap"}}>
                <span style={{display:"flex",alignItems:"center",gap:6,fontSize:11,color:"var(--fx-tx4,#555)"}}><span style={{width:12,height:12,borderRadius:3,background:"#22c55e",boxShadow:"0 0 6px rgba(34,197,94,.4)",display:"inline-block"}}/>Recorde do período</span>
                <span style={{display:"flex",alignItems:"center",gap:6,fontSize:11,color:"var(--fx-tx4,#555)"}}><span style={{width:12,height:12,borderRadius:3,background:AMBER,boxShadow:"0 0 6px rgba(245,158,11,.4)",display:"inline-block"}}/>Hoje</span>
                <span style={{display:"flex",alignItems:"center",gap:6,fontSize:11,color:"var(--fx-tx4,#555)"}}><span style={{width:12,height:12,borderRadius:3,background:RED,boxShadow:"0 0 6px rgba(204,31,31,.3)",display:"inline-block"}}/>Outros dias</span>
              </div>
            </div>
          );
        })()}
        </>)}
        </div>)}
      {/* ── ABA INTELIGÊNCIA (cadastrar1 sem admin) ── */}
      {tab==="inteldash"&&hasRole(session,"cadastrar1")&&!hasRole(session,"admin")&&(()=>{
        const allConc=[];
        quotes.filter(q=>!q.erroInterno).forEach(q=>{
          const items=parseConcObs(q.obs);
          items.forEach(item=>{
            allConc.push({...item,medida:q.medida,numero:q.numero,criadoEm:q.criadoEm,loja:q.loja,valorFox:q.valor,obs:q.obs,anexoBase64:q.anexoBase64,anexoTipo:q.anexoTipo,anexoNome:q.anexoNome,tipo:q.tipo});
          });
        });
        // Agrupa por medida
        const medMap={};
        allConc.forEach(item=>{
          if(!medMap[item.medida])medMap[item.medida]={medida:item.medida,concs:[],imgs:[]};
          medMap[item.medida].concs.push(item);
          if(item.anexoNome&&item.anexoTipo&&item.anexoTipo.startsWith("image")&&!medMap[item.medida].imgs.find(x=>x.numero===item.numero)){
            medMap[item.medida].imgs.push({...quotes.find(q=>q.numero===item.numero)||{},obs:item.obs,medida:item.medida,tipo:item.tipo});
          }
        });
        const medList=Object.values(medMap).sort((a,b)=>b.concs.length-a.concs.length);
        if(!medList.length)return(<div className="card" style={{textAlign:"center",padding:40}}><div style={{fontSize:32,marginBottom:12}}>📊</div><div style={{color:MUTED}}>Nenhuma negociação com concorrentes registrada ainda.</div></div>);
        return(<>
          <div style={{display:"flex",alignItems:"center",gap:12,marginBottom:20,paddingBottom:14,borderBottom:"1px solid var(--fx-bd,#1E1E1E)"}}>
            <div style={{width:4,height:28,background:"#9B59B6",borderRadius:2}}/>
            <div>
              <div style={{fontFamily:"'Bebas Neue',sans-serif",fontSize:20,letterSpacing:2,color:"var(--fx-tx0,#fff)"}}>INTELIGÊNCIA DE CONCORRÊNCIA</div>
              <div style={{fontSize:11,color:"var(--fx-tx4,#555)",letterSpacing:1}}>Negociações registradas com dados de concorrentes</div>
            </div>
          </div>
          <div style={{display:"grid",gridTemplateColumns:"repeat(auto-fill,minmax(280px,1fr))",gap:14}}>
            {medList.map(m=>(
              <div key={m.medida} style={{background:"var(--fx-s1,#1C1C1C)",border:"1px solid var(--fx-bd,#2E2E2E)",borderRadius:10,padding:16}}>
                <div style={{display:"flex",alignItems:"center",justifyContent:"space-between",marginBottom:12}}>
                  <div style={{fontFamily:"'Bebas Neue',sans-serif",fontSize:18,color:"var(--fx-tx0,#fff)",letterSpacing:1}}>{m.medida}</div>
                  <div style={{display:"flex",gap:6}}>
                    <span style={{background:"var(--fx-inbg,#1A1E2E)",color:BLUE,borderRadius:4,padding:"2px 8px",fontSize:11,fontWeight:700}}>{m.concs.length} reg.</span>
                    {m.imgs.length>0&&<button onClick={async()=>{
                      setGaleriaModal({medida:m.medida,imagens:m.imgs,semFoto:[]});
                      const fotos=await buscarFotos(m.imgs);
                      const loaded=m.imgs.map(q=>({...q,anexoBase64:fotoDe(fotos,q)}));
                      if(fotos.size)setQuotes(prev=>prev.map(x=>{const b=fotoDe(fotos,x);return b&&!x.anexoBase64?{...x,anexoBase64:b}:x;}));
                      setGaleriaModal(prev=>prev?{...prev,imagens:loaded}:prev);
                    }} style={{background:"var(--fx-inbg,#1A1E2E)",border:"1px solid "+BLUE,color:BLUE,borderRadius:4,padding:"2px 8px",fontSize:11,fontWeight:700,cursor:"pointer"}}>🖼️ {m.imgs.length}</button>}
                  </div>
                </div>
                <div style={{display:"flex",flexDirection:"column",gap:6}}>
                  {[...new Map(m.concs.map(c=>[c.empresa,c])).values()].slice(0,4).map((c,i)=>(
                    <div key={i} style={{display:"flex",justifyContent:"space-between",alignItems:"center",background:"var(--fx-bg,#111)",borderRadius:6,padding:"6px 10px"}}>
                      <span style={{fontSize:12,color:TEXT,fontWeight:600}}>{c.empresa}</span>
                      <span style={{fontSize:13,fontWeight:800,color:"#FF6B6B"}}>{fmtVal(c.valor)}</span>
                    </div>
                  ))}
                </div>
              </div>
            ))}
          </div>
        </>);
      })()}
      {tab==="cadastrar"&&hasRole(session,"cadastrar1")&&!hasRole(session,"televendas")&&!hasRole(session,"cadastrar2")&&!hasRole(session,"cadastrar_full")&&(<>
      <div style={{display:"flex",alignItems:"center",gap:12,marginBottom:20,paddingBottom:14,borderBottom:"1px solid var(--fx-bd,#1E1E1E)"}}>
        <div style={{width:4,height:28,background:"#9B59B6",borderRadius:2}}/>
        <div>
          <div style={{fontFamily:"'Bebas Neue',sans-serif",fontSize:20,letterSpacing:2,color:"var(--fx-tx0,#fff)"}}>CADASTRAR CONCORRÊNCIA</div>
          <div style={{fontSize:11,color:"var(--fx-tx4,#555)",letterSpacing:1}}>Registre preços da concorrência com comprovante obrigatório</div>
        </div>
      </div>
      <div className="card" style={{maxWidth:900}}>
        <div style={{display:"grid",gridTemplateColumns:"1fr 1fr",gap:12,marginBottom:12}}>
          <div className="field">
            <label>Medida do Pneu *</label>
            <input placeholder="Ex: 175/65R14" value={concForm1.medida} onChange={e=>setConcForm1(f=>({...f,medida:e.target.value.toUpperCase()}))}/>
          </div>
          <div className="field">
            <label>Segmento *</label>
            <select value={concForm1.segmento} onChange={e=>setConcForm1(f=>({...f,segmento:e.target.value}))}>
              <option value="">Selecione...</option>
              {SEGS.map(s=><option key={s}>{s}</option>)}
            </select>
          </div>
        </div>
        <div className="field" style={{marginBottom:12}}>
          <label>📍 Loja *{!concForm1.loja&&<span style={{color:RED,marginLeft:6,fontSize:11}}>⚠ obrigatório</span>}</label>
          <select value={concForm1.loja||""} onChange={e=>setConcForm1(f=>({...f,loja:e.target.value}))}
            style={{width:"100%",border:"1px solid "+(!concForm1.loja?"var(--fx-ac,#CC1F1F)":"#2E2E2E")}}>
            <option value="">Selecione a loja...</option>
            {LOJAS.map(l=><option key={l}>{l}</option>)}
          </select>
        </div>
        <div className="field mb" style={{marginBottom:12}}>
          <label>🏢 Nome do Concorrente *</label>
          <div style={{position:"relative"}}>
            <input placeholder="Digite para buscar concorrente..." value={concQuery1}
              onChange={e=>{setConcQuery1(e.target.value);setConcDrop1(true);setConcForm1(f=>({...f,empresa:e.target.value}));}}
              onFocus={()=>setConcDrop1(true)} onBlur={()=>setTimeout(()=>setConcDrop1(false),180)}
              style={{width:"100%",boxSizing:"border-box"}} autoComplete="off"/>
            {concDrop1&&concQuery1.length>0&&(()=>{
              const todas=todasEmpresas;
              const sug=todas.filter(x=>semAcento(x).includes(semAcento(concQuery1)));
              if(!sug.length)return null;
              return(<div style={{position:"absolute",top:"100%",left:0,right:0,background:"var(--fx-s1,#1C1C1C)",border:"1px solid var(--fx-bd,#3A3A3A)",borderRadius:7,zIndex:99,maxHeight:200,overflowY:"auto",boxShadow:"0 8px 24px rgba(0,0,0,.6)"}}>
                {sug.map(s=>(<div key={s} onMouseDown={()=>{setConcQuery1(s);setConcForm1(f=>({...f,empresa:s}));setConcDrop1(false);}} style={{padding:"8px 12px",cursor:"pointer",fontSize:13,color:"var(--fx-tx,#F0F0F0)"}} onMouseEnter={e=>e.currentTarget.style.background="#2E2E2E"} onMouseLeave={e=>e.currentTarget.style.background="transparent"}>{s}</div>))}
              </div>);
            })()}
          </div>
        </div>
        <div style={{display:"grid",gridTemplateColumns:"1fr 1fr",gap:12,marginBottom:12}}>
          <div className="field">
            <label>💰 Valor *</label>
            <input type="number" step="0.01" placeholder="Ex: 350.00" value={concForm1.valor}
              onChange={e=>setConcForm1(f=>({...f,valor:e.target.value}))} style={{width:"100%",boxSizing:"border-box"}}/>
          </div>
          <div className="field">
            <label>💳 Forma de Pagamento *</label>
            <select value={concForm1.pgto} onChange={e=>setConcForm1(f=>({...f,pgto:e.target.value}))} style={{width:"100%"}}>
              <option value="">Selecione...</option>
              {PGTO.map(o=><option key={o}>{o}</option>)}
            </select>
          </div>
        </div>
        <div className="field mb" style={{marginBottom:16}}>
          <label>📸 Arquivo *{!concForm1.anexo&&<span style={{color:RED,marginLeft:6,fontSize:11}}>⚠ obrigatório</span>}</label>
          <div style={{display:"flex",alignItems:"center",gap:12,marginTop:6}}>
            <label style={{cursor:"pointer",display:"inline-flex",alignItems:"center",gap:8,background:"var(--fx-s1,#1C1C1C)",border:"2px dashed "+(concForm1.anexo?"#4CAF50":"#CC1F1F"),borderRadius:8,padding:"12px 18px",fontSize:13,color:concForm1.anexo?"#4CAF50":"#CC1F1F",flex:1}}>
              <span style={{fontSize:18}}>{concForm1.anexo?"✅":"📎"}</span>
              <div>
                <div style={{fontWeight:700}}>{concForm1.anexo?concForm1.anexo.nome:"Selecionar arquivo"}</div>
                <div style={{fontSize:11,opacity:.7}}>{concForm1.anexo?"Arquivo selecionado":"Obrigatório: print ou foto"}</div>
              </div>
              <input type="file" accept="image/*,audio/*" style={{display:"none"}} onChange={e=>{
                const file=e.target.files[0];if(!file)return;
                if(file.size>5*1024*1024){toast_("Máx 5MB.",false);return;}
                const reader=new FileReader();
                reader.onload=ev=>{setConcForm1(f=>({...f,anexo:{base64:ev.target.result,tipo:file.type,nome:file.name}}));};
                reader.readAsDataURL(file);
              }}/>
            </label>
            {concForm1.anexo&&<button onClick={()=>setConcForm1(f=>({...f,anexo:null}))} style={{background:"transparent",border:"none",color:RED,cursor:"pointer",fontSize:22}}>×</button>}
          </div>
        </div>
        <button className="btn-red" onClick={()=>{
          if(!concForm1.medida||!concForm1.segmento||!concForm1.loja||!concForm1.empresa){toast_("Preencha medida, segmento, loja e concorrente.",false);return;}
          if(!concForm1.anexo){toast_("O arquivo é obrigatório!",false);return;}
          doAddConc1();
        }} style={{width:"100%",marginTop:4}}>✅ Salvar Registro de Concorrência</button>
      </div>
      </>)}
      {/* ── FORM SIMPLES · Cadastrar (televendas) ── */}
      {tab==="cadastrar"&&hasRole(session,"televendas")&&!hasRole(session,"admin")&&!hasRole(session,"cadastrar2")&&!hasRole(session,"cadastrar_full")&&(<>
      <div style={{display:"flex",alignItems:"center",gap:12,marginBottom:20,paddingBottom:14,borderBottom:"1px solid var(--fx-bd,#1E1E1E)"}}>
        <div style={{width:4,height:28,background:BLUE,borderRadius:2}}/>
        <div>
          <div style={{fontFamily:"'Bebas Neue',sans-serif",fontSize:20,letterSpacing:2,color:"var(--fx-tx0,#fff)"}}>CADASTRAR CONCORRÊNCIA</div>
          <div style={{fontSize:11,color:"var(--fx-tx4,#555)",letterSpacing:1}}>Registre o preço do concorrente com comprovante</div>
        </div>
      </div>
      <div className="card" style={{maxWidth:900}}>
        {/* Medida + Segmento */}
        <div style={{display:"grid",gridTemplateColumns:"1fr 1fr",gap:12,marginBottom:14}}>
          <div className="field">
            <label>🔵 Medida do Pneu *</label>
            <input placeholder="Ex: 175/65R14" value={concForm1.medida}
              onChange={e=>setConcForm1(f=>({...f,medida:e.target.value.toUpperCase()}))}
              style={{width:"100%",boxSizing:"border-box"}}/>
          </div>
          <div className="field">
            <label>📦 Segmento *</label>
            <select value={concForm1.segmento} onChange={e=>setConcForm1(f=>({...f,segmento:e.target.value}))} style={{width:"100%"}}>
              <option value="">Selecione...</option>
              {SEGS.map(s=><option key={s}>{s}</option>)}
            </select>
          </div>
        </div>
        {/* Loja */}
        <div className="field" style={{marginBottom:14}}>
          <label>📍 Loja *{!concForm1.loja&&<span style={{color:RED,marginLeft:6,fontSize:11}}>⚠ obrigatório</span>}</label>
          <select value={concForm1.loja||""} onChange={e=>setConcForm1(f=>({...f,loja:e.target.value}))}
            style={{width:"100%",border:"1px solid "+(!concForm1.loja?"var(--fx-ac,#CC1F1F)":"#2E2E2E")}}>
            <option value="">Selecione a loja...</option>
            {LOJAS.map(l=><option key={l}>{l}</option>)}
          </select>
        </div>
        {/* Concorrente */}
        <div className="field" style={{marginBottom:14}}>
          <label>🏢 Nome do Concorrente *</label>
          <div style={{position:"relative"}}>
            <input placeholder="Digite para buscar concorrente..." value={concQuery1}
              onChange={e=>{setConcQuery1(e.target.value);setConcDrop1(true);setConcForm1(f=>({...f,empresa:e.target.value}));}}
              onFocus={()=>setConcDrop1(true)} onBlur={()=>setTimeout(()=>setConcDrop1(false),180)}
              style={{width:"100%",boxSizing:"border-box"}} autoComplete="off"/>
            {concDrop1&&concQuery1.length>0&&(()=>{
              const todas=todasEmpresas;
              const sug=todas.filter(x=>semAcento(x).includes(semAcento(concQuery1)));
              if(!sug.length)return null;
              return(<div style={{position:"absolute",top:"100%",left:0,right:0,background:"var(--fx-s1,#1C1C1C)",border:"1px solid var(--fx-bd,#3A3A3A)",borderRadius:7,zIndex:99,maxHeight:200,overflowY:"auto",boxShadow:"0 8px 24px rgba(0,0,0,.6)"}}>
                {sug.map(s=>(<div key={s} onMouseDown={()=>{setConcQuery1(s);setConcForm1(f=>({...f,empresa:s}));setConcDrop1(false);}} style={{padding:"8px 12px",cursor:"pointer",fontSize:13,color:"var(--fx-tx,#F0F0F0)"}} onMouseEnter={e=>e.currentTarget.style.background="#2E2E2E"} onMouseLeave={e=>e.currentTarget.style.background="transparent"}>{s}</div>))}
              </div>);
            })()}
          </div>
        </div>
        {/* Valor + Pgto */}
        <div style={{display:"grid",gridTemplateColumns:"1fr 1fr",gap:12,marginBottom:14}}>
          <div className="field">
            <label>💰 Valor do Concorrente *</label>
            <input type="number" step="0.01" placeholder="Ex: 350.00" value={concForm1.valor}
              onChange={e=>setConcForm1(f=>({...f,valor:e.target.value}))} style={{width:"100%",boxSizing:"border-box"}}/>
          </div>
          <div className="field">
            <label>💳 Forma de Pagamento *</label>
            <select value={concForm1.pgto} onChange={e=>setConcForm1(f=>({...f,pgto:e.target.value}))} style={{width:"100%"}}>
              <option value="">Selecione...</option>
              {PGTO.map(o=><option key={o}>{o}</option>)}
            </select>
          </div>
        </div>
        {/* Foto OBRIGATÓRIA */}
        <div className="field" style={{marginBottom:18}}>
          <label>📸 Foto/Print do Concorrente *{!concForm1.anexo&&<span style={{color:RED,marginLeft:6,fontSize:11}}>⚠ obrigatório</span>}</label>
          <div style={{display:"flex",alignItems:"center",gap:12,marginTop:6}}>
            <label style={{cursor:"pointer",display:"inline-flex",alignItems:"center",gap:8,background:"var(--fx-s1,#1C1C1C)",border:"2px dashed "+(concForm1.anexo?"#4CAF50":"#CC1F1F"),borderRadius:8,padding:"14px 20px",fontSize:13,color:concForm1.anexo?"#4CAF50":"#CC1F1F",transition:"all .2s",flex:1}}>
              <span style={{fontSize:20}}>{concForm1.anexo?"✅":"📎"}</span>
              <div>
                <div style={{fontWeight:700}}>{concForm1.anexo?concForm1.anexo.nome:"Selecionar imagem"}</div>
                <div style={{fontSize:11,opacity:.7}}>{concForm1.anexo?"Clique para trocar":"Obrigatório: print ou foto do concorrente"}</div>
              </div>
              <input type="file" accept="image/*" style={{display:"none"}} onChange={e=>{
                const file=e.target.files[0];if(!file)return;
                if(file.size>5*1024*1024){toast_("Imagem muito grande. Máx 5MB.",false);return;}
                const reader=new FileReader();
                reader.onload=ev=>{setConcForm1(f=>({...f,anexo:{base64:ev.target.result,tipo:file.type,nome:file.name}}));};
                reader.readAsDataURL(file);
              }}/>
            </label>
            {concForm1.anexo&&<>
              <img src={concForm1.anexo.base64} alt="preview" style={{width:64,height:64,objectFit:"cover",borderRadius:8,border:"2px solid #4CAF50"}}/>
              <button onClick={()=>setConcForm1(f=>({...f,anexo:null}))} style={{background:"transparent",border:"none",color:RED,cursor:"pointer",fontSize:22,padding:4}}>×</button>
            </>}
          </div>
        </div>
        <button className="btn-red" onClick={()=>{
          if(!concForm1.medida||!concForm1.segmento||!concForm1.loja||!concForm1.empresa){toast_("Preencha medida, segmento, loja e concorrente.",false);return;}
          if(!concForm1.valor){toast_("Informe o valor do concorrente.",false);return;}
          if(!concForm1.pgto){toast_("Selecione a forma de pagamento.",false);return;}
          if(!concForm1.anexo){toast_("A foto/print do concorrente é obrigatória.",false);return;}
          doAddConc1();
        }} style={{width:"100%",padding:"14px",fontSize:15,letterSpacing:1}}>
          ✅ SALVAR REGISTRO DE CONCORRÊNCIA
        </button>
      </div>
      </>)}
      {tab==="cadastrar"&&(hasRole(session,"admin")||hasRole(session,"cadastrar2")||hasRole(session,"cadastrar_full"))&&(<>
      <div style={{display:"flex",alignItems:"flex-start",justifyContent:"space-between",marginBottom:22,flexWrap:"wrap",gap:12}}>
        <div className="ph">
          <div className="ph-icon" style={{background:"var(--fx-inbg,#1A1E2E)",border:"2px solid "+BLUE}}><span style={{fontSize:24}}>📞</span></div>
          <div><div className="ph-t">Descontos · Cadastrar</div><div className="ph-s">Cadastre o produto aqui: informe o orçamento ou ordem de serviço.<br/>O Comercial consultará pelo número no balcão.</div></div>
        </div>
      </div>
      <div className="card">
        <label style={{marginBottom:6,display:"block"}}>Tipo de documento *</label>
        <div className="tipo-row">
          <button data-fe="tipo-orcamento" className={`tipo-btn ${form.tipo==="orcamento"?"sel":""}`} onClick={()=>setForm(f=>({...f,tipo:"orcamento"}))}>Orçamento</button>
          <button data-fe="tipo-os" className={`tipo-btn ${form.tipo==="os"?"sel":""}`} onClick={()=>setForm(f=>({...f,tipo:"os"}))}>Ordem de Serviço (O.S.)</button>
        </div>
        <div className="fg2">
          <div className="field"><label>Nº {form.tipo==="os"?"da O.S.":"do Orçamento"} *</label><input data-fe="numero" placeholder={form.tipo==="os"?"Ex: OS-00123":"Ex: 000123"} value={form.numero} onChange={e=>setForm(f=>({...f,numero:e.target.value}))}/></div>
          <div className="field"><label>Loja *</label><select data-fe="loja" value={form.loja} onChange={e=>setForm(f=>({...f,loja:e.target.value}))}><option value="">Selecione...</option>{LOJAS.map(l=><option key={l}>{l}</option>)}</select></div>
          <div className="field"><label>Vendedor responsável *</label><select data-fe="vendedor" value={form.vendedor} onChange={e=>setForm(f=>({...f,vendedor:e.target.value}))}><option value="">Selecione o vendedor...</option>{vendedores.map(v=><option key={v}>{v}</option>)}</select></div>
          <div className="field"><label>Telefone do cliente</label><input data-fe="telefone" type="tel" maxLength={20} placeholder="(00) 00000-0000" value={form.telefone||""} onChange={e=>setForm(f=>({...f,telefone:e.target.value}))}/></div>
        </div>
        <div className="fg3">
          <div className="field"><label>CBA *</label><input data-fe="cba" placeholder="Ex: 0000" value={form.cba} onChange={e=>setForm(f=>({...f,cba:e.target.value}))}/></div>
          <div className="field"><label>Medida do Pneu *</label><input data-fe="medida" placeholder="Ex: 175/65R17" value={form.medida} onChange={e=>setForm(f=>({...f,medida:e.target.value.toUpperCase()}))}/></div>
          <div className="field"><label>Segmento *</label><select data-fe="segmento" value={form.segmento} onChange={e=>setForm(f=>({...f,segmento:e.target.value}))}><option value="">Selecione...</option>{SEGS.map(s=><option key={s}>{s}</option>)}</select></div>
        </div>
        <div className="fg3">
          <div className="field"><label>Valor com Desconto *</label><input data-fe="valor" type="number" step="0.01" placeholder="0,00" value={form.valor} onChange={e=>setForm(f=>({...f,valor:e.target.value}))}/></div>
          <div className="field"><label>Forma de Pagamento *</label><select data-fe="pgto" value={form.pgto} onChange={e=>setForm(f=>({...f,pgto:e.target.value}))}><option value="">Selecione...</option>{PGTO.map(o=><option key={o}>{o}</option>)}</select></div>
          <div className="field"><label>Validade *</label><input data-fe="validade" type="date" value={form.validade} onChange={e=>setForm(f=>({...f,validade:e.target.value}))}/></div>
        </div>
        <div className="field mb"><label>Observações</label><input data-fe="obs" placeholder="Opcional" value={form.obs} onChange={e=>setForm(f=>({...f,obs:e.target.value}))}/></div>
        {/* Concorrentes */}
        <div className="field mb" style={{marginTop:6}}>
          <label>🏢 Concorrentes (opcional)</label>
          <div style={{display:"flex",gap:8,marginTop:6,flexWrap:"wrap",alignItems:"flex-end"}}>
            <div style={{flex:2,minWidth:180,position:"relative"}}>
              <input
                data-fe="conc-nome"
                placeholder="Digite para buscar concorrente..."
                value={concQuery}
                onChange={e=>{setConcQuery(e.target.value);setConcShowDrop(true);}}
                onFocus={()=>setConcShowDrop(true)}
                onBlur={()=>setTimeout(()=>setConcShowDrop(false),180)}
                style={{width:"100%",boxSizing:"border-box"}}
                autoComplete="off"
              />
              {concShowDrop&&concQuery.length>0&&(()=>{
                const todas=todasEmpresas;
                const sug=todas.filter(x=>semAcento(x).includes(semAcento(concQuery)));
                const novaOpc=concQuery.trim()&&!todas.map(semAcento).includes(semAcento(concQuery));
                if(!sug.length&&!novaOpc)return null;
                return(<div style={{position:"absolute",top:"100%",left:0,right:0,background:"var(--fx-s1,#1C1C1C)",border:"1px solid var(--fx-bd,#3A3A3A)",borderRadius:7,zIndex:99,maxHeight:200,overflowY:"auto",boxShadow:"0 8px 24px rgba(0,0,0,.6)"}}>
                  {sug.map(s=>(
                    <div key={s} onMouseDown={()=>{setConcQuery(s);setConcShowDrop(false);}} style={{padding:"8px 12px",cursor:"pointer",fontSize:13,color:"var(--fx-tx,#F0F0F0)"}} onMouseEnter={e=>e.currentTarget.style.background="#2E2E2E"} onMouseLeave={e=>e.currentTarget.style.background="transparent"}>{s}</div>
                  ))}
                  {novaOpc&&(<div onMouseDown={()=>{const n=concQuery.trim();const upd=[...concExtras,n];setConcExtras(upd);localStorage.setItem("fox_concorrentes",JSON.stringify(upd));setConcQuery(n);setConcShowDrop(false);}} style={{padding:"8px 12px",cursor:"pointer",fontSize:13,color:"#6090E0",borderTop:"1px solid var(--fx-bd,#2E2E2E)"}} onMouseEnter={e=>e.currentTarget.style.background="#2E2E2E"} onMouseLeave={e=>e.currentTarget.style.background="transparent"}>➕ Adicionar "{concQuery.trim()}"</div>)}
                </div>);
              })()}
            </div>
            <div style={{flex:1,minWidth:110}}>
              <input data-fe="conc-valor" type="number" step="0.01" placeholder="Valor deles" value={concValor} onChange={e=>setConcValor(e.target.value)} style={{width:"100%",boxSizing:"border-box"}}/>
            </div>
            <div style={{flex:1,minWidth:130}}>
              <select data-fe="conc-pgto" value={concPgto} onChange={e=>setConcPgto(e.target.value)} style={{width:"100%"}}>
                <option value="">Pagamento</option>
                {PGTO.map(o=><option key={o}>{o}</option>)}
              </select>
            </div>
            <button data-fe="conc-add" type="button" onClick={()=>{if(!concQuery.trim())return;setConcAdicionados(a=>[...a,{empresa:concQuery.trim(),valor:concValor,pgto:concPgto}]);setConcQuery("");setConcValor("");setConcPgto("");}} style={{background:BLUE,color:"#fff",border:"none",borderRadius:7,padding:"0 16px",height:40,fontWeight:700,cursor:"pointer",whiteSpace:"nowrap",fontSize:13}}>+ Adicionar</button>
          </div>
          {concAdicionados.length>0&&(
            <div style={{marginTop:10,display:"flex",flexDirection:"column",gap:6}}>
              {concAdicionados.map((item,i)=>(
                <div key={i} style={{display:"flex",alignItems:"center",gap:10,background:"var(--fx-s1,#161616)",border:"1px solid var(--fx-bd,#2E2E2E)",borderRadius:7,padding:"7px 12px"}}>
                  <span style={{fontWeight:700,color:"var(--fx-tx,#F0F0F0)",fontSize:13,flex:2}}>{item.empresa}</span>
                  {item.valor&&<span style={{color:"var(--fx-ac,#CC1F1F)",fontWeight:700,fontSize:13}}>{parseFloat(item.valor).toLocaleString("pt-BR",{style:"currency",currency:"BRL"})}</span>}
                  {item.pgto&&<span style={{color:"var(--fx-tx3,#888)",fontSize:12}}>{item.pgto}</span>}
                  <button onClick={()=>setConcAdicionados(a=>a.filter((_,j)=>j!==i))} style={{background:"transparent",border:"none",color:"var(--fx-tx3,#888)",cursor:"pointer",fontSize:18,lineHeight:1,marginLeft:"auto"}}>×</button>
                </div>
              ))}
            </div>
          )}
        </div>
        {/* Anexo opcional */}
        <div className="field mb" style={{marginTop:6}}>
          <label>Anexo: imagem ou áudio (opcional)</label>
          <div style={{display:"flex",alignItems:"center",gap:12,marginTop:4}}>
            <label style={{background:"var(--fx-s1,#161616)",border:"1px dashed var(--fx-bd,#3A3A3A)",borderRadius:8,padding:"10px 18px",cursor:"pointer",color:MUTED,fontSize:13,fontWeight:500,transition:"all .15s",textTransform:"none",letterSpacing:0}} onMouseEnter={e=>{e.currentTarget.style.borderColor=RED;e.currentTarget.style.color="#F0F0F0";}} onMouseLeave={e=>{e.currentTarget.style.borderColor="#3A3A3A";e.currentTarget.style.color=MUTED;}}>
              📎 Selecionar arquivo
              <input data-fe="anexo" type="file" accept="image/png,image/jpeg,image/jpg,image/webp,audio/mp3,audio/mpeg,audio/ogg,audio/wav,audio/m4a" style={{display:"none"}} onChange={handleAnexo}/>
            </label>
            {anexo&&(
              <div style={{display:"flex",alignItems:"center",gap:8,background:"var(--fx-okbg,#1A2E1A)",border:"1px solid #2E4A2E",borderRadius:7,padding:"6px 14px"}}>
                <span style={{fontSize:16}}>{anexo.tipo.startsWith("audio")?"🎵":"🖼️"}</span>
                <span style={{fontSize:12,color:"#4CAF50",fontWeight:600}}>{anexo.nome}</span>
                <button onClick={()=>setAnexo(null)} style={{background:"transparent",border:"none",color:MUTED,cursor:"pointer",fontSize:16,lineHeight:1}}>×</button>
              </div>
            )}
          </div>
        </div>
        <div style={{display:"flex",alignItems:"center",gap:10,marginBottom:10,marginTop:4}}>
          <label style={{display:"flex",alignItems:"center",gap:8,cursor:"pointer",userSelect:"none",padding:"8px 14px",background:form.erroInterno?"#2A1A1A":"#161616",border:"1px solid "+(form.erroInterno?"var(--fx-ac,#CC1F1F)":"#2E2E2E"),borderRadius:8,transition:"all .2s"}}>
            <input type="checkbox" checked={form.erroInterno} onChange={e=>setForm(f=>({...f,erroInterno:e.target.checked}))} style={{width:15,height:15,accentColor:"#CC1F1F",cursor:"pointer"}}/>
            <span style={{fontSize:12,fontWeight:700,color:form.erroInterno?"var(--fx-ac,#CC1F1F)":"#888"}}>⚠️ Erro interno: não contabilizar no Dashboard</span>
          </label>
          {form.erroInterno&&<span style={{fontSize:11,color:"var(--fx-tx3,#888)",fontStyle:"italic"}}>Esta negociação não aparecerá nas análises.</span>}
        </div>
        <button data-fe="salvar" className="btn-red" onClick={doAdd} style={{marginTop:6}}>Salvar Desconto Autorizado</button>
      </div>
    </>)}
    {/* CONSULTAR */}
    {tab==="consultar"&&(hasRole(session,"comercial")||hasRole(session,"admin")||hasRole(session,"cadastrar2")||hasRole(session,"consultar"))&&(<>
      <div style={{display:"flex",alignItems:"flex-start",justifyContent:"space-between",marginBottom:22,flexWrap:"wrap",gap:12}}>
        <div className="ph">
          <div className="ph-icon" style={{background:"#2E2A1A",border:"2px solid "+AMBER}}><span style={{fontSize:24}}>🤝</span></div>
          <div><div className="ph-t">Comercial · Consultar</div><div className="ph-s">Busque pelo Orçamento ou O.S., ou clique em uma linha da lista.</div></div>
        </div>
{session.role==="admin"&&<button className="btn-out" onClick={()=>{const sl=filtroStatus==="todos"?"Todos":filtroStatus==="validos"?"Validos":filtroStatus==="liberado"?"Liberados":filtroStatus==="venda"?"Venda_Movere":"Vencidas";setExportDataPendente({data:quotesPorStatus,statusLabel:sl});setExportDateFiltro({de:"",ate:""});setShowExportDateModal(true);}}>🗓️ Gerar Planilha · {filtroStatus==="todos"?"Todos":filtroStatus==="validos"?"Válidos":filtroStatus==="liberado"?"Liberados":filtroStatus==="venda"?"Venda concluída":"Vencidas"} ({quotesPorStatus.length})</button>}
      </div>
      <div className="card">
        <div className="s-wrap">
          <input className="s-in" placeholder="ORÇAMENTO ou Nº O.S. ..." value={search} onChange={e=>{setSearch(e.target.value);setResult(null);setNotFound(false);}} onKeyDown={e=>e.key==="Enter"&&doSearch()}/>
          <button className="s-btn" onClick={doSearch}>BUSCAR</button>
        </div>
      </div>
      {result&&(<div className="rc">
        <div className="rh">
          <div>
            {result.negociadorNome&&<div style={{display:"flex",alignItems:"center",gap:7,background:"rgba(0,0,0,.25)",borderRadius:6,padding:"4px 10px",marginBottom:8,width:"fit-content"}}><img src="/logo-fox.png" alt="" style={{width:16,height:16,objectFit:"contain"}}/>
              <span style={{fontSize:11,fontWeight:700,color:"rgba(255,255,255,.9)",letterSpacing:".5px"}}>{result.negociadorNome}</span>
              {result.negociadorEmail&&<span style={{fontSize:10,color:"rgba(255,255,255,.55)"}}>· {result.negociadorEmail}</span>}
            </div>}
            <div style={{fontSize:11,fontWeight:700,color:"rgba(255,255,255,.6)",letterSpacing:"1.5px",marginBottom:3}}>{result.tipo==="os"?"ORDEM DE SERVIÇO":"ORÇAMENTO"} · {result.loja}</div>
            <div className="rn">#{result.numero}</div>
          </div>
          <div style={{display:"flex",flexDirection:"column",alignItems:"flex-end",gap:8}}>
            <span className="rt">{isExp(result.validade)?"⚠ EXPIRADO":"✓ VÁLIDO"}</span>
            {vendeuSemLib(result)&&<span style={{background:"var(--fx-okbg,#0E2A1F)",color:"var(--fx-oktx,#4ADE80)",border:"1px solid #22C55E",borderRadius:6,padding:"5px 12px",fontSize:12,fontWeight:800,letterSpacing:.5}}>✅ VENDA CONCLUÍDA (MOVERE){result.vendaMovereEm?" · "+fmtDate(result.vendaMovereEm):""}</span>}
            <span className={`badge ${result.tipo==="os"?"b-os":"b-orc"}`}>{result.tipo==="os"?"Ordem de Serviço":"Orçamento"}</span>
              {mexe&&!result.liberado&&<button onClick={()=>doEdit(result)} style={{background:"rgba(0,0,0,0.4)",color:"var(--fx-tx0,#fff)",border:"1px solid rgba(255,255,255,0.4)",borderRadius:6,padding:"5px 14px",fontFamily:"'Inter',sans-serif",fontWeight:600,fontSize:12,cursor:"pointer",marginTop:4}}>✏ Editar</button>}
              {session.role==="admin"&&!result.perdida&&(
                <button onClick={()=>{setPerdidaModal(result);setMotivoInput("");}} style={{background:"rgba(139,0,0,.25)",color:"var(--fx-ertx,#f87171)",border:"1px solid rgba(139,0,0,.6)",borderRadius:6,padding:"5px 14px",fontFamily:"'Inter',sans-serif",fontWeight:700,fontSize:12,cursor:"pointer",marginTop:4}}><svg width="16" height="16" viewBox="0 0 28 28" fill="none" style={{display:"inline-block",verticalAlign:"middle",marginRight:4}}><circle cx="14" cy="14" r="13" fill="#1A0000" stroke="#8B0000" strokeWidth="1.5"/><line x1="8" y1="8" x2="20" y2="20" stroke="#CC2222" strokeWidth="3" strokeLinecap="round"/><line x1="20" y1="8" x2="8" y2="20" stroke="#CC2222" strokeWidth="3" strokeLinecap="round"/><path d="M14 1 L13 5 L15.5 4 L14.5 8" stroke="#8B0000" strokeWidth="1" strokeLinecap="round" fill="none"/><path d="M25 9 L27 13" stroke="#8B0000" strokeWidth="1" strokeLinecap="round" fill="none"/><path d="M1 18 L3 16" stroke="#8B0000" strokeWidth="1" strokeLinecap="round" fill="none"/></svg>Perdida</button>
              )}
              {result.perdida&&!vendeuSemLib(result)&&(
                <div style={{background:"#1A0000",border:"1px solid var(--fx-ac3,#8B0000)",borderRadius:7,padding:"6px 12px",marginTop:4}}>
                  <div style={{fontSize:9,color:"var(--fx-ertx,#CC4444)",fontWeight:800,textTransform:"uppercase",letterSpacing:1}}><svg width="18" height="18" viewBox="0 0 28 28" fill="none" xmlns="http://www.w3.org/2000/svg"><circle cx="14" cy="14" r="13" fill="#1A0000" stroke="#8B0000" strokeWidth="1.5"/><line x1="8" y1="8" x2="20" y2="20" stroke="#CC2222" strokeWidth="3" strokeLinecap="round"/><line x1="20" y1="8" x2="8" y2="20" stroke="#CC2222" strokeWidth="3" strokeLinecap="round"/><path d="M14 1 L13 5 L15.5 4 L14.5 8" stroke="#8B0000" strokeWidth="1" strokeLinecap="round" fill="none"/><path d="M25 9 L27 13" stroke="#8B0000" strokeWidth="1" strokeLinecap="round" fill="none"/><path d="M1 18 L3 16" stroke="#8B0000" strokeWidth="1" strokeLinecap="round" fill="none"/></svg> Negociação Perdida</div>
                  <div style={{fontSize:12,color:"var(--fx-tx,#F0F0F0)",marginTop:2}}>{result.motivoPerda||"Motivo não informado"}</div>
                </div>
              )}
              {session.role==="admin"&&<button onClick={()=>{if(window.confirm("Excluir esta negociação? Esta ação não pode ser desfeita.")){doDel({numero:result.numero,tipo:result.tipo});setResult(null);setSearch("");}}} style={{background:"rgba(0,0,0,0.5)",color:"var(--fx-ertx,#E57373)",border:"1px solid rgba(229,115,115,0.5)",borderRadius:6,padding:"5px 14px",fontFamily:"'Inter',sans-serif",fontWeight:600,fontSize:12,cursor:"pointer",marginTop:4}}>🗑 Excluir</button>}
              {result.anexoBase64&&session.role==="admin"&&<span style={{background:"rgba(0,0,0,0.35)",color:"var(--fx-tx0,#fff)",borderRadius:5,padding:"3px 10px",fontSize:11,fontWeight:600,display:"flex",alignItems:"center",gap:4}}>{result.anexoTipo&&result.anexoTipo.startsWith("audio")?"🎵":"🖼️"} {result.anexoTipo&&result.anexoTipo.startsWith("audio")?"Áudio anexado":"Imagem anexada"}</span>}
            {mexe&&(!result.liberado||(result.liberado&&session.role==="admin"))&&<button onClick={()=>doLiberar(result,null)} style={{background:result.liberado?"rgba(0,0,0,.5)":"rgba(0,0,0,.5)",color:result.liberado?GREEN:"#fff",border:"2px solid "+(result.liberado?GREEN:"rgba(255,255,255,.5)"),borderRadius:7,padding:"7px 16px",fontFamily:"'Inter',sans-serif",fontWeight:700,fontSize:12,cursor:"pointer",marginTop:4}}>
              {result.liberado?"✓ LIBERADO · Remover":"Liberar Desconto"}
            </button>}
            {result.liberado&&result.liberadorNome&&<div style={{background:"rgba(0,0,0,.3)",borderRadius:5,padding:"4px 10px",display:"flex",alignItems:"center",gap:5}}>
              ✓<span style={{fontSize:10,color:"rgba(255,255,255,.7)",fontWeight:600}}>{result.liberadorNome}</span>
            </div>}
          </div>
        </div>
        <div className="rgrid">
          <div className="rcell"><div className="rl">CBA</div><div className="rv">{result.cba}</div></div>
          <div className="rcell"><div className="rl">Medida</div><div className="rv" style={{fontWeight:700,color:AMBER}}>{result.medida}</div></div>
          <div className="rcell"><div className="rl">Valor com Desconto</div><div className="rv-big">{fmtVal(result.valor)}</div></div>
          <div className="rcell"><div className="rl">Segmento</div><div className="rv">{result.segmento}</div></div>
          <div className="rcell"><div className="rl">Pagamento</div><div className="rv">{result.pgto}</div></div>
          <div className="rcell"><div className="rl">Loja</div><div className="rv">{result.loja}</div></div>
                    {result.vendedor&&<div className="rcell"><div className="rl">Vendedor</div><div className="rv" style={{color:AMBER,fontWeight:600}}>{result.vendedor}</div></div>}
          {result.telefoneCliente&&<div className="rcell"><div className="rl">📱 Telefone do Cliente</div><div className="rv" style={{color:"#3498DB"}}>{result.telefoneCliente}</div></div>}
          <div className="rcell"><div className="rl">Validade</div><div className={result.liberado?"rv-ok":isExp(result.validade)?"rv-exp":"rv-ok"}>{fmtDate(result.validade)}</div></div>
          <div className="rcell"><div className="rl">Status</div><div className={result.liberado?"rv-ok":isExp(result.validade)?"rv-exp":"rv-ok"}>{result.liberado?"Venda liberada":isExp(result.validade)?"Fora da validade":"Pendente de liberação"}</div></div>
          {vendeuSemLib(result)&&<div className="rcell full"><div className="rl">Movere</div><div className="rv-ok">✅ Venda concluída (Movere){result.vendaMovereEm?" · "+fmtDate(result.vendaMovereEm):""}{result.vendaMovereValor?" · "+fmtVal(result.vendaMovereValor):""}<div style={{fontSize:11,color:MUTED,fontWeight:400,marginTop:4}}>🤖 Registrado pelo robô{result.vendaMovereRegistro?" em "+new Date(result.vendaMovereRegistro).toLocaleString("pt-BR",{timeZone:"America/Porto_Velho",day:"2-digit",month:"2-digit",year:"numeric",hour:"2-digit",minute:"2-digit"}):""} · conferido pelo telefone do cliente no relatório de vendas do Analytics.</div></div></div>}
          
          {result.obs&&<div className="rcell full"><div className="rl">Obs</div><div className="rv">{result.obs}</div></div>}
        </div>
        {/* ANEXO · somente admin */}
        {result.anexoBase64&&session.role==="admin"&&(
          <div style={{background:"#0D1117",borderTop:"2px solid #1A1E3A",padding:"18px 22px"}}>
            <div style={{display:"flex",alignItems:"center",gap:8,marginBottom:12}}>
              <span style={{fontSize:14}}>{result.anexoTipo&&result.anexoTipo.startsWith("audio")?"🎵":"🖼️"}</span>
              <span style={{fontSize:11,fontWeight:700,color:BLUE,letterSpacing:1,textTransform:"uppercase"}}>Anexo: somente você (admin) vê isso</span>
            </div>
            {result.anexoTipo&&result.anexoTipo.startsWith("image")
              ?<div>
                <img
                  src={result.anexoBase64}
                  alt={result.anexoNome}
                  onClick={()=>setImgModal({src:result.anexoBase64,nome:result.anexoNome})}
                  style={{maxWidth:"100%",maxHeight:260,borderRadius:8,border:"1px solid #2E2E3E",cursor:"zoom-in",display:"block"}}
                  title="Clique para ver em tela cheia"
                />
                <div style={{display:"flex",gap:10,marginTop:10}}>
                  <button onClick={()=>setImgModal({src:result.anexoBase64,nome:result.anexoNome})} style={{background:"var(--fx-inbg,#1A1E2E)",border:"1px solid "+BLUE,color:BLUE,borderRadius:7,padding:"7px 16px",fontFamily:"'Inter',sans-serif",fontWeight:700,fontSize:12,cursor:"pointer"}}>🔍 Tela cheia</button>
                  <a href={result.anexoBase64} download={result.anexoNome} style={{background:RED,color:"#fff",borderRadius:7,padding:"7px 16px",fontFamily:"'Inter',sans-serif",fontWeight:700,fontSize:12,textDecoration:"none",display:"inline-flex",alignItems:"center",gap:5}}>⬇ Baixar</a>
                </div>
              </div>
              :<div>
                <audio controls src={result.anexoBase64} style={{width:"100%",outline:"none",marginBottom:10}}><track kind="captions"/></audio>
                <a href={result.anexoBase64} download={result.anexoNome} style={{background:RED,color:"#fff",borderRadius:7,padding:"7px 16px",fontFamily:"'Inter',sans-serif",fontWeight:700,fontSize:12,textDecoration:"none",display:"inline-flex",alignItems:"center",gap:5}}>⬇ Baixar áudio</a>
              </div>
            }
            <div style={{fontSize:11,color:MUTED,marginTop:8}}>{result.anexoNome}</div>
          </div>
        )}
        {/* Concorrentes na consulta */}
        {(()=>{
          const conc=parseConcObs(result.obs);
          if(!conc.length)return null;
          return(
            <div style={{background:"var(--fx-bg,#0D0D0D)",border:"1px solid #CC1F1F44",borderRadius:10,padding:"14px 18px",margin:"0 0 0 0"}}>
              <div style={{fontSize:10,color:RED,fontWeight:800,textTransform:"uppercase",letterSpacing:1.5,marginBottom:12}}>🏢 Concorrentes nesta negociação</div>
              <div style={{display:"flex",flexDirection:"column",gap:8}}>
                {conc.map((item,i)=>(
                  <div key={i} style={{display:"flex",alignItems:"center",justifyContent:"space-between",background:"var(--fx-s1,#161616)",borderRadius:8,padding:"10px 14px"}}>
                    <span style={{fontSize:14,fontWeight:700,color:"var(--fx-tx,#E0E0E0)"}}>{item.empresa}</span>
                    <div style={{textAlign:"right"}}>
                      {item.valor>0&&<div style={{fontSize:16,fontWeight:800,color:"#FF6B6B"}}>{fmtVal(item.valor)}</div>}
                      {item.pgto&&<div style={{fontSize:11,color:MUTED}}>{item.pgto}</div>}
                    </div>
                  </div>
                ))}
              </div>
            </div>
          );
        })()}
        {isExp(result.validade)&&!result.liberado&&<div className="warn-bar"><span>⚠</span>Desconto fora do prazo. Contate o setor de Descontos antes de aplicar.</div>}
          {result.liberado&&<div style={{background:"var(--fx-okbg,#1A2E1A)",borderTop:"1px solid #2E4A2E",padding:"13px 22px",color:"#4CAF50",fontSize:13,fontWeight:600,display:"flex",alignItems:"center",gap:8}}>
            <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round"><polyline points="20 6 9 17 4 12"/></svg>
            Venda liberada por <strong style={{marginLeft:4}}>{result.liberadorNome}</strong>{result.liberadoEm&&<span style={{color:"var(--fx-tx3,#888)",fontWeight:400,marginLeft:6}}>· {new Date(result.liberadoEm).toLocaleString("pt-BR",{day:"2-digit",month:"2-digit",hour:"2-digit",minute:"2-digit"})}</span>}
          </div>}
      </div>)}
      {notFound&&<div className="card" style={{marginBottom:16}}><div className="empty"><span style={{fontSize:32,opacity:.2}}>🔍</span><p style={{color:RED,fontWeight:700,marginBottom:6}}>Não encontrado</p><p>Verifique o número com o cliente.</p></div></div>}
      {/* Lista */}
      <div style={{marginTop:8,marginBottom:12}}>
        <p className="sec-t">Todos os Descontos</p>
        <div style={{display:"flex",gap:8,marginBottom:14,marginTop:8,flexWrap:"wrap"}}>
          {[
            ["todos","Todos","#555"],
            ["validos","Válidos",GREEN],
            ["liberado","Liberados",GREEN],
            ["vencido","Vencidas","#CC1F1F"],
            ["venda","✅ Venda concluída (Movere)","#22C55E"]
          ].map(([v,l,c])=>{
            const cnt = v==="todos"?quotes.length
              :v==="validos"?quotes.filter(q=>!isExp(q.validade)&&!q.liberado&&!q.vendaMovere).length
              :v==="liberado"?quotes.filter(q=>!!q.liberado).length
              :v==="venda"?quotes.filter(vendeuSemLib).length
              :quotes.filter(q=>isExp(q.validade)&&!q.liberado&&!q.vendaMovere).length;
            return(<button key={v} onClick={()=>setFiltroStatus(v)} style={{background:filtroStatus===v?c+"22":"transparent",border:"1px solid "+(filtroStatus===v?c:"#333"),color:filtroStatus===v?c:"#888",borderRadius:6,padding:"6px 14px",fontFamily:"'Inter',sans-serif",fontWeight:700,fontSize:12,cursor:"pointer",transition:"all .15s"}}>
              {l} ({cnt})
            </button>);
          })}
        </div>
        {ehAdmin&&roboStatus&&(()=>{
          const fmt=iso=>new Date(iso).toLocaleString("pt-BR",{timeZone:"America/Porto_Velho",day:"2-digit",month:"2-digit",hour:"2-digit",minute:"2-digit"}).replace(","," às");
          const u=roboStatus.ultima,c=roboStatus.ultimaCerta;
          const horas=(Date.now()-new Date(u.inicio).getTime())/36e5;
          const parado=horas>40; // sábado 17h50 → segunda 7h50 = 38h
          const cor=!u.ok?"#F87171":parado?"#FBBF24":"#4ADE80";
          const texto=!u.ok
            ?"⚠️ Última rodada do robô falhou ("+fmt(u.inicio)+"): "+(u.mensagem||"erro")+(c?" · última certa: "+fmt(c.inicio):"")
            :parado
              ?"⚠️ Robô sem rodar desde "+fmt(u.inicio)+", confira no GitHub"
              :"Última conferência do robô: "+fmt(u.inicio)+" ✅ · "+(u.conferidos??0)+" pendentes conferidos · "+(u.encontrados??0)+" vendas novas"+(u.teste?" · (teste, sem gravar)":"");
          return(<div style={{fontSize:12,color:cor,margin:"-4px 0 14px",display:"flex",flexWrap:"wrap",gap:6,alignItems:"center"}}>
            <span>{texto}</span>
            <a href="https://github.com/pneusfoxltda/fox-descontos/actions/workflows/conferir-vendas-movere.yml" target="_blank" rel="noreferrer" style={{color:MUTED,textDecoration:"underline"}}>ver detalhes ↗</a>
          </div>);
        })()}
      </div>
      {quotes.length===0?(<div className="card"><div className="empty"><span style={{fontSize:32,opacity:.2}}>📋</span><p>Nenhum desconto cadastrado.</p></div></div>):(
        <div className="card-np">{listaConsultar}
          {quotesPorStatus.length>limiteLista&&<div style={{padding:"14px",textAlign:"center"}}>
            <button className="btn-out" onClick={()=>setLimiteLista(l=>l+60)}>Mostrar mais ({quotesPorStatus.length-limiteLista} restantes)</button>
          </div>}
        </div>
      )}
    </>)}
    {/* USERS */}
    {tab==="users"&&session.role==="admin"&&(<>
      <div style={{marginBottom:20}}><p className="sec-t">Gerenciar Usuários</p><p className="sec-s">Somente o administrador cria acessos e define o nível. As senhas ficam criptografadas: ninguém, nem o admin, consegue vê-las.</p></div>
      <div className="card">
        <p style={{fontSize:13,fontWeight:700,color:TEXT,marginBottom:14}}>Criar novo acesso</p>
        <div className="fg2">
          <div className="field"><label>Nome completo</label><input placeholder="Nome do colaborador" value={newUser.nome} onChange={e=>setNewUser(f=>({...f,nome:e.target.value}))}/></div>
          <div className="field"><label>E-mail</label><input type="email" placeholder="nome@redefox.com.br" value={newUser.email} onChange={e=>setNewUser(f=>({...f,email:e.target.value}))}/></div>
        </div>
        <div className="fg2">
          <div className="field"><label>Senha inicial (mín. 8)</label><input type="password" placeholder="A pessoa pode trocar depois" value={newUser.pass} onChange={e=>setNewUser(f=>({...f,pass:e.target.value}))}/></div>
          <div className="field"><label>Loja (Ligações das lojas)</label>
            <select value={newUser.loja} onChange={e=>setNewUser(f=>({...f,loja:e.target.value}))}>
              <option value="">Sem loja</option>{LOJAS_LIGACOES.map(l=><option key={l}>{l}</option>)}
            </select>
            <div style={{fontSize:10,color:MUTED,marginTop:4}}>Quem tem loja vê a lista de ligações dessa loja. Vendedor de loja pode ficar só com a loja, sem nível.</div>
          </div>
          <div className="field"><label>Permissões</label>
              <div style={{display:"flex",flexDirection:"column",gap:8,marginTop:6}}>
                {NIVEIS.map(([v,ic,nm])=>[v,ic+" "+nm]).map(([val,lbl])=>(
                  <label key={val} style={{display:"flex",alignItems:"center",gap:8,cursor:"pointer",padding:"6px 10px",background:newUser.roles.includes(val)?"var(--fx-inbg,#1A1E2E)":"#161616",border:"1px solid "+(newUser.roles.includes(val)?BLUE:"#2E2E2E"),borderRadius:6,fontSize:12,color:newUser.roles.includes(val)?"var(--fx-tx0,#fff)":"#888",transition:"all .15s"}}>
                    <input type="checkbox" checked={newUser.roles.includes(val)} onChange={e=>setNewUser(f=>({...f,roles:e.target.checked?[...f.roles,val]:f.roles.filter(r=>r!==val)}))} style={{accentColor:BLUE,cursor:"pointer"}}/>
                    {lbl}
                  </label>
                ))}
              </div>
            </div>
        </div>
        <button className="btn-red" onClick={doAddUser}>Criar Usuário</button>
      </div>
      <hr className="divider"/>
      <p className="sec-t" style={{marginBottom:4}}>Usuários ({users.length})</p>
      {users.length===0?(<div className="card"><div className="empty"><span style={{fontSize:32,opacity:.2}}>👥</span><p>Nenhum usuário.</p></div></div>):(<>
        {/* Permission matrix header */}
        <div style={{display:"grid",gridTemplateColumns:"1fr repeat(4,80px) 96px",gap:0,background:"var(--fx-bg,#0D0D0D)",borderRadius:"10px 10px 0 0",padding:"8px 14px",border:"1px solid var(--fx-bd,#2E2E2E)",borderBottom:"none"}}>
          <div style={{fontSize:10,color:MUTED,fontWeight:700,letterSpacing:1,textTransform:"uppercase"}}>Colaborador</div>
          {NIVEIS.map(([,icon,lbl])=>[icon,lbl]).map(([icon,lbl])=>(
            <div key={lbl} style={{textAlign:"center",fontSize:9,color:MUTED,fontWeight:700,letterSpacing:.5,textTransform:"uppercase",lineHeight:1.3}}>{icon}<br/>{lbl}</div>
          ))}
          <div style={{textAlign:"center",fontSize:9,color:MUTED,fontWeight:700,letterSpacing:.5,textTransform:"uppercase"}}></div>
        </div>
        <div className="card-np" style={{borderRadius:"0 0 10px 10px",border:"1px solid var(--fx-bd,#2E2E2E)"}}>{users.map(u=>{
          const has=r=>(u.funcoes||[]).includes(r);
          return(
          <div key={u.email} style={{display:"grid",gridTemplateColumns:"1fr repeat(4,80px) 96px",gap:0,padding:"10px 14px",borderBottom:"1px solid #1A1A1A",alignItems:"center",opacity:u.ativo===false?.45:1}}>
            {/* User info */}
            <div style={{display:"flex",alignItems:"center",gap:10}}>
              <label style={{cursor:"pointer",flexShrink:0,position:"relative"}} title="Clique para trocar a foto">
                {u.foto
                  ?<img src={u.foto} alt={u.nome} style={{width:34,height:34,borderRadius:"50%",objectFit:"cover",border:"2px solid var(--fx-bd,#333)",display:"block"}}/>
                  :<div style={{width:34,height:34,borderRadius:"50%",background:"var(--fx-s1,#1C1C1C)",border:"2px solid var(--fx-bd,#333)",display:"flex",alignItems:"center",justifyContent:"center",fontSize:13,fontWeight:700,color:"var(--fx-tx3,#888)"}}>{(u.nome||u.email)[0].toUpperCase()}</div>
                }
                <div style={{position:"absolute",bottom:-2,right:-2,background:RED,borderRadius:"50%",width:14,height:14,display:"flex",alignItems:"center",justifyContent:"center",fontSize:8,color:"#fff",fontWeight:700}}>+</div>
                <input type="file" accept="image/*" style={{display:"none"}} onChange={async e=>{
                  const file=e.target.files[0];if(!file)return;
                  const reader=new FileReader();
                  reader.onload=async ev=>{
                    const b64=ev.target.result;
                    const {error}=await sb.from("perfis").update({foto:b64}).eq("id",u.id);
                    if(error){toast_("Erro ao salvar a foto.",false);return;}
                    setUsers(prev=>prev.map(x=>x.id===u.id?{...x,foto:b64}:x));
                    toast_("Foto atualizada!");
                  };
                  reader.readAsDataURL(file);
                }}/>
              </label>
              <div>
                <div style={{fontSize:13,fontWeight:700,color:TEXT}}>{u.nome}</div>
                <div style={{fontSize:10,color:MUTED}}>{u.email}{u.ativo===false?" · desativado":""}</div>
                <select value={u.loja||""} onChange={e=>doMudarLoja(u,e.target.value)} title="Loja (Ligações das lojas)" style={{marginTop:4,background:"var(--fx-bg,#0D0D0D)",color:u.loja?"var(--fx-tx0,#fff)":MUTED,border:"1px solid var(--fx-bd,#333)",borderRadius:5,fontSize:10,padding:"2px 4px"}}>
                  <option value="">📞 sem loja</option>{LOJAS_LIGACOES.map(l=><option key={l} value={l}>📞 {l}</option>)}
                </select>
              </div>
            </div>
            {/* Permission toggles */}
            {[["admin",RED],["comercial","#F39C12"],["gerente","#E67E22"],["televendas","#3498DB"]].map(([role,cor])=>(
              <div key={role} style={{display:"flex",justifyContent:"center"}}>
                <div onClick={()=>doToggleRole(u,role)} title={has(role)?"Remover acesso":"Dar acesso"} style={{
                  width:28,height:28,borderRadius:"50%",cursor:"pointer",
                  background:has(role)?cor+"33":"#1A1A1A",
                  border:"2px solid "+(has(role)?cor:"#333"),
                  display:"flex",alignItems:"center",justifyContent:"center",
                  transition:"all .2s",
                  boxShadow:has(role)?"0 0 8px "+cor+"55":"none"
                }}>
                  {has(role)&&<div style={{width:10,height:10,borderRadius:"50%",background:cor}}/>}
                </div>
              </div>
            ))}
            {/* Remove button */}
            <div style={{display:"flex",justifyContent:"center"}}>
              <div style={{display:"flex",gap:6,flexDirection:"column"}}>
                <button onClick={()=>{setAdminSenhaModal({id:u.id,email:u.email,nome:u.nome,trocar:true});setAdminNovaSenha(gerarSenhaFox());}} style={{background:"var(--fx-inbg,#1A1E2E)",border:"1px solid "+BLUE,color:BLUE,borderRadius:6,padding:"4px 10px",fontSize:11,fontWeight:700,cursor:"pointer"}}>🔑 Senha</button>
                <button className="btn-sm" onClick={()=>doDelUser(u.email)} style={{padding:"4px 10px",fontSize:11}}>{u.ativo===false?"Ativar":"Desativar"}</button>
              </div>
            </div>
          </div>
          );
        })}</div>
      </>)}
      <div className="info-box" style={{marginTop:16}}><strong style={{color:TEXT}}>Senhas:</strong> se alguém esquecer, clique em <strong style={{color:BLUE}}>🔑 Senha</strong>, defina uma senha provisória e passe para a pessoa: no próximo acesso o sistema pede para ela criar a própria. Quem já tem senha própria continua igual. Para tirar o acesso, use <strong style={{color:RED}}>Desativar</strong>. Lista completa de acessos e último login: <strong style={{color:TEXT}}>/admin</strong>.</div>
      <div style={{background:"var(--fx-s1,#1C1C1C)",border:"1px solid var(--fx-bd,#2E2E2E)",borderRadius:10,padding:20,marginTop:20}}>
        <div style={{fontFamily:"'Bebas Neue',sans-serif",fontSize:18,letterSpacing:2,color:"var(--fx-tx0,#fff)",marginBottom:4}}>👤 Gerenciar Vendedores</div>
        <div style={{fontSize:11,color:MUTED,marginBottom:16}}>Adicione ou remova vendedores sem precisar mexer no código</div>
        <div style={{display:"flex",gap:10,marginBottom:16}}>
          <input placeholder="Nome do novo vendedor..." value={novoVendedor} onChange={e=>setNovoVendedor(e.target.value)}
            onKeyDown={e=>{if(e.key==="Enter"&&novoVendedor.trim()){const novo=novoVendedor.trim();if(!vendedores.includes(novo)){saveVendedores([...vendedores,novo].sort());}setNovoVendedor("");}}}
            style={{flex:1,boxSizing:"border-box"}}/>
          <button onClick={()=>{const novo=novoVendedor.trim();if(!novo){toast_("Digite o nome.",false);return;}if(vendedores.includes(novo)){toast_("Já existe.",false);return;}saveVendedores([...vendedores,novo].sort());setNovoVendedor("");}}
            style={{background:GREEN,color:"#fff",border:"none",borderRadius:8,padding:"10px 18px",fontWeight:700,cursor:"pointer",fontSize:13,whiteSpace:"nowrap"}}>+ Adicionar</button>
        </div>
        <div style={{display:"flex",flexWrap:"wrap",gap:8}}>
          {vendedores.map(v=>(
            <div key={v} style={{display:"flex",alignItems:"center",gap:6,background:"var(--fx-bg,#111)",border:"1px solid var(--fx-bd,#2E2E2E)",borderRadius:20,padding:"6px 14px"}}>
              <span style={{fontSize:13,fontWeight:600,color:TEXT}}>{v}</span>
              <button onClick={()=>{if(!window.confirm(`Remover "${v}"?`))return;saveVendedores(vendedores.filter(x=>x!==v));}}
                style={{background:"transparent",border:"none",color:RED,cursor:"pointer",fontSize:16,lineHeight:1,padding:0,fontWeight:700}}>×</button>
            </div>
          ))}
        </div>
      </div>
    </>)}
    </div>
    {/* EXPORT MODAL */}
    {imgModal&&(
      <div onClick={()=>setImgModal(null)} style={{position:"fixed",inset:0,background:"rgba(0,0,0,.92)",zIndex:2000,display:"flex",flexDirection:"column",alignItems:"center",justifyContent:"center",padding:16,cursor:"zoom-out"}}>
        <div style={{position:"absolute",top:16,right:20,display:"flex",gap:12}}>
          <a href={imgModal.src} download={imgModal.nome} onClick={e=>e.stopPropagation()} style={{background:RED,color:"#fff",borderRadius:8,padding:"9px 22px",fontFamily:"'Inter',sans-serif",fontWeight:700,fontSize:13,cursor:"pointer",textDecoration:"none",display:"inline-flex",alignItems:"center",gap:7}}>⬇ Baixar</a>
          <button onClick={()=>setImgModal(null)} style={{background:"var(--fx-s2,#2E2E2E)",color:"var(--fx-tx0,#fff)",border:"none",borderRadius:8,padding:"9px 18px",fontFamily:"'Inter',sans-serif",fontWeight:700,fontSize:13,cursor:"pointer"}}>✕ Fechar</button>
        </div>
        <img src={imgModal.src} alt={imgModal.nome} onClick={e=>e.stopPropagation()} style={{maxWidth:"94vw",maxHeight:"88vh",borderRadius:10,border:"1px solid var(--fx-bd,#3A3A3A)",objectFit:"contain"}}/>
        <div style={{color:"var(--fx-tx3,#888)",fontSize:12,marginTop:10}}>{imgModal.nome}</div>
      </div>
    )}
    {editModal&&(
      <div className="edit-overlay" onClick={()=>setEditModal(null)}>
        <div className="edit-modal" onClick={e=>e.stopPropagation()} style={{maxWidth:560,width:"100%"}}>
          <div className="edit-title">✏ Editar · #{editModal.numero}</div>
          <div style={{display:"grid",gridTemplateColumns:"1fr 1fr",gap:12,marginBottom:14}}>
            <div className="field"><label>CBA</label><input placeholder="CBA" value={editForm.cba} onChange={e=>setEditForm(f=>({...f,cba:e.target.value}))}/></div>
            <div className="field"><label>Medida *</label><input placeholder="Ex: 175/65R17" value={editForm.medida} onChange={e=>setEditForm(f=>({...f,medida:e.target.value.toUpperCase()}))}/></div>
            <div className="field"><label>Segmento</label><select value={editForm.segmento} onChange={e=>setEditForm(f=>({...f,segmento:e.target.value}))}><option value="">Selecione...</option>{SEGS.map(s=><option key={s}>{s}</option>)}</select></div>
            <div className="field"><label>Loja</label><select value={editForm.loja} onChange={e=>setEditForm(f=>({...f,loja:e.target.value}))}><option value="">Selecione...</option>{LOJAS.map(l=><option key={l}>{l}</option>)}</select></div>
            <div className="field"><label>Valor com Desconto *</label><input type="number" step="0.01" placeholder="0,00" value={editForm.valor} onChange={e=>setEditForm(f=>({...f,valor:e.target.value}))}/></div>
            <div className="field"><label>Forma de Pagamento</label><select value={editForm.pgto} onChange={e=>setEditForm(f=>({...f,pgto:e.target.value}))}><option value="">Selecione...</option>{PGTO.map(o=><option key={o}>{o}</option>)}</select></div>
            <div className="field"><label>Validade *</label><input type="date" value={editForm.validade} onChange={e=>setEditForm(f=>({...f,validade:e.target.value}))}/></div>
            <div className="field"><label>Observações</label><input placeholder="Motivo / obs" value={editForm.obs} onChange={e=>setEditForm(f=>({...f,obs:e.target.value}))}/></div>
          </div>
          {/* Concorrentes no edit */}
          <div style={{borderTop:"1px solid var(--fx-bd,#2E2E2E)",paddingTop:14,marginBottom:14}}>
            <div style={{fontSize:11,color:MUTED,fontWeight:700,textTransform:"uppercase",letterSpacing:1,marginBottom:10}}>🏢 Concorrentes</div>
            <div style={{display:"flex",gap:8,flexWrap:"wrap",alignItems:"flex-end",marginBottom:8}}>
              <div style={{flex:2,minWidth:150,position:"relative"}}>
                <input placeholder="Buscar concorrente..." value={editConcQuery} onChange={e=>{setEditConcQuery(e.target.value);setEditConcDrop(true);}} onFocus={()=>setEditConcDrop(true)} onBlur={()=>setTimeout(()=>setEditConcDrop(false),180)} style={{width:"100%",boxSizing:"border-box"}} autoComplete="off"/>
                {editConcDrop&&editConcQuery.length>0&&(()=>{
                  const todas=todasEmpresas;
                  const sug=todas.filter(x=>semAcento(x).includes(semAcento(editConcQuery)));
                  if(!sug.length)return null;
                  return(<div style={{position:"absolute",top:"100%",left:0,right:0,background:"var(--fx-s1,#1C1C1C)",border:"1px solid var(--fx-bd,#3A3A3A)",borderRadius:7,zIndex:99,maxHeight:160,overflowY:"auto",boxShadow:"0 8px 24px rgba(0,0,0,.6)"}}>
                    {sug.map(s=>(<div key={s} onMouseDown={()=>{setEditConcQuery(s);setEditConcDrop(false);}} style={{padding:"7px 12px",cursor:"pointer",fontSize:13,color:"var(--fx-tx,#F0F0F0)"}} onMouseEnter={e=>e.currentTarget.style.background="#2E2E2E"} onMouseLeave={e=>e.currentTarget.style.background="transparent"}>{s}</div>))}
                  </div>);
                })()}
              </div>
              <div style={{flex:1,minWidth:90}}><input type="number" step="0.01" placeholder="Valor deles" value={editConcValor} onChange={e=>setEditConcValor(e.target.value)} style={{width:"100%",boxSizing:"border-box"}}/></div>
              <div style={{flex:1,minWidth:110}}><select value={editConcPgto} onChange={e=>setEditConcPgto(e.target.value)} style={{width:"100%"}}><option value="">Pagamento</option>{PGTO.map(o=><option key={o}>{o}</option>)}</select></div>
              <button type="button" onClick={()=>{if(!editConcQuery.trim())return;setEditConcAdicionados(a=>[...a,{empresa:editConcQuery.trim(),valor:editConcValor,pgto:editConcPgto}]);setEditConcQuery("");setEditConcValor("");setEditConcPgto("");}} style={{background:BLUE,color:"#fff",border:"none",borderRadius:7,padding:"0 14px",height:40,fontWeight:700,cursor:"pointer",fontSize:13}}>+ Add</button>
            </div>
            {editConcAdicionados.length>0&&(
              <div style={{display:"flex",flexDirection:"column",gap:5}}>
                {editConcAdicionados.map((item,i)=>(
                  <div key={i} style={{display:"flex",alignItems:"center",gap:10,background:"var(--fx-s1,#161616)",border:"1px solid var(--fx-bd,#2E2E2E)",borderRadius:7,padding:"6px 10px"}}>
                    <span style={{fontWeight:700,color:"var(--fx-tx,#F0F0F0)",fontSize:12,flex:2}}>{item.empresa}</span>
                    {item.valor&&<span style={{color:RED,fontWeight:700,fontSize:12}}>{parseFloat(item.valor).toLocaleString("pt-BR",{style:"currency",currency:"BRL"})}</span>}
                    {item.pgto&&<span style={{color:MUTED,fontSize:11}}>{item.pgto}</span>}
                    <button onClick={()=>setEditConcAdicionados(a=>a.filter((_,j)=>j!==i))} style={{background:"transparent",border:"none",color:MUTED,cursor:"pointer",fontSize:16,marginLeft:"auto"}}>×</button>
                  </div>
                ))}
              </div>
            )}
          </div>
          {/* Erro interno */}
          <label style={{display:"flex",alignItems:"center",gap:8,cursor:"pointer",padding:"8px 12px",background:editForm.erroInterno?"#2A1A1A":"#161616",border:"1px solid "+(editForm.erroInterno?RED:"#2E2E2E"),borderRadius:8,marginBottom:12,transition:"all .2s"}}>
            <input type="checkbox" checked={editForm.erroInterno} onChange={e=>setEditForm(f=>({...f,erroInterno:e.target.checked}))} style={{width:15,height:15,accentColor:RED,cursor:"pointer"}}/>
            <span style={{fontSize:12,fontWeight:700,color:editForm.erroInterno?RED:"#888"}}>⚠️ Erro interno: não contabilizar no Dashboard</span>
          </label>
          <div style={{display:"flex",gap:10}}>
            <button className="btn-sm" style={{flex:1,padding:"10px"}} onClick={()=>setEditModal(null)}>Cancelar</button>
            <button className="btn-red" style={{flex:2}} onClick={doSaveEdit}>Salvar Atualização</button>
          </div>
        </div>
      </div>
    )}
    {showExport&&exportRows.length>0&&(
      <div className="overlay" onClick={()=>setShowExport(false)}>
        <div className="modal" onClick={e=>e.stopPropagation()}>
          <div style={{display:"flex",alignItems:"center",justifyContent:"space-between"}}>
            <div className="modal-t">Dados Exportados · {exportRows.length} registro(s)</div>
            <button className="btn-red" style={{width:"auto",padding:"7px 18px"}} onClick={()=>setShowExport(false)}>Fechar</button>
          </div>
          <div style={{fontSize:11,color:MUTED,background:"var(--fx-s1,#161616)",borderRadius:6,padding:"8px 12px",display:"flex",alignItems:"center",gap:8}}>
            Selecione toda a tabela, copie (Ctrl+C) e cole direto no Excel ou Google Planilhas.
          </div>
          <div className="exp-table">
            <table>
              <thead><tr>{Object.keys(exportRows[0]).map(h=><th key={h}>{h}</th>)}</tr></thead>
              <tbody>{exportRows.map((row,i)=>(
                <tr key={i}>{Object.entries(row).map(([k,v],j)=>(
                  <td key={j} style={{color:k==="Status"?(v==="Liberado"?GREEN:AMBER):TEXT,fontWeight:k==="Status"||k==="Medida"?700:400}}>{v||""}</td>
                ))}</tr>
              ))}</tbody>
            </table>
          </div>
        </div>
      </div>
    )}
    {galeriaModal&&(
      <div onClick={()=>setGaleriaModal(null)} style={{position:"fixed",inset:0,background:"rgba(0,0,0,.92)",zIndex:1000,display:"flex",flexDirection:"column",alignItems:"center",padding:"24px 16px",overflowY:"auto"}}>
        <div onClick={e=>e.stopPropagation()} style={{width:"100%",maxWidth:1100}}>
          <div style={{display:"flex",alignItems:"center",justifyContent:"space-between",marginBottom:20}}>
            <div>
              <div style={{fontFamily:"'Bebas Neue',sans-serif",fontSize:26,color:"var(--fx-tx0,#fff)",letterSpacing:2}}>🖼️ Comprovantes · {galeriaModal.medida}</div>
              <div style={{fontSize:12,color:MUTED,marginTop:2}}>{galeriaModal.imagens.length} imagem{galeriaModal.imagens.length!==1?"ns":""} · {(galeriaModal.semFoto||[]).length} sem foto com concorrentes</div>
            </div>
            <button onClick={()=>setGaleriaModal(null)} style={{background:"var(--fx-s2,#2E2E2E)",border:"none",color:"var(--fx-tx0,#fff)",borderRadius:8,padding:"8px 20px",fontSize:13,fontWeight:700,cursor:"pointer"}}>✕ Fechar</button>
          </div>
          <div style={{display:"grid",gridTemplateColumns:"repeat(auto-fill,minmax(260px,1fr))",gap:16}}>
            {galeriaModal.imagens.map((q,i)=>{
              const conc=parseConcObs(q.obs);
              const isCopied=copiedNum===q.numero;
              const isConc=q.tipo==="conc";
              const copyNum=()=>{navigator.clipboard.writeText(q.numero).then(()=>{setCopiedNum(q.numero);setTimeout(()=>setCopiedNum(null),2000);});};
              return(
              <div key={q.numero+i} style={{background:"var(--fx-s1,#1C1C1C)",borderRadius:10,overflow:"hidden",border:"1px solid "+(isConc?"#9B59B644":"#2E2E2E"),display:"flex",flexDirection:"column"}}>
                {/* Header */}
                <div style={{background:"var(--fx-s1,#141414)",borderBottom:"1px solid var(--fx-bd,#2E2E2E)",padding:"10px 12px",display:"flex",alignItems:"center",justifyContent:"space-between"}}>
                  <div>
                    {isConc
                      ?<><div style={{fontSize:9,color:"#9B59B6",fontWeight:800,letterSpacing:1,textTransform:"uppercase"}}>🔍 Inteligência de Concorrência</div>
                        <div style={{fontSize:11,color:MUTED,marginTop:2}}>por {q.negociadorNome} · {q.criadoEm?new Date(q.criadoEm).toLocaleDateString("pt-BR"):""}</div></>
                      :<><div style={{fontSize:9,color:MUTED,fontWeight:700,letterSpacing:1,textTransform:"uppercase"}}>{q.tipo==="os"?"Ordem de Serviço":"Orçamento"}</div>
                        <div style={{fontFamily:"'Bebas Neue',sans-serif",fontSize:22,color:"var(--fx-tx0,#fff)",letterSpacing:2,lineHeight:1.1}}>#{q.numero}</div></>
                    }
                  </div>
                  {!isConc&&<button onClick={copyNum} title="Copiar número" style={{background:isCopied?GREEN+"22":"#1A1E2E",border:"1px solid "+(isCopied?GREEN:BLUE),color:isCopied?GREEN:BLUE,borderRadius:7,padding:"6px 14px",fontSize:12,fontWeight:700,cursor:"pointer",transition:"all .2s",whiteSpace:"nowrap"}}>
                    {isCopied?"✓ Copiado!":"📋 Copiar"}
                  </button>}
                </div>
                {/* Imagem */}
                {q.anexoBase64
                  ?<img src={q.anexoBase64} alt={q.anexoNome} onClick={()=>setImgModal({src:q.anexoBase64,nome:q.anexoNome})} style={{width:"100%",height:180,objectFit:"cover",display:"block",cursor:"zoom-in"}} title="Clique para ampliar"/>
                  :<div style={{width:"100%",height:180,background:"var(--fx-bg,#111)",display:"flex",flexDirection:"column",alignItems:"center",justifyContent:"center",gap:8}}>
                    <div style={{width:28,height:28,border:"3px solid var(--fx-bd,#2E2E2E)",borderTopColor:BLUE,borderRadius:"50%",animation:"spin .8s linear infinite"}}/>
                    <div style={{fontSize:11,color:MUTED}}>Carregando imagem...</div>
                  </div>
                }
                {/* Corpo do card */}
                <div style={{padding:"10px 12px",flex:1}}>
                  {isConc
                    ?<div style={{marginBottom:8}}>
                      <div style={{display:"flex",gap:8,flexWrap:"wrap",marginBottom:6}}>
                        <span style={{background:AMBER+"22",color:AMBER,borderRadius:4,padding:"2px 8px",fontSize:12,fontWeight:700}}>{q.medida}</span>
                        <span style={{background:RED22,color:RED,borderRadius:4,padding:"2px 8px",fontSize:11,fontWeight:700}}>{q.segmento}</span>
                      </div>
                    </div>
                    :<div style={{fontSize:11,color:MUTED,marginBottom:8}}>{q.loja} · {q.criadoEm?new Date(q.criadoEm).toLocaleDateString("pt-BR"):""}</div>
                  }
                  {/* Nosso preço - só para não-conc */}
                  {!isConc&&<div style={{display:"flex",alignItems:"center",justifyContent:"space-between",marginBottom:conc.length>0?8:0}}>
                    <span style={{fontSize:10,color:MUTED,fontWeight:600}}>Nosso preço negociado:</span>
                    <span style={{background:GREEN+"22",color:GREEN,borderRadius:4,padding:"2px 10px",fontSize:13,fontWeight:800}}>{fmtVal(q.valor)}</span>
                  </div>}
                  {/* Concorrentes abaixo do preço */}
                  {conc.length>0&&(
                    <div style={{borderTop:"1px solid var(--fx-bd,#2E2E2E)",paddingTop:8,marginTop:4}}>
                      <div style={{fontSize:9,color:RED,fontWeight:800,textTransform:"uppercase",letterSpacing:1,marginBottom:6}}>🏢 Concorrentes</div>
                      {conc.map((item,ci)=>(
                        <div key={ci} style={{display:"flex",alignItems:"center",justifyContent:"space-between",marginBottom:ci<conc.length-1?5:0}}>
                          <span style={{fontSize:12,color:"var(--fx-tx2,#D0D0D0)",fontWeight:600}}>{item.empresa}</span>
                          <div style={{textAlign:"right"}}>
                            {item.valor>0&&<div style={{fontSize:13,fontWeight:800,color:"#FF6B6B"}}>{fmtVal(item.valor)}</div>}
                            {item.pgto&&<div style={{fontSize:9,color:MUTED}}>{item.pgto}</div>}
                          </div>
                        </div>
                      ))}
                    </div>
                  )}
                </div>
              </div>
              );
            })}
          </div>
          {/* Cards sem foto mas com concorrentes */}
          {(galeriaModal.semFoto||[]).length>0&&(
            <div style={{marginTop:20}}>
              <div style={{fontSize:11,color:MUTED,fontWeight:700,textTransform:"uppercase",letterSpacing:1,marginBottom:10}}>🏢 Negociações sem foto: dados de concorrência</div>
              <div style={{display:"grid",gridTemplateColumns:"repeat(auto-fill,minmax(260px,1fr))",gap:12}}>
                {(galeriaModal.semFoto||[]).map((q,i)=>{
                  const conc=parseConcObs(q.obs);
                  const isCopied=copiedNum===q.numero;
                  return(
                    <div key={q.numero+i} style={{background:"var(--fx-s1,#1C1C1C)",borderRadius:10,overflow:"hidden",border:"1px solid #2E3E2E"}}>
                      <div style={{background:"var(--fx-s1,#141414)",borderBottom:"1px solid var(--fx-bd,#2E2E2E)",padding:"10px 12px",display:"flex",alignItems:"center",justifyContent:"space-between"}}>
                        <div>
                          <div style={{fontSize:9,color:MUTED,fontWeight:700,letterSpacing:1,textTransform:"uppercase"}}>{q.tipo==="os"?"Ordem de Serviço":"Orçamento"}</div>
                          <div style={{fontFamily:"'Bebas Neue',sans-serif",fontSize:22,color:"var(--fx-tx0,#fff)",letterSpacing:2,lineHeight:1.1}}>#{q.numero}</div>
                        </div>
                        <button onClick={()=>{navigator.clipboard.writeText(q.numero).then(()=>{setCopiedNum(q.numero);setTimeout(()=>setCopiedNum(null),2000);});}} style={{background:isCopied?GREEN+"22":"#1A1E2E",border:"1px solid "+(isCopied?GREEN:BLUE),color:isCopied?GREEN:BLUE,borderRadius:7,padding:"6px 14px",fontSize:12,fontWeight:700,cursor:"pointer",transition:"all .2s"}}>
                          {isCopied?"✓ Copiado!":"📋 Copiar"}
                        </button>
                      </div>
                      <div style={{padding:"10px 12px"}}>
                        <div style={{fontSize:11,color:MUTED,marginBottom:8}}>{q.loja} · {q.criadoEm?new Date(q.criadoEm).toLocaleDateString("pt-BR"):""}</div>
                        {conc.length>0&&(
                          <div style={{background:"var(--fx-bg,#0D0D0D)",border:"1px solid "+RED44,borderRadius:8,padding:"8px 10px",marginBottom:8}}>
                            <div style={{fontSize:9,color:RED,fontWeight:700,textTransform:"uppercase",letterSpacing:1,marginBottom:6}}>🏢 Concorrentes</div>
                            {conc.map((item,ci)=>(
                              <div key={ci} style={{display:"flex",alignItems:"center",justifyContent:"space-between",marginBottom:ci<conc.length-1?6:0}}>
                                <span style={{fontSize:12,color:"var(--fx-tx,#E0E0E0)",fontWeight:700}}>{item.empresa}</span>
                                <div style={{textAlign:"right"}}>
                                  <div style={{fontSize:14,fontWeight:800,color:RED}}>{item.valor?fmtVal(item.valor):""}</div>
                                  {item.pgto&&<div style={{fontSize:9,color:MUTED}}>{item.pgto}</div>}
                                </div>
                              </div>
                            ))}
                          </div>
                        )}
                        <div style={{display:"flex",alignItems:"center",justifyContent:"space-between"}}>
                          <span style={{fontSize:10,color:MUTED,fontWeight:600}}>Nosso preço negociado:</span>
                          <span style={{background:GREEN+"22",color:GREEN,borderRadius:4,padding:"2px 10px",fontSize:13,fontWeight:800}}>{fmtVal(q.valor)}</span>
                        </div>
                      </div>
                    </div>
                  );
                })}
              </div>
            </div>
          )}
        </div>
      </div>
    )}
    {perdidaModal&&(
      <div onClick={()=>setPerdidaModal(null)} style={{position:"fixed",inset:0,background:"rgba(0,0,0,.88)",zIndex:3000,display:"flex",alignItems:"center",justifyContent:"center",padding:16}}>
        <div onClick={e=>e.stopPropagation()} style={{background:"var(--fx-s1,#1C1C1C)",border:"1px solid var(--fx-ac3,#8B0000)",borderRadius:12,padding:"28px",maxWidth:440,width:"100%"}}>
          <div style={{fontFamily:"'Bebas Neue',sans-serif",fontSize:22,color:"var(--fx-ertx,#f87171)",letterSpacing:1,marginBottom:6}}><svg width="28" height="28" viewBox="0 0 28 28" fill="none" xmlns="http://www.w3.org/2000/svg"><circle cx="14" cy="14" r="13" fill="#1A0000" stroke="#8B0000" strokeWidth="1.5"/><line x1="8" y1="8" x2="20" y2="20" stroke="#CC2222" strokeWidth="3" strokeLinecap="round"/><line x1="20" y1="8" x2="8" y2="20" stroke="#CC2222" strokeWidth="3" strokeLinecap="round"/><path d="M14 1 L13 5 L15.5 4 L14.5 8" stroke="#8B0000" strokeWidth="1" strokeLinecap="round" fill="none"/><path d="M25 9 L27 13" stroke="#8B0000" strokeWidth="1" strokeLinecap="round" fill="none"/><path d="M1 18 L3 16" stroke="#8B0000" strokeWidth="1" strokeLinecap="round" fill="none"/></svg> Marcar como Perdida</div>
          <div style={{fontSize:13,color:"var(--fx-tx3,#888)",marginBottom:20}}>Orçamento <strong style={{color:"var(--fx-tx0,#fff)"}}>#{perdidaModal.numero}</strong> · {perdidaModal.medida}</div>
          <div style={{marginBottom:16}}>
            <label style={{fontSize:11,color:"var(--fx-tx3,#888)",fontWeight:700,textTransform:"uppercase",letterSpacing:1,display:"block",marginBottom:8}}>Motivo da perda *</label>
            <input
              type="text"
              placeholder="Ex: Cliente fechou na Pemaza por R$ 280,00"
              value={motivoInput}
              onChange={e=>setMotivoInput(e.target.value)}
              onKeyDown={e=>e.key==="Enter"&&motivoInput.trim()&&doPerdida(perdidaModal,motivoInput.trim())}
              style={{width:"100%",boxSizing:"border-box",background:"var(--fx-bg,#0D0D0D)",border:"1px solid var(--fx-ac3,#8B0000)",borderRadius:8,padding:"10px 14px",color:"var(--fx-tx0,#fff)",fontSize:13,outline:"none"}}
              autoFocus
            />
          </div>
          <div style={{display:"flex",gap:10}}>
            <button onClick={()=>setPerdidaModal(null)} style={{flex:1,background:"var(--fx-s2,#2E2E2E)",color:"var(--fx-tx0,#fff)",border:"none",borderRadius:8,padding:"11px",fontSize:13,fontWeight:700,cursor:"pointer"}}>Cancelar</button>
            <button onClick={()=>motivoInput.trim()&&doPerdida(perdidaModal,motivoInput.trim())} style={{flex:2,background:motivoInput.trim()?"var(--fx-ac3,#8B0000)":"#3E1A1A",color:motivoInput.trim()?"var(--fx-tx0,#fff)":"#888",border:"none",borderRadius:8,padding:"11px",fontSize:13,fontWeight:700,cursor:"pointer",transition:"all .2s"}}>Confirmar Perda</button>
          </div>
        </div>
      </div>
    )}
    {showConcAviso&&(
      <div onClick={()=>setShowConcAviso(false)} style={{position:"fixed",inset:0,background:"rgba(0,0,0,.85)",zIndex:3000,display:"flex",alignItems:"center",justifyContent:"center",padding:16}}>
        <div onClick={e=>e.stopPropagation()} style={{background:"var(--fx-s1,#1C1C1C)",border:"1px solid var(--fx-bd,#3A3A3A)",borderRadius:12,padding:"28px 28px",maxWidth:420,width:"100%",textAlign:"center"}}>
          <div style={{fontSize:32,marginBottom:12}}>⚠️</div>
          <div style={{fontFamily:"'Bebas Neue',sans-serif",fontSize:20,color:"var(--fx-tx0,#fff)",letterSpacing:1,marginBottom:8}}>Nenhum concorrente adicionado</div>
          <p style={{fontSize:13,color:"var(--fx-tx3,#888)",marginBottom:24,lineHeight:1.6}}>Você não informou nenhum concorrente nessa negociação. Tem certeza que deseja salvar assim? Se foi um <strong style={{color:"var(--fx-tx0,#fff)"}}>erro interno</strong>, marque a opção correspondente antes de salvar.</p>
          <div style={{display:"flex",gap:10,justifyContent:"center"}}>
            <button onClick={()=>setShowConcAviso(false)} style={{background:"var(--fx-s2,#2E2E2E)",color:"var(--fx-tx0,#fff)",border:"none",borderRadius:8,padding:"10px 24px",fontSize:13,fontWeight:700,cursor:"pointer"}}>← Voltar e adicionar</button>
            <button onClick={()=>{setShowConcAviso(false);doAdd(true);}} style={{background:"var(--fx-ac,#CC1F1F)",color:"#fff",border:"none",borderRadius:8,padding:"10px 24px",fontSize:13,fontWeight:700,cursor:"pointer"}}>Salvar mesmo assim</button>
          </div>
        </div>
      </div>
    )}
    {showExportDateModal&&exportDataPendente&&(
      <div onClick={()=>setShowExportDateModal(false)} style={{position:"fixed",inset:0,background:"rgba(0,0,0,.88)",zIndex:4000,display:"flex",alignItems:"center",justifyContent:"center",padding:16}}>
        <div onClick={e=>e.stopPropagation()} style={{background:"var(--fx-s1,#1C1C1C)",border:"1px solid var(--fx-ac,#CC1F1F)",borderRadius:14,padding:"28px 32px",maxWidth:460,width:"100%",boxShadow:"0 8px 40px #000"}}>
          <div style={{fontFamily:"'Bebas Neue',sans-serif",fontSize:22,color:"var(--fx-tx0,#fff)",letterSpacing:1,marginBottom:4}}>📊 Gerar Planilha · {exportDataPendente.statusLabel}</div>
          <div style={{fontSize:13,color:"var(--fx-tx3,#888)",marginBottom:20,lineHeight:1.5}}>
            Filtre por <strong style={{color:"var(--fx-tx0,#fff)"}}>data de registro</strong> da negociação.<br/>
            <span style={{fontSize:11}}>Deixe em branco para exportar todos os {exportDataPendente.data.length} registros.</span>
          </div>
          <div style={{display:"grid",gridTemplateColumns:"1fr 1fr",gap:14,marginBottom:20}}>
            <div>
              <label style={{display:"block",fontSize:11,fontWeight:700,color:"var(--fx-tx3,#888)",textTransform:"uppercase",letterSpacing:1,marginBottom:6}}>📅 Data inicial</label>
              <input type="date" value={exportDateFiltro.de} onChange={e=>setExportDateFiltro(f=>({...f,de:e.target.value}))} style={{width:"100%",boxSizing:"border-box",background:"var(--fx-bg,#111)",border:"1px solid var(--fx-bd,#3A3A3A)",borderRadius:8,color:"var(--fx-tx0,#fff)",padding:"10px 12px",fontSize:14}}/>
            </div>
            <div>
              <label style={{display:"block",fontSize:11,fontWeight:700,color:"var(--fx-tx3,#888)",textTransform:"uppercase",letterSpacing:1,marginBottom:6}}>📅 Data final</label>
              <input type="date" value={exportDateFiltro.ate} onChange={e=>setExportDateFiltro(f=>({...f,ate:e.target.value}))} style={{width:"100%",boxSizing:"border-box",background:"var(--fx-bg,#111)",border:"1px solid var(--fx-bd,#3A3A3A)",borderRadius:8,color:"var(--fx-tx0,#fff)",padding:"10px 12px",fontSize:14}}/>
            </div>
          </div>
          {(exportDateFiltro.de||exportDateFiltro.ate)&&(()=>{
            let preview=exportDataPendente.data;
            if(exportDateFiltro.de)preview=preview.filter(q=>q.criadoEm&&q.criadoEm.slice(0,10)>=exportDateFiltro.de);
            if(exportDateFiltro.ate)preview=preview.filter(q=>q.criadoEm&&q.criadoEm.slice(0,10)<=exportDateFiltro.ate);
            return(<div style={{background:"#0D1117",border:"1px solid var(--fx-bd,#2E2E2E)",borderRadius:8,padding:"10px 14px",marginBottom:16,fontSize:12,color:"#6090E0"}}>
              🔍 {preview.length} registro(s) encontrados para o período selecionado
            </div>);
          })()}
          <div style={{background:"var(--fx-bg,#0D0D0D)",border:"1px solid var(--fx-bd,#2E2E2E)",borderRadius:8,padding:"10px 14px",marginBottom:20,fontSize:11,color:"var(--fx-tx4,#666)"}}>
            <strong style={{color:"var(--fx-tx3,#999)",display:"block",marginBottom:4}}>📋 Colunas na planilha:</strong>
            Nº Orçamento · CBA · Valor com Desconto · Forma de Pagamento · Validade · Observações · Concorrência · Valor Concorrência · Pgto Concorrência · Loja · Vendedor · Data de Registro
          </div>
          <div style={{display:"flex",gap:10}}>
            <button onClick={()=>{setShowExportDateModal(false);setExportDataPendente(null);}} style={{flex:1,background:"var(--fx-s2,#2E2E2E)",color:"var(--fx-tx0,#fff)",border:"none",borderRadius:8,padding:"12px",fontSize:13,fontWeight:700,cursor:"pointer"}}>Cancelar</button>
            <button onClick={()=>{doExportConsultaXLS(exportDataPendente.data,exportDataPendente.statusLabel,exportDateFiltro);setShowExportDateModal(false);setExportDataPendente(null);}} style={{flex:2,background:"var(--fx-ac,#CC1F1F)",color:"#fff",border:"none",borderRadius:8,padding:"12px",fontSize:14,fontWeight:700,cursor:"pointer",letterSpacing:.5}}>⬇️ Baixar Planilha Excel</button>
          </div>
        </div>
      </div>
    )}
    {toast&&<div className={`toast ${toast.ok?"t-ok":"t-err"}`}>{toast.msg}</div>}
    {/* Modal alterar senha pelo admin */}
    {adminSenhaModal&&<div onClick={()=>setAdminSenhaModal(null)} style={{position:"fixed",inset:0,background:"rgba(0,0,0,.85)",zIndex:3000,display:"flex",alignItems:"center",justifyContent:"center",padding:16}}>
      <div onClick={e=>e.stopPropagation()} style={{background:"var(--fx-s1,#1C1C1C)",border:"1px solid var(--fx-bd,#3A3A3A)",borderRadius:12,padding:"28px",maxWidth:400,width:"100%"}}>
        <div style={{fontFamily:"'Bebas Neue',sans-serif",fontSize:20,color:"var(--fx-tx0,#fff)",letterSpacing:1,marginBottom:4}}>🔑 Definir senha</div>
        <div style={{fontSize:13,color:MUTED,marginBottom:16}}>{adminSenhaModal.nome} · {adminSenhaModal.email}</div>
        {!adminSenhaModal.pronto?<>
          <div style={{fontSize:12,color:MUTED,marginBottom:6,textAlign:"left"}}>Senha (8 letras ou números, ou mais)</div>
          <div style={{display:"flex",gap:8,marginBottom:14}}>
            <input value={adminNovaSenha} onChange={e=>setAdminNovaSenha(e.target.value)} spellCheck={false} autoComplete="off" style={{flex:1,background:"var(--fx-bg,#111)",border:"1px solid var(--fx-bd,#3A3A3A)",borderRadius:8,color:"var(--fx-tx0,#fff)",fontSize:16,padding:"10px 11px",fontFamily:"monospace"}}/>
            <button onClick={()=>setAdminNovaSenha(gerarSenhaFox())} style={{background:"var(--fx-s2,#2E2E2E)",color:"var(--fx-tx0,#fff)",border:"none",borderRadius:8,padding:"0 12px",fontSize:13,fontWeight:700,cursor:"pointer"}}>🎲 Gerar</button>
          </div>
          <label style={{display:"flex",gap:8,alignItems:"flex-start",fontSize:13,color:"var(--fx-tx2,#ccc)",lineHeight:1.5,marginBottom:12,cursor:"pointer",textTransform:"none",letterSpacing:0,textAlign:"left",fontWeight:400}}>
            <input type="checkbox" checked={adminSenhaModal.trocar!==false} onChange={e=>setAdminSenhaModal(m=>({...m,trocar:e.target.checked}))} style={{marginTop:3}}/>
            <span><strong style={{color:"var(--fx-tx0,#fff)"}}>Pedir para a pessoa criar a própria senha no próximo acesso</strong> (recomendado). A senha acima vira provisória.</span>
          </label>
          <div style={{fontSize:12,color:MUTED,lineHeight:1.5,marginBottom:18,textAlign:"left"}}>A pessoa sai dos outros aparelhos e entra de novo com esta senha. Quem já tem senha própria e não é mexido aqui continua igual.</div>
          <div style={{display:"flex",gap:10}}>
            <button onClick={()=>setAdminSenhaModal(null)} style={{flex:1,background:"var(--fx-s2,#2E2E2E)",color:"var(--fx-tx0,#fff)",border:"none",borderRadius:8,padding:"11px",fontSize:13,fontWeight:700,cursor:"pointer"}}>Cancelar</button>
            <button onClick={doAdminAlterarSenha} style={{flex:2,background:RED,color:"#fff",border:"none",borderRadius:8,padding:"11px",fontSize:13,fontWeight:700,cursor:"pointer"}}>Salvar senha</button>
          </div>
        </>:<>
          <div style={{whiteSpace:"pre-wrap",textAlign:"left",fontSize:13,lineHeight:1.5,background:"var(--fx-okbg,#0E2A1F)",border:"1px solid #27AE60",borderRadius:10,padding:12,color:"var(--fx-tx0,#fff)",marginBottom:14}}>{adminSenhaModal.pronto}</div>
          <div style={{display:"flex",gap:10}}>
            <button onClick={async()=>{try{await navigator.clipboard.writeText(adminSenhaModal.pronto);toast_("Mensagem copiada 📋");}catch(e){toast_("Selecione o texto e copie.",false);}}} style={{flex:1,background:"var(--fx-s2,#2E2E2E)",color:"var(--fx-tx0,#fff)",border:"none",borderRadius:8,padding:"11px",fontSize:13,fontWeight:700,cursor:"pointer"}}>📋 Copiar mensagem</button>
            <button onClick={()=>setAdminSenhaModal(null)} style={{flex:1,background:RED,color:"#fff",border:"none",borderRadius:8,padding:"11px",fontSize:13,fontWeight:700,cursor:"pointer"}}>Fechar</button>
          </div>
        </>}
      </div>
    </div>}
    {/* Logs tab view */}
    {tab==="logs"&&session.role==="admin"&&<div style={{position:"fixed",inset:0,background:"rgba(0,0,0,.92)",zIndex:2500,display:"flex",flexDirection:"column",overflow:"hidden"}}>
      <div style={{background:"var(--fx-bg,#111)",borderBottom:"1px solid var(--fx-bd,#2E2E2E)",padding:"16px 24px",display:"flex",alignItems:"center",justifyContent:"space-between",flexShrink:0}}>
        <div><div style={{fontFamily:"'Bebas Neue',sans-serif",fontSize:22,letterSpacing:2,color:"var(--fx-tx0,#fff)"}}>📋 Logs · Acessos e Consultas</div>
        <div style={{fontSize:11,color:MUTED,marginTop:2}}>{logs.length} registro(s)</div></div>
        <div style={{display:"flex",gap:10}}>
          {logs.length>0&&<button onClick={async()=>{if(!window.confirm("Limpar TODOS os logs?"))return;try{const h={"apikey":SUPA_KEY,"Authorization":"Bearer "+tokenAtual(),"Content-Type":"application/json"};await fetch(SUPA_URL+"/rest/v1/logs_consulta?id=neq.00000000-0000-0000-0000-000000000000",{method:"DELETE",headers:h});setLogs([]);toast_("Logs limpos! 🗑️");}catch(e){toast_("Erro.",false);}}} style={{background:"#2A0A0A",border:"1px solid "+RED,color:RED,borderRadius:8,padding:"8px 16px",fontSize:12,fontWeight:700,cursor:"pointer"}}>🗑️ Limpar</button>}
          <button onClick={()=>setTab("dashboard")} style={{background:"var(--fx-s2,#2E2E2E)",color:"var(--fx-tx0,#fff)",border:"none",borderRadius:8,padding:"8px 18px",fontSize:13,fontWeight:700,cursor:"pointer"}}>✕ Fechar</button>
        </div>
      </div>
      <div style={{flex:1,overflowY:"auto",padding:20}}>
        {logs.length===0?<div style={{textAlign:"center",color:MUTED,padding:"40px",fontSize:14}}>Nenhum log ainda.</div>:
        <table style={{width:"100%",borderCollapse:"collapse",fontSize:13}}>
          <thead><tr style={{borderBottom:"1px solid var(--fx-bd,#2E2E2E)"}}>{["Data/Hora","Ação","Termo Buscado","Loja","IP","Dispositivo / Status"].map(h=><th key={h} style={{padding:"8px 12px",textAlign:"left",fontSize:10,fontWeight:700,color:MUTED,textTransform:"uppercase",whiteSpace:"nowrap"}}>{h}</th>)}</tr></thead>
          <tbody>{logs.map((l,i)=>{
            const isAcesso=l.email&&l.email.includes("Acesso");
            const dispositivo=l.motivo&&l.motivo.includes("Mobile")?"📱 Mobile":l.motivo&&l.motivo.includes("Desktop")?"🖥️ Desktop":"";
            const motivoSemDisp=l.motivo?l.motivo.replace(/ \| (📱 Mobile|🖥️ Desktop)/,"").trim():null;
            return(<tr key={i} style={{borderBottom:"1px solid #1A1A1A",background:isAcesso?"#0D0D1A":l.sucesso?"transparent":"#1A0000"}}>
            <td style={{padding:"10px 12px",color:"var(--fx-tx3,#888)",fontSize:11,whiteSpace:"nowrap"}}>{new Date(l.created_at).toLocaleString("pt-BR")}</td>
            <td style={{padding:"10px 12px",fontWeight:600,color:isAcesso?"#7B68EE":l.sucesso?TEXT:RED,whiteSpace:"nowrap"}}>{l.email||""}</td>
            <td style={{padding:"10px 12px",color:BLUE,fontWeight:700}}>{l.medida||<span style={{color:MUTED}}></span>}</td>
            <td style={{padding:"10px 12px",color:MUTED,fontSize:12}}>{l.loja||""}</td>
            <td style={{padding:"10px 12px",color:MUTED,fontSize:11}}>{l.ip||""}</td>
            <td style={{padding:"10px 12px",whiteSpace:"nowrap"}}>
              <span style={{marginRight:6,fontSize:12}}>{dispositivo}</span>
              {l.sucesso?<span style={{background:GREEN+"22",color:GREEN,borderRadius:4,padding:"2px 8px",fontSize:11,fontWeight:700}}>✅</span>:<span style={{background:RED22,color:RED,borderRadius:4,padding:"2px 8px",fontSize:11,fontWeight:700}}>❌ {motivoSemDisp||"Sem resultado"}</span>}
            </td>
          </tr>);})}</tbody>
        </table>}
      </div>
    </div>}
    {/* Atividade tab view */}
    {tab==="atividade"&&session.role==="admin"&&(()=>{
      const statsMap={};
      users.forEach(u=>{statsMap[u.email]={nome:u.nome||u.email,email:u.email,role:u.role,logins:0,ultimoAcesso:u.ultimoAcesso||null,negociacoes:0,liberacoes:0,tipo:"sistema"};});
      logs.filter(l=>l.sucesso).forEach(l=>{if(!statsMap[l.email]){statsMap[l.email]={nome:l.email,email:l.email,role:"publico",logins:0,ultimoAcesso:null,negociacoes:0,liberacoes:0,tipo:"publico"};}});
      quotes.filter(q=>q.vendedor).forEach(q=>{if(q.negociadorEmail&&statsMap[q.negociadorEmail])statsMap[q.negociadorEmail].negociacoes++;});
      logsUsuarios.forEach(l=>{if(statsMap[l.email]){statsMap[l.email].logins++;if(!statsMap[l.email].ultimoAcesso||new Date(l.created_at)>new Date(statsMap[l.email].ultimoAcesso))statsMap[l.email].ultimoAcesso=l.created_at;}});
      logs.filter(l=>l.sucesso).forEach(l=>{if(statsMap[l.email]&&statsMap[l.email].tipo==="publico"){statsMap[l.email].logins++;if(!statsMap[l.email].ultimoAcesso||new Date(l.created_at)>new Date(statsMap[l.email].ultimoAcesso))statsMap[l.email].ultimoAcesso=l.created_at;}});
      const statsList=Object.values(statsMap).sort((a,b)=>{const aO=a.ultimoAcesso&&(new Date()-new Date(a.ultimoAcesso))<15*60*1000;const bO=b.ultimoAcesso&&(new Date()-new Date(b.ultimoAcesso))<15*60*1000;if(aO&&!bO)return -1;if(!aO&&bO)return 1;return b.logins-a.logins;});
      const emailStats={};const lojaStats={};
      logs.filter(l=>l.sucesso).forEach(l=>{emailStats[l.email]=(emailStats[l.email]||0)+1;if(l.loja)lojaStats[l.loja]=(lojaStats[l.loja]||0)+1;});
      return(<div style={{position:"fixed",inset:0,background:"rgba(0,0,0,.92)",zIndex:2500,display:"flex",flexDirection:"column",overflow:"hidden"}}>
        <div style={{background:"var(--fx-bg,#111)",borderBottom:"1px solid var(--fx-bd,#2E2E2E)",padding:"16px 24px",display:"flex",alignItems:"center",justifyContent:"space-between",flexShrink:0}}>
          <div><div style={{fontFamily:"'Bebas Neue',sans-serif",fontSize:22,letterSpacing:2,color:"var(--fx-tx0,#fff)"}}>📊 Atividade da Plataforma</div>
          <div style={{fontSize:11,color:MUTED,marginTop:2}}>Visão geral de uso por usuário e consulta pública</div></div>
          <button onClick={()=>setTab("dashboard")} style={{background:"var(--fx-s2,#2E2E2E)",color:"var(--fx-tx0,#fff)",border:"none",borderRadius:8,padding:"8px 18px",fontSize:13,fontWeight:700,cursor:"pointer"}}>✕ Fechar</button>
        </div>
        <div style={{flex:1,overflowY:"auto",padding:20}}>
          <div style={{background:"var(--fx-s1,#1C1C1C)",border:"1px solid var(--fx-bd,#2E2E2E)",borderRadius:10,padding:16,marginBottom:20}}>
            <div style={{fontFamily:"'Bebas Neue',sans-serif",fontSize:16,letterSpacing:2,color:"var(--fx-tx0,#fff)",marginBottom:14}}>👥 ATIVIDADE POR USUÁRIO</div>
            <div style={{overflowX:"auto"}}><table style={{width:"100%",borderCollapse:"collapse",fontSize:13}}>
              <thead><tr style={{borderBottom:"1px solid var(--fx-bd,#2E2E2E)"}}>{["","Usuário","Perfil","Negociações","Logins","Último Acesso"].map(h=><th key={h} style={{padding:"8px 12px",textAlign:"left",fontSize:10,fontWeight:700,color:MUTED,textTransform:"uppercase",whiteSpace:"nowrap"}}>{h}</th>)}</tr></thead>
              <tbody>{statsList.map((u,i)=>{const ua=u.ultimoAcesso;const online=ua&&(new Date()-new Date(ua))<15*60*1000;
                return(<tr key={u.email} style={{borderBottom:"1px solid #1A1A1A",background:online?"#0D1A0D":"transparent"}}>
                  <td style={{padding:"10px 12px",textAlign:"center"}}><div style={{width:10,height:10,borderRadius:"50%",background:online?"#4CAF50":"#444",display:"inline-block",boxShadow:online?"0 0 8px #4CAF50":"none"}}/></td>
                  <td style={{padding:"10px 12px"}}><div style={{fontWeight:700,color:TEXT,fontSize:13}}>{u.nome}</div><div style={{fontSize:10,color:MUTED}}>{u.email}</div>{online&&<div style={{fontSize:10,color:"#4CAF50",fontWeight:700}}>● Online</div>}</td>
                  <td style={{padding:"10px 12px"}}><span style={{background:u.tipo==="publico"?"#1A1A2E":roleColor(u.role)+"22",color:u.tipo==="publico"?"#7B68EE":roleColor(u.role),borderRadius:4,padding:"2px 8px",fontSize:11,fontWeight:700}}>{u.tipo==="publico"?"🔗 Consulta Pública":roleName(u.role)}</span></td>
                  <td style={{padding:"10px 12px"}}><span style={{background:RED22,color:u.tipo==="publico"?MUTED:RED,borderRadius:4,padding:"2px 10px",fontWeight:700}}>{u.tipo==="publico"?"":u.negociacoes}</span></td>
                  <td style={{padding:"10px 12px"}}><span style={{background:"var(--fx-inbg,#1A1E2E)",color:BLUE,borderRadius:4,padding:"2px 10px",fontWeight:700}}>{u.logins}{u.tipo==="publico"&&<span style={{fontSize:10,color:MUTED}}> pesq.</span>}</span></td>
                  <td style={{padding:"10px 12px",color:ua?TEXT:MUTED,fontSize:12}}>{ua?new Date(ua).toLocaleString("pt-BR",{day:"2-digit",month:"2-digit",year:"numeric",hour:"2-digit",minute:"2-digit"}):"Nunca"}</td>
                </tr>);})}</tbody>
            </table></div>
          </div>
          <div style={{display:"grid",gridTemplateColumns:"1fr 1fr",gap:16,marginBottom:20}}>
            <div style={{background:"var(--fx-s1,#1C1C1C)",border:"1px solid var(--fx-bd,#2E2E2E)",borderRadius:10,padding:16}}>
              <div style={{fontFamily:"'Bebas Neue',sans-serif",fontSize:15,letterSpacing:2,color:"var(--fx-tx0,#fff)",marginBottom:12}}>📧 PESQUISAS POR E-MAIL</div>
              {Object.entries(emailStats).sort((a,b)=>b[1]-a[1]).map(([email,cnt],i)=>(<div key={email} style={{display:"flex",alignItems:"center",justifyContent:"space-between",padding:"8px 0",borderBottom:"1px solid #1A1A1A"}}>
                <span style={{fontSize:12,color:TEXT,fontWeight:600}}>#{i+1} {email}</span>
                <span style={{background:BLUE+"22",color:BLUE,borderRadius:4,padding:"2px 10px",fontSize:12,fontWeight:700}}>{cnt}x</span>
              </div>))}
            </div>
            <div style={{background:"var(--fx-s1,#1C1C1C)",border:"1px solid var(--fx-bd,#2E2E2E)",borderRadius:10,padding:16}}>
              <div style={{fontFamily:"'Bebas Neue',sans-serif",fontSize:15,letterSpacing:2,color:"var(--fx-tx0,#fff)",marginBottom:12}}>📍 PESQUISAS POR LOJA</div>
              {Object.entries(lojaStats).sort((a,b)=>b[1]-a[1]).map(([loja,cnt],i)=>(<div key={loja} style={{display:"flex",alignItems:"center",justifyContent:"space-between",padding:"8px 0",borderBottom:"1px solid #1A1A1A"}}>
                <span style={{fontSize:12,color:TEXT,fontWeight:600}}>#{i+1} {loja}</span>
                <span style={{background:AMBER+"22",color:AMBER,borderRadius:4,padding:"2px 10px",fontSize:12,fontWeight:700}}>{cnt}x</span>
              </div>))}
            </div>
          </div>
        </div>
      </div>);
    })()}
  </div></div></>);
}
