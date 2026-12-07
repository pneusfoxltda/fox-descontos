-- 50 · Inteligência de mercado: lista venda por venda (Estatísticas do televendas, seção 12) · TI Fox Pneus, 07/12/2026
-- Cada venda de cliente que passou pelo Kommo numa linha, para o admin conferir sem depender de ninguém:
--   nº do cartão do Kommo, dia em que entrou, loja do cartão, dia e valor da venda, nº da cotação, nº da O.S., nº da nota,
--   loja que vendeu, como a venda foi achada (telefone · cotação virou O.S. · código do cliente), se a O.S. ainda está aberta,
--   regra (até 60 dias ou operador do televendas na O.S.) e se o cliente recebeu o preço.
-- Nada de nome nem telefone. Só o admin lê. Só o robô (chave de serviço) grava: a cada rodada troca a lista inteira.
-- Pode rodar mais de uma vez.

create table if not exists public.mercado_vendas (
  id             bigserial   primary key,
  lead_id        bigint      not null,                 -- cartão do Kommo
  entrou         date,                                 -- dia em que o cartão entrou no Kommo
  loja_kommo     text,                                 -- loja do cartão (campo Loja do Kommo)
  dia            date        not null,                 -- dia da venda (nota) ou da O.S. aberta
  valor          numeric(14,2) not null default 0,
  caminhos       text[]      not null default '{}',    -- telefone · cotacao · codigo
  cotacoes       text[]      not null default '{}',    -- nº da cotação do televendas
  os             text[]      not null default '{}',    -- nº da O.S.
  notas          text[]      not null default '{}',    -- nº da nota
  lojas          text[]      not null default '{}',    -- loja que vendeu
  situacao       text,                                 -- nota · os_aberta
  regra          text,                                 -- 60d · operador
  operador       boolean     not null default false,   -- operador do televendas na O.S.
  recebeu_preco  boolean     not null default false,
  atualizado_em  timestamptz not null default now()
);
create index if not exists mercado_vendas_dia on public.mercado_vendas (dia);

alter table public.mercado_vendas enable row level security;
drop policy if exists "mercado_vendas: admin lê" on public.mercado_vendas;
create policy "mercado_vendas: admin lê" on public.mercado_vendas for select to authenticated using (public.eh_admin());

-- Troca a lista inteira de uma vez (o robô manda todas as vendas desde 01/09/2026)
create or replace function public.mercado_vendas_trocar(p_linhas jsonb)
returns integer
language plpgsql security definer
set search_path = public
as $$
declare n integer;
begin
  delete from public.mercado_vendas where true;
  insert into public.mercado_vendas (lead_id, entrou, loja_kommo, dia, valor, caminhos, cotacoes, os, notas, lojas,
                                     situacao, regra, operador, recebeu_preco)
  select x.lead_id, x.entrou, x.loja_kommo, x.dia, coalesce(x.valor, 0),
         coalesce(x.caminhos, '{}'), coalesce(x.cotacoes, '{}'), coalesce(x.os, '{}'), coalesce(x.notas, '{}'),
         coalesce(x.lojas, '{}'), x.situacao, x.regra, coalesce(x.operador, false), coalesce(x.recebeu_preco, false)
  from jsonb_to_recordset(coalesce(p_linhas, '[]'::jsonb)) as x(
    lead_id bigint, entrou date, loja_kommo text, dia date, valor numeric, caminhos text[], cotacoes text[], os text[],
    notas text[], lojas text[], situacao text, regra text, operador boolean, recebeu_preco boolean)
  where x.lead_id is not null and x.dia is not null;
  get diagnostics n = row_count;
  return n;
end $$;
revoke execute on function public.mercado_vendas_trocar(jsonb) from public, anon, authenticated;

notify pgrst, 'reload schema';

-- Conferência (depois da próxima rodada do robô aparecem as linhas)
select count(*) as vendas_na_lista from public.mercado_vendas;
