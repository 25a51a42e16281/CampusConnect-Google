(() => {
  const app = document.getElementById("route-app");
  const data = JSON.parse(document.getElementById("route-data").textContent);
  const content = document.getElementById("route-content");
  const language = document.getElementById("route-language");
  const live = document.getElementById("route-live-status");
  const instruction = document.getElementById("route-instruction");
  const title = document.getElementById("route-step-title");
  const speechStatus = document.getElementById("route-speech-status");
  const previous = document.getElementById("route-prev");
  const next = document.getElementById("route-next");
  const arrived = document.getElementById("route-arrived");
  const titles = {en:["Reach the building","Reach the correct floor","Find your room"],te:["భవనానికి చేరండి","సరైన అంతస్తుకు చేరండి","మీ గదిని కనుగొనండి"],hi:["भवन तक पहुँचें","सही मंजिल पर जाएँ","अपना कमरा खोजें"]};
  let step = 0, status = data.status, audio, done = false, locked = false;
  language.value = data.language in data.instructions ? data.language : "en";
  function stopSpeech() {
    if (window.speechSynthesis) window.speechSynthesis.cancel();
    if (audio) { audio.pause(); audio = null; }
  }
  function show() {
    const lang = language.value;
    document.querySelectorAll("[data-panel]").forEach(el => el.hidden = Number(el.dataset.panel) !== step);
    document.querySelectorAll("[data-step]").forEach(el => {
      const active = Number(el.dataset.step) === step;
      el.classList.toggle("selected",active); el.setAttribute("aria-pressed",String(active));
    });
    document.getElementById("route-progress").textContent = "Step " + (step+1) + " of 3";
    title.textContent = titles[lang][step];
    instruction.textContent = data.instructions[lang][step];
    previous.disabled = step === 0;
    next.disabled = done || status !== "Checked In";
    next.textContent = step === 2 ? "Reached room" : "Next step →";
    arrived.hidden = !done;
  }
  function setStatus(value) {
    status = value;
    if (!["Approved","Checked In"].includes(status)) {
      stopSpeech(); locked = true; content.hidden = true;
      live.textContent = "This route is no longer available. Return to your visitor pass."; return;
    }
    live.textContent = status === "Approved" ? "APPROVED • Visit the Main Gate security desk for physical check-in. You may preview all map stages now." : "CHECKED IN • Follow the illustrated route. Confirm actual directions with campus staff.";
    show();
  }
  function selectStep(n) {stopSpeech(); speechStatus.textContent = ""; done = false; step = n; show();}
  document.querySelectorAll("[data-step]").forEach(el => el.addEventListener("click", () => selectStep(Number(el.dataset.step))));
  previous.addEventListener("click", () => { if (step > 0) selectStep(step-1); });
  next.addEventListener("click", () => {
    if (status !== "Checked In") return;
    if (step < 2) selectStep(step+1); else {done = true; show();}
  });
  language.addEventListener("change", () => {stopSpeech(); speechStatus.textContent = ""; show();});
  document.getElementById("route-speak").addEventListener("click", () => {
    stopSpeech();
    const lang = language.value;
    const voices = window.speechSynthesis?.getVoices() || [];
    const voice = voices.find(v => v.lang.toLowerCase().startsWith(lang));
    speechStatus.textContent = "";
    if (voice && window.SpeechSynthesisUtterance) {
      const utterance = new SpeechSynthesisUtterance(instruction.textContent);
      utterance.voice = voice; utterance.lang = voice.lang;
      utterance.onerror = () => { speechStatus.textContent = "Voice playback unavailable. Read the written directions."; };
      window.speechSynthesis.speak(utterance);
    } else {
      audio = new Audio(app.dataset.ttsUrl + "?lang=" + encodeURIComponent(lang) + "&text=" + encodeURIComponent(instruction.textContent));
      audio.play().catch(() => { speechStatus.textContent = "Voice playback unavailable. Read the written directions."; });
    }
  });
  async function poll() {
    if (locked) return;
    try {
      const response = await fetch(app.dataset.statusUrl,{cache:"no-store",credentials:"same-origin"});
      if (response.status === 403 || response.status === 404) {setStatus("Unavailable"); return;}
      if (!response.ok) throw Error("Status unavailable");
      const result = await response.json();
      setStatus(result.status);
    } catch(e) {
      live.textContent = "Unable to confirm current approval. Check your connection or ask security.";
      next.disabled = true;
    }
    if (!locked) setTimeout(poll,3000);
  }
  setStatus(status); poll();
})();
