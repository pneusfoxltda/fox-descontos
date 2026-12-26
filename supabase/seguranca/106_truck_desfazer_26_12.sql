-- 106 · Carteira de Clientes 2.0 · desfaz a distribuição de 26/12/2026 (TI, 26/12/2026: o dia 26 foi marcado depois como "não conta"
-- no ✏️ Editar metas, mas o robô já tinha distribuído os clientes de manhã).
-- O que faz, só com os clientes que o ROBÔ pôs na lista de 26/12 e que ninguém mexeu depois (nenhum status, anotação, orçamento, agendamento
-- nem venda registrados no histórico depois da distribuição):
--   · saem da lista de 26/12 e voltam para a fila do mês (dist_dia e dist_tipo como estavam antes: vazio, porque a distribuição começou em 17/12
--     e quem já tinha passado em dezembro não entra de novo);
--   · o status volta ao que era antes da distribuição (o robô tinha posto Pendente de contato); agendado continua igual;
--   · histórico: "↩️ Saiu da lista de 26/12/2026…".
-- Quem já foi trabalhado hoje FICA na lista de 26/12 (o trabalho foi feito; não volta para ser distribuído de novo).
-- Os que voltaram para a fila entram nas próximas distribuições (28, 29, 30 e 31/12), primeiro na fila, como seriam hoje.
-- Também marca o dia 26 como "não conta" no calendário de 12/2026 (se ainda não estiver). Cópia de cada cliente em carteira_truck_desfeita_106.
-- Pode rodar duas vezes (na 2ª não acha mais ninguém).

create table if not exists public.carteira_truck_desfeita_106 (
  cod_cliente bigint primary key,
  dados       jsonb not null,
  guardado_em timestamptz not null default now()
);
alter table public.carteira_truck_desfeita_106 enable row level security;   -- sem regra: só a chave de serviço / SQL Editor

do $$
declare
  dia   constant date := date '2026-12-26';
  marca constant text := '%Entrou na lista de 26/12/2026%';
  n_volta int; n_fica int;
begin
  -- TI pediu o dia 26 como "não conta" (a 1ª vez o calendário não tinha salvo: o robô ainda via só 19 e 25). Marca aqui também.
  insert into public.carteira_truck_metas (mes, vendedor_cod, meta) values ('2026-12', 'feriado_26', 0)
  on conflict (mes, vendedor_cod) do nothing;

  create temp table _dist on commit drop as
  select c.cod_cliente, c.status, c.agendado_para, c.dist_dia, c.dist_tipo,
         (select max(h.em) from public.carteira_truck_hist h
           where h.cod_cliente = c.cod_cliente and h.tipo = 'distribuicao'
             and h.por is null and h.por_nome like '%Sistema (distribui%' and h.texto like marca) as dist_em
    from public.carteira_truck c
   where c.dist_dia = dia;

  -- entrou pelo robô hoje e ninguém mexeu depois
  create temp table _volta on commit drop as
  select d.*,
         (select h.status from public.carteira_truck_hist h
           where h.cod_cliente = d.cod_cliente and h.em < d.dist_em and h.status is not null
           order by h.em desc limit 1) as status_antes
    from _dist d
   where d.dist_em is not null
     and not exists (select 1 from public.carteira_truck_hist h
                      where h.cod_cliente = d.cod_cliente and h.em > d.dist_em);

  select count(*) into n_volta from _volta;
  select count(*) into n_fica from _dist where cod_cliente not in (select cod_cliente from _volta);

  insert into public.carteira_truck_desfeita_106 (cod_cliente, dados)
  select c.cod_cliente, to_jsonb(c) from public.carteira_truck c join _volta v using (cod_cliente)
  on conflict (cod_cliente) do nothing;

  update public.carteira_truck c set
    dist_dia  = null,
    dist_tipo = null,
    status    = case
                  when v.status = 'agendou' then c.status                       -- agendado: o robô não tinha mudado
                  when v.status_antes is null or v.status_antes = 'agendou' then 'pendente'
                  else v.status_antes
                end,
    atualizado_em = now()
  from _volta v
  where c.cod_cliente = v.cod_cliente;

  insert into public.carteira_truck_hist (cod_cliente, por_nome, tipo, status, texto)
  select v.cod_cliente, '🤖 Sistema (distribuição)', 'distribuicao', c.status,
         '↩️ Saiu da lista de 26/12/2026: o dia foi marcado como "não conta". Volta para a fila dos próximos dias úteis'
    from _volta v join public.carteira_truck c using (cod_cliente);

  raise notice 'Voltaram para a fila: % · ficaram na lista de 26/12 (já trabalhados hoje): %', n_volta, n_fica;
end $$;

select (select count(*) from public.carteira_truck_metas where mes = '2026-12' and vendedor_cod = 'feriado_26') as dia_26_marcado,
       (select count(*) from public.carteira_truck where dist_dia = date '2026-12-26') as ficaram_em_26_12,
       (select count(*) from public.carteira_truck_desfeita_106)                      as voltaram_para_a_fila;
