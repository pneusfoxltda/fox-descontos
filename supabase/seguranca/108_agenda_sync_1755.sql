-- ════════════════════════════════════════════════════════════════════════
-- 108 · Agenda dos robôs: a rodada das 17h55 de seg a sex, pronta às 18h15 (TI, 29/12/2026)
-- Rodar DEPOIS do 86 e do 87. Só acrescenta o horário 17h55 (seg a sex) do Sync na agenda do Supabase.
-- A agenda continua no modo que estiver: em 'teste' ela avisa só o robô de teste (quem dispara de verdade é o cron-job.org,
-- onde o TI cria o mesmo horário). Pode rodar mais de uma vez.
-- ════════════════════════════════════════════════════════════════════════

insert into public.agenda_robos (nome, workflow, dias, hora, quando)
values ('sync_1755', 'sync-televendas.yml', array[1,2,3,4,5], '17:55', 'Sync (pronto 18h15: Televendas, Varejo, Atacado e a Rede)')
on conflict (nome) do update set workflow = excluded.workflow, dias = excluded.dias, hora = excluded.hora, quando = excluded.quando;

-- Liga o horário no relógio do banco (pg_cron)
select cron.schedule('agenda_sync_1755', public.agenda_cron(array[1,2,3,4,5], '17:55'), 'select public.agenda_disparar(''sync_1755'')');

-- Conferência: deve aparecer 1 linha com 21:55 (= 17h55 de Porto Velho em UTC) de seg a sex
select r.nome, r.hora, j.schedule from public.agenda_robos r join cron.job j on j.jobname = 'agenda_' || r.nome where r.nome = 'sync_1755';
