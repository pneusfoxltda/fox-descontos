// ligacoes-voip · Edge Function do Supabase (roda em São Paulo) · TI Fox Pneus, 02/12/2026
// O painel de telefonia da Brasil Digital (brasildigital.newave.cloud) não responde fora do Brasil, então o robô do
// GitHub (EUA) não alcança. Esta função roda no Supabase em São Paulo: entra no painel com o usuário e a senha
// (segredos NEWAVE_USUARIO e NEWAVE_SENHA, cadastrados no Supabase), pega as ligações RECEBIDAS de um dia e devolve.
// Só responde ao robô (chave de serviço do Supabase). Nunca grava nada.
//   GET /functions/v1/ligacoes-voip?dia=2026-12-01        (cabeçalho x-region: sa-east-1)

const BASE = "https://brasildigital.newave.cloud/api/v1";
const EMPRESA = Deno.env.get("NEWAVE_EMPRESA") ?? "3";
const DIAS = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"];
const MESES = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];

function papel(req: Request): string | null {
  const a = (req.headers.get("authorization") ?? "").replace(/^Bearer\s+/i, "");
  try {
    const p = JSON.parse(atob(a.split(".")[1].replace(/-/g, "+").replace(/_/g, "/")));
    return p.role ?? null;
  } catch {
    return null;
  }
}

// O painel manda a data como o navegador escreve: "Wed Dec 02 2026 00:00:00 GMT-0300 (Horário Padrão de Brasília)"
function dataPainel(dia: string, hora: string): string {
  const [a, m, d] = dia.split("-").map(Number);
  const dt = new Date(Date.UTC(a, m - 1, d));
  return `${DIAS[dt.getUTCDay()]} ${MESES[m - 1]} ${String(d).padStart(2, "0")} ${a} ${hora} GMT-0300 (Horário Padrão de Brasília)`;
}

function acharToken(j: unknown): string | null {
  if (!j || typeof j !== "object") return null;
  const o = j as Record<string, unknown>;
  for (const k of ["token", "accessToken", "access_token", "jwt", "authToken"]) {
    if (typeof o[k] === "string" && (o[k] as string).length > 20) return o[k] as string;
  }
  for (const v of Object.values(o)) {
    const t = acharToken(v);
    if (t) return t;
  }
  return null;
}

async function entrar(): Promise<{ token: string; rota: string }> {
  const u = (Deno.env.get("NEWAVE_USUARIO") ?? "").trim();
  const s = (Deno.env.get("NEWAVE_SENHA") ?? "").trim();
  if (!u || !s) throw new Error("faltam os segredos NEWAVE_USUARIO e NEWAVE_SENHA no Supabase");
  const fixa = Deno.env.get("NEWAVE_ROTA_LOGIN");
  const rotas = fixa ? [fixa] : ["/auth/login", "/login", "/auth/signin", "/auth", "/session", "/sessions", "/users/login", "/user/login", "/authenticate"];
  const corpos = [{ username: u, password: s }, { email: u, password: s }, { login: u, password: s }, { user: u, password: s }];
  const tentou: string[] = [];
  for (const rota of rotas) {
    for (const corpo of corpos) {
      const r = await fetch(BASE + rota, {
        method: "POST",
        headers: { "content-type": "application/json", accept: "application/json, text/plain, */*" },
        body: JSON.stringify(corpo),
      });
      tentou.push(`${rota} ${Object.keys(corpo)[0]}: ${r.status}`);
      if (r.status === 404) break;                       // rota não existe: tenta a próxima
      if (!r.ok) continue;
      const t = acharToken(await r.json().catch(() => null));
      if (t) return { token: t, rota: `${rota} (${Object.keys(corpo)[0]})` };
    }
  }
  throw new Error("não consegui entrar no painel: " + tentou.join(" · "));
}

Deno.serve(async (req) => {
  const json = (o: unknown, status = 200) =>
    new Response(JSON.stringify(o), { status, headers: { "content-type": "application/json" } });
  const enviada = (req.headers.get("authorization") ?? "").replace(/^Bearer\s+/i, "");
  const servico = Deno.env.get("SUPABASE_SERVICE_ROLE_KEY") ?? "";
  if (!(papel(req) === "service_role" || (servico && enviada === servico))) return json({ erro: "só o robô pode chamar" }, 403);
  const dia = new URL(req.url).searchParams.get("dia") ?? "";
  if (!/^\d{4}-\d{2}-\d{2}$/.test(dia)) return json({ erro: "dia=AAAA-MM-DD" }, 400);
  try {
    const { token, rota } = await entrar();
    // Igual ao navegador: espaços como %20 (não "+"); se não der, tenta com "+"
    const ini = dataPainel(dia, "00:00:00"), fim = dataPainel(dia, "23:59:59");
    const enderecos = [
      `${BASE}/cdrs/${EMPRESA}/incoming?startsin=${encodeURIComponent(ini)}&endsin=${encodeURIComponent(fim)}`,
      `${BASE}/cdrs/${EMPRESA}/incoming?${new URLSearchParams({ startsin: ini, endsin: fim })}`,
    ];
    let r: Response | null = null;
    const tentativas: string[] = [];
    for (const e of enderecos) {
      r = await fetch(e, { headers: { authorization: `Bearer ${token}`, accept: "application/json, text/plain, */*" } });
      if (r.ok) break;
      tentativas.push(`${r.status}: ${(await r.text()).slice(0, 160)}`);
    }
    if (!r || !r.ok) return json({ erro: `relatório não veio (${tentativas.join(" | ")})`, rota_login: rota }, 502);
    const j = await r.json();
    const lista = Array.isArray(j) ? j : (j.data ?? j.rows ?? j.items ?? j.cdrs ?? j.records ?? []);
    return json({ dia, rota_login: rota, total: lista.length, ligacoes: lista });
  } catch (e) {
    return json({ erro: String((e as Error).message ?? e).slice(0, 600) }, 502);
  }
});
