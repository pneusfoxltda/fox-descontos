-- 82 · 🌐 Resultado Geral Rede Fox Pneus (TI, 21/12/2026). Pode rodar mais de uma vez.
-- rede_resultado: o robô grava, por mês e estabelecimento, o "Faturamento LOJAS" (loja_valor) e a soma das regiões de Guajará-Mirim
--   (gm_valor) do BI do Kleber, até ontem (ate). Só números, nada de cliente.
-- rede_metas: o objetivo de faturamento de cada estabelecimento (loja = nome) e os dias que NÃO contam (loja = 'feriado_DD').
-- Quem vê: admin e supervisores (Ligações/Varejo, Atacado, Truck). Quem muda o objetivo: só o admin.
create table if not exists public.rede_resultado (
  mes          date        not null,
  loja         text        not null,
  loja_valor   numeric(14,2) not null default 0,
  gm_valor     numeric(14,2) not null default 0,
  ate          date,
  atualizado_em timestamptz not null default now(),
  primary key (mes, loja)
);
create table if not exists public.rede_metas (
  mes          date        not null,
  loja         text        not null,
  objetivo     numeric(14,2) not null default 0,
  alterado_por text,
  alterado_em  timestamptz not null default now(),
  primary key (mes, loja)
);
create or replace function public.ve_rede()
returns boolean language sql stable security definer set search_path = public as $$
  select public.eh_admin() or public.ve_todas_ligacoes() or public.tem_funcao('gerente_atacado') or public.tem_funcao('gerente_truck');
$$;
revoke execute on function public.ve_rede() from public, anon;
grant  execute on function public.ve_rede() to authenticated;

alter table public.rede_resultado enable row level security;
alter table public.rede_metas enable row level security;
drop policy if exists "rede_resultado: quem ve" on public.rede_resultado;
create policy "rede_resultado: quem ve" on public.rede_resultado for select to authenticated using ((select public.ve_rede()));
drop policy if exists "rede_metas: quem ve" on public.rede_metas;
create policy "rede_metas: quem ve" on public.rede_metas for select to authenticated using ((select public.ve_rede()));
drop policy if exists "rede_metas: admin muda" on public.rede_metas;
create policy "rede_metas: admin muda" on public.rede_metas for all to authenticated
  using ((select public.eh_admin())) with check ((select public.eh_admin()));
grant select on public.rede_resultado to authenticated;
grant select, insert, update, delete on public.rede_metas to authenticated;

-- Objetivos de dezembro/2026 (planilha do TI); só entram se o mês ainda não tem objetivo
insert into public.rede_metas (mes, loja, objetivo, alterado_por)
select '2026-12-01'::date, v.loja, v.obj, 'SQL 82' from (values
  ('JI-PARANA', 1670000), ('XAPURI', 1270000), ('CACOAL', 1530000), ('MATRIZ', 950000), ('PARINTINS', 570000),
  ('ARIQUEMES', 1050000), ('C.AUTO PVH', 820000), ('ATACADO', 470000), ('C.AUTO VLH', 840000), ('RECAP-PVH', 1350000),
  ('MANAUS', 3330000), ('RECAP-VLH', 1350000)) v(loja, obj)
where not exists (select 1 from public.rede_metas m where m.mes = '2026-12-01' and m.loja not like 'feriado_%')
on conflict do nothing;

-- Dias que não contam em dezembro/2026 (a planilha do TI: 25 dias úteis, 16 trabalhados até 20/12): sábado 19/12 e o Natal
insert into public.rede_metas (mes, loja, objetivo, alterado_por)
select '2026-12-01'::date, f, 0, 'SQL 82' from unnest(array['feriado_19', 'feriado_25']) f
where not exists (select 1 from public.rede_metas m where m.mes = '2026-12-01' and m.loja like 'feriado_%')
on conflict do nothing;

select 'ok: Resultado Geral Rede Fox Pneus' as resultado;
