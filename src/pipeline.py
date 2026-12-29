"""Executa o pipeline: procura meses novos no INSS, soma, testa e publica painel e insights."""
import argparse
import tempfile
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import duckdb
import requests

import extrair
import ibge
import insights
import painel
import qualidade

RAIZ = Path(__file__).resolve().parents[1]
DADOS = RAIZ / "dados"
TABELAS = ["tb_silver_afastamentos", "tb_controle_meses", "tb_silver_empregos"]
GOLD = ["tb_gold_meses", "tb_gold_motivos", "tb_gold_idades", "tb_gold_taxas"]


def abrir(arquivo, dados=DADOS):
    """Abre o banco. Na primeira vez, começa pelos totais já somados que estão no repositório."""
    Path(arquivo).parent.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect(str(arquivo))
    con.execute("""
        create table if not exists tb_silver_afastamentos (dt_mes date, nm_uf varchar, tp_sexo varchar, nm_faixa_etaria varchar, nm_motivo varchar,
            st_saude_mental boolean, st_acidente_trabalho boolean, qt_afastamento int, qt_afastamento_com_prazo int, qt_dia_afastado int);
        create table if not exists tb_controle_meses (dt_mes date primary key, ds_endereco varchar, qt_afastamento_total int,
            qt_saude_mental_total int, qt_afastamento_empregado int, ts_carga_utc timestamp);
        create table if not exists tb_silver_empregos (nm_uf varchar, tp_sexo varchar, qt_empregado int, vl_salario_med_brl double, cd_trimestre varchar)""")
    if dados and not con.execute("select count(*) from tb_controle_meses").fetchone()[0]:
        for tabela in TABELAS:
            con.execute(f"insert into {tabela} by name from read_parquet('{dados}/{tabela}.parquet')")
    return con


def salvar(con, dados=DADOS):
    """Grava os totais no repositório. A execução no GitHub parte deles."""
    for tabela in TABELAS:
        con.execute(f"copy (from {tabela} order by all) to '{dados}/{tabela}.parquet' (format parquet, compression zstd)")


def gravar_mes(con, mes, endereco):
    """Troca o mês inteiro, então rodar de novo não duplica nada."""
    con.execute("delete from tb_silver_afastamentos where dt_mes = ?", [mes])
    con.execute((RAIZ / "sql/tb_silver_afastamentos.sql").read_text(encoding="utf-8"))
    con.execute("""insert or replace into tb_controle_meses
        select ?, ?, count(*), count(*) filter (cd_cid like 'F%'), count(*) filter (nm_filiacao = 'EMPREGADO'), now() at time zone 'UTC'
        from tmp_afastamentos""", [mes, endereco])
    con.execute("drop table tmp_afastamentos")


def carregar_mes(con, mes, endereco):
    with tempfile.TemporaryDirectory() as pasta:
        extrair.ler(con, extrair.baixar(endereco, f"{pasta}/mes.xlsx"), mes)


def executar(con, agora, listar=extrair.listar, carregar=carregar_mes, empregos=ibge.empregos):
    """Tudo ou nada: se a leitura ou um teste falhar, o banco volta ao estado anterior."""
    carregados = dict(con.execute("select dt_mes, ds_endereco from tb_controle_meses").fetchall())
    # mês novo ou arquivo trocado pelo INSS
    try:
        pendentes, fonte_ok = {m: e for m, e in listar().items() if carregados.get(m) != e}, True
    except requests.RequestException as erro:  # o INSS recusou ou não respondeu: o painel segue com o último dado e avisa
        print(f"::warning::INSS indisponível, mantidos os meses já carregados: {erro}")
        pendentes, fonte_ok = {}, False
    try:
        linhas = empregos()
    except Exception as erro:  # o IBGE só muda a cada trimestre: se estiver fora do ar, vale o último dado
        print(f"IBGE indisponível, mantido o dado anterior: {erro}")
        linhas = []
    con.execute("begin")
    try:
        if linhas:
            con.execute("delete from tb_silver_empregos")
            con.executemany("insert into tb_silver_empregos values (?, ?, ?, ?, ?)", linhas)
        for mes, endereco in pendentes.items():
            carregar(con, mes, endereco)
            gravar_mes(con, mes, endereco)
        for tabela in GOLD:
            con.execute((RAIZ / f"sql/{tabela}.sql").read_text(encoding="utf-8"))
        testes = qualidade.testar(con)
        if any(testes.values()):
            raise RuntimeError(f"testes de qualidade reprovados: { {n: q for n, q in testes.items() if q} }")
        lista = insights.gerar(con)
        con.execute("commit")
    except Exception:
        con.execute("rollback")
        raise
    ultimo, total, lidos = con.execute("select max(dt_mes), count(*), sum(qt_afastamento_total) from tb_controle_meses").fetchone()
    return lista, {"referencia": agora, "ultimo_mes": ultimo, "meses": total, "lidos": int(lidos), "novos": len(pendentes), "fonte_ok": fonte_ok, "testes": testes}


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--banco", type=Path, default=RAIZ / "lake/saude_mental.duckdb")
    p.add_argument("--saida", type=Path, default=RAIZ / "saida")
    p.add_argument("--salvar", action="store_true", help="grava os totais em dados/, para enviar ao GitHub")
    a = p.parse_args()
    banco = abrir(a.banco)
    lista, resumo = executar(banco, datetime.now(ZoneInfo("America/Sao_Paulo")).replace(tzinfo=None, microsecond=0))
    if a.salvar and resumo["novos"]:
        salvar(banco)
    a.saida.mkdir(parents=True, exist_ok=True)
    painel.publicar(banco, lista, resumo, a.saida / "painel")
    texto = painel.relatorio(lista, resumo)
    (a.saida / "relatorio.md").write_text(texto, encoding="utf-8")
    print(texto)
