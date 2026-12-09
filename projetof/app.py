from flask import Flask, jsonify, render_template, request
from solar import buscar_capacidade, buscar_precos, simular_conta_luz

# Inicializa a aplicação web Flask.
# Por padrão, o Flask procura HTML em ./templates e CSS/JS/imagens em ./static.
app = Flask(__name__)


@app.route("/")
def index():
    """Renderiza a página principal da aplicação web."""
    return render_template("index.html")


@app.route("/api/capacidade")
def api_capacidade():
    """Endpoint JSON que retorna anos, capacidade solar (GW) e origem dos dados ('online' ou 'exemplo')."""
    pais = request.args.get("pais", "Brazil").strip() or "Brazil"
    try:
        anos, valores, fonte = buscar_capacidade(pais)
        return jsonify({
            "pais": pais,
            "anos": anos,
            "valores": valores,
            "fonte": fonte,
        })
    except Exception as erro:
        # Retorna JSON com status 500 para o front-end exibir o aviso em vez de quebrar com HTML de erro.
        return jsonify({"erro": f"Falha ao obter capacidade solar: {erro}"}), 500


@app.route("/api/precos")
def api_precos():
    """Endpoint JSON que retorna a série histórica do preço dos módulos (US$/W) e a fonte."""
    try:
        anos, valores, fonte = buscar_precos()
        return jsonify({
            "anos": anos,
            "valores": valores,
            "fonte": fonte,
        })
    except Exception as erro:
        return jsonify({"erro": f"Falha ao obter preços dos módulos: {erro}"}), 500


@app.route("/api/simular")
def api_simular():
    """Recebe parâmetros via query string, executa simular_conta_luz() e devolve o resultado em JSON."""
    try:
        # Lê os parâmetros da URL com valores padrão caso algum não seja enviado.
        consumo = float(request.args.get("consumo", 400))
        tarifa = float(request.args.get("tarifa", 0.95))
        custo = float(request.args.get("custo", 4500))
        horas = float(request.args.get("horas", 5))
        anos = int(request.args.get("anos", 25))

        # Parâmetros financeiros/técnicos opcionais com valores padrão realistas.
        reajuste = float(request.args.get("reajuste", 0.05))
        degradacao = float(request.args.get("degradacao", 0.005))
        custo_fixo = float(request.args.get("custo_fixo", 0.0))

        # Chama a função de simulação mais completa definida em solar.py.
        resultado = simular_conta_luz(
            consumo_kwh_mes=consumo,
            tarifa_kwh=tarifa,
            custo_kwp=custo,
            horas_sol_dia=horas,
            anos=anos,
            reajuste_anual=reajuste,
            degradacao_anual=degradacao,
            custo_fixo_mensal=custo_fixo,
        )
        return jsonify(resultado)
    except ValueError as erro:
        # Status 400 (Bad Request): entrada inválida (texto onde esperava número ou valor menor ou igual a zero).
        return jsonify({"erro": str(erro)}), 400
    except Exception as erro:
        return jsonify({"erro": f"Erro interno na simulação: {erro}"}), 500


# Em produção, prefira rodar via servidor WSGI (ex.: gunicorn) e desative debug=True.
if __name__ == "__main__":
    app.run(debug=True)