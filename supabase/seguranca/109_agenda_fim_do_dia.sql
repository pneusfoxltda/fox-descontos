-- ════════════════════════════════════════════════════════════════════════
-- 109 · Agenda dos robôs: fim do dia de seg a sex (TI, 29/12/2026)
-- Rodar DEPOIS do 108. Horários do Sync no fim do dia: 17h45, 17h55, 18h10, 18h20, 18h30 e a última 18h55 (pronta 19h).
-- Acrescenta 18h10, 18h20 e 18h30 e TIRA a 18h25. O resto do dia não muda.
-- A agenda continua no modo que estiver (em 'teste' só avisa o robô de teste; quem dispara de verdade é o cron-job.org).
-- Pode rodar mais de uma vez.
-- ════════════════════════════════════════════════════════════════════════

insert into public.agenda_robos (nome, workflow, dias, hora, quando) values
  ('sync_1810', 'sync-televendas.yml', array[1,2,3,4,5], '18:10', 'Sync (pronto 18h20)'),
  ('sync_1820', 'sync-televendas.yml', array[1,2,3,4,5], '18:20', 'Sync (pronto 18h30)'),
  ('sync_1830', 'sync-televendas.yml', array[1,2,3,4,5], '18:30', 'Sync (pronto 18h45)')
on conflict (nome) do update set workflow = excluded.workflow, dias = excluded.dias, hora = excluded.hora, quando = excluded.quando;

-- Liga os 3 horários novos no relógio do banco (pg_cron)
select cron.schedule('agenda_' || nome, public.agenda_cron(dias, hora), format('select public.agenda_disparar(%L)', nome))
from public.agenda_robos where nome in ('sync_1810', 'sync_1820', 'sync_1830');

-- Tira a 18h25
select cron.unschedule(jobname) from cron.job where jobname = 'agenda_sync_1825';
delete from public.agenda_robos where nome = 'sync_1825';

-- Conferência: devem aparecer 6 linhas (17:45, 17:55, 18:10, 18:20, 18:30 e 18:55), sem a 18:25
select r.nome, r.hora, j.schedule from public.agenda_robos r join cron.job j on j.jobname = 'agenda_' || r.nome
where r.nome like 'sync\_1%' and r.hora >= '17:45' order by r.hora;
