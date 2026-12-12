"""Gera dados FALSOS no mesmo formato dos arquivos da CVM e do BCB, para testar
o pipeline sem internet. Os números NÃO são reais: não use em post.

Uso:  python testes/gerar_dados_simulados.py   (escreve em dados/raw/)
"""
import io
import sys
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
import config as C  # noqa: E402

rng = np.random.default_rng(42)
DIAS = pd.bdate_range(f"{C.ANO_INI}-01-01", f"{C.ANO_FIM}-{C.MES_FIM:02d}-28")
N = len(DIAS)
CDI_DIA = (1 + 0.10) ** (1 / 252) - 1
INICIO_175 = pd.Timestamp("2024-04-01")  # formato novo de colunas a partir daqui

PERFIS = {  # classe: (excesso anual médio, desvio do excesso entre fundos, vol anual)
    "Fundo de Renda Fixa": (-0.006, 0.010, 0.01),
    "Fundo Multimercado": (-0.012, 0.030, 0.06),
    "Fundo de Ações": (-0.010, 0.040, 0.22),
}


def simular_fundos(n_fundos=450):
    linhas, cad = [], []
    for k in range(n_fundos):
        cnpj = f"{10_000_000 + k:08d}/0001-{k % 100:02d}"
        classe = rng.choice(list(PERFIS), p=[0.45, 0.4, 0.15])
        mu, dp, vol = PERFIS[classe]
        alfa = rng.normal(mu, dp)
        nasce = int(rng.integers(0, N // 2)) if rng.random() < 0.6 else 0
        # morte: quanto pior o alfa, maior a chance de fechar
        risco_mensal = 0.004 + max(0.0, -alfa) * 0.25
        dias_vida = N - nasce
        meses = dias_vida // 21
        morre = np.argmax(rng.random(meses) < risco_mensal) if rng.random() < 0.97 else 0
        fim = nasce + (morre * 21 if morre > 0 else dias_vida)
        n = fim - nasce
        if n < 30:
            continue
        r = CDI_DIA + alfa / 252 + rng.normal(0, vol / np.sqrt(252), n)
        cota = np.cumprod(1 + r)
        if k == 7:  # erro de cota proposital
            cota[n // 2:] *= 50  # salto permanente, como um erro de digitação da cota
        master = rng.random() < 0.1
        cotistas = 3 if master else int(rng.integers(50, 20000))
        pl = rng.lognormal(np.log(80e6), 1.2)
        exclusivo = rng.random() < 0.05
        dias = DIAS[nasce:fim]
        subclasse = (k % 25 == 0) and dias[-1] > INICIO_175 + pd.Timedelta(days=200)
        for d, c in zip(dias, cota):
            if subclasse and d >= INICIO_175 + pd.Timedelta(days=150):
                # passa a reportar duas subclasses com taxas diferentes
                linhas.append((cnpj, "SUB_A", d, c * 1.0, pl * 0.7, cotistas * 0.7))
                linhas.append((cnpj, "SUB_B", d, c * 0.98, pl * 0.3, cotistas * 0.3))
            else:
                linhas.append((cnpj, "", d, c, pl, cotistas))
        cad.append({
            "CNPJ_FUNDO": cnpj, "DENOM_SOCIAL": f"FUNDO SIMULADO {k}",
            "CLASSE": classe, "FUNDO_EXCLUSIVO": "S" if exclusivo else "N",
            "FUNDO_COTAS": "N" if master else "S", "TAXA_ADM": str(round(max(0.1, rng.normal(1.2, 0.6)), 2)).replace(".", ","),
            "DT_CANCEL": "" if fim == N else str(DIAS[fim - 1].date()),
            "SIT": "EM FUNCIONAMENTO NORMAL" if fim == N else "CANCELADA",
        })
    df = pd.DataFrame(linhas, columns=["cnpj", "sub", "data", "cota", "pl", "cotistas"])
    return df, pd.DataFrame(cad)


def _csv_cvm(df_mes, data_ref):
    if data_ref < INICIO_175:
        out = pd.DataFrame({
            "TP_FUNDO": "FI", "CNPJ_FUNDO": df_mes["cnpj"],
            "DT_COMPTC": df_mes["data"].dt.strftime("%Y-%m-%d"),
            "VL_TOTAL": df_mes["pl"].round(2), "VL_QUOTA": df_mes["cota"].round(12),
            "VL_PATRIM_LIQ": df_mes["pl"].round(2), "CAPTC_DIA": 0, "RESG_DIA": 0,
            "NR_COTST": df_mes["cotistas"].round().astype(int)})
    else:
        out = pd.DataFrame({
            "TP_FUNDO_CLASSE": "CLASSES - FIF", "CNPJ_FUNDO_CLASSE": df_mes["cnpj"],
            "ID_SUBCLASSE": df_mes["sub"],
            "DT_COMPTC": df_mes["data"].dt.strftime("%Y-%m-%d"),
            "VL_TOTAL": df_mes["pl"].round(2), "VL_QUOTA": df_mes["cota"].round(12),
            "VL_PATRIM_LIQ": df_mes["pl"].round(2), "CAPTC_DIA": 0, "RESG_DIA": 0,
            "NR_COTST": df_mes["cotistas"].round().astype(int)})
    return out.to_csv(sep=";", index=False).encode("latin-1")


def escrever(df, cad):
    pasta = C.DIR_RAW / "inf_diario"
    pasta.mkdir(parents=True, exist_ok=True)
    df["ym"] = df["data"].dt.to_period("M")
    for ano, g_ano in df.groupby(df["data"].dt.year):
        if ano < 2021:
            with zipfile.ZipFile(pasta / f"inf_diario_fi_{ano}.zip", "w", zipfile.ZIP_DEFLATED) as z:
                for ym, g in g_ano.groupby("ym"):
                    z.writestr(f"inf_diario_fi_{ym.year}{ym.month:02d}.csv",
                               _csv_cvm(g, ym.to_timestamp()))
        else:
            for ym, g in g_ano.groupby("ym"):
                nome = f"inf_diario_fi_{ym.year}{ym.month:02d}"
                with zipfile.ZipFile(pasta / f"{nome}.zip", "w", zipfile.ZIP_DEFLATED) as z:
                    z.writestr(f"{nome}.csv", _csv_cvm(g, ym.to_timestamp()))

    pc = C.DIR_RAW / "cadastro"
    pc.mkdir(parents=True, exist_ok=True)
    cad.to_csv(pc / "cad_fi.csv", sep=";", index=False, encoding="latin-1")
    # cadastro novo só para parte dos fundos vivos, com outra grafia de classe
    vivos = cad[cad["DT_CANCEL"] == ""].sample(frac=0.5, random_state=1)
    novo = pd.DataFrame({
        "ID_Registro_Fundo": range(len(vivos)), "CNPJ_Classe": vivos["CNPJ_FUNDO"],
        "Denominacao_Social": vivos["DENOM_SOCIAL"],
        "Classificacao": vivos["CLASSE"].str.replace("Fundo de ", "").str.replace("Fundo ", ""),
        "Exclusivo": vivos["FUNDO_EXCLUSIVO"], "Classe_Cotas": vivos["FUNDO_COTAS"]})
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("registro_classe.csv", novo.to_csv(sep=";", index=False).encode("latin-1"))
        z.writestr("registro_fundo.csv", "ID_Registro_Fundo;CNPJ_Fundo\n")
        z.writestr("registro_subclasse.csv", "ID_Registro_Classe;ID_Subclasse\n")
    (pc / "registro_fundo_classe.zip").write_bytes(buf.getvalue())

    pd.DataFrame({"data": DIAS, "cdi_dia": CDI_DIA}).to_csv(C.DIR_RAW / "cdi.csv", index=False)


if __name__ == "__main__":
    df, cad = simular_fundos()
    escrever(df, cad)
    print(f"Dados simulados: {df.cnpj.nunique()} fundos, {len(df):,} linhas diárias em {C.DIR_RAW}")
