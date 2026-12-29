-- Parcela da saúde mental em cada faixa etária, nos últimos 12 meses. Quem não tem diagnóstico fica fora da conta
create or replace table tb_gold_idades as
select
    nm_uf, tp_sexo, nm_faixa_etaria,
    sum(qt_afastamento)::int                                               as qt_afastamento_com_diagnostico,
    coalesce(sum(qt_afastamento) filter (st_saude_mental), 0)::int         as qt_saude_mental
from tb_silver_afastamentos
where nm_motivo <> 'Sem diagnóstico' and nm_faixa_etaria <> 'Não informada'
  and dt_mes > (select max(dt_mes) - interval 12 month from tb_silver_afastamentos)
group by all;
