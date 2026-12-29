"""Escreve os insights a partir das tabelas gold. Cada um diz o que aconteceu, por que importa e o que fazer."""
import custo

EMPRESA = 500  # tamanho usado no exemplo de custo


def num(v, casas=0):
    return f"{v:,.{casas}f}".replace(",", "_").replace(".", ",").replace("_", ".")


def pct(v, casas=0):
    return num(100 * v, casas) + "%"


def sinal(v):
    return ("+" if v > 0 else "") + pct(v)


def periodos(con):
    """Totais dos últimos 12 meses e dos 12 anteriores. A parcela não conta quem está sem diagnóstico."""
    r = con.execute("""
        with f as (select max(dt_mes) as fim from tb_gold_meses)
        select dt_mes > fim - interval 12 month as st_atual, sum(qt_saude_mental) as qt, sum(qt_saude_mental_trabalho) as trabalho,
               sum(qt_saude_mental) / sum(qt_afastamento - qt_sem_diagnostico) as parcela, sum(qt_sem_diagnostico) / sum(qt_afastamento) as sem,
               sum(qt_dia_saude_mental) / sum(qt_saude_mental_com_prazo) as dias
        from tb_gold_meses, f where dt_mes > fim - interval 24 month group by 1 order by 1 desc""")
    nomes = [d[0] for d in r.description]
    return [dict(zip(nomes, map(float, l))) for l in r.fetchall()]


def trabalho(con):
    a, b = periodos(con)
    v = a["trabalho"] / b["trabalho"] - 1
    if abs(v) < 0.10:
        return None
    outras = [float(x) for x, in con.execute("""
        with f as (select max(dt_mes) as fim from tb_silver_afastamentos)
        select sum(qt_afastamento) filter (st_acidente_trabalho) / sum(qt_afastamento) from tb_silver_afastamentos, f
        where nm_motivo = 'Outras doenças' and dt_mes > fim - interval 24 month group by dt_mes > fim - interval 12 month
        order by dt_mes > fim - interval 12 month""").fetchall()]
    return dict(cd="trabalho", tema="Risco para a empresa", valor=a["trabalho"], destaque=sinal(v),
                titulo=f"Afastamentos por saúde mental ligados ao trabalho {'subiram' if v > 0 else 'caíram'} para {num(a['trabalho'])} em 12 meses",
                importa=f"Já são {pct(a['trabalho'] / a['qt'])} dos afastamentos por saúde mental, contra {pct(b['trabalho'] / b['qt'])} um ano antes. "
                        "Nesse caso, a empresa segue depositando o FGTS e quem volta tem 12 meses de estabilidade.",
                fazer="Inclua carga de trabalho, metas e assédio no mapa de riscos da empresa e registre o que foi feito.",
                limite=f"Nas outras doenças, a parcela ligada ao trabalho foi de {pct(outras[0])} para {pct(outras[1])}. "
                       "Parte da mudança pode vir da forma como o INSS analisa os pedidos, não só de mais adoecimento.")


def tendencia(con):
    a, b = periodos(con)
    v = a["qt"] / b["qt"] - 1
    um_em = round(1 / a["parcela"])
    if abs(v) < 0.03:
        titulo = f"O total parou de crescer, mas 1 em cada {um_em} afastamentos ainda é por saúde mental"
    else:
        titulo = f"O total {'cresceu' if v > 0 else 'caiu'} {pct(abs(v))} em 12 meses, e 1 em cada {um_em} afastamentos é por saúde mental"
    return dict(cd="tendencia", tema="Tendência", valor=a["parcela"], destaque=pct(a["parcela"], 1), titulo=titulo,
                importa=f"Foram {num(a['qt'])} afastamentos em 12 meses, contra {num(b['qt'])} no período anterior. A duração média foi de {num(b['dias'])} para {num(a['dias'])} dias.",
                fazer="Trate como custo permanente, com meta e orçamento anuais, e não como campanha de um mês."
                      if v > -0.10 else "Descubra o que mudou nas áreas que melhoraram e repita nas outras.",
                limite=f"Os registros sem diagnóstico foram de {pct(b['sem'], 1)} para {pct(a['sem'], 1)}. Por isso, a parcela é calculada só com quem tem diagnóstico.")


def sexo(con):
    r = dict(con.execute("select tp_sexo, sum(qt_saude_mental) * 1000 / sum(qt_empregado) from tb_gold_taxas group by 1").fetchall())
    f, m = float(r["F"]), float(r["M"])
    maior, a, b = ("Mulheres", f, m) if f >= m else ("Homens", m, f)
    if a / b < 1.2:
        return None
    return dict(cd="sexo", tema="Quem se afasta", valor=a / b, destaque=num(a / b, 1) + " vezes",
                titulo=f"A taxa de afastamento por saúde mental das mulheres é {num(a / b, 1)} vezes a dos homens" if maior == "Mulheres" else
                       f"A taxa de afastamento por saúde mental dos homens é {num(a / b, 1)} vezes a das mulheres",
                importa=f"São {num(a, 1)} afastamentos por mil empregadas ao ano, contra {num(b, 1)} por mil empregados." if maior == "Mulheres" else
                        f"São {num(a, 1)} afastamentos por mil empregados ao ano, contra {num(b, 1)} por mil empregadas.",
                fazer="Compare carga, jornada e denúncias de assédio entre homens e mulheres da mesma área. Nunca use este dado para contratar ou promover.",
                limite="Mostra quem se afasta, não a causa. Homens podem procurar menos ajuda, o que esconde casos.")


def idade(con):
    r = con.execute("""select nm_faixa_etaria, sum(qt_saude_mental) / sum(qt_afastamento_com_diagnostico) as pc, sum(qt_saude_mental) as qt
        from tb_gold_idades group by 1 having sum(qt_afastamento_com_diagnostico) >= 1000 order by 2 desc""").fetchall()
    if len(r) < 3:
        return None
    n, p, q = r[0]
    total = sum(x[2] for x in r)
    return dict(cd="idade", tema="Idade", valor=float(p), destaque=pct(float(p)),
                titulo=f"De {n}, {pct(float(p))} dos afastamentos são por saúde mental, a maior parcela entre as idades",
                importa=f"Essa faixa responde por {pct(float(q / total))} dos casos. Em {r[-1][0].lower()}, a parcela é de {pct(float(r[-1][1]))}.",
                fazer="Comece por essa faixa: converse com essas pessoas sobre volume de trabalho, jornada e carreira antes de definir as ações.",
                limite="É a parcela dentro dos afastamentos de cada idade, não a chance de adoecer.")


def motivos(con):
    r = con.execute("""select nm_motivo, sum(qt_afastamento) as qt, sum(qt_dia_afastado) / sum(qt_afastamento_com_prazo) as dias
        from tb_gold_motivos group by 1 order by 2 desc""").fetchall()
    total = sum(x[1] for x in r)
    (a, qa, da), (b, qb, dbb) = r[:2]
    p = float((qa + qb) / total)
    return dict(cd="motivos", tema="Motivo", valor=p, destaque=pct(p),
                titulo=f"{a} e {b.lower()} causam {pct(p)} dos afastamentos por saúde mental",
                importa=f"O INSS concede em média {num(da)} dias para {a.lower()} e {num(dbb)} para {b.lower()}, além dos 15 dias pagos pela empresa.",
                fazer="Ofereça consulta rápida com psicólogo ou psiquiatra e treine gestores para notar os primeiros sinais. São quadros que podem ser tratados cedo.",
                limite="É o diagnóstico informado no pedido. Esgotamento profissional (burnout) tem outro código e fica fora desta conta.")


def custos(con):
    qt, empregados = con.execute("select sum(qt_saude_mental), sum(qt_empregado) from tb_gold_taxas").fetchone()
    salario = con.execute("select max(vl_salario_med_brl) from tb_silver_empregos where nm_uf = 'Brasil'").fetchone()[0]
    casos = float(qt) / float(empregados) * EMPRESA
    um = custo.por_afastamento(float(salario), periodos(con)[0]["dias"])
    return dict(cd="custo", tema="Custo", valor=um, destaque=f"R$ {num(um / 1000, 1)} mil",
                titulo=f"É o custo direto de cada afastamento. Com {EMPRESA} empregados, a empresa espera {num(casos, 1)} por ano",
                importa=f"São cerca de R$ {num(casos * um / 1000)} mil por ano. Só o custo direto não paga um programa caro.",
                fazer="Comece por ações baratas nas áreas de maior risco. Para aprovar um programa maior, some a rotatividade e a queda de produção da sua empresa.",
                limite="Estimativa com salário médio e cobertura por hora extra. Use o simulador com os números da sua empresa.")


REGRAS = [trabalho, tendencia, custos, sexo, idade, motivos]


def gerar(con):
    return [i for regra in REGRAS if (i := regra(con))]
