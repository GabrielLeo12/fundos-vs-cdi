"""Etapa 3 - Responde às perguntas do estudo.

Uso:  python src/analise.py
Saídas (CSV) em resultados/.

Pergunta central: dos fundos que existiam no INÍCIO de uma janela, quantos
renderam mais que o CDI até o fim dela, ou até o mês em que deixaram de existir?

Detalhes de método:
  - A cota já é líquida das taxas de administração e performance, mas é BRUTA
    de imposto de renda. O CDI também é bruto. Comparação justa: bruto x bruto.
  - Fundos que fecharam no meio da janela entram com o retorno até o último mês
    em que reportaram, comparado ao CDI do mesmo período.
  - "Só sobreviventes" é o número que você veria num ranking feito hoje, que
    só mostra fundos vivos. A diferença para "todos" é o viés de sobrevivência.
"""
import numpy as np
import pandas as pd

import config as C


def carregar():
    painel = pd.read_parquet(C.DIR_PROC / "painel.parquet")
    cad = pd.read_parquet(C.DIR_PROC / "cadastro.parquet")
    cdi = pd.read_parquet(C.DIR_PROC / "cdi.parquet").sort_values("data")
    painel = painel.merge(cad, on="cnpj", how="left")
    painel["classe"] = painel["classe"].fillna("Sem cadastro")
    return painel, cdi


class FatorCDI:
    """Fator acumulado do CDI entre duas datas de cota.

    A taxa DI do dia D rende de D até o dia útil seguinte. A cota da data D já
    incorpora o rendimento até D. Então, entre as cotas de D0 e D1, contam as
    taxas dos dias D0 <= dia < D1: F(D1) / F(D0), com F(t) = prod_{s < t} (1 + r_s).
    """

    def __init__(self, cdi):
        self.datas = cdi["data"].values
        self.F = np.concatenate([[1.0], np.cumprod(1 + cdi["cdi_dia"].values)])

    def __call__(self, d0, d1):
        i0 = np.searchsorted(self.datas, np.asarray(d0, dtype="datetime64[ns]"), side="left")
        i1 = np.searchsorted(self.datas, np.asarray(d1, dtype="datetime64[ns]"), side="left")
        return self.F[i1] / self.F[i0]


def universo(painel, mes_ini, filtrar_tamanho=True):
    """Fundos elegíveis no início da janela."""
    u = painel[painel["mes"] == pd.Period(mes_ini, "M")]
    u = u[u["classe"].isin(C.CLASSES)]
    if filtrar_tamanho:
        u = u[(u["cotistas"] >= C.MIN_COTISTAS) & (u["pl"] >= C.MIN_PL)]
    if C.EXCLUIR_EXCLUSIVOS:
        u = u[~u["exclusivo"].fillna(False).astype(bool)]
    if C.EXCLUIR_FIC:
        u = u[~u["fic"].fillna(False).astype(bool)]
    return u


def resultado_janela(painel, fator_cdi, mes_ini, mes_fim, filtrar_tamanho=True):
    """Uma linha por fundo do universo inicial, com retorno, CDI e status."""
    p_ini, p_fim = pd.Period(mes_ini, "M"), pd.Period(mes_fim, "M")
    u = universo(painel, mes_ini, filtrar_tamanho)
    ini = u.set_index("cnpj")[["data", "indice", "classe", "nome", "taxa_adm"]]

    dentro = painel[painel["cnpj"].isin(ini.index)
                    & (painel["mes"] > p_ini) & (painel["mes"] <= p_fim)]
    com_erro = dentro.loc[dentro["erro_cota"], "cnpj"].unique()
    fim = dentro.sort_values("mes").groupby("cnpj").last()[["mes", "data", "indice"]]

    r = ini.join(fim.rename(columns={"data": "data_fim", "indice": "indice_fim"}), how="left")
    # fundo sem nenhum mês depois do início: fechou logo; retorno zero
    r["mes"] = r["mes"].fillna(p_ini)
    r["data_fim"] = r["data_fim"].fillna(r["data"])
    r["indice_fim"] = r["indice_fim"].fillna(r["indice"])
    r = r.drop(index=[c for c in com_erro if c in r.index])

    r["vivo"] = r["mes"] == p_fim
    r["ret_fundo"] = r["indice_fim"] / r["indice"] - 1
    r["ret_cdi"] = fator_cdi(r["data"].values, r["data_fim"].values) - 1
    r["anos"] = (r["data_fim"] - r["data"]).dt.days / 365.25
    r["bate_cdi"] = r["ret_fundo"] > r["ret_cdi"]
    # retorno em % do CDI, a métrica que o mercado usa ("rendeu 92% do CDI")
    r["pct_do_cdi"] = np.where(r["ret_cdi"] > 0, r["ret_fundo"] / r["ret_cdi"], np.nan)
    with np.errstate(invalid="ignore", divide="ignore"):
        r["excesso_aa"] = np.where(
            r["anos"] > 0.25,
            ((1 + r["ret_fundo"]) / (1 + r["ret_cdi"])) ** (1 / r["anos"]) - 1,
            np.nan)
    r["janela"] = f"{mes_ini} a {mes_fim}"
    r["n_excluidos_erro"] = len(com_erro)
    return r.reset_index()


def resumo(r):
    def agg(g):
        viv = g[g["vivo"]]
        return pd.Series({
            "fundos_no_inicio": len(g),
            "fecharam_no_periodo": int((~g["vivo"]).sum()),
            "pct_fecharam": (~g["vivo"]).mean(),
            "pct_bate_cdi_so_sobreviventes": viv["bate_cdi"].mean(),
            "pct_bate_cdi_todos": g["bate_cdi"].mean(),
            "mediana_pct_do_cdi_sobreviventes": viv["pct_do_cdi"].median(),
            "mediana_pct_do_cdi_fechados": g.loc[~g["vivo"], "pct_do_cdi"].median(),
        })
    por_classe = r.groupby("classe").apply(agg, include_groups=False)
    por_classe.loc["Todas"] = agg(r)
    por_classe["vies_sobrevivencia_pp"] = 100 * (
        por_classe["pct_bate_cdi_so_sobreviventes"] - por_classe["pct_bate_cdi_todos"])
    return por_classe


def curva_sobrevivencia(painel, mes_ini):
    """% da safra inicial que ainda reportava cota em cada mês seguinte."""
    u = universo(painel, mes_ini)
    ultimo = painel[painel["cnpj"].isin(u["cnpj"])].groupby("cnpj")["mes"].max()
    ultimo = u.set_index("cnpj")["classe"].to_frame().join(ultimo.rename("ultimo_mes"))
    meses = pd.period_range(mes_ini, painel["mes"].max(), freq="M")
    linhas = []
    for classe, g in list(ultimo.groupby("classe")) + [("Todas", ultimo)]:
        for m in meses:
            linhas.append({"classe": classe, "mes": str(m),
                           "pct_vivos": (g["ultimo_mes"] >= m).mean(), "n_safra": len(g)})
    return pd.DataFrame(linhas)


def persistencia(painel, fator_cdi):
    """Quem foi top 25% num período continua no topo no período seguinte?"""
    a, b, c = C.PERSISTENCIA
    p1 = resultado_janela(painel, fator_cdi, a, b)
    p1 = p1[p1["vivo"]].copy()
    p1["quartil_p1"] = p1.groupby("classe")["excesso_aa"].transform(
        lambda s: pd.qcut(s.rank(method="first"), 4, labels=["Q4 (pior)", "Q3", "Q2", "Q1 (melhor)"]))

    p2 = resultado_janela_lista(painel, fator_cdi, p1["cnpj"], b, c)
    p2v = p2[p2["vivo"]].copy()
    p2v["quartil_p2"] = p2v.groupby("classe")["excesso_aa"].transform(
        lambda s: pd.qcut(s.rank(method="first"), 4, labels=["Q4 (pior)", "Q3", "Q2", "Q1 (melhor)"]))
    m = p1[["cnpj", "classe", "quartil_p1"]].merge(
        p2v[["cnpj", "quartil_p2"]], on="cnpj", how="left")
    m["quartil_p2"] = m["quartil_p2"].astype(object).fillna("Fechou ou sem dado")
    ordem_lin = ["Q1 (melhor)", "Q2", "Q3", "Q4 (pior)"]
    ordem_col = ordem_lin + ["Fechou ou sem dado"]
    tab = pd.crosstab(m["quartil_p1"], m["quartil_p2"], normalize="index")
    return tab.reindex(index=ordem_lin, columns=ordem_col).fillna(0), len(m)


def resultado_janela_lista(painel, fator_cdi, cnpjs, mes_ini, mes_fim):
    """Como resultado_janela, mas para uma lista fixa de fundos. Não refiltra
    por tamanho, para não excluir quem encolheu no caminho."""
    sub = painel[painel["cnpj"].isin(set(cnpjs))]
    return resultado_janela(sub, fator_cdi, mes_ini, mes_fim, filtrar_tamanho=False)


def taxa_vs_desempenho(r):
    """Fundos mais caros entregam mais? Usa os sobreviventes da janela longa.

    A taxa só existe no cadastro antigo da CVM, que hoje cobre quase só fundos
    que não migraram para a RCVM 175. Se poucos sobreviventes tiverem a taxa,
    a análise é pulada: com essa cobertura o resultado seria enviesado."""
    viv = r[r["vivo"] & r["excesso_aa"].notna()]
    cobertura = viv["taxa_adm"].notna().mean() if len(viv) else 0
    if cobertura < 0.5:
        print(f"  taxa de administração disponível para só {cobertura:.0%} dos "
              "sobreviventes; análise de taxa pulada.")
        return viv.iloc[0:0], pd.DataFrame()
    d = viv[viv["taxa_adm"].notna()].copy()
    d["faixa_taxa"] = pd.cut(d["taxa_adm"], [-0.01, 0.5, 1.0, 1.5, 2.0, 100],
                             labels=["até 0,5%", "0,5-1%", "1-1,5%", "1,5-2%", "acima de 2%"])
    tab = d.groupby(["classe", "faixa_taxa"], observed=True)["excesso_aa"].agg(["median", "count"])
    tab["spearman_classe"] = tab.index.get_level_values(0).map(
        d.groupby("classe").apply(lambda g: g["taxa_adm"].corr(g["excesso_aa"], method="spearman"),
                                  include_groups=False))
    return d, tab


if __name__ == "__main__":
    C.DIR_RESULT.mkdir(parents=True, exist_ok=True)
    painel, cdi = carregar()
    fator = FatorCDI(cdi)

    todos = []
    for ini, fim in C.JANELAS:
        r = resultado_janela(painel, fator, ini, fim)
        todos.append(r)
        res = resumo(r)
        res.to_csv(C.DIR_RESULT / f"resumo_{ini}_{fim}.csv")
        print(f"\n=== Janela {ini} a {fim} "
              f"(excluídos por erro de cota: {r['n_excluidos_erro'].iloc[0] if len(r) else 0}) ===")
        print(res[["fundos_no_inicio", "pct_fecharam", "pct_bate_cdi_so_sobreviventes",
                   "pct_bate_cdi_todos", "vies_sobrevivencia_pp"]].round(3).to_string())
    pd.concat(todos).to_csv(C.DIR_RESULT / "fundos_por_janela.csv", index=False)

    curva_sobrevivencia(painel, C.JANELAS[0][0]).to_csv(
        C.DIR_RESULT / "curva_sobrevivencia.csv", index=False)

    tab, n = persistencia(painel, fator)
    tab.to_csv(C.DIR_RESULT / "persistencia.csv")
    print(f"\n=== Persistência {C.PERSISTENCIA} ({n} fundos) ===")
    print(tab.round(2).to_string())

    longa = max(todos, key=lambda r: r["anos"].max() if len(r) else 0)
    d, tab_taxa = taxa_vs_desempenho(longa)
    d.to_csv(C.DIR_RESULT / "taxa_vs_desempenho.csv", index=False)
    tab_taxa.to_csv(C.DIR_RESULT / "taxa_vs_desempenho_resumo.csv")
    print("\n=== Taxa de administração x excesso sobre o CDI (a.a.) ===")
    print(tab_taxa.round(4).to_string())
    print("\nAnálise concluída. Resultados em resultados/")
