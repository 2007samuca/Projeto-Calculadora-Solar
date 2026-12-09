import os
import pandas as pd

# URLs oficiais do Our World in Data (OWID) no formato CSV.
# Usamos o endpoint /grapher/...csv porque entrega tabela estruturada pronta para o pandas.
URL_CAPACIDADE = (
    "https://ourworldindata.org/grapher/installed-solar-pv-capacity.csv"
    "?v=1&csvType=full&useColumnShortNames=false"
)
URL_PRECO = "https://ourworldindata.org/grapher/solar-pv-prices.csv"

# Cabeçalho HTTP simulando um navegador comum.
# Alguns servidores bloqueiam requisições padrão do Python/urllib por falta de User-Agent.
CABECALHO = {"User-Agent": "Mozilla/5.0"}

# Calcula o diretório absoluto onde este arquivo (.py) está salvo.
# Isso garante que os caminhos relativos funcionem independentemente da pasta de onde o script for rodado.
PASTA = os.path.dirname(os.path.abspath(__file__))
ARQ_CAPACIDADE = os.path.join(PASTA, "data", "capacidade_exemplo.csv")
ARQ_PRECO = os.path.join(PASTA, "data", "preco_exemplo.csv")


def ler_csv(url, arquivo_reserva):
    """Tenta baixar o CSV online; se houver falha, carrega o arquivo local de contingência."""
    try:
        # storage_options repassa o cabeçalho HTTP para a biblioteca de leitura (fsspec/urllib) usada pelo pandas.
        df = pd.read_csv(url, storage_options=CABECALHO)
        return df, "online"
    except Exception as erro:
        # Captura qualquer erro de rede, timeout ou bloqueio para evitar que o programa quebre na apresentação.
        print(f"Sem internet ou fonte indisponível ({erro}). Usando dados de exemplo.")
        df = pd.read_csv(arquivo_reserva)
        return df, "exemplo"


def buscar_capacidade(entidade="Brazil"):
    """Filtra capacidade solar instalada (em GW) por país/região e retorna listas ordenadas por ano."""
    df, fonte = ler_csv(URL_CAPACIDADE, ARQ_CAPACIDADE)

    # Normaliza para minúsculas na comparação para evitar erro por diferença de capitalização ("brazil" vs "Brazil").
    df = df[df["Entity"].str.lower() == entidade.lower()]

    # Nos CSVs do OWID, a última coluna costuma ser o indicador principal .
    coluna = df.columns[-1]

    # Remove linhas sem valor numérico na coluna alvo e ordena cronologicamente.
    df = df.dropna(subset=[coluna]).sort_values("Year")

    # Converte tipos do pandas/numpy (int64, float64) para tipos nativos do Python (int, float),
    # facilitando serialização JSON (para API/Flask) e formatação.
    anos = []
    valores = []
    for _, linha in df.iterrows():
        anos.append(int(linha["Year"]))
        valores.append(round(float(linha[coluna]), 2))
    return anos, valores, fonte


def buscar_precos():
    """Devolve anos, preços (US$/W) dos módulos e a fonte dos dados."""
    df, fonte = ler_csv(URL_PRECO, ARQ_PRECO)

    coluna = df.columns[-1]
    df = df.dropna(subset=["Year", coluna]).copy()
    df["Year"] = pd.to_numeric(df["Year"], errors="coerce")
    df[coluna] = pd.to_numeric(df[coluna], errors="coerce")
    df = df.dropna(subset=["Year", coluna]).sort_values("Year")

    anos = [int(ano) for ano in df["Year"]]
    valores = [round(float(val), 4) for val in df[coluna]]
    return anos, valores, fonte


def simular(consumo_kwh_mes, tarifa_kwh, custo_kwp, horas_sol_dia, anos):
    """Modelo simplificado: tarifa fixa, sem degradação dos painéis e geração mensal constante."""
    # Impede entradas nulas ou negativas que produziriam potências, custos ou prazos inválidos.
    if min(consumo_kwh_mes, tarifa_kwh, custo_kwp, horas_sol_dia) <= 0 or anos <= 0:
        raise ValueError("Todos os valores precisam ser maiores que zero.")

    # Energia gerada por 1 kWp em 1 mês:
    # 1 kWp * horas de sol/dia * 30 dias * 0.80 de fator de desempenho (perdas térmicas, cabeamento, inversor).
    geracao_mensal_kwp = horas_sol_dia * 30 * 0.8

    # Potência de pico (kWp) necessária para que a geração mensal iguale o consumo mensal.
    potencia_kwp = consumo_kwh_mes / geracao_mensal_kwp

    # CAPEX estimado (custo inicial) e economia anual assumindo compensação integral a tarifa constante.
    investimento = potencia_kwp * custo_kwp
    economia_anual = consumo_kwh_mes * tarifa_kwh * 12

    # Payback simples: tempo (em anos) para o retorno acumulado igualar o investimento inicial.
    payback_anos = investimento / economia_anual

    tabela = []
    acumulado = 0.0
    for ano in range(1, anos + 1):
        acumulado += economia_anual
        ganho_liquido = acumulado - investimento
        tabela.append({
            "ano": ano,
            "acumulado": round(acumulado, 2),
            "ganho_liquido": round(ganho_liquido, 2),
            "payback": ganho_liquido >= 0,
        })

    return {
        "potencia_kwp": round(potencia_kwp, 2),
        "investimento": round(investimento, 2),
        "economia_anual": round(economia_anual, 2),
        "payback_anos": round(payback_anos, 1),
        "tabela": tabela,
    }


def ler_numero(texto):
    """Lê um número do terminal aceitando vírgula ou ponto decimal e repetindo em caso de erro."""
    while True:
        try:
            # Substitui ',' por '.' porque o float() do Python exige ponto como separador decimal.
            return float(input(texto).replace(",", "."))
        except ValueError:
            print("Digite um número válido.")


def simular_conta_luz(
    consumo_kwh_mes,
    tarifa_kwh,
    custo_kwp,
    horas_sol_dia,
    anos=25,
    reajuste_anual=0.05,      # Taxa anual de reajuste da tarifa de energia (ex.: 0.05 = 5% ao ano).
    degradacao_anual=0.005,    # Perda anual de eficiência dos módulos fotovoltaicos (ex.: 0.005 = 0,5% ao ano).
    fator_perdas=0.80,
    custo_fixo_mensal=0.0,     # Parcelas fixas/mínimas mensais fora da compensação direta (ex.: CIP/taxa).
):
    """Modelo financeiro com reajuste tarifário anual, degradação dos módulos e payback interpolado."""
    if min(consumo_kwh_mes, tarifa_kwh, custo_kwp, horas_sol_dia) <= 0 or anos <= 0:
        raise ValueError("Todos os valores principais devem ser maiores que zero.")

    # Dimensiona o sistema para atender ao consumo mensal inicial.
    potencia_kwp = consumo_kwh_mes / (horas_sol_dia * 30 * fator_perdas)
    investimento = potencia_kwp * custo_kwp

    conta_mensal_atual = consumo_kwh_mes * tarifa_kwh + custo_fixo_mensal
    economia_mensal_ano1 = consumo_kwh_mes * tarifa_kwh
    economia_anual_ano1 = economia_mensal_ano1 * 12

    acumulado = 0.0
    payback_exato = None
    saldo_anterior = -investimento  # No ano 0, o saldo líquido é o próprio investimento negativo.
    tabela = []

    for ano in range(1, anos + 1):
        # Juros compostos anuais sobre a tarifa base: T_t = T_0 * (1 + r)^(t - 1).
        tarifa_ano = tarifa_kwh * ((1 + reajuste_anual) ** (ano - 1))

        # Geração mensal decai levemente a cada ano devido à degradação dos módulos.
        geracao_mensal_ano = (potencia_kwp * horas_sol_dia * 30 * fator_perdas) * (
            (1 - degradacao_anual) ** (ano - 1)
        )

        # Limita a energia compensada ao consumo mensal (simplificação: sem considerar créditos excedentes).
        kwh_compensado_mes = min(consumo_kwh_mes, geracao_mensal_ano)
        economia_anual_ano = kwh_compensado_mes * tarifa_ano * 12

        acumulado += economia_anual_ano
        ganho_liquido = acumulado - investimento

        # Detecta o primeiro ano em que o ganho líquido deixa de ser negativo (cruza o zero).
        if payback_exato is None and ganho_liquido >= 0:
            denominador = ganho_liquido - saldo_anterior
            # Interpolação linear entre o saldo do ano anterior (< 0) e o atual (>= 0)
            # para estimar em qual fração do ano o investimento foi pago.
            fracao = (0 - saldo_anterior) / denominador if denominador > 0 else 1.0
            payback_exato = round((ano - 1) + fracao, 1)

        saldo_anterior = ganho_liquido
        tabela.append({
            "ano": ano,
            "tarifa_kwh": round(tarifa_ano, 2),
            "economia_anual": round(economia_anual_ano, 2),
            "acumulado": round(acumulado, 2),
            "ganho_liquido": round(ganho_liquido, 2),
            "payback": ganho_liquido >= 0,
        })

    payback_numero = (
        payback_exato
        if payback_exato is not None
        else round(investimento / economia_anual_ano1, 1)
    )

    return {
        "potencia_kwp": round(potencia_kwp, 2),
        "investimento": round(investimento, 2),
        "conta_mensal_atual": round(conta_mensal_atual, 2),
        "economia_mensal_ano1": round(economia_mensal_ano1, 2),
        "economia_anual_ano1": round(economia_anual_ano1, 2),
        "economia_anual": round(economia_anual_ano1, 2),
        "payback_anos": payback_numero,
        "payback_texto": (
            f"{payback_exato} anos"
            if payback_exato is not None
            else f"> {anos} anos"
        ),
        "tabela": tabela,
    }
def menu_terminal():
    """Interface de linha de comando para executar consultas e simulações no terminal."""
    while True:
        print("\n=== PROJETO SOLAR ===")
        print("1 - Capacidade instalada e preços")
        print("2 - Calcular instalação e ganhos")
        print("3 - Sair")
        escolha = input("Opção: ").strip()

        if escolha == "1":
            pais = input("País/região em inglês [Brazil]: ").strip() or "Brazil"
            anos, valores, fonte = buscar_capacidade(pais)
            print(f"\nCapacidade (GW) - fonte: {fonte}")
            # Exibe apenas os últimos 8 anos para não poluir o terminal com séries muito longas.
            for i in range(max(0, len(anos) - 8), len(anos)):
                print(f"Ano {anos[i]}: {valores[i]} GW")
            anos, valores, fonte = buscar_precos()
            print(f"\nPreço dos módulos (US$/W) - fonte: {fonte}")
            for i in range(max(0, len(anos) - 8), len(anos)):
                print(f"Ano {anos[i]}: {valores[i]}")
        elif escolha == "2":
            consumo = ler_numero("Consumo mensal (kWh): ")
            tarifa = ler_numero("Tarifa (R$/kWh): ")
            custo = ler_numero("Custo por kWp (R$): ")
            horas = ler_numero("Horas de sol/dia: ")
            anos = int(ler_numero("Anos de simulação: "))
            try:
                r = simular_conta_luz(consumo, tarifa, custo, horas, anos)
            except ValueError as erro:
                print(erro)
                continue
            print(f"Conta mensal atual estimada: R$ {r['conta_mensal_atual']:,.2f}")
            print(f"Potência: {r['potencia_kwp']} kWp")
            print(f"Investimento: R$ {r['investimento']:,.2f}")
            print(f"Economia no 1º ano: R$ {r['economia_anual_ano1']:,.2f}")
            print(f"Payback estimado: {r['payback_texto']}")
            for linha in r["tabela"]:
                situacao = "Payback atingido" if linha["payback"] else "Recuperando custo"
                print(
                    f"Ano {linha['ano']:2d} | Tarifa: R$ {linha['tarifa_kwh']:.2f} | "
                    f"Ganho líquido: R$ {linha['ganho_liquido']:,.2f} | {situacao}"
                )
        elif escolha == "3":
            print("Programa finalizado.")
            break
        else:
            print("Opção inválida.")


# Garante que o menu só execute quando rodamos este arquivo diretamente,
# e não quando ele é importado por outro módulo (como um servidor Flask ou testes).
if __name__ == "__main__":
    menu_terminal()