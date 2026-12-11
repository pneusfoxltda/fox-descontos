-- 62 · Validação → Kommo como VENDA GANHA (TI Fox Pneus, 11/12/2026)
-- Cada venda da Validação que recebeu a operadora vai UMA vez para o Kommo (VENDA GANHA, data na 1ª … 6ª Venda, valor no campo Venda).
--   kommo_em   = quando foi para o Kommo (vazio = ainda não foi)
--   kommo_lead = nº do cartão do Kommo que recebeu a venda
--   kommo_erro = aviso quando não deu (cliente não encontrado, 6 vendas cheias, cartão em outro funil)
-- Só o robô grava (chave de serviço); quem lê é o admin (regra do passo 52). Precisa dos passos 52 a 61. Pode rodar mais de uma vez.

alter table public.validacao_televendas add column if not exists kommo_em timestamptz;
alter table public.validacao_televendas add column if not exists kommo_lead bigint;
alter table public.validacao_televendas add column if not exists kommo_erro text;

notify pgrst, 'reload schema';

select situacao, count(*) as vendas, count(kommo_em) as no_kommo from public.validacao_televendas group by 1 order by 1;
