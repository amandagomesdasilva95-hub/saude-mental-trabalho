-- Soma os afastamentos de EMPREGADOS por mês, estado, sexo, idade e motivo. Nenhuma linha individual é guardada.
insert into tb_silver_afastamentos
select
    dt_mes,
    nm_uf,
    tp_sexo,
    case when qt_idade between 14 and 19 then 'Até 19 anos' when qt_idade between 20 and 29 then '20 a 29 anos'
         when qt_idade between 30 and 39 then '30 a 39 anos' when qt_idade between 40 and 49 then '40 a 49 anos'
         when qt_idade between 50 and 59 then '50 a 59 anos' when qt_idade between 60 and 90 then '60 anos ou mais'
         else 'Não informada' end                                                    as nm_faixa_etaria,
    case when cd_cid = '' then 'Sem diagnóstico'
         when cd_cid not like 'F%' then 'Outras doenças'
         when cd_cid = 'F41' then 'Ansiedade'
         when cd_cid in ('F32', 'F33') then 'Depressão'
         when cd_cid in ('F30', 'F31') then 'Transtorno bipolar'
         when cd_cid = 'F43' then 'Estresse grave'
         when cd_cid between 'F10' and 'F19' then 'Álcool e outras drogas'
         when cd_cid between 'F20' and 'F29' then 'Esquizofrenia e psicoses'
         else 'Outros transtornos' end                                               as nm_motivo,
    cd_cid like 'F%'                                                                 as st_saude_mental,  -- capítulo F da classificação de doenças
    st_acidente_trabalho,
    count(*)                                                                         as qt_afastamento,
    count(*) filter (qt_dia between 1 and 730)                                       as qt_afastamento_com_prazo,
    coalesce(sum(qt_dia) filter (qt_dia between 1 and 730), 0)                       as qt_dia_afastado  -- acima de 2 anos, em geral, é decisão judicial antiga
from tmp_afastamentos
where nm_filiacao = 'EMPREGADO'
group by all;
