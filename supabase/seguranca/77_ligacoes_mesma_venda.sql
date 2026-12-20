-- ═════════════════════════════════════════════════════════════════════════
-- 77) Ligações: "Mesma venda da cotação N" (TI, 20/12/2026) · pode rodar duas vezes
--     O cliente fez 2 ou 3 cotações e comprou com UMA delas. As outras do mesmo telefone,
--     feitas até o dia da venda, saem da pendência com o status 'mesma_venda' e guardam
--     o nº da cotação que virou a venda (mesma_venda_de). Conta como 1 venda só:
--     o Dashboard não conta essas linhas. Só o robô marca.
-- ═════════════════════════════════════════════════════════════════════════

alter table public.ligacoes add column if not exists mesma_venda_de text;

alter table public.ligacoes drop constraint if exists ligacoes_status_valido;
alter table public.ligacoes add constraint ligacoes_status_valido check (status in
  ('pendente', 'nao_atende', 'retornar', 'aguardando_wa', 'sem_interesse', 'agendou',
   'venda_ganha', 'venda_perdida', 'venda_televendas', 'comprou', 'mesma_venda'));

select 'ok: status "Mesma venda" aceito nas Ligações' as resultado;
