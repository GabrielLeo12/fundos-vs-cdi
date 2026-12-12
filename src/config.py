"""Configurações do projeto. Ajuste aqui antes de rodar."""
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
DIR_RAW = RAIZ / "dados" / "raw"            # arquivos baixados, sem mexer
DIR_PROC = RAIZ / "dados" / "processado"    # painel limpo (parquet)
DIR_RESULT = RAIZ / "resultados"            # tabelas (csv) e gráficos (png)

# Período de coleta (ano/mês inicial e final, inclusive)
ANO_INI, MES_INI = 2014, 1
ANO_FIM, MES_FIM = 2026, 11

# Janelas de análise: (mês de início, mês de fim). Use meses fechados com dados.
JANELAS = [
    ("2016-12", "2021-12"),  # 5 anos
    ("2019-12", "2024-12"),  # 5 anos
    ("2016-12", "2026-11"),  # ~10 anos
]

# Persistência: dois períodos seguidos, sem sobreposição
PERSISTENCIA = ("2017-12", "2020-12", "2023-12")

# Filtros de universo, aplicados no INÍCIO de cada janela.
# Fundos master (que só recebem dinheiro de FICs) costumam ter pouquíssimos
# cotistas; o filtro de cotistas tira a maioria deles e evita dupla contagem.
MIN_COTISTAS = 100
MIN_PL = 10_000_000          # patrimônio líquido mínimo, em R$
EXCLUIR_EXCLUSIVOS = True    # fundos exclusivos (um único investidor)
EXCLUIR_FIC = False          # True = analisa só fundos que não são FIC

# Um fundo é considerado "vivo" no fim da janela se reportou cota no último mês.
# Retorno mensal acima disso (em módulo, log) é tratado como erro de cota.
LIMITE_SALTO_LOG = 1.1       # ~ +200% ou -67% em um mês

CLASSES = ["Renda Fixa", "Multimercado", "Ações"]

# URLs oficiais
URL_INF_MENSAL = "https://dados.cvm.gov.br/dados/FI/DOC/INF_DIARIO/DADOS/inf_diario_fi_{ano}{mes:02d}.zip"
URL_INF_HIST = "https://dados.cvm.gov.br/dados/FI/DOC/INF_DIARIO/DADOS/HIST/inf_diario_fi_{ano}.zip"
URL_CAD_LEGADO = "https://dados.cvm.gov.br/dados/FI/CAD/DADOS/cad_fi.csv"
URL_CAD_175 = "https://dados.cvm.gov.br/dados/FI/CAD/DADOS/registro_fundo_classe.zip"
URL_CDI = ("https://api.bcb.gov.br/dados/serie/bcdata.sgs.12/dados"
           "?formato=json&dataInicial={ini}&dataFinal={fim}")
