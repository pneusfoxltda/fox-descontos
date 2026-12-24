-- 103 · Carteira de Clientes 2.0 · orçamento do vendedor tira o cliente das tarefas futuras do mês (TI, 24/12/2026). Rodar ANTES de publicar.
-- Cliente que ainda não entrou na lista do mês (estava planejado para um dia futuro) e recebe um orçamento feito pelo VENDEDOR DA CARTEIRA:
-- o robô põe o status "Orçamento enviado" (se estava Pendente de contato) e marca fora_mes = 1º dia do mês; a distribuição não o põe mais nas
-- tarefas deste mês. Na virada do mês ele volta para a fila (fora_mes de outro mês não conta). Só o robô grava esta coluna.
-- Pode rodar duas vezes.

alter table public.carteira_truck add column if not exists fora_mes date;

select 'ok' as sql_103;
