-- 100 · Carteira de Clientes 2.0 · aviso "API × rotina 718" com os 2 casos (TI, 24/12/2026). Rodar depois do 99.
-- No fim de cada volta do cadastro a API do Movere (Vendedor 1) e a rotina 718 de cada vendedor do Truck precisam concordar:
--   · sumiu da API e também não está na 718 → o robô tira da carteira sozinho (o histórico fica)
--   · 'sem_api' → a API não mostra mais o cliente com o vendedor, mas ele ainda está na 718 do vendedor → só avisa
--   · 'sem_718' → a API mostra o cliente com o vendedor, mas ele não está na 718 desse vendedor → só avisa
-- O aviso aparece só para os supervisores do Truck e o admin (regra do SQL 99). Pode rodar duas vezes.

alter table public.carteira_truck_alerta_718 add column if not exists tipo text not null default 'sem_api';

alter table public.carteira_truck_alerta_718 drop constraint if exists carteira_truck_alerta_718_tipo_ck;
alter table public.carteira_truck_alerta_718 add constraint carteira_truck_alerta_718_tipo_ck check (tipo in ('sem_api', 'sem_718'));

select 'ok' as sql_100, (select count(*) from public.carteira_truck_alerta_718) as avisos;
