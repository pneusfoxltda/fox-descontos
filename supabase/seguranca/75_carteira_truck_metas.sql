-- 75 · Carteira Ativa Truck: metas de faturamento por vendedor + quem fez o orçamento + cotação avulsa aberta (TI, 18/12/2026).
-- 1) carteira_truck_metas: meta de cada vendedor por mês ('2026-12'). Sem meta cadastrada a página usa a do mês anterior
--    ou R$ 250.000. Lê: o próprio vendedor (a dele), a Bel e o admin (todas). Muda: só a Bel (gerente do Truck) e o admin.
-- 2) carteira_truck_orcamentos.vendedor_cod: código do vendedor que fez o orçamento (o quadro "Orçamentos" mostra só os que o
--    dono da carteira fez). O robô preenche nas próximas rodadas.
-- 3) carteira_truck_avulsas.aberta: a cotação avulsa ainda está aberta (não virou O.S.). O quadro "⚠️ Orç. sem cadastro 30D" conta só as abertas.
-- Rodar depois do 69, 70 e 73. Pode rodar duas vezes.
create table if not exists public.carteira_truck_metas (
  mes           text not null check (mes ~ '^\d{4}-\d{2}$'),
  vendedor_cod  text not null,
  meta          numeric not null check (meta >= 0),
  atualizado_em timestamptz not null default now(),
  atualizado_por uuid default auth.uid(),
  primary key (mes, vendedor_cod)
);
alter table public.carteira_truck_metas enable row level security;
drop policy if exists "carteira_truck_metas: le" on public.carteira_truck_metas;
create policy "carteira_truck_metas: le" on public.carteira_truck_metas for select to authenticated
  using ((select public.ve_carteira_truck_tudo()) or vendedor_cod = (select public.meu_cod_truck()));
drop policy if exists "carteira_truck_metas: gerente muda" on public.carteira_truck_metas;
create policy "carteira_truck_metas: gerente muda" on public.carteira_truck_metas for all to authenticated
  using ((select public.ve_carteira_truck_tudo())) with check ((select public.ve_carteira_truck_tudo()));
grant select, insert, update, delete on public.carteira_truck_metas to authenticated;

alter table public.carteira_truck_orcamentos add column if not exists vendedor_cod text;
alter table public.carteira_truck_avulsas add column if not exists aberta boolean not null default true;

notify pgrst, 'reload schema';
select 'ok' as carteira_truck_metas,
       (select count(*) from public.carteira_truck_metas) as metas,
       (select count(*) from public.carteira_truck_orcamentos where vendedor_cod is not null) as orcamentos_com_vendedor,
       (select count(*) from public.carteira_truck_avulsas where aberta) as avulsas_abertas;
