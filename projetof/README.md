# Projeto Solar

**Autor:** Samuel de Souza Pereira
**Disciplina:** CPE, Profa. Claudia Abbas

## Descrição
Mostra a evolução da capacidade solar instalada (GW) e do preço dos módulos fotovoltaicos (dados do Our World in Data) e calcula a viabilidade de instalar painéis em casa (potência, investimento, economia anual, payback e ganho líquido ano a ano).

- **Recebe:** país/região (botões) e dados de consumo, tarifa, custo por kWp, horas de sol e anos.
- **Processa:** baixa os CSVs do OWID com pandas (se a internet falhar, usa `data/*_exemplo.csv`) e faz as contas.
- **Apresenta:** página web com gráficos e cartões de resultado.

## Requisitos
- Python 3.13.14
- Git
- Navegador com internet 
- Testado em:  Windows 11, Python 3.13.14
- Arquivo principal: `app.py`. Pastas: `templates/`, `static/`, `data/`

## Clonagem
```bash
git clone (https://github.com/2007samuca/Projeto-Calculadora-Solar)
cd REPOSITORIO
```

## Instalação
macOS/Linux:
```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```
Windows (Prompt de Comando):
```bat
py -m venv .venv
.venv\Scripts\activate.bat
python -m pip install -r requirements.txt
```

## Execução
```bash
python app.py
```
Abra no navegador: http://127.0.0.1:5000/

Versão só de terminal: `python solar.py`

**Exemplo de uso:** com os valores padrão (400 kWh, R$ 0,95, R$ 4.500/kWp, 5 h de sol, 25 anos), a página mostra cerca de 3,33 kWp, investimento de R$ 15.000 e payback de aproximadamente 3,3 anos.

## Arquivos e configurações
Não há chaves de API nem variáveis de ambiente. Os CSVs em `data/` são dados de exemplo aproximados, usados só quando não há internet.

## Teste de verificação
Sistema operacional: PREENCHER | Python: PREENCHER | Exemplo executado: PREENCHER
