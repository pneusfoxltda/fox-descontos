-- 62 · Validação → Kommo como VENDA GANHA (TI Fox Pneus, 11/12/2026)
-- Cada venda da Validação que recebeu a operadora vai UMA vez para o Kommo (VENDA GANHA, data na 1ª … 6ª Venda, valor no campo Venda).
--   kommo_em   = quando foi para o Kommo (vazio = ainda não foi)
--   kommo_lead = nº do cartão do Kommo que recebeu a venda
--   kommo_erro = aviso quando não deu (cliente não encontrado, 6 vendas cheias, cartão em outro funil)
--   kommo_situacao = ganha (fechou) · aguardando (o cliente mandou mensagem e está sem resposta: não fechou, tarefa para a operadora;
--                    fecha quando responderem ou 2 dias depois da compra) · aviso
--   kommo_visto_em = última vez que o robô conferiu no Kommo
-- Só o robô grava (chave de serviço); quem lê é o admin (regra do passo 52). Precisa dos passos 52 a 61. Pode rodar mais de uma vez.

alter table public.validacao_televendas add column if not exists kommo_em timestamptz;
alter table public.validacao_televendas add column if not exists kommo_lead bigint;
alter table public.validacao_televendas add column if not exists kommo_erro text;
alter table public.validacao_televendas add column if not exists kommo_situacao text;
alter table public.validacao_televendas add column if not exists kommo_visto_em timestamptz;

notify pgrst, 'reload schema';

select situacao, count(*) as vendas, count(kommo_em) as no_kommo, count(kommo_situacao) as conferidas from public.validacao_televendas group by 1 order by 1;
