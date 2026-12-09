// Define a cor padrão dos textos (rótulos e legendas) nos gráficos do Chart.js
// para manter contraste adequado sobre o fundo escuro da página.
Chart.defaults.color = "#9fb2c9";

// Define a cor padrão das linhas de grade dos eixos nos gráficos.
Chart.defaults.borderColor = "rgba(39, 64, 95, 0.5)";

// Variáveis globais para armazenar as instâncias dos gráficos.
// Precisamos guardar cada instância para destruí-la antes de criar outra
// quando o usuário troca de país ou recalcula a simulação.
let graficoCap = null;
let graficoPreco = null;
let graficoGanho = null;

// Formata um número como moeda brasileira (ex.: 1500.5 -> "R$ 1.500,50").
function reais(valor) {
  return "R$ " + valor.toLocaleString("pt-BR", {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2
  });
}

// Traduz o identificador da origem dos dados vindo do back-end ("exemplo" ou "online")
// em uma mensagem clara para o usuário.
function textoFonte(fonte) {
  if (fonte === "exemplo") {
    return "Modo offline: exibindo dados de exemplo (valores aproximados).";
  }
  return "Dados atualizados diretamente do Our World in Data.";
}

// Função genérica que cria ou recria um gráfico no Chart.js.
// 'antigo': instância anterior do gráfico (ou null na primeira vez).
// 'idCanvas': id do elemento <canvas> no HTML.
// 'tipo': tipo de gráfico ("bar", "line", etc.).
// 'rotulos' e 'valores': arrays que formam os eixos X e Y.
// 'titulo': legenda da série de dados.
// 'cor': cor única ou array de cores (usado no gráfico de ganho líquido).
// 'unidade': sufixo ou prefixo de unidade ("GW", "US$/W" ou "R$").
function desenhar(antigo, idCanvas, tipo, rotulos, valores, titulo, cor, unidade = "") {
  // Evita sobreposição de gráficos ou vazamento de canvas no Chart.js.
  if (antigo) {
    antigo.destroy();
  }

  return new Chart(document.getElementById(idCanvas), {
    type: tipo,
    data: {
      labels: rotulos,
      datasets: [{
        label: titulo,
        data: valores,
        backgroundColor: cor,
        // Se 'cor' for um array (uma cor por barra), usa verde-água na linha de borda;
        // caso contrário, usa a mesma cor do preenchimento.
        borderColor: Array.isArray(cor) ? "#2ec4b6" : cor,
        borderWidth: 2,
        // Suaviza levemente as linhas de gráficos de linha.
        tension: 0.3,
        // Preenche a área até a origem (0) apenas em gráficos de linha.
        fill: tipo === "line" ? "origin" : false
      }],
    },
    options: {
      // Permite que o gráfico se adapte ao tamanho do contêiner pai.
      responsive: true,
      // Usa a altura definida no CSS (.canvas-box) em vez de manter proporção fixa.
      maintainAspectRatio: false,
      plugins: {
        tooltip: {
          callbacks: {
            // Personaliza o texto exibido ao passar o mouse sobre um ponto/barra.
            label: function (ctx) {
              const v = ctx.parsed.y;
              if (unidade === "R$") return " " + reais(v);
              return " " + v.toLocaleString("pt-BR") + (unidade ? " " + unidade : "");
            }
          }
        }
      },
      scales: {
        y: {
          ticks: {
            // Personaliza os rótulos numéricos do eixo vertical (eixo Y).
            callback: function (val) {
              if (unidade === "R$") return "R$ " + val.toLocaleString("pt-BR");
              return val + (unidade ? " " + unidade : "");
            }
          }
        }
      }
    }
  });
}

// Busca de forma assíncrona a capacidade solar instalada para o país selecionado
// e atualiza o gráfico de barras correspondente.
async function carregarCapacidade(pais) {
  const aviso = document.getElementById("avisoCap");
  aviso.textContent = "Carregando dados...";
  try {
    // encodeURIComponent garante que espaços e caracteres especiais na URL sejam tratados com segurança.
    const resposta = await fetch("/api/capacidade?pais=" + encodeURIComponent(pais));
    const dados = await resposta.json();

    // Se o servidor retornou status HTTP de erro (ex.: 400 ou 500), mostra a mensagem de erro.
    if (!resposta.ok) {
      aviso.textContent = dados.erro;
      return;
    }

    aviso.textContent = textoFonte(dados.fonte);
    graficoCap = desenhar(
      graficoCap,
      "graficoCap",
      "bar",
      dados.anos,
      dados.valores,
      "Capacidade (GW)",
      "#ffb703",
      "GW"
    );
  } catch (erro) {
    // Falha de rede, servidor desligado ou resposta não-JSON.
    aviso.textContent = "Não foi possível falar com o servidor.";
  }
}

// Busca a série histórica de preços dos módulos solares e desenha o gráfico de linha.
async function carregarPrecos() {
  const aviso = document.getElementById("avisoPreco");
  aviso.textContent = "Carregando dados...";
  try {
    const resposta = await fetch("/api/precos");
    const dados = await resposta.json();
    if (!resposta.ok) {
      aviso.textContent = dados.erro || "Erro ao obter os preços no servidor.";
      return;
    }
    aviso.textContent = textoFonte(dados.fonte);
    graficoPreco = desenhar(
      graficoPreco,
      "graficoPreco",
      "line",
      dados.anos,
      dados.valores,
      "Preço (US$/W)",
      "rgba(46, 196, 182, 0.25)",
      "US$/W"
    );
  } catch (erro) {
    console.error("Erro em carregarPrecos:", erro);
    aviso.textContent = "Não foi possível carregar os preços.";
  }
}

// Preenche o <tbody> da tabela ano a ano com os dados retornados pela simulação.
function preencherTabela(tabela) {
  const corpo = document.getElementById("corpoTabela");
  // Mapeia cada objeto 'linha' para uma linha HTML <tr> e junta tudo em uma string.
  corpo.innerHTML = tabela.map(linha => `
    <tr>
      <td>Ano ${linha.ano}</td>
      <td>${reais(linha.acumulado)}</td>
      <td class="${linha.payback ? "status-ok" : "status-neg"}">${reais(linha.ganho_liquido)}</td>
      <td>${linha.payback ? "Payback atingido" : "Recuperando custo"}</td>
    </tr>
  `).join("");
}

// Lê os valores do formulário, chama /api/simular no back-end Flask,
// atualiza os cartões de resumo, o gráfico de ganho líquido e a tabela.
async function simular(evento) {
  // Impede que o envio do formulário recarregue a página inteira do navegador.
  if (evento) evento.preventDefault();

  const aviso = document.getElementById("avisoSim");
  aviso.textContent = "";

  // Monta os parâmetros da query string de forma limpa usando URLSearchParams.
  const campos = ["consumo", "tarifa", "custo", "horas", "anos"];
  const params = new URLSearchParams();
  for (const campo of campos) {
    params.append(campo, document.getElementById(campo).value);
  }

  try {
    const resposta = await fetch("/api/simular?" + params.toString());
    const dados = await resposta.json();
    if (!resposta.ok) {
      aviso.textContent = dados.erro;
      return;
    }

    // Pega o ganho líquido acumulado do último ano simulado.
    const ganhoFinal = dados.tabela[dados.tabela.length - 1].ganho_liquido;

    // Atualiza os cartões de métricas principais.
    document.getElementById("resultados").innerHTML = `
      <div class="cartao"><span>Potência necessária</span><strong>${dados.potencia_kwp} kWp</strong></div>
      <div class="cartao"><span>Investimento inicial</span><strong>${reais(dados.investimento)}</strong></div>
      <div class="cartao"><span>Economia por ano</span><strong>${reais(dados.economia_anual)}</strong></div>
      <div class="cartao destaque"><span>Payback estimado</span><strong>${dados.payback_anos} anos</strong></div>
      <div class="cartao"><span>Lucro líquido no período</span><strong>${reais(ganhoFinal)}</strong></div>
    `;

    // Separa rótulos, valores e cores por ano:
    // vermelho (#ff6b6b) enquanto o ganho líquido ainda é negativo;
    // verde-água (#2ec4b6) após atingir o payback.
    const anos = [];
    const ganhos = [];
    const coresPontos = [];
    for (const linha of dados.tabela) {
      anos.push("Ano " + linha.ano);
      ganhos.push(linha.ganho_liquido);
      coresPontos.push(linha.payback ? "#2ec4b6" : "#ff6b6b");
    }

    graficoGanho = desenhar(
      graficoGanho,
      "graficoGanho",
      "bar",
      anos,
      ganhos,
      "Ganho líquido acumulado (R$)",
      coresPontos,
      "R$"
    );

    preencherTabela(dados.tabela);
  } catch (erro) {
    aviso.textContent = "Não foi possível calcular agora.";
  }
}

// Registra o evento de clique nos botões de seleção de país/região.
const botoesPais = document.querySelectorAll("#botoesPais button");
for (const botao of botoesPais) {
  botao.addEventListener("click", function () {
    // Remove a classe 'ativo' de todos os botões antes de destacar o clicado.
    for (const outro of botoesPais) outro.classList.remove("ativo");
    botao.classList.add("ativo");
    carregarCapacidade(botao.dataset.pais);
  });
}

// Registra o evento de clique nos botões de cenários pré-configurados (presets).
for (const btn of document.querySelectorAll(".btn-preset")) {
  btn.addEventListener("click", function () {
    document.getElementById("consumo").value = btn.dataset.consumo;
    document.getElementById("tarifa").value = btn.dataset.tarifa;
    document.getElementById("custo").value = btn.dataset.custo;
    document.getElementById("horas").value = btn.dataset.horas;
    document.getElementById("anos").value = btn.dataset.anos;
    // Dispara a simulação imediatamente com os valores carregados.
    simular();
  });
}

// Alterna a visibilidade entre o painel do gráfico e o painel da tabela ano a ano.
for (const aba of document.querySelectorAll(".aba")) {
  aba.addEventListener("click", function () {
    for (const outra of document.querySelectorAll(".aba")) outra.classList.remove("ativa");
    aba.classList.add("ativa");
    const alvo = aba.dataset.alvo;
    document.getElementById("painelGrafico").hidden = alvo !== "painelGrafico";
    document.getElementById("painelTabela").hidden = alvo !== "painelTabela";
  });
}

// Escuta o envio do formulário (clique em "Calcular" ou tecla Enter nos inputs).
document.getElementById("formSimulacao").addEventListener("submit", simular);

// Carga inicial ao abrir a página para a tela já aparecer preenchida.
carregarCapacidade("Brazil");
carregarPrecos();
simular();