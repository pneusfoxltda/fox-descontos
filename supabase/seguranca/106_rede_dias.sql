-- 106 · 🌐 Resultado Geral Rede Fox Pneus · venda do dia (TI, 29/12/2026). Rodar ANTES de publicar. Pode rodar duas vezes.
-- rede_dias: o robô rede_fox.py grava, por dia e estabelecimento, a venda da Loja (loja_valor) e a do Guajará-Mirim pelas regiões
--   (gm_valor), com as mesmas regras do mês (vendas − devoluções; canceladas, remessas, transferências e INTERNO fora). Só números.
-- A página mostra nas colunas "Loja Hoje" e "GM Hoje" (botão + ao lado do título) e no filtro de data.
-- Quem vê: os mesmos do Resultado Geral (admin e supervisores, ve_rede do SQL 82). Só o robô (chave de serviço) grava.
create table if not exists public.rede_dias (
  dia           date          not null,
  loja          text          not null,
  loja_valor    numeric(14,2) not null default 0,
  gm_valor      numeric(14,2) not null default 0,
  atualizado_em timestamptz   not null default now(),
  primary key (dia, loja)
);
alter table public.rede_dias enable row level security;
drop policy if exists "rede_dias: quem ve" on public.rede_dias;
create policy "rede_dias: quem ve" on public.rede_dias for select to authenticated using ((select public.ve_rede()));
revoke all on public.rede_dias from anon;
grant select on public.rede_dias to authenticated;
notify pgrst, 'reload schema';

select 'ok' as sql_106, (select count(*) from public.rede_dias) as dias_gravados;
