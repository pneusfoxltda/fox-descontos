-- ════════════════════════════════════════════════════════════════════════
-- 111 · Agenda da CARTEIRA ATACADO 2.0 de 30 em 30 minutos (TI, 30/12/2026)
-- Rodar SÓ NO FIM, depois da 1ª leitura do cadastro e de conferir os números: é este passo que liga a distribuição do dia.
-- Horário de Porto Velho, sempre 15 min depois do Truck (os dois usam o mesmo login do Movere):
--   seg–sex: 6h55 (a 1ª, monta a lista do dia), 7h25, 7h55 … 19h25 · sábado: 6h55 … 13h25 · domingo não roda
--   conferência dos clientes (cadastro + rotina 718), depois da do Truck: seg–sex 23h10 · sábado 17h10
-- Só acrescenta os horários 'atacado_…' na agenda; não muda nenhum outro robô. Precisa dos SQL 86 e 87. Pode rodar mais de uma vez.
-- ════════════════════════════════════════════════════════════════════════
do $$
declare
  t time := '06:55';
  nomes text[] := '{}';
  n text;
begin
  while t <= '19:25'::time loop
    n := 'atacado_' || to_char(t, 'HH24MI');
    nomes := nomes || n;
    insert into public.agenda_robos (nome, workflow, dias, hora, entradas, quando, sempre_valendo)
    values (n, 'carteira-atacado.yml',
            case when t <= '13:25'::time then array[1,2,3,4,5,6] else array[1,2,3,4,5] end,
            t, '{"minutos": "20", "agenda": "true"}'::jsonb,
            case when t = '06:55'::time then 'Carteira Atacado (lista do dia + cotações e vendas)' else 'Carteira Atacado (cotações e vendas)' end,
            true)
    on conflict (nome) do update set workflow = excluded.workflow, dias = excluded.dias, hora = excluded.hora,
      entradas = excluded.entradas, quando = excluded.quando, sempre_valendo = true;
    t := t + interval '30 minutes';
  end loop;
  insert into public.agenda_robos (nome, workflow, dias, hora, entradas, quando, sempre_valendo) values
    ('atacado_2310', 'carteira-atacado.yml', array[1,2,3,4,5], '23:10', '{"minutos": "50", "agenda": "true"}'::jsonb, 'Carteira Atacado (conferência dos clientes)', true),
    ('atacado_1710sab', 'carteira-atacado.yml', array[6], '17:10', '{"minutos": "50", "agenda": "true"}'::jsonb, 'Carteira Atacado (conferência dos clientes, sábado)', true)
  on conflict (nome) do update set workflow = excluded.workflow, dias = excluded.dias, hora = excluded.hora,
    entradas = excluded.entradas, quando = excluded.quando, sempre_valendo = true;
  nomes := nomes || array['atacado_2310', 'atacado_1710sab'];
  delete from public.agenda_robos where nome like 'atacado\_%' and not (nome = any(nomes));
end $$;

-- Liga os horários no relógio (e tira os do Atacado que saíram da lista)
do $$
declare r record;
begin
  for r in select * from public.agenda_robos where nome like 'atacado\_%' loop
    perform cron.schedule('agenda_' || r.nome, public.agenda_cron(r.dias, r.hora), format('select public.agenda_disparar(%L)', r.nome));
  end loop;
  for r in select jobname from cron.job
            where jobname like 'agenda\_atacado\_%'
              and substr(jobname, 8) not in (select nome from public.agenda_robos) loop
    perform cron.unschedule(r.jobname);
  end loop;
end $$;

select 'ok' as agenda_atacado_111,
       (select count(*) from public.agenda_robos where nome like 'atacado\_%') as horarios_atacado,
       (select count(*) from cron.job where jobname like 'agenda\_atacado\_%') as atacado_no_relogio,
       (select string_agg(to_char(hora, 'HH24:MI'), ' ' order by hora) from public.agenda_robos where nome like 'atacado\_%') as horas;
