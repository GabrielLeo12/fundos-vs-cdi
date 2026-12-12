"""Etapa 2 - Transforma os arquivos brutos num painel mensal limpo.

Uso:  python src/limpeza.py

Saídas em dados/processado/:
  painel.parquet    uma linha por fundo e mês (cota de fim de mês, PL, cotistas)
  cadastro.parquet  uma linha por fundo (nome, classe, exclusivo, FIC, taxa)
  cdi.parquet       CDI diário

Decisões importantes (explique-as no post e na entrevista):
  1. Usamos só a ÚLTIMA cota de cada mês. Isso reduz ~20x o volume de dados
     e não muda o retorno acumulado da janela.
  2. Desde a Resolução CVM 175, alguns fundos passaram a reportar por
     subclasse de cota. Para não "matar" um fundo que só mudou o formato do
     informe, montamos um ÍNDICE DE COTA ENCADEADO por CNPJ: em cada mês usamos
     a linha sem subclasse se existir, senão a subclasse de maior PL, e
     encadeamos os retornos mensais em vez de comparar níveis de cota.
     Aproximação: no mês exato da troca, o retorno desse mês é zerado (a nova
     série ainda não tem cota anterior). Afeta poucos fundos e menos de um mês.
  3. Retornos mensais absurdos (|log| > LIMITE_SALTO_LOG) são marcados como
     erro de cota; o fundo é excluído das análises que passam por esse mês.
"""
import io
import zipfile

import numpy as np
import pandas as pd

import config as C

# nomes possíveis de cada coluna (a CVM renomeou várias ao longo do tempo)
COLS_INF = {
    "cnpj": ["CNPJ_FUNDO_CLASSE", "CNPJ_FUNDO"],
    "sub": ["ID_SUBCLASSE"],
    "data": ["DT_COMPTC"],
    "cota": ["VL_QUOTA"],
    "pl": ["VL_PATRIM_LIQ"],
    "cotistas": ["NR_COTST"],
}


def normalizar_cnpj(serie):
    """Deixa só letras e números: '12.345.678/0001-90' e '12345678000190'
    viram a mesma chave. O cadastro novo (RCVM 175) usa o formato sem pontuação,
    os informes usam com pontuação. Letras ficam porque o CNPJ alfanumérico
    passou a existir em 2026."""
    return serie.astype(str).str.replace(r"[^0-9A-Za-z]", "", regex=True).str.upper()


def _mapear(colunas, mapa):
    """Devolve {nome_original: nome_padrao} para as colunas que existirem."""
    sup = {c.upper(): c for c in colunas}
    saida = {}
    for padrao, candidatos in mapa.items():
        for cand in candidatos:
            if cand.upper() in sup:
                saida[sup[cand.upper()]] = padrao
                break
    return saida


def _ler_csv_informe(bytes_csv):
    cab = pd.read_csv(io.BytesIO(bytes_csv), sep=";", encoding="latin-1", nrows=0)
    mapa = _mapear(cab.columns, COLS_INF)
    df = pd.read_csv(io.BytesIO(bytes_csv), sep=";", encoding="latin-1",
                     usecols=list(mapa), dtype=str)
    df = df.rename(columns=mapa)
    if "sub" not in df:
        df["sub"] = ""
    df["sub"] = df["sub"].fillna("")
    df["data"] = pd.to_datetime(df["data"], errors="coerce")
    for c in ["cota", "pl", "cotistas"]:
        df[c] = pd.to_numeric(df[c], errors="coerce")
    df = df.dropna(subset=["cnpj", "data", "cota"])
    df["cnpj"] = normalizar_cnpj(df["cnpj"])
    df = df[df["cota"] > 0]
    df["mes"] = df["data"].dt.to_period("M")
    # última observação de cada série no mês
    df = df.sort_values("data").groupby(["cnpj", "sub", "mes"], as_index=False).last()
    return df


def ler_informes():
    arquivos = sorted((C.DIR_RAW / "inf_diario").glob("inf_diario_fi_*.zip"))
    if not arquivos:
        raise SystemExit("Nenhum informe encontrado. Rode antes: python src/coleta.py")
    partes = []
    for arq in arquivos:
        with zipfile.ZipFile(arq) as z:
            for nome in z.namelist():
                if nome.lower().endswith(".csv"):
                    partes.append(_ler_csv_informe(z.read(nome)))
        print(f"  lido {arq.name}")
    df = pd.concat(partes, ignore_index=True)
    # se um mesmo mês apareceu em dois arquivos, fica a última data
    df = df.sort_values("data").groupby(["cnpj", "sub", "mes"], as_index=False).last()
    return df


def montar_indice(df):
    """Índice de cota encadeado por CNPJ (ver decisão 2 no topo)."""
    df = df.sort_values(["cnpj", "sub", "mes"])
    # retorno de cada série em relação à observação anterior da MESMA série
    df["ret_serie"] = df.groupby(["cnpj", "sub"])["cota"].pct_change()

    # no mês da troca de formato coexistem linhas antigas e novas: ficam só as
    # séries que reportaram na última data do mês daquele CNPJ
    ultima = df.groupby(["cnpj", "mes"])["data"].transform("max")
    df = df[df["data"] == ultima]

    # escolhe uma série por CNPJ e mês: sem subclasse primeiro, depois maior PL
    df["prioridade"] = np.where(df["sub"] == "", 1, 0)
    escolhido = (df.sort_values(["cnpj", "mes", "prioridade", "pl"])
                   .groupby(["cnpj", "mes"], as_index=False).last())
    escolhido = escolhido.sort_values(["cnpj", "mes"])
    troca = escolhido.groupby("cnpj")["sub"].shift() != escolhido["sub"]
    primeira = escolhido.groupby("cnpj").cumcount() == 0

    # PL e cotistas somam todas as subclasses do CNPJ no mês
    tot = (df.groupby(["cnpj", "mes"])
             .agg(pl_total=("pl", "sum"), cotistas_total=("cotistas", "sum"))
             .reset_index())
    escolhido = escolhido.merge(tot, on=["cnpj", "mes"])

    ret = escolhido["ret_serie"].copy()
    ret[primeira] = 0.0
    sem_historico = ret.isna() & troca
    ret[sem_historico] = 0.0          # troca de série sem histórico: não inventa retorno
    ret = ret.fillna(0.0)
    escolhido["ret_mes"] = ret
    escolhido["erro_cota"] = np.abs(np.log1p(ret)) > C.LIMITE_SALTO_LOG
    escolhido["indice"] = (1 + escolhido["ret_mes"]).groupby(escolhido["cnpj"]).cumprod()

    return escolhido[["cnpj", "mes", "data", "indice", "ret_mes", "erro_cota",
                      "pl_total", "cotistas_total"]].rename(
        columns={"pl_total": "pl", "cotistas_total": "cotistas"})


def _classe_padrao(txt):
    t = str(txt).lower()
    if "multimercado" in t:
        return "Multimercado"
    if "renda fixa" in t or "referenciado" in t:  # referenciado DI é renda fixa
        return "Renda Fixa"
    if "aç" in t or "acoes" in t or "ações" in t:
        return "Ações"
    if "cambial" in t:
        return "Cambial"
    return "Outra"


def ler_cadastro():
    """Combina o cadastro antigo (cad_fi.csv) com o da RCVM 175, que tem
    prioridade quando os dois têm o mesmo CNPJ.

    Atenção: hoje o cad_fi.csv só traz fundos que NÃO migraram para a RCVM 175
    (na prática, quase só cancelados). Os fundos ativos estão no cadastro novo.
    Sem juntar os dois, o estudo enxergaria quase só fundos mortos."""
    pasta = C.DIR_RAW / "cadastro"
    tabelas = []

    legado = pasta / "cad_fi.csv"
    if legado.exists():
        d = pd.read_csv(legado, sep=";", encoding="latin-1", dtype=str)
        m = _mapear(d.columns, {
            "cnpj": ["CNPJ_FUNDO"], "nome": ["DENOM_SOCIAL"], "classe_txt": ["CLASSE"],
            "exclusivo": ["FUNDO_EXCLUSIVO"], "fic": ["FUNDO_COTAS"],
            "taxa_adm": ["TAXA_ADM"], "dt_cancel": ["DT_CANCEL"]})
        d = d[list(m)].rename(columns=m)
        d["fonte"] = 0
        tabelas.append(d)

    novo = pasta / "registro_fundo_classe.zip"
    if novo.exists():
        with zipfile.ZipFile(novo) as z:
            nomes = {n.lower(): n for n in z.namelist()}
            if "registro_classe.csv" in nomes:
                d = pd.read_csv(io.BytesIO(z.read(nomes["registro_classe.csv"])),
                                sep=";", encoding="latin-1", dtype=str)
                m = _mapear(d.columns, {
                    "cnpj": ["CNPJ_Classe"], "nome": ["Denominacao_Social"],
                    "classe_txt": ["Classificacao", "Tipo_Classe"],
                    "exclusivo": ["Exclusivo"], "fic": ["Classe_Cotas"]})
                d = d[list(m)].rename(columns=m)
                d["fonte"] = 1
                tabelas.append(d)

    if not tabelas:
        raise SystemExit("Cadastro não encontrado. Rode antes: python src/coleta.py")
    cad = pd.concat(tabelas, ignore_index=True)
    cad["cnpj"] = normalizar_cnpj(cad["cnpj"])
    for col in ["nome", "classe_txt", "exclusivo", "fic", "taxa_adm", "dt_cancel"]:
        if col not in cad:
            cad[col] = np.nan
    cad["taxa_adm"] = pd.to_numeric(cad["taxa_adm"].str.replace(",", "."), errors="coerce")
    # a taxa só existe no cadastro antigo: guarda antes de deduplicar
    taxa = cad.dropna(subset=["taxa_adm"]).groupby("cnpj")["taxa_adm"].last()
    cad = cad.sort_values("fonte").groupby("cnpj", as_index=False).last()
    cad["taxa_adm"] = cad["cnpj"].map(taxa)
    cad["classe"] = cad["classe_txt"].map(_classe_padrao)
    cad["exclusivo"] = cad["exclusivo"].fillna("N").str.upper().str.startswith("S")
    cad["fic"] = cad["fic"].fillna("N").str.upper().str.startswith("S")
    return cad[["cnpj", "nome", "classe", "exclusivo", "fic", "taxa_adm", "dt_cancel"]]


if __name__ == "__main__":
    C.DIR_PROC.mkdir(parents=True, exist_ok=True)
    print("Lendo informes diários...")
    bruto = ler_informes()
    print(f"  {len(bruto):,} linhas fundo-mês, {bruto.cnpj.nunique():,} CNPJs")
    painel = montar_indice(bruto)
    painel.to_parquet(C.DIR_PROC / "painel.parquet", index=False)
    print(f"  painel: {len(painel):,} linhas; meses com erro de cota: {painel.erro_cota.sum():,}")

    print("Lendo cadastro...")
    cad = ler_cadastro()
    cad.to_parquet(C.DIR_PROC / "cadastro.parquet", index=False)
    print(f"  {len(cad):,} fundos; por classe:\n{cad.classe.value_counts().to_string()}")

    cdi = pd.read_csv(C.DIR_RAW / "cdi.csv", parse_dates=["data"])
    cdi.to_parquet(C.DIR_PROC / "cdi.parquet", index=False)
    sem_cad = ~painel.cnpj.isin(cad.cnpj)
    print(f"  fundos do painel sem cadastro: {painel.loc[sem_cad, 'cnpj'].nunique():,}")
    print("Limpeza concluída.")
