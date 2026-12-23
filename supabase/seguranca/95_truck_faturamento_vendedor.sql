-- 95 · Carteira de Clientes 2.0 · "💰 Faturamento no mês" pelo VENDEDOR DA NOTA (TI, 23/12/2026)
-- Pode rodar duas vezes (idempotente). Rodar ANTES de publicar a página nova.
--
-- Regra do TI: o faturamento do vendedor = todas as notas fiscais de VENDA que ELE emitiu (API do Movere), em qualquer loja e para
-- qualquer cliente, MENOS as devoluções dele. Nota cancelada depois não conta (o robô tira na rodada seguinte). Se outro vendedor vendeu
-- para um cliente da carteira, conta para quem vendeu. Só número da nota, loja, vendedor, dia e valor (nada de cliente).

create table if not exists public.carteira_truck_vendas (
  loja          text not null,
  nota          text not null,
  loja_nome     text,
  vendedor_cod  text not null,
  dia           date not null,
  tipo          text not null default 'venda',   -- venda | devolucao (valor negativo)
  valor         numeric not null default 0,
  atualizado_em timestamptz not null default now(),
  primary key (loja, nota)
);
create index if not exists carteira_truck_vendas_dia_idx on public.carteira_truck_vendas (dia, vendedor_cod);

alter table public.carteira_truck_vendas enable row level security;
drop policy if exists "carteira_truck_vendas: le" on public.carteira_truck_vendas;
create policy "carteira_truck_vendas: le" on public.carteira_truck_vendas for select to authenticated
  using ((select public.ve_carteira_truck_tudo()) or vendedor_cod = (select public.meu_cod_truck()));
-- grava só o robô (chave de serviço): sem regra de insert/update/delete para os logins

-- Conferir: deve aparecer 0 linhas agora; depois da 1ª rodada do robô, as notas do mês
select count(*) as notas_do_mes from public.carteira_truck_vendas where dia >= date_trunc('month', now() at time zone 'America/Porto_Velho');
