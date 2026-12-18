-- 73 · Carteira Ativa Truck: cotação avulsa (TI, 18/12/2026).
-- Orçamento aberto por um vendedor do Truck SEM o cadastro da empresa (sem código de cliente, código 0/1 ou "consumidor final").
-- Não vai para a carteira de ninguém: vira só uma contagem. O vendedor vê as dele (a linha embaixo dos Orçamentos 3 dias, só de hoje);
-- a Bel e o admin veem de todos no 📊 Dashboard (hoje, 3 dias, 30 dias). Nada de cliente é guardado. Grava só o robô.
-- Rodar depois do 69. Pode rodar duas vezes.
create table if not exists public.carteira_truck_avulsas (
  numero        text primary key,
  vendedor_cod  text not null,
  loja          text,
  loja_nome     text,
  dia           date not null,
  criado_em     timestamptz,
  valor         numeric,
  atualizado_em timestamptz not null default now()
);
create index if not exists carteira_truck_avulsas_dia_idx on public.carteira_truck_avulsas (dia, vendedor_cod);
alter table public.carteira_truck_avulsas enable row level security;
drop policy if exists "carteira_truck_avulsas: le" on public.carteira_truck_avulsas;
create policy "carteira_truck_avulsas: le" on public.carteira_truck_avulsas for select to authenticated
  using ((select public.ve_carteira_truck_tudo()) or vendedor_cod = (select public.meu_cod_truck()));

notify pgrst, 'reload schema';
select 'ok' as carteira_truck_avulsas, (select count(*) from public.carteira_truck_avulsas) as avulsas;
