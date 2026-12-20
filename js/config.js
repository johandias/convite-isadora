/**
 * ============================================================================
 * CONVITE DE ANIVERSÁRIO - ISADORA (1 ANINHO)
 * Arquivo de Configuração Centralizada
 * ============================================================================
 * Altere as informações abaixo para personalizar todos os dados do convite,
 * confirmação no WhatsApp, endereço da festa e chave Pix!
 */

const CONVITE_CONFIG = {
  // Informações da Aniversariante
  aniversariante: {
    nome: "Isadora",
    nomeCompleto: "Isadora Louise",
    idade: "1 ano",
    subtitulo: "1º aninho em um conto de fadas",
    tema: "Branca de Neve e os Sete Anões"
  },

  // Data e Horário
  evento: {
    data: "17/01",
    diaDaSemana: "domingo",
    horario: "16:30",
    ano: 2027, // Ano do evento para a contagem regressiva
    // Data completa para contagem regressiva ISO (ano, mês 0-indexado, dia, hora, minuto)
    dataAlvo: new Date(2027, 0, 17, 16, 30, 0),
    dataTextoCompleto: "Domingo, 17 de Janeiro de 2027 às 16:30h"
  },

  // Local da Festa
  local: {
    nome: "Rua Mato Grosso, 308",
    endereco: "Rua Mato Grosso, 308",
    bairro: "Monte Castelo",
    cidade: "Campina Grande",
    estado: "PB",
    cep: "",
    referencia: "Fácil estacionamento no local. Recebemos vocês a partir das 16:30.",
    // Link direto do Google Maps para abrir no app/navegador
    googleMapsUrl: "https://www.google.com/maps/search/?api=1&query=Rua+Mato+Grosso%2C+308+-+Monte+Castelo%2C+Campina+Grande+-+PB",
    // Link do Waze
    wazeUrl: "https://waze.com/ul?q=Rua%20Mato%20Grosso%2C%20308%2C%20Monte%20Castelo%2C%20Campina%20Grande%2C%20PB",
    // Link do Uber (abre app do Uber com destino pré-preenchido)
    uberUrl: "https://m.uber.com/ul/?action=setPickup&dropoff%5Bformatted_address%5D=Rua%20Mato%20Grosso%2C%20308%20-%20Monte%20Castelo%2C%20Campina%20Grande%20-%20PB",
    // Iframe embed para exibição na página de localização
    mapEmbedUrl: "https://www.google.com/maps?q=Rua+Mato+Grosso%2C+308+-+Monte+Castelo%2C+Campina+Grande+-+PB&output=embed"
  },

  // WhatsApp para Contato / Informações
  rsvp: {
    whatsapp: "5583986379126",
    dataLimite: "10/01",
    mensagemPadrao: "Olá! Gostaria de confirmar presença no aniversário de 1 aninho da Isadora!"
  },

  // Configurações do Painel Admin
  admin: {
    senha: "isadora1ano",
    cotaMinima: 50
  },

  // Sugestões de Presentes
  presentes: {
    tamanhos: {
      roupa: "Tamanho 2/3 anos",
      calcado: "Nº 21/22 e 22/23",
      brinquedo: "Variados"
    },
    pix: {
      chave: "", // << Preencha a chave Pix aqui (ou pelo painel admin)
      tipoChave: "",
      titular: "",
      banco: ""
    },
    categorias: [
      {
        titulo: "👗 Roupinhas Encantadas",
        descricao: "Tamanho 2/3 anos - Vestidinhos, conjuntos leves e confortáveis, macaquinhos e pijaminhas fresquinhos."
      },
      {
        titulo: "👟 Sapatinhos Reais",
        descricao: "Tamanho 21/22 e 22/23 - Sandalinhas macias, tênis de velcro fáceis de calçar e sapatilhas confortáveis."
      },
      {
        titulo: "🧸 Brinquedos Educativos",
        descricao: "Para a fase de 1 aninho: blocos de encaixar, livrinhos interativos, instrumentos musicais e brinquedos sensoriais."
      }
    ],
    // Sugestoes de presente. Sem link de loja e sem Pix: a pagina so sugere.
    itens: [
      {
        id: "sug-roupa",
        titulo: "Roupinha",
        descricao: "Tamanho 2/3 anos. Vestidinhos, conjuntos leves, macaquinhos e pijaminhas fresquinhos.",
        categoria: "Roupinhas",
        tipo: "pessoal",
        imagem: "",
        status: "disponivel",
        reservadoPor: null
      },
      {
        id: "sug-sapato",
        titulo: "Sapatinho",
        descricao: "Tamanho 21/22 e 22/23. Sandalinhas macias, tênis de velcro e sapatilhas confortáveis.",
        categoria: "Sapatinhos",
        tipo: "pessoal",
        imagem: "",
        status: "disponivel",
        reservadoPor: null
      },
      {
        id: "sug-brinquedo",
        titulo: "Brinquedos",
        descricao: "Para a fase de 1 aninho: blocos de encaixar, livrinhos interativos, instrumentos musicais e brinquedos sensoriais.",
        categoria: "Brinquedos",
        tipo: "pessoal",
        imagem: "",
        status: "disponivel",
        reservadoPor: null
      }
    ]
  },

  // Vídeo de Abertura
  video: {
    arquivo: "assets/video/convite-video.mp4",
    poster: "assets/video-poster.jpg",
    titulo: "O Convite Real da Princesa Isadora",
    duracaoSegundos: 8
  },

  // Trilha Sonora
  audio: {
    trilhaAmbiente: "assets/o-conto-de-isadora-louise.mp3",
    titulo: "O Conto de Isadora Louise (Versão Orquestral Clássica 1)",
    autoPlayAposIntro: true
  }
};

// Exporta globalmente para uso em todos os scripts
window.CONVITE_CONFIG = CONVITE_CONFIG;
