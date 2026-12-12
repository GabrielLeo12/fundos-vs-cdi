@echo off
chcp 65001 >nul
set PYTHONUTF8=1
cd /d "%~dp0"

echo ============================================
echo  Fundos x CDI - rodando o projeto completo
echo ============================================
echo.

if not exist "src\coleta.py" (
    echo ERRO: coloque este arquivo dentro da pasta do projeto,
    echo ao lado das pastas "src" e "testes".
    pause
    exit /b 1
)

set PY=python
python --version >nul 2>&1
if errorlevel 1 (
    set PY=py
    py --version >nul 2>&1
    if errorlevel 1 (
        echo ERRO: Python nao encontrado.
        echo Instale em https://www.python.org/downloads/
        echo e marque a opcao "Add Python to PATH" no instalador.
        pause
        exit /b 1
    )
)

if not exist ".venv\Scripts\python.exe" (
    echo [1/7] Criando ambiente virtual...
    %PY% -m venv .venv || goto erro
)
set VPY=.venv\Scripts\python.exe

echo [2/7] Instalando bibliotecas...
%VPY% -m pip install --quiet --upgrade pip
%VPY% -m pip install --quiet -r requirements.txt || goto erro

echo [3/7] Baixando dados da CVM e do Banco Central (pode demorar horas)...
%VPY% src\coleta.py || goto erro

echo [4/7] Limpando os dados...
%VPY% src\limpeza.py || goto erro

echo [5/7] Rodando as analises...
%VPY% src\analise.py > resultados_analise.txt 2>&1
if errorlevel 1 (
    type resultados_analise.txt
    goto erro
)
type resultados_analise.txt

echo [6/7] Gerando os graficos...
%VPY% src\graficos.py || goto erro

echo [7/7] Exportando numeros agregados e imagens do portfolio...
%VPY% src\exportar.py || goto erro

echo.
echo ============================================
echo  PRONTO! Os graficos e tabelas estao na pasta "resultados".
echo  O resumo da analise foi salvo em "resultados_analise.txt".
echo  Mande esse arquivo para o Claude.
echo ============================================
start "" "resultados"
pause
exit /b 0

:erro
echo.
echo ============================================
echo  Deu erro. Tire um print desta janela e mande para o Claude.
echo  Para continuar de onde parou, e so rodar este arquivo de novo.
echo ============================================
pause
exit /b 1
