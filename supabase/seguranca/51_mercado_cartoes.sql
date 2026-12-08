-- 51 · Inteligência de mercado: lista dos cartões do Kommo por medida (Estatísticas do televendas, seção 12) · TI Fox Pneus, 08/12/2026
-- Clicar numa medida (ex.: 185/65R15) mostra cada cliente do Kommo que pediu aquela medida: quando entrou, a loja, se recebeu o preço,
-- se fechou (dia e valor da 1ª compra) e, quem não fechou, o motivo da perda e a última frase do cliente (números trocados por ••••).
-- Nada de nome nem telefone. Só o admin lê. Só o robô (chave de serviço) grava: a cada rodada troca a lista inteira (em partes).
-- Pode rodar mais de uma vez.

create table if not exists public.mercado_cartoes (
  lead_id        bigint      primary key,            -- cartão do Kommo
  entrou         date        not null,               -- dia em que o cartão entrou no Kommo
  loja           text,                               -- loja do cartão (campo Lojas do Kommo)
  medidas        text[]      not null default '{}',  -- medidas que o CLIENTE pediu
  segmentos      jsonb,                              -- {medida: [Liso|Misto|Lameiro|Não identificado]}
  recebeu_preco  boolean     not null default false,
  preco_em       timestamptz,                        -- quando recebeu o preço (conversa ou marcação do Kommo)
  cotacoes       text[]      not null default '{}',  -- nº das cotações do televendas
  fechou         boolean     not null default false,
  comprou_em     date,                               -- 1ª compra que conta
  valor          numeric(14,2) not null default 0,   -- soma das compras que contam
  vendas         integer     not null default 0,
  perda          text,                               -- comprou_outro · preco · sem_estoque · sem_interesse · sumiu · outros
  motivo_kommo   text,                               -- motivo de perda marcado no Kommo
  conversa       boolean     not null default false, -- a conversa foi lida
  cliente_ult    timestamptz,                        -- última mensagem do cliente
  frase          text,                               -- última frase curta do cliente (números → ••••)
  atualizado_em  timestamptz not null default now()
);
create index if not exists mercado_cartoes_entrou on public.mercado_cartoes (entrou);
create index if not exists mercado_cartoes_medidas on public.mercado_cartoes using gin (medidas);

alter table public.mercado_cartoes enable row level security;
drop policy if exists "mercado_cartoes: admin lê" on public.mercado_cartoes;
create policy "mercado_cartoes: admin lê" on public.mercado_cartoes for select to authenticated using (public.eh_admin());

-- Grava em partes: a 1ª parte com p_limpar = true apaga a lista antiga
create or replace function public.mercado_cartoes_trocar(p_linhas jsonb, p_limpar boolean default false)
returns integer
language plpgsql security definer
set search_path = public
as $$
declare n integer;
begin
  if p_limpar then
    delete from public.mercado_cartoes where true;
  end if;
  insert into public.mercado_cartoes (lead_id, entrou, loja, medidas, segmentos, recebeu_preco, preco_em, cotacoes, fechou, comprou_em,
                                      valor, vendas, perda, motivo_kommo, conversa, cliente_ult, frase)
  select x.lead_id, x.entrou, x.loja, coalesce(x.medidas, '{}'), x.segmentos, coalesce(x.recebeu_preco, false), x.preco_em,
         coalesce(x.cotacoes, '{}'), coalesce(x.fechou, false), x.comprou_em, coalesce(x.valor, 0), coalesce(x.vendas, 0),
         x.perda, x.motivo_kommo, coalesce(x.conversa, false), x.cliente_ult, x.frase
  from jsonb_to_recordset(coalesce(p_linhas, '[]'::jsonb)) as x(
    lead_id bigint, entrou date, loja text, medidas text[], segmentos jsonb, recebeu_preco boolean, preco_em timestamptz,
    cotacoes text[], fechou boolean, comprou_em date, valor numeric, vendas integer, perda text, motivo_kommo text,
    conversa boolean, cliente_ult timestamptz, frase text)
  where x.lead_id is not null and x.entrou is not null
  on conflict (lead_id) do update set
    entrou = excluded.entrou, loja = excluded.loja, medidas = excluded.medidas, segmentos = excluded.segmentos,
    recebeu_preco = excluded.recebeu_preco, preco_em = excluded.preco_em, cotacoes = excluded.cotacoes, fechou = excluded.fechou,
    comprou_em = excluded.comprou_em, valor = excluded.valor, vendas = excluded.vendas, perda = excluded.perda,
    motivo_kommo = excluded.motivo_kommo, conversa = excluded.conversa, cliente_ult = excluded.cliente_ult, frase = excluded.frase,
    atualizado_em = now();
  get diagnostics n = row_count;
  return n;
end $$;
revoke execute on function public.mercado_cartoes_trocar(jsonb, boolean) from public, anon, authenticated;

notify pgrst, 'reload schema';

-- Conferência (depois da próxima rodada do robô aparecem as linhas)
select count(*) as cartoes_na_lista from public.mercado_cartoes;
