"""Etapa 1 - Baixa os dados brutos da CVM e do Banco Central.

Uso:  python src/coleta.py
Arquivos já baixados são pulados (dá para rodar de novo se a conexão cair).
O mês corrente costuma ser reescrito pela CVM; use --forcar-ultimo para rebaixá-lo.
"""
import sys
import time
from datetime import date

import pandas as pd
import requests

import config as C

SESSAO = requests.Session()
SESSAO.headers["User-Agent"] = "estudo-fundos-cdi (projeto educacional)"


def baixar(url, destino, forcar=False, tentativas=3):
    if destino.exists() and not forcar:
        return True
    destino.parent.mkdir(parents=True, exist_ok=True)
    for i in range(tentativas):
        try:
            r = SESSAO.get(url, timeout=120)
            if r.status_code == 404:
                print(f"  não existe (404): {url}")
                return False
            r.raise_for_status()
            tmp = destino.with_suffix(destino.suffix + ".part")
            tmp.write_bytes(r.content)
            tmp.replace(destino)  # replace sobrescreve no Windows; rename não
            print(f"  ok  {destino.name}  ({len(r.content)/1e6:.1f} MB)")
            return True
        except requests.RequestException as e:
            print(f"  erro ({e}); tentativa {i+1}/{tentativas}")
            time.sleep(5 * (i + 1))
    return False


def coletar_informes(forcar_ultimo=False):
    print("Informes diários (cotas):")
    destino = C.DIR_RAW / "inf_diario"
    for ano in range(C.ANO_INI, C.ANO_FIM + 1):
        if ano < 2021:  # a CVM guarda anos antigos num zip anual em /HIST
            baixar(C.URL_INF_HIST.format(ano=ano), destino / f"inf_diario_fi_{ano}.zip")
            continue
        m_ini = C.MES_INI if ano == C.ANO_INI else 1
        m_fim = C.MES_FIM if ano == C.ANO_FIM else 12
        for mes in range(m_ini, m_fim + 1):
            ultimo = (ano, mes) == (C.ANO_FIM, C.MES_FIM)
            baixar(C.URL_INF_MENSAL.format(ano=ano, mes=mes),
                   destino / f"inf_diario_fi_{ano}{mes:02d}.zip",
                   forcar=forcar_ultimo and ultimo)


def coletar_cadastro():
    print("Cadastro de fundos:")
    destino = C.DIR_RAW / "cadastro"
    baixar(C.URL_CAD_LEGADO, destino / "cad_fi.csv", forcar=True)
    baixar(C.URL_CAD_175, destino / "registro_fundo_classe.zip", forcar=True)


def _baixar_cdi_ano(ano, tentativas=6):
    """Um ano por consulta: a API do BC costuma responder 503 a pedidos grandes
    ou quando está sobrecarregada. Tenta de novo esperando cada vez mais."""
    fim = f"31/12/{ano}" if ano < C.ANO_FIM else date.today().strftime("%d/%m/%Y")
    url = C.URL_CDI.format(ini=f"01/01/{ano}", fim=fim)
    for i in range(tentativas):
        try:
            r = SESSAO.get(url, timeout=60, headers={"Accept": "application/json"})
            if r.status_code == 200:
                return pd.DataFrame(r.json())
            motivo = f"HTTP {r.status_code}"
        except (requests.RequestException, ValueError) as e:
            motivo = type(e).__name__
        espera = 10 * (i + 1)
        print(f"  {ano}: {motivo}; tentando de novo em {espera}s ({i+1}/{tentativas})")
        time.sleep(espera)
    return None


def coletar_cdi():
    """Série 12 do SGS: CDI diário, em % ao dia. Cada ano fica salvo num
    arquivo próprio; anos já baixados são pulados ao rodar de novo."""
    print("CDI (BCB/SGS série 12):")
    pasta = C.DIR_RAW / "cdi_anos"
    pasta.mkdir(parents=True, exist_ok=True)
    faltando = []
    for ano in range(C.ANO_INI, C.ANO_FIM + 1):
        arq = pasta / f"cdi_{ano}.csv"
        if arq.exists() and ano < C.ANO_FIM:
            continue
        df = _baixar_cdi_ano(ano)
        if df is None or df.empty:
            faltando.append(ano)
            continue
        df.to_csv(arq, index=False)
        print(f"  ok  {ano}")
        time.sleep(1)  # educação com o servidor do BC
    if faltando:
        print(f"  ATENÇÃO: não foi possível baixar o CDI de {faltando}. "
              "Rode de novo mais tarde; o que já foi baixado fica salvo.")
        return False
    cdi = pd.concat([pd.read_csv(a) for a in sorted(pasta.glob("cdi_*.csv"))],
                    ignore_index=True)
    cdi["data"] = pd.to_datetime(cdi["data"], format="%d/%m/%Y")
    cdi["cdi_dia"] = cdi["valor"].astype(float) / 100
    cdi = cdi[["data", "cdi_dia"]].drop_duplicates("data").sort_values("data")
    cdi.to_csv(C.DIR_RAW / "cdi.csv", index=False)
    print(f"  ok  {len(cdi)} dias, de {cdi.data.min():%d/%m/%Y} a {cdi.data.max():%d/%m/%Y}")
    return True


if __name__ == "__main__":
    # CVM primeiro: se o BC estiver fora do ar, o download pesado não espera por ele
    coletar_cadastro()
    coletar_informes(forcar_ultimo="--forcar-ultimo" in sys.argv)
    if not coletar_cdi():
        sys.exit(1)
    print("Coleta concluída.")
