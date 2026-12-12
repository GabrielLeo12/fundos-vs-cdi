"""Etapa 4 - Gráficos para o post (PNG 1200x1200, bom para o LinkedIn).

Uso:  python src/graficos.py
"""
import matplotlib
matplotlib.use("Agg")
import matplotlib.dates as mdates
import matplotlib.pyplot as plt
from matplotlib.colors import LinearSegmentedColormap
import textwrap

import pandas as pd

import config as C

# paleta validada (azul, laranja, verde-água) e tintas de texto/eixo
AZUL, LARANJA, AQUA = "#257de0", "#f47230", "#00b894"
TXT, TXT2, GRADE, EIXO = "#191919", "#666666", "#e7e7e7", "#c2c2c2"
CORES_CLASSE = {"Renda Fixa": AZUL, "Multimercado": LARANJA, "Ações": AQUA}

plt.rcParams.update({
    "font.family": "DejaVu Sans", "font.size": 13, "text.color": TXT,
    "axes.edgecolor": EIXO, "axes.labelcolor": TXT2, "xtick.color": TXT2,
    "ytick.color": TXT2, "axes.spines.top": False, "axes.spines.right": False,
    "axes.grid": True, "grid.color": GRADE, "grid.linewidth": 0.8,
    "axes.axisbelow": True, "figure.facecolor": "white",
})


def _quebrar(txt, largura):
    return "\n".join(textwrap.fill(p, largura) for p in txt.split("\n"))


def _titulo(fig, titulo, subtitulo, fonte):
    fig.text(0.06, 0.95, titulo, fontsize=20, weight="bold", ha="left", va="top")
    fig.text(0.06, 0.895, _quebrar(subtitulo, 66), fontsize=13, color=TXT2, ha="left", va="top")
    fig.text(0.06, 0.02, _quebrar(fonte, 100), fontsize=10, color=TXT2, ha="left", va="bottom")


def _mes(m):
    p = pd.Period(m, "M")
    return f"{p.month:02d}/{p.year}"


def _pct(x):
    return f"{100 * x:.0f}%".replace(".", ",")


def grafico_bate_cdi():
    ini, fim = max(C.JANELAS, key=lambda j: (pd.Period(j[1], "M") - pd.Period(j[0], "M")).n)
    res = pd.read_csv(C.DIR_RESULT / f"resumo_{ini}_{fim}.csv", index_col=0)
    classes = [c for c in C.CLASSES + ["Todas"] if c in res.index]
    res = res.loc[classes]

    fig, ax = plt.subplots(figsize=(8, 8), dpi=150)
    fig.subplots_adjust(top=0.72, bottom=0.14, left=0.1, right=0.96)
    x = range(len(classes))
    w = 0.38
    b1 = ax.bar([i - w / 2 - 0.01 for i in x], res["pct_bate_cdi_so_sobreviventes"], w,
                color=LARANJA, label="Só fundos que sobreviveram")
    b2 = ax.bar([i + w / 2 + 0.01 for i in x], res["pct_bate_cdi_todos"], w,
                color=AZUL, label="Todos os fundos (inclui os que fecharam)")
    for barras in (b1, b2):
        for r in barras:
            ax.text(r.get_x() + r.get_width() / 2, r.get_height() + 0.012,
                    _pct(r.get_height()), ha="center", va="bottom", fontsize=12, color=TXT)
    ax.set_xticks(list(x), classes)
    ax.set_ylim(0, max(1e-9, res[["pct_bate_cdi_so_sobreviventes", "pct_bate_cdi_todos"]].max().max()) * 1.2)
    ax.yaxis.set_major_formatter(lambda v, _: _pct(v))
    ax.grid(axis="x", visible=False)
    ax.legend(loc="upper left", frameon=False, fontsize=11, bbox_to_anchor=(0, 1.08), ncol=1)
    todas = res.loc["Todas"] if "Todas" in res.index else res.iloc[-1]
    so_viv, todos = todas["pct_bate_cdi_so_sobreviventes"], todas["pct_bate_cdi_todos"]
    if round(100 * so_viv) == round(100 * todos):
        comp = "Olhando só os sobreviventes, o número é praticamente o mesmo."
    else:
        verbo = "sobe" if so_viv > todos else "cai"
        comp = f"Olhando só os sobreviventes, o número {verbo} para {_pct(so_viv)}."
    _titulo(fig, f"Só {_pct(todos)} dos fundos bateram o CDI",
            f"Fundos existentes em {_mes(ini)}, acompanhados até {_mes(fim)} "
            f"ou até fecharem. {comp}",
            "Fonte: CVM (informes diários) e Banco Central (CDI). Retornos brutos de IR. "
            "Não é recomendação de investimento.")
    fig.savefig(C.DIR_RESULT / "1_bate_cdi.png")
    plt.close(fig)


def grafico_sobrevivencia():
    d = pd.read_csv(C.DIR_RESULT / "curva_sobrevivencia.csv")
    d["mes"] = pd.PeriodIndex(d["mes"], freq="M").to_timestamp()
    fig, ax = plt.subplots(figsize=(8, 8), dpi=150)
    fig.subplots_adjust(top=0.8, bottom=0.12, left=0.1, right=0.74)
    finais = {}
    for classe, cor in CORES_CLASSE.items():
        g = d[d["classe"] == classe]
        if g.empty:
            continue
        ax.plot(g["mes"], g["pct_vivos"], color=cor, linewidth=2, label=classe)
        finais[classe] = (g["mes"].iloc[-1], g["pct_vivos"].iloc[-1], cor)
    # rótulos diretos no fim das linhas, afastados se ficarem perto demais
    pos = sorted(finais.items(), key=lambda kv: kv[1][1])
    ultimo_y = -1
    for classe, (xm, y, cor) in pos:
        y_txt = max(y, ultimo_y + 0.05)
        ax.annotate(f"{classe}  {_pct(y)}", (xm, y_txt), xytext=(8, 0),
                    textcoords="offset points", va="center", fontsize=12,
                    color=TXT, annotation_clip=False)
        ultimo_y = y_txt
    ax.set_ylim(0, 1.02)
    ax.yaxis.set_major_formatter(lambda v, _: _pct(v))
    ax.xaxis.set_major_locator(mdates.YearLocator(2))
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%Y"))
    todas = d[d["classe"] == "Todas"]
    fim_pct = todas["pct_vivos"].iloc[-1] if len(todas) else float("nan")
    safra = d["mes"].min().strftime("%m/%Y")
    _titulo(fig, f"{_pct(1 - fim_pct)} dos fundos de {safra[-4:]} já fecharam",
            f"Porcentagem dos fundos existentes em {safra} que continuavam reportando cota.",
            "Fonte: CVM (informes diários). Fechamento inclui incorporações a outros fundos.")
    fig.savefig(C.DIR_RESULT / "2_sobrevivencia.png")
    plt.close(fig)


def grafico_persistencia():
    t = pd.read_csv(C.DIR_RESULT / "persistencia.csv", index_col=0)
    a, b, c = C.PERSISTENCIA
    cmap = LinearSegmentedColormap.from_list("azul", ["#ffffff", "#cce3fd", "#6aabf1", "#2370cd", "#0e3d7e"])
    fig, ax = plt.subplots(figsize=(8, 8), dpi=150)
    fig.subplots_adjust(top=0.76, bottom=0.2, left=0.2, right=0.97)
    ax.imshow(t.values, cmap=cmap, vmin=0, vmax=max(0.5, t.values.max()), aspect="auto")
    ax.grid(False)
    for s in ax.spines.values():
        s.set_visible(False)
    ax.set_xticks(range(t.shape[1]), [c_.replace(" ou sem dado", "") for c_ in t.columns],
                  rotation=0, fontsize=11)
    ax.set_yticks(range(t.shape[0]), t.index)
    ax.set_xlabel(f"Quartil em {b[:4]}-{c[:4]}")
    ax.set_ylabel(f"Quartil em {a[:4]}-{b[:4]}")
    ax.xaxis.set_label_position("top")
    ax.xaxis.tick_top()
    for i in range(t.shape[0]):
        for j in range(t.shape[1]):
            v = t.values[i, j]
            ax.text(j, i, _pct(v), ha="center", va="center", fontsize=13,
                    color="white" if v > 0.3 else TXT)
    top = t.loc["Q1 (melhor)", "Q1 (melhor)"] if "Q1 (melhor)" in t.index else float("nan")
    _titulo(fig, f"Só {_pct(top)} dos melhores continuaram no topo",
            "Linha: posição no primeiro período, dentro da classe.\nColuna: posição no período seguinte.",
            "Fonte: CVM e Banco Central. Quartis de retorno acima do CDI, ao ano.")
    fig.savefig(C.DIR_RESULT / "3_persistencia.png")
    plt.close(fig)


def grafico_taxa():
    arq = C.DIR_RESULT / "taxa_vs_desempenho_resumo.csv"
    t = pd.read_csv(arq)
    if t.empty:
        print("  sem dados de taxa; gráfico 4 pulado")
        return
    classes = [c for c in C.CLASSES if c in set(t["classe"])]
    fig, axes = plt.subplots(1, len(classes), figsize=(8, 8), dpi=150, sharey=True)
    axes = [axes] if len(classes) == 1 else axes
    fig.subplots_adjust(top=0.78, bottom=0.2, left=0.12, right=0.97, wspace=0.12)
    for ax, classe in zip(axes, classes):
        g = t[t["classe"] == classe]
        ax.bar(range(len(g)), g["median"], color=CORES_CLASSE[classe], width=0.7)
        ax.axhline(0, color=EIXO, linewidth=1)
        ax.set_xticks(range(len(g)), g["faixa_taxa"], rotation=90, fontsize=10)
        ax.set_title(classe, fontsize=13, color=TXT)
        ax.grid(axis="x", visible=False)
    axes[0].yaxis.set_major_formatter(lambda v, _: f"{100 * v:+.1f}".replace(".", ",") + " p.p.")
    axes[0].set_ylabel("Mediana do retorno acima do CDI, ao ano")
    _titulo(fig, "Taxa de administração x desempenho",
            "Fundos sobreviventes agrupados pela taxa de administração.",
            "Fonte: CVM e Banco Central. Taxa do cadastro da CVM; retorno já líquido de taxas.")
    fig.savefig(C.DIR_RESULT / "4_taxa.png")
    plt.close(fig)


if __name__ == "__main__":
    grafico_bate_cdi()
    grafico_sobrevivencia()
    grafico_persistencia()
    grafico_taxa()
    print("Gráficos salvos em resultados/")
