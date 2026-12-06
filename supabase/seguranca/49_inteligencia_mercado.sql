-- 49 · Inteligência de mercado (Estatísticas do televendas, seção 12) · TI Fox Pneus, 06/12/2026
-- O texto das conversas do Kommo chega pela função kommo-mensagens (webhook do Kommo + carga única pelo Chrome).
-- Aqui fica SÓ o que a seção 12 precisa, um registro por cartão (lead) do Kommo:
--   medidas pedidas pelo cliente, medidas orçadas pela IA com o segmento, se recebeu preço e quando, quando o cliente falou
--   pela última vez, se a IA disse que não tem o pneu, o tipo de frase do cliente (preço, comprou em outro lugar, sem interesse)
--   e as 3 últimas frases curtas do cliente (números grandes viram ••••).
-- Nada de nome nem telefone. Só o admin lê as conversas; o resumo pronto lê quem vê o Funil (ve_funil, SQL 33).
-- Só a chave de serviço (a função e o robô) grava. Pode rodar mais de uma vez.

create table if not exists public.mercado_conversas (
  lead_id        bigint primary key,
  medidas        text[]      not null default '{}',   -- pedidas pelo cliente (175/70R14)
  medidas_ia     text[]      not null default '{}',   -- orçadas pela IA: "185/65R15|Liso"
  segmentos      text[]      not null default '{}',   -- o cliente falou: Liso / Misto / Lameiro
  preco_primeiro timestamptz,                         -- 1ª mensagem com preço (⦿ … por *R$)
  preco_em       timestamptz,                         -- última mensagem com preço
  cliente_prim   timestamptz,                         -- 1ª mensagem do cliente
  cliente_ult    timestamptz,                         -- última mensagem do cliente
  sem_estoque    boolean     not null default false,  -- a IA respondeu "No momento não temos" / "Infelizmente"
  categorias     text[]      not null default '{}',   -- preco · comprou_outro · sem_interesse
  frases         text[]      not null default '{}',   -- 3 últimas frases curtas do cliente (mascaradas)
  fonte          text,                                -- webhook · carga
  atualizado_em  timestamptz not null default now()
);

create table if not exists public.mercado_resumo (
  periodo       text primary key,                      -- 90d · desde_0109
  dados         jsonb       not null,
  atualizado_em timestamptz not null default now()
);

alter table public.mercado_conversas enable row level security;
alter table public.mercado_resumo    enable row level security;

drop policy if exists "mercado_conversas: admin lê" on public.mercado_conversas;
create policy "mercado_conversas: admin lê" on public.mercado_conversas for select to authenticated using (public.eh_admin());
drop policy if exists "mercado_resumo: quem vê o funil lê" on public.mercado_resumo;
create policy "mercado_resumo: quem vê o funil lê" on public.mercado_resumo for select to authenticated using (public.ve_funil());

-- Junta um lote de cartões (cada um já resumido pela função kommo-mensagens) sem repetir nada.
-- p_lote = [{lead, medidas[], medidas_ia[], segmentos[], categorias[], frases[], sem_estoque, preco_prim, preco_ult, cli_prim, cli_ult}]
create or replace function public.mercado_juntar_lote(p_lote jsonb, p_fonte text default 'webhook')
returns integer
language plpgsql security definer
set search_path = public
as $$
declare
  e jsonb; n int := 0;
  arr text[];
begin
  for e in select * from jsonb_array_elements(coalesce(p_lote, '[]'::jsonb)) loop
    insert into public.mercado_conversas (lead_id, fonte) values ((e->>'lead')::bigint, p_fonte) on conflict (lead_id) do nothing;
    select coalesce(array_agg(x), '{}') into arr from jsonb_array_elements_text(coalesce(e->'frases', '[]')) x;
    update public.mercado_conversas m set
      medidas        = (select coalesce(array_agg(distinct x order by x), '{}') from (select unnest(m.medidas) x union select jsonb_array_elements_text(coalesce(e->'medidas', '[]'))) u),
      medidas_ia     = (select coalesce(array_agg(distinct x order by x), '{}') from (select unnest(m.medidas_ia) x union select jsonb_array_elements_text(coalesce(e->'medidas_ia', '[]'))) u),
      segmentos      = (select coalesce(array_agg(distinct x order by x), '{}') from (select unnest(m.segmentos) x union select jsonb_array_elements_text(coalesce(e->'segmentos', '[]'))) u),
      categorias     = (select coalesce(array_agg(distinct x order by x), '{}') from (select unnest(m.categorias) x union select jsonb_array_elements_text(coalesce(e->'categorias', '[]'))) u),
      preco_primeiro = least(m.preco_primeiro, (e->>'preco_prim')::timestamptz),
      preco_em       = greatest(m.preco_em, (e->>'preco_ult')::timestamptz),
      cliente_prim   = least(m.cliente_prim, (e->>'cli_prim')::timestamptz),
      cliente_ult    = greatest(m.cliente_ult, (e->>'cli_ult')::timestamptz),
      sem_estoque    = m.sem_estoque or coalesce((e->>'sem_estoque')::boolean, false),
      frases         = (select coalesce(array_agg(f order by o), '{}') from (
                          select f, o from (select f, max(o) o from (select f, o from unnest(m.frases) with ordinality t(f, o)
                                                                 union all select f, 100 + o from unnest(arr) with ordinality t(f, o)) a group by f) b
                          order by o desc limit 3) c),
      fonte          = case when m.fonte is not null and m.fonte <> p_fonte and m.fonte <> 'webhook+carga' then 'webhook+carga' else coalesce(m.fonte, p_fonte) end,
      atualizado_em  = now()
    where m.lead_id = (e->>'lead')::bigint;
    n := n + 1;
  end loop;
  return n;
end;
$$;
revoke execute on function public.mercado_juntar_lote(jsonb, text) from public, anon, authenticated;
drop function if exists public.mercado_juntar(bigint, boolean, timestamptz, text[], text[], text[], boolean, boolean, text[], text, text);

-- Apaga o que tiver mais de 400 dias (o robô chama no sábado)
create or replace function public.mercado_limpar() returns integer
language sql security definer set search_path = public as $$
  with d as (delete from public.mercado_conversas where atualizado_em < now() - interval '400 days' returning 1) select count(*)::int from d;
$$;
revoke execute on function public.mercado_limpar() from public, anon, authenticated;

notify pgrst, 'reload schema';
