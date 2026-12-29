import sys
from datetime import date, datetime
from pathlib import Path

import duckdb
import pytest
import requests

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "src"))
import custo, extrair, ibge, insights, painel, pipeline  # noqa: E402

AGORA = datetime(2026, 12, 29, 12)
OUT, DEZ = date(2026, 10, 1), date(2026, 12, 1)
ANTIGO = ["APS", "Espécie", "Espécie_1", "CID", "CID_1", "Dt Nascimento", "Sexo.", "Forma Filiação", "UF", "Dt DCB", "Dt DDB", "Dt DIB"]
DEZO = ["Espécie (Código)", "Espécie (Nome)", "CID 10 (Código)", "CID 10 (Nome)", "Data Nascimento Titular", "Sexo Titular (Nome)",
        "Forma Filiação (Nome)", "UF (Nome)", "DCB - Data Cessação Benefício", "DDB - Data Despacho Benefício", "DIB - Data Início Benefício"]


@pytest.fixture
def con():
    return pipeline.abrir(":memory:")


def enderecos(con):
    return dict(con.execute("select dt_mes, ds_endereco from tb_controle_meses").fetchall())


def falso_mes(con, mes, endereco):
    """Repete o mês de outubro como se fosse outro, já no formato de uma linha por afastamento."""
    con.execute("""create or replace temp table tmp_afastamentos as
        select ?::date as dt_mes, st_acidente_trabalho, case when st_saude_mental then 'F41' when nm_motivo = 'Sem diagnóstico' then '' else 'M54' end as cd_cid,
               tp_sexo, nm_uf, 'EMPREGADO' as nm_filiacao, 35 as qt_idade, 60 as qt_dia
        from tb_silver_afastamentos, range(qt_afastamento) where dt_mes = date '2026-10-01'""", [mes])


def rodar(con, extra=None, carregar=falso_mes, empregos=lambda: []):
    return pipeline.executar(con, AGORA, listar=lambda: enderecos(con) | (extra or {}), carregar=carregar, empregos=empregos)


def valor(con, sql):
    return con.execute(sql).fetchone()[0]


def planilha(tmp_path, linhas, cabecalho, titulo=True):
    arquivo = tmp_path / "mes.xlsx"
    c = duckdb.connect()
    c.execute("install excel; load excel")
    tabela = ([["BENEFÍCIOS CONCEDIDOS"] + [None] * (len(cabecalho) - 1)] if titulo else []) + [cabecalho] + linhas
    c.execute("create table t (" + ", ".join(f"c{i} varchar" for i in range(len(cabecalho))) + ")")
    c.executemany(f"insert into t values ({', '.join('?' * len(cabecalho))})", tabela)
    c.execute(f"copy t to '{arquivo}' (format xlsx, header false)")
    return arquivo


@pytest.mark.parametrize("cabecalho", [ANTIGO, DEZO])
def test_acha_as_colunas_nos_formatos_do_inss(cabecalho):
    mapa, especies = extrair.mapear(cabecalho)
    assert "DCB" in mapa["dcb"] and "DIB" in mapa["dib"] and "Nascimento" in mapa["nascimento"]
    assert len(especies) == 2


def test_formato_desconhecido_interrompe_a_carga():
    with pytest.raises(RuntimeError, match="'cid' não encontrada"):
        extrair.mapear([c for c in ANTIGO if not c.startswith("CID")])


@pytest.mark.parametrize("titulo", [True, False])
def test_le_planilha_com_e_sem_titulo(tmp_path, titulo):
    linha = ["1", "91", "Auxílio", "F321", "Depressão", "32874", "Feminino", "Empregado", "Espírito Santo", "46082", "46030", "46022"]
    outra = ["1", "41", "Aposentadoria", "0", "Zerados", "22000", "Masculino", "Empregado", "Acre", "00/00/0000", "46030", "46022"]
    c = duckdb.connect()
    extrair.ler(c, planilha(tmp_path, [linha, outra], ANTIGO, titulo), OUT)
    r = c.execute("select st_acidente_trabalho, cd_cid, tp_sexo, nm_uf, nm_filiacao, qt_idade, qt_dia from tmp_afastamentos").fetchall()
    assert r == [(True, "F32", "F", "ESPIRITO SANTO", "EMPREGADO", 35, 60)]


def test_codigo_da_especie_pode_estar_na_segunda_coluna(tmp_path):
    linha = ["1", "Auxílio Doença", "31", "F41", "Ansiedade", "1990-01-01", "Masculino", "Empregado", "Acre", "2026-03-01", "x", "01/01/2026"]
    c = duckdb.connect()
    extrair.ler(c, planilha(tmp_path, [linha], ANTIGO), OUT)
    assert c.execute("select st_acidente_trabalho, qt_idade, qt_dia from tmp_afastamentos").fetchall() == [(False, 36, 59)]


def test_mes_novo_entra_e_repetir_nao_duplica(con):
    antes = valor(con, "select sum(qt_afastamento) from tb_silver_afastamentos")
    _, r = rodar(con, {DEZ: "novo.xlsx"})
    depois = valor(con, "select sum(qt_afastamento) from tb_silver_afastamentos")
    assert r["novos"] == 1 and r["ultimo_mes"] == DEZ and depois > antes
    _, r = rodar(con)
    assert r["novos"] == 0 and valor(con, "select sum(qt_afastamento) from tb_silver_afastamentos") == depois


def test_arquivo_trocado_pelo_inss_substitui_o_mes(con):
    antes = valor(con, "select sum(qt_afastamento) from tb_silver_afastamentos")
    _, r = rodar(con, {OUT: "corrigido.xlsx"})
    assert r["novos"] == 1 and valor(con, "select sum(qt_afastamento) from tb_silver_afastamentos") == antes


def test_mes_incompleto_nao_e_publicado(con):
    def poucas(con, mes, endereco):
        falso_mes(con, mes, endereco)
        con.execute("delete from tmp_afastamentos where random() < 0.9")
    antes = valor(con, "select sum(qt_afastamento) from tb_silver_afastamentos")
    with pytest.raises(RuntimeError, match="volume fora do comum"):
        rodar(con, {DEZ: "novo.xlsx"}, poucas)
    assert valor(con, "select sum(qt_afastamento) from tb_silver_afastamentos") == antes
    assert DEZ not in enderecos(con)


def test_mes_pulado_e_acusado(con):
    with pytest.raises(RuntimeError, match="mês faltando"):
        rodar(con, {date(2027, 1, 1): "janeiro.xlsx"})


def test_inss_fora_do_ar_mantem_o_painel_e_avisa(con):
    def recusa():
        raise requests.HTTPError("403")
    lista, r = pipeline.executar(con, AGORA, listar=recusa, carregar=falso_mes, empregos=lambda: [])
    assert len(lista) == 6 and not r["fonte_ok"] and "INSS não respondeu" in painel.relatorio(lista, r)


def test_le_os_links_da_pagina_do_inss():
    item = '<li class="resource-item"><a title="Benefícios concedidos Março 2026"></a><a href="https://x.gov/mar%C3%A7o.xlsx">Baixar</a></li>'
    assert extrair.ler_pagina(item) == {date(2026, 3, 1): "https://x.gov/mar%C3%A7o.xlsx"}
    with pytest.raises(RuntimeError, match="nenhum arquivo"):
        extrair.ler_pagina("<html></html>")


def test_totais_salvos_permitem_recomecar(con, tmp_path):
    rodar(con, {DEZ: "novo.xlsx"})
    pipeline.salvar(con, tmp_path)
    novo = pipeline.abrir(":memory:", tmp_path)
    assert enderecos(novo) == enderecos(con)
    assert valor(novo, "select sum(qt_dia_afastado) from tb_silver_afastamentos") == valor(con, "select sum(qt_dia_afastado) from tb_silver_afastamentos")


def test_ibge_fora_do_ar_mantem_o_ultimo_dado(con):
    def fora():
        raise ConnectionError("fora do ar")
    rodar(con, empregos=fora)
    assert valor(con, "select count(*) from tb_silver_empregos") == 56


def test_empregos_por_sexo_seguem_o_censo():
    def consultar(caminho):
        if caminho.startswith("4097"):
            return [(["31722"], "Brasil", {"1": 90.0, "2": 110.0}), (["31728"], "Brasil", {"1": 20.0, "2": 20.0})]
        if caminho.startswith("5440"):
            return [(["31722"], "Brasil", {"2": 3000.0})]
        return [(["31722", "4", "95251"], "Brasil", {"2022": 60.0}), (["31722", "5", "95251"], "Brasil", {"2022": 40.0})]
    assert ibge.empregos(consultar) == [("Brasil", "F", 48000, 3000.0, "2"), ("Brasil", "M", 72000, 3000.0, "2")]


def test_sem_diagnostico_nao_entra_na_parcela(con):
    rodar(con)
    a = insights.periodos(con)[0]
    qt, sem, sm = con.execute("""select sum(qt_afastamento), sum(qt_sem_diagnostico), sum(qt_saude_mental) from tb_gold_meses
        where dt_mes > (select max(dt_mes) - interval 12 month from tb_gold_meses)""").fetchone()
    assert a["parcela"] == pytest.approx(float(sm) / float(qt - sem))


def test_custo_por_afastamento():
    # salário de 3.000: 1.500 dos 15 dias + 75 dias a 50 de adicional = 5.250, mais 8% de FGTS
    assert custo.por_afastamento(3000, 60) == pytest.approx(5670)


def test_insights_dizem_o_que_fazer_e_o_limite(con):
    lista, _ = rodar(con)
    assert [i["cd"] for i in lista] == ["trabalho", "tendencia", "custo", "sexo", "idade", "motivos"]
    assert all(i["titulo"] and i["importa"] and i["fazer"] and i["limite"] for i in lista)


def test_painel_nao_publica_dado_individual(con, tmp_path):
    lista, r = rodar(con)
    painel.publicar(con, lista, r, tmp_path / "site")
    texto = (tmp_path / "site/dados.json").read_text(encoding="utf-8")
    assert "nascimento" not in texto.lower() and "cd_cid" not in texto and "municipio" not in texto
    assert (tmp_path / "site/index.html").exists()
