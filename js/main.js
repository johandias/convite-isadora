/**
 * ============================================================================
 * LÓGICA PRINCIPAL - CONVITE REAL DA ISADORA
 * Controla o vídeo de introdução, contagem regressiva e interações
 * ============================================================================
 */

document.addEventListener("DOMContentLoaded", () => {
  initIntroExperience();
  initCountdown();
  initCalendarAction();
  initToast();
  setupButtonSounds();
  initScrollStory();
});

/* =========================================================================
 * 1. EXPERIÊNCIA DE INTRODUÇÃO & VÍDEO
 * ========================================================================= */
function initIntroExperience() {
  const introGate = document.getElementById("introGate");
  const btnStartIntro = document.getElementById("btnStartIntro");
  const videoTheater = document.getElementById("videoTheater");
  const introVideo = document.getElementById("introVideo");
  const btnSkipVideo = document.getElementById("btnSkipVideo");
  const videoTimerTag = document.getElementById("videoTimerTag");
  const btnRewatch = document.getElementById("btnRewatch");
  const introRoyalCard = document.getElementById("introRoyalCard");

  const hasSeenIntro = sessionStorage.getItem("isadora_intro_seen") === "true";
  const urlParams = new URLSearchParams(window.location.search);
  const skipViaParam = urlParams.get("convite") === "1";

  function hideIntroGate() {
    if (!introGate) return;
    introGate.classList.add("hidden");
    introGate.style.display = "none";
  }

  function playIntroVideo() {
    if (!videoTheater || !introVideo) {
      closeVideoAndReveal();
      return;
    }

    // Em nova reprodução, tenta com som primeiro (o fallback pode ter deixado mudo).
    introVideo.muted = false;
    videoTheater.classList.add("active");
    introVideo.currentTime = 0;

    const playPromise = introVideo.play();
    if (playPromise && typeof playPromise.catch === "function") {
      playPromise.catch(() => {
        // Autoplay com som pode ser bloqueado na primeira visita (sem gesto do usuário).
        introVideo.muted = true;
        const mutedPromise = introVideo.play();
        if (mutedPromise && typeof mutedPromise.catch === "function") {
          mutedPromise.catch((err) => {
            console.log("Erro ao iniciar vídeo automaticamente:", err);
          });
        }
      });
    }
  }

  function startIntroExperience() {
    if (window.fairytaleAudio) {
      window.fairytaleAudio.unlock();
      window.fairytaleAudio.playSparkle();
    }
    hideIntroGate();
    playIntroVideo();
  }

  // Faz o quadro acompanhar a proporção real do vídeo. Sem isso o quadro fica
  // travado em 16/9 e um vídeo vertical aparece como uma tira entre barras
  // pretas. Como o admin pode trocar o arquivo, lemos do próprio vídeo.
  if (introVideo) {
    const ajustarProporcaoVideo = () => {
      const { videoWidth: w, videoHeight: h } = introVideo;
      if (!w || !h) return;
      const frame = introVideo.closest(".video-frame-royal");
      if (!frame) return;
      frame.style.setProperty("--video-aspect", `${w} / ${h}`);
      // Vídeo em pé não deve esticar até a largura de um widescreen.
      frame.style.setProperty("--video-max-width", h > w ? "min(92vw, 420px)" : "520px");
    };
    introVideo.addEventListener("loadedmetadata", ajustarProporcaoVideo);
    if (introVideo.readyState >= 1) ajustarProporcaoVideo();
  }

  // Primeira visita: vai direto para o vídeo (sem mostrar o card de informações).
  // Visita recorrente: pula a abertura e segue para o convite.
  if (hasSeenIntro || skipViaParam) {
    hideIntroGate();
    if (window.fairytaleAudio) {
      window.fairytaleAudio.playMusic();
    }
  } else {
    hideIntroGate();
    playIntroVideo();
  }

  // Mantido por segurança caso o card volte a ser exibido no futuro.
  if (btnStartIntro) {
    btnStartIntro.addEventListener("click", (e) => {
      e.stopPropagation();
      startIntroExperience();
    });
  }

  if (introRoyalCard) {
    introRoyalCard.addEventListener("click", () => {
      startIntroExperience();
    });
  }

  // Atualização do contador do vídeo
  if (introVideo && videoTimerTag) {
    introVideo.addEventListener("timeupdate", () => {
      const remaining = Math.max(0, Math.ceil(introVideo.duration - introVideo.currentTime));
      if (!isNaN(remaining)) {
        videoTimerTag.textContent = `Avançando em ${remaining}s...`;
      }
    });

    // Ao terminar o vídeo, fecha e vai para o convite com chuva de confetes
    introVideo.addEventListener("ended", () => {
      closeVideoAndReveal();
    });
  }

  // Botão "Pular / Ver Convite"
  if (btnSkipVideo) {
    btnSkipVideo.addEventListener("click", () => {
      if (window.fairytaleAudio) {
        window.fairytaleAudio.unlock();
      }
      closeVideoAndReveal();
    });
  }

  // Botão "Rever Vídeo de Abertura"
  if (btnRewatch) {
    btnRewatch.addEventListener("click", (e) => {
      e.preventDefault();
      if (window.fairytaleAudio) {
        window.fairytaleAudio.unlock();
      }
      playIntroVideo();
    });
  }

  function closeVideoAndReveal() {
    sessionStorage.setItem("isadora_intro_seen", "true");
    if (introVideo) {
      introVideo.pause();
      introVideo.muted = false;
    }
    if (videoTheater) videoTheater.classList.remove("active");

    // Efeitos comemorativos ao entrar no convite
    if (window.fairytaleConfetti) {
      window.fairytaleConfetti.burst({ count: 80 });
      setTimeout(() => window.fairytaleConfetti.shower(2500), 400);
    }
    if (window.fairytaleAudio) {
      window.fairytaleAudio.playRoyalFanfare();
      // Inicia trilha sonora oficial de cara com som ativo
      if (window.CONVITE_CONFIG && window.CONVITE_CONFIG.audio.autoPlayAposIntro) {
        window.fairytaleAudio.playMusic();
      }
    }
    if (window.fairytaleBalloons) {
      window.fairytaleBalloons.spawnBatch(4);
    }
  }
}

/* =========================================================================
 * 2. CONTAGEM REGRESSIVA
 * ========================================================================= */
function initCountdown() {
  const daysEl = document.getElementById("countdownDays");
  const hoursEl = document.getElementById("countdownHours");
  const minutesEl = document.getElementById("countdownMinutes");
  const secondsEl = document.getElementById("countdownSeconds");

  if (!daysEl) return;

  const targetDate = (window.CONVITE_CONFIG && window.CONVITE_CONFIG.evento)
    ? window.CONVITE_CONFIG.evento.dataAlvo
    : new Date(2027, 0, 17, 16, 30, 0);

  function update() {
    const now = new Date().getTime();
    const difference = targetDate.getTime() - now;

    if (difference <= 0) {
      daysEl.textContent = "00";
      hoursEl.textContent = "00";
      minutesEl.textContent = "00";
      secondsEl.textContent = "00";
      const title = document.querySelector(".countdown-title");
      if (title) title.innerHTML = "✨ O Grande Dia Chegou! Parabéns Isadora! 🎂";
      return;
    }

    const days = Math.floor(difference / (1000 * 60 * 60 * 24));
    const hours = Math.floor((difference % (1000 * 60 * 60 * 24)) / (1000 * 60 * 60));
    const minutes = Math.floor((difference % (1000 * 60 * 60)) / (1000 * 60));
    const seconds = Math.floor((difference % (1000 * 60)) / 1000);

    daysEl.textContent = String(days).padStart(2, "0");
    hoursEl.textContent = String(hours).padStart(2, "0");
    minutesEl.textContent = String(minutes).padStart(2, "0");
    secondsEl.textContent = String(seconds).padStart(2, "0");
  }

  update();
  setInterval(update, 1000);
}

/* =========================================================================
 * 3. ADICIONAR À AGENDA (Google Agenda & iCal)
 * ========================================================================= */
function initCalendarAction() {
  const btnCalendar = document.getElementById("btnAddToCalendar");
  if (!btnCalendar) return;

  btnCalendar.addEventListener("click", () => {
    const title = encodeURIComponent("1º Aninho da Isadora - Conto de Fadas Branca de Neve");
    const details = encodeURIComponent("Venha comemorar o primeiro aninho da Isadora em um lindo conto de fadas! Venha com alegria!");
    const location = encodeURIComponent(window.CONVITE_CONFIG ? window.CONVITE_CONFIG.local.nome + ", " + window.CONVITE_CONFIG.local.endereco : "Buffet Infantil");
    
    // Data no formato YYYYMMDDTHHMMSSZ (17/01/2027 16:30h horário Brasil = 19:30h UTC)
    const dates = "20270117T193000Z/20270117T233000Z";
    const googleUrl = `https://calendar.google.com/calendar/render?action=TEMPLATE&text=${title}&dates=${dates}&details=${details}&location=${location}`;

    window.open(googleUrl, "_blank");
    showToast("Abrindo Google Agenda... 📅");
  });
}

/* =========================================================================
 * 4. FEEDBACK DE TOAST
 * ========================================================================= */
function initToast() {
  if (document.getElementById("fairyToast")) return;
  const toast = document.createElement("div");
  toast.id = "fairyToast";
  toast.className = "fairy-toast";
  document.body.appendChild(toast);
}

function showToast(message, duration = 3000) {
  const toast = document.getElementById("fairyToast");
  if (!toast) return;

  toast.innerHTML = `<span>✨</span> <span>${message}</span>`;
  toast.classList.add("show");

  if (window.fairytaleAudio) {
    window.fairytaleAudio.playSparkle();
  }

  clearTimeout(toast._timer);
  toast._timer = setTimeout(() => {
    toast.classList.remove("show");
  }, duration);
}
window.showToast = showToast;

/* =========================================================================
 * 5. SONS E INTERAÇÕES NOS BOTÕES
 * ========================================================================= */
function setupButtonSounds() {
  const interactiveBtns = document.querySelectorAll("a, button, .quick-card-btn, .btn-hotspot");
  interactiveBtns.forEach((btn) => {
    btn.addEventListener("click", () => {
      if (window.fairytaleAudio) {
        window.fairytaleAudio.playSparkle();
      }
    });
  });

  // Botão de alternar música
  const musicToggleBtn = document.getElementById("musicToggleBtn");
  if (musicToggleBtn) {
    musicToggleBtn.addEventListener("click", () => {
      if (window.fairytaleAudio) {
        window.fairytaleAudio.toggleMusic();
      }
    });
  }

  // Botão de soltar balões
  const btnBalloons = document.getElementById("btnLaunchBalloons");
  if (btnBalloons) {
    btnBalloons.addEventListener("click", () => {
      if (window.fairytaleBalloons) {
        window.fairytaleBalloons.spawnBatch(6);
      }
      showToast("Balões mágicos soltos no ar! 🎈");
    });
  }

  // Botão de soltar confetes (brilho sutil de festa)
  const btnConfetti = document.getElementById("btnThrowConfetti");
  if (btnConfetti) {
    btnConfetti.addEventListener("click", () => {
      if (window.fairytaleConfetti) {
        window.fairytaleConfetti.burst({ count: 32 });
      }
      showToast("Chuva de confetes comemorativa! 🎊");
    });
  }
}

/* =========================================================================
 * 6. ANIMAÇÕES DE ROLAGEM MÁGICA ("STORYTELLING SCROLL")
 * Controla o surgimento suave dos personagens da Isadora e mensagens ao rolar
 * ========================================================================= */
function initScrollStory() {
  const revealElements = document.querySelectorAll(".scroll-reveal");
  if (!revealElements.length) return;

  // Observador de Interseção para animar suavemente ao entrar e sair da tela
  const observerOptions = {
    root: null,
    rootMargin: "0px 0px -40px 0px",
    threshold: 0.12
  };

  const storyObserver = new IntersectionObserver((entries) => {
    entries.forEach((entry) => {
      if (entry.isIntersecting) {
        entry.target.classList.add("revealed");
      } else {
        // Ao rolar para fora da tela, recolhe suavemente conforme solicitado
        const rect = entry.target.getBoundingClientRect();
        if (rect.top > window.innerHeight || rect.bottom < 0) {
          entry.target.classList.remove("revealed");
        }
      }
    });
  }, observerOptions);

  revealElements.forEach((el) => storyObserver.observe(el));

  // Interatividade: Toque nos personagens da Isadora
  const characterBoxes = document.querySelectorAll(".story-character-box");
  characterBoxes.forEach((box) => {
    box.addEventListener("click", () => {
      const img = box.querySelector(".story-isadora-img");
      const bubble = box.querySelector(".character-speech-bubble");

      if (img) {
        img.style.animation = "none";
        void img.offsetWidth; // força reflow
        img.style.animation = "isadoraBounceTap 0.6s ease";
      }

      if (bubble) {
        bubble.style.animation = "none";
        void bubble.offsetWidth;
        bubble.style.animation = "speechBubblePop 0.5s cubic-bezier(0.175, 0.885, 0.32, 1.275)";
      }

      if (window.fairytaleAudio) {
        window.fairytaleAudio.playSparkle();
      }
    });
  });
}
