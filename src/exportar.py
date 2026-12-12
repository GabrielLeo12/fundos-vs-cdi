"""Etapa 5 (opcional) - Exporta os resultados AGREGADOS para o site e as
imagens no estilo do portfólio.

Uso:  python src/exportar.py
Saídas em publicacao/:
  fundos.json              números do dashboard do site (sem nenhum fundo identificado)
  site/*.webp              imagens da página do projeto
  linkedin/*.png           imagens do post

Nada aqui identifica fundos: só contagens, porcentagens e medianas por classe.
"""
import json
import math

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager
import numpy as np
import pandas as pd

import analise as A
import config as C

SAIDA = C.RAIZ / "publicacao"
AZUL, CINZA, TRILHO = "#2a78d6", "#a3a29d", "#edebe5"
FUNDO, TINTA, SUAVE = "#fbfbf9", "#15171a", "#5d6068"
FONTE = "Inter" if any("Inter" in f.name for f in font_manager.fontManager.ttflist) else "DejaVu Sans"
plt.rcParams.update({"font.family": FONTE, "text.color": TINTA, "figure.facecolor": FUNDO})

ORDEM = ["Todas"] + C.CLASSES
QUARTIS = ["Q1 (melhor)", "Q2", "Q3", "Q4 (pior)"]


def pct(x, casas=0):
    """Arredonda meio para cima, igual ao navegador (o Python arredonda 18,5 para 18)."""
    v = math.floor(100 * x * 10 ** casas + 0.5 + 1e-9) / 10 ** casas
    return f"{v:.{casas}f}%".replace(".", ",")


def milhar(n):
    return f"{int(n):,}".replace(",", ".")


# ---------------------------------------------------------------- números
def quartil(s):
    return pd.qcut(s.rank(method="first"), 4, labels=QUARTIS[::-1])


def calcular():
    painel, cdi = A.carregar()
    fator = A.FatorCDI(cdi)
    saida = {"janelas": [], "faixas": [], "persistencia": [], "sobrevivencia": []}

    faixas = [-np.inf, -0.05, -0.03, -0.01, 0, 0.01, 0.03, 0.05, np.inf]
    rot_faixas = ["< −5", "−5 a −3", "−3 a −1", "−1 a 0", "0 a +1", "+1 a +3", "+3 a +5", "> +5"]
    for ini, fim in C.JANELAS:
        r = A.resultado_janela(painel, fator, ini, fim)
        nome = f"{ini[:4]}–{fim[:4]}"
        for classe in ORDEM:
            g = r if classe == "Todas" else r[r["classe"] == classe]
            viv = g[g["vivo"]]
            saida["janelas"].append({
                "janela": nome, "classe": classe, "fundos": int(len(g)),
                "fecharam": int((~g["vivo"]).sum()),
                "pct_fecharam": round(100 * (~g["vivo"]).mean(), 2),
                "pct_bate_todos": round(100 * g["bate_cdi"].mean(), 2),
                "pct_bate_sobreviventes": round(100 * viv["bate_cdi"].mean(), 2),
                "mediana_pct_do_cdi": round(100 * g["pct_do_cdi"].median(), 2),
                "mediana_excesso_aa_pp": round(100 * g["excesso_aa"].median(), 2),
            })
            dist = pd.cut(g["excesso_aa"].dropna(), faixas, labels=rot_faixas).value_counts(normalize=True)
            for f in rot_faixas:
                saida["faixas"].append({"janela": nome, "classe": classe, "faixa": f,
                                        "pct": round(100 * dist.get(f, 0), 2)})

    a, b, c = C.PERSISTENCIA
    p1 = A.resultado_janela(painel, fator, a, b)
    p1 = p1[p1["vivo"]].copy()
    p1["q1"] = p1.groupby("classe")["excesso_aa"].transform(quartil)
    p2 = A.resultado_janela_lista(painel, fator, p1["cnpj"], b, c)
    p2 = p2[p2["vivo"]].copy()
    p2["q2"] = p2.groupby("classe")["excesso_aa"].transform(quartil)
    m = p1[["cnpj", "classe", "q1"]].merge(p2[["cnpj", "q2"]], on="cnpj", how="left")
    m["q2"] = m["q2"].astype(object).fillna("Fechou")
    rank = {q: i for i, q in enumerate(QUARTIS)}
    for classe in ORDEM:
        g = m if classe == "Todas" else m[m["classe"] == classe]
        vivos = g[g["q2"] != "Fechou"]
        rho = vivos["q1"].map(rank).astype(float).corr(vivos["q2"].map(rank).astype(float), method="spearman")
        for q1 in QUARTIS:
            h = g[g["q1"] == q1]
            for q2 in QUARTIS + ["Fechou"]:
                saida["persistencia"].append({
                    "classe": classe, "de": q1, "para": q2, "fundos_de": int(len(h)),
                    "pct": round(100 * (h["q2"] == q2).mean(), 2) if len(h) else 0,
                    "correlacao": round(rho, 2)})
    saida["persistencia_periodos"] = [f"{a[:4]}–{b[:4]}", f"{b[:4]}–{c[:4]}"]

    curva = A.curva_sobrevivencia(painel, C.JANELAS[0][0])
    curva = curva[curva["mes"].str.endswith("-12") | (curva["mes"] == curva["mes"].max())]
    saida["sobrevivencia"] = [{"classe": r.classe, "mes": r.mes, "pct_vivos": round(100 * r.pct_vivos, 2),
                               "safra": int(r.n_safra)} for r in curva.itertuples()]
    saida["cdi_10_anos"] = round(100 * (fator(pd.Timestamp(C.JANELAS[-1][0] + "-30"),
                                                  painel["data"].max()) - 1), 1)
    return saida


# ---------------------------------------------------------------- imagens
def _fig(w, h):
    fig = plt.figure(figsize=(w / 100, h / 100), dpi=100)
    fig.patch.set_facecolor(FUNDO)
    return fig


def _barra(fig, x, y, w, h, v, cor, rotulo, direita=None, tam=26):
    ax = fig.add_axes([x, y, w, h])
    ax.set_xlim(0, 1); ax.set_ylim(0, 1); ax.axis("off")
    ax.add_patch(plt.Rectangle((0, 0), 1, 1, color=TRILHO, lw=0))
    ax.add_patch(plt.Rectangle((0, 0), v, 1, color=cor, lw=0))
    ax.text(v + 0.015, 0.5, rotulo, va="center", ha="left", fontsize=tam, weight="bold", color=TINTA)
    if direita:
        ax.text(0.99, 0.5, direita, va="center", ha="right", fontsize=tam * 0.55, color=SUAVE)


def _jan(d, classe, janela):
    return next(r for r in d["janelas"] if r["classe"] == classe and r["janela"] == janela)


def capa(d, janela, arq, w=1400, h=787):
    fig = _fig(w, h)
    t = _jan(d, "Todas", janela)
    fig.text(0.055, 0.83, "Fundos de investimento que\nrenderam mais que o CDI", fontsize=30,
             color=SUAVE, va="top", linespacing=1.25)
    fig.text(0.05, 0.36, pct(t["pct_bate_todos"] / 100), fontsize=150, weight="bold", color=AZUL)
    fig.text(0.055, 0.27, f"em 10 anos ({janela.replace('–', ' a ')})", fontsize=28, weight="bold")
    fig.text(0.055, 0.135, f"{milhar(t['fundos'])} fundos analisados", fontsize=26, weight="bold")
    fig.text(0.055, 0.08, "Dados abertos da CVM e do Banco Central", fontsize=21, color=SUAVE)
    fig.text(0.56, 0.83, "Por classe", fontsize=28, color=SUAVE, va="top")
    y = 0.64
    for classe in C.CLASSES:
        r = _jan(d, classe, janela)
        fig.text(0.56, y + 0.075, classe, fontsize=26, weight="bold")
        fig.text(0.95, y + 0.075, f"{milhar(r['fundos'])} fundos", fontsize=16, color=SUAVE, ha="right")
        _barra(fig, 0.56, y, 0.39, 0.06, r["pct_bate_todos"] / 100, AZUL,
               pct(r["pct_bate_todos"] / 100))
        y -= 0.2
    fig.savefig(arq, facecolor=FUNDO)
    plt.close(fig)


def retrato_classes(d, janela, arq, w=900, h=1125):
    fig = _fig(w, h)
    fig.text(0.07, 0.94, "Quantos fundos bateram o CDI?", fontsize=29, weight="bold", va="top")
    fig.text(0.07, 0.885, f"% dos fundos de cada classe · {janela.replace('–', ' a ')}",
             fontsize=15, color=SUAVE, va="top")
    y = 0.72
    for classe in ORDEM:
        r = _jan(d, classe, janela)
        fig.text(0.07, y + 0.075, "Todas as classes" if classe == "Todas" else classe,
                 fontsize=21, weight="bold")
        _barra(fig, 0.07, y + 0.018, 0.86, 0.05, r["pct_bate_todos"] / 100, AZUL,
               pct(r["pct_bate_todos"] / 100), "todos os fundos", tam=21)
        _barra(fig, 0.07, y - 0.04, 0.86, 0.05, r["pct_bate_sobreviventes"] / 100, CINZA,
               pct(r["pct_bate_sobreviventes"] / 100), "só os que sobreviveram", tam=21)
        y -= 0.175
    fig.text(0.07, 0.03, "Fonte: CVM (informes diários) e Banco Central (CDI) · Análise: Gabriel Leonardelli",
             fontsize=12, color=SUAVE)
    fig.savefig(arq, facecolor=FUNDO)
    plt.close(fig)


def retrato_persistencia(d, arq, w=900, h=1125):
    p1, p2 = d["persistencia_periodos"]
    fig = _fig(w, h)
    fig.text(0.07, 0.94, "O que aconteceu com os 25%\nmelhores fundos?", fontsize=29, weight="bold",
             va="top", linespacing=1.2)
    fig.text(0.07, 0.835, f"Fundos no top 25% da sua classe em {p1}:\nonde estavam em {p2}",
             fontsize=15, color=SUAVE, va="top", linespacing=1.4)
    y = 0.64
    for classe in ORDEM:
        sub = {r["para"]: r["pct"] for r in d["persistencia"] if r["classe"] == classe and r["de"] == "Q1 (melhor)"}
        n = next(r["fundos_de"] for r in d["persistencia"] if r["classe"] == classe and r["de"] == "Q1 (melhor)")
        fig.text(0.07, y + 0.075, ("Todas as classes" if classe == "Todas" else classe) + f"  ·  {n} fundos",
                 fontsize=19, weight="bold")
        _barra(fig, 0.07, y + 0.018, 0.86, 0.05, sub["Q1 (melhor)"] / 100, AZUL,
               pct(sub["Q1 (melhor)"] / 100), "seguiram no top 25%", tam=21)
        _barra(fig, 0.07, y - 0.04, 0.86, 0.05, sub["Q4 (pior)"] / 100, CINZA,
               pct(sub["Q4 (pior)"] / 100), "caíram para os 25% piores", tam=21)
        y -= 0.165
    fig.text(0.07, 0.03, "Quartis de retorno acima do CDI ao ano, dentro de cada classe · Fonte: CVM e Banco Central",
             fontsize=12, color=SUAVE)
    fig.savefig(arq, facecolor=FUNDO)
    plt.close(fig)


def retrato_sobrevivencia(d, arq, w=900, h=1125):
    fig = _fig(w, h)
    fig.text(0.07, 0.94, "Quantos fundos continuaram\nabertos?", fontsize=29, weight="bold",
             va="top", linespacing=1.2)
    s = pd.DataFrame(d["sobrevivencia"])
    fig.text(0.07, 0.835, f"% dos fundos de dez/{s['mes'].min()[:4]} que ainda existiam em cada ano",
             fontsize=15, color=SUAVE, va="top")
    ax = fig.add_axes([0.1, 0.12, 0.62, 0.66])
    ax.set_facecolor(FUNDO)
    cores = {"Todas": AZUL, "Renda Fixa": "#8fb8ea", "Multimercado": CINZA, "Ações": "#5d6068"}
    fins = []
    for classe in ORDEM:
        g = s[s["classe"] == classe]
        x = pd.PeriodIndex(g["mes"], freq="M").to_timestamp()
        ax.plot(x, g["pct_vivos"], color=cores[classe], lw=3.2 if classe == "Todas" else 2)
        fins.append([classe, x[-1], g["pct_vivos"].iloc[-1], cores[classe]])
    fins.sort(key=lambda f: f[2])
    ult = -99
    for classe, xm, yv, cor in fins:
        yt = max(yv, ult + 4.2)
        ax.annotate(f"{'Todas' if classe == 'Todas' else classe}  {pct(yv / 100)}", (xm, yt),
                    xytext=(8, 0), textcoords="offset points", va="center", fontsize=15,
                    weight="bold" if classe == "Todas" else "normal", annotation_clip=False)
        ult = yt
    ax.set_ylim(50, 101)
    ax.set_xlim(right=x[-1] + pd.Timedelta(days=60))
    ax.yaxis.set_major_formatter(lambda v, _: f"{v:.0f}%")
    for sp in ["top", "right"]:
        ax.spines[sp].set_visible(False)
    for sp in ["left", "bottom"]:
        ax.spines[sp].set_color("#c9c7c0")
    ax.tick_params(colors=SUAVE, labelsize=13)
    ax.grid(axis="y", color=TRILHO)
    fig.text(0.07, 0.03, "Fechar inclui incorporação a outro fundo · Fonte: CVM", fontsize=12, color=SUAVE)
    fig.savefig(arq, facecolor=FUNDO)
    plt.close(fig)


def linkedin_dashboard(d, janela, arq, w=1080, h=1350):
    """Imagem principal do post: KPIs em cartões + barras, como um dashboard."""
    t = _jan(d, "Todas", janela)
    top = {r["para"]: r["pct"] for r in d["persistencia"] if r["classe"] == "Todas" and r["de"] == "Q1 (melhor)"}
    fig = _fig(w, h)
    fig.text(0.07, 0.955, "FUNDOS × CDI  ·  10 ANOS", fontsize=17, weight="bold", color=AZUL, va="top")
    fig.text(0.07, 0.915, f"Só {pct(t['pct_bate_todos'] / 100)} dos fundos de\ninvestimento bateram\no CDI", fontsize=42, weight="bold",
             va="top", linespacing=1.12)
    kpis = [(milhar(t["fundos"]), "fundos acompanhados\nde 2016 a 2026"),
            (pct(t["mediana_pct_do_cdi"] / 100), "do CDI: o que o fundo\ntípico (mediana) rendeu"),
            (pct(t["pct_fecharam"] / 100), "fecharam no\ncaminho"),
            (pct(top["Q1 (melhor)"] / 100), "dos melhores seguiram\nno topo depois")]
    for i, (v, s) in enumerate(kpis):
        x = 0.07 + (i % 2) * 0.44
        y = 0.565 - (i // 2) * 0.15
        ax = fig.add_axes([x, y, 0.42, 0.135]); ax.axis("off")
        ax.add_patch(plt.Rectangle((0, 0), 1, 1, color="white", ec="#e3e1da", lw=1.5,
                                   transform=ax.transAxes))
        ax.text(0.07, 0.62, v, fontsize=40, weight="bold", color=TINTA,
                va="center", transform=ax.transAxes)
        ax.text(0.07, 0.24, s, fontsize=14, color=SUAVE, va="center", transform=ax.transAxes, linespacing=1.3)
    fig.text(0.07, 0.37, "Bateram o CDI, por classe", fontsize=21, weight="bold")
    y = 0.29
    for classe in C.CLASSES:
        r = _jan(d, classe, janela)
        fig.text(0.07, y + 0.012, classe, fontsize=19, va="bottom")
        _barra(fig, 0.33, y, 0.6, 0.045, r["pct_bate_todos"] / 100, AZUL,
               pct(r["pct_bate_todos"] / 100), tam=22)
        y -= 0.075
    fig.text(0.07, 0.05, "Dados abertos: CVM e Banco Central  ·  Análise: Gabriel Leonardelli, analista de dados",
             fontsize=13, color=SUAVE)
    fig.text(0.07, 0.022, "Projeto completo em gabrielleo.com.br", fontsize=13, weight="bold", color=AZUL)
    fig.savefig(arq, facecolor=FUNDO)
    plt.close(fig)


def linkedin_persistencia(d, arq, w=1080, h=1350):
    p1, p2 = d["persistencia_periodos"]
    fig = _fig(w, h)
    fig.text(0.07, 0.955, "E O RANKING DE QUEM FOI BEM?", fontsize=17, weight="bold", color=AZUL, va="top")
    fig.text(0.07, 0.915, "O topo de ontem\nvirou o fundo de hoje", fontsize=46, weight="bold",
             va="top", linespacing=1.12)
    fig.text(0.07, 0.765, f"Fundos no top 25% da sua classe em {p1}: onde estavam em {p2}",
             fontsize=17, color=SUAVE, va="top")
    y = 0.6
    for classe in ORDEM:
        sub = {r["para"]: r["pct"] for r in d["persistencia"] if r["classe"] == classe and r["de"] == "Q1 (melhor)"}
        fig.text(0.07, y + 0.07, "Todas as classes" if classe == "Todas" else classe, fontsize=21, weight="bold")
        _barra(fig, 0.07, y + 0.017, 0.86, 0.045, sub["Q1 (melhor)"] / 100, AZUL,
               pct(sub["Q1 (melhor)"] / 100), "seguiram no top 25%", tam=21)
        _barra(fig, 0.07, y - 0.035, 0.86, 0.045, sub["Q4 (pior)"] / 100, CINZA,
               pct(sub["Q4 (pior)"] / 100), "caíram para os 25% piores", tam=21)
        y -= 0.148
    fig.text(0.07, 0.05, "Quartis de retorno acima do CDI, dentro de cada classe  ·  Fonte: CVM e Banco Central",
             fontsize=13, color=SUAVE)
    fig.text(0.07, 0.022, "Projeto completo em gabrielleo.com.br", fontsize=13, weight="bold", color=AZUL)
    fig.savefig(arq, facecolor=FUNDO)
    plt.close(fig)


if __name__ == "__main__":
    (SAIDA / "site").mkdir(parents=True, exist_ok=True)
    (SAIDA / "linkedin").mkdir(parents=True, exist_ok=True)
    d = calcular()
    (SAIDA / "fundos.json").write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")
    longa = f"{C.JANELAS[-1][0][:4]}–{C.JANELAS[-1][1][:4]}"
    capa(d, longa, SAIDA / "site" / "fundos-capa.webp")
    retrato_classes(d, longa, SAIDA / "site" / "fundos-classes.webp")
    retrato_persistencia(d, SAIDA / "site" / "fundos-persistencia.webp")
    retrato_sobrevivencia(d, SAIDA / "site" / "fundos-sobrevivencia.webp")
    linkedin_dashboard(d, longa, SAIDA / "linkedin" / "1-dashboard.png")
    linkedin_persistencia(d, SAIDA / "linkedin" / "2-persistencia.png")
    print(f"Exportado para {SAIDA}")
