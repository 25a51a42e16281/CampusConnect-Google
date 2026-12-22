/**
 * CampusConnect AI — Multilingual Conversational Voice Assistant
 * Languages: English (en), Telugu (te), Hindi (hi)
 * Features:
 *  - Step-by-step guided conversation (Welcome -> Name -> Phone -> Purpose -> Host -> Confirm -> Register)
 *  - Strictly listens ONLY after spoken output finishes (+ brief echo-guard pause)
 *  - Browser speechSynthesis with native voice detection + /api/tts (gTTS) fallback for Telugu & Hindi
 *  - Real-time auto-fill into editable visitor registration form
 *  - Department resolution & grounded campus navigation from SQLite campus_locations
 *  - Graceful microphone permission handling preserving manual form registration
 */

(() => {
  "use strict";

  const LANG_CONFIG = {
    en: {
      code: "en",
      speechLang: "en-IN",
      label: "English",
      startBtn: "Start Voice Conversation",
      initialGreeting:
        "Welcome to CampusConnect AI! Choose your language and press Start Voice Conversation — I will ask your details step by step, auto-fill the form, and guide you to the right department.",
      placeholder: "Type your answer or question...",
      welcome: "Welcome to CampusConnect AI. I will help you register as a visitor.",
      askName: "Please tell me your full name.",
      askNameRetry: "I didn't catch your name clearly. Could you please say your full name?",
      nameSaved: (v) => `Thank you, ${v}.`,
      askPhone: "What is your phone number?",
      askPhoneRetry: "Please share a valid phone number with at least 10 digits.",
      phoneSaved: (v) => `Got it, phone number ${v}.`,
      askPurpose:
        "What is the purpose of your visit? For example, fee payment, admission enquiry, principal meeting, faculty meeting, or certificate collection.",
      askPurposeRetry: "Please tell me the reason for your visit.",
      purposeSaved: (purpose, dept) => `Purpose noted as ${purpose}. I have selected the ${dept}.`,
      askHost: "Who would you like to meet? You can say a name, or say skip if not applicable.",
      hostSaved: (v) => `Person to meet noted as ${v}.`,
      hostSkipped: "No problem, I'll leave the person to meet blank.",
      confirmPrompt: (data) =>
        `Please confirm your details. Name: ${data.full_name}. Phone: ${data.phone}. Purpose: ${data.purpose}. Department: ${data.department}. ` +
        (data.host_name ? `Meeting: ${data.host_name}. ` : "") +
        `${data.navText} Say yes to confirm and generate your visitor pass, or edit any field in the form manually.`,
      confirmRetry:
        "Please say yes to confirm your registration, or say edit if you would like to change your details manually.",
      editNotice:
        "Sure! You can update any field in the form on the left, then click Confirm & Generate Visitor Pass.",
      submitting: "Saving your visitor registration and generating your pass code.",
      success: (passCode, navText) =>
        `Registration complete! Your visitor pass code is ${passCode.split("").join(" ")}. Status is PENDING security approval. ${navText}`,
      missingFields:
        "Please complete Name, Phone, Purpose, and Department before confirming.",
      micUnsupported:
        "Speech recognition isn't supported in this browser. Please use Chrome/Edge for voice, or type your answers and use the form.",
      micDenied:
        "Microphone permission was denied. Manual registration and typed chat remain fully available — or allow microphone access in your browser settings to use voice.",
      micNotFound:
        "No microphone was detected. Please continue using typed chat or the registration form on the left.",
      micNoSpeech:
        "I didn't hear anything. You can click Start/Repeat to speak again or type your answer below.",
      micError:
        "Voice recognition encountered an issue. You can continue by typing or filling the form manually.",
      stopped: "Conversation paused. You can resume anytime or complete the form manually.",
      ttsNative: (name) => `Voice output: Browser native (${name})`,
      ttsFallback: (lang) => `Voice output: Server TTS fallback (${lang})`,
      ttsTextOnly: "Voice audio unavailable offline — continuing in text mode.",
      skipWords: ["skip", "none", "no", "nobody", "not applicable", "na", "no one", "nothing"],
      yesWords: ["yes", "confirm", "correct", "ok", "okay", "submit", "proceed", "sure", "right", "go ahead", "yeah", "yep"],
      editWords: ["no", "edit", "change", "cancel", "stop", "wrong", "wait", "manual"],
      namePrefixes: [
        /^my\s+name\s+is\s+/i,
        /^i\s+am\s+/i,
        /^this\s+is\s+/i,
        /^i'm\s+/i,
        /^name\s+is\s+/i,
        /^call\s+me\s+/i,
      ],
      stateLabels: {
        idle: "Ready",
        speaking: "Speaking...",
        listening: "Listening...",
        processing: "Processing...",
        confirm: "Confirm Details",
        done: "Pass Generated",
        error: "Manual Mode",
      },
    },
    te: {
      code: "te",
      speechLang: "te-IN",
      label: "Telugu",
      startBtn: "వాయిస్ సంభాషణ ప్రారంభించండి",
      initialGreeting:
        "CampusConnect AI కి స్వాగతం! మీ భాషను ఎంచుకుని 'వాయిస్ సంభాషణ ప్రారంభించండి' నొక్కండి — నేను దశలవారీగా మీ వివరాలను అడిగి ఫారమ్ నింపుతాను.",
      placeholder: "మీ సమాధానం లేదా ప్రశ్న టైప్ చేయండి...",
      welcome: "CampusConnect AI కి స్వాగతం. మీ విజిటర్ రిజిస్ట్రేషన్‌లో నేను సహాయం చేస్తాను.",
      askName: "దయచేసి మీ పూర్తి పేరు చెప్పండి.",
      askNameRetry: "మీ పేరు స్పష్టంగా వినిపించలేదు. దయచేసి మళ్లీ పూర్తి పేరు చెప్పండి.",
      nameSaved: (v) => `ధన్యవాదాలు, ${v}.`,
      askPhone: "మీ ఫోన్ నంబర్ ఏమిటి?",
      askPhoneRetry: "దయచేసి కనీసం 10 అంకెల సరైన ఫోన్ నంబర్ చెప్పండి.",
      phoneSaved: (v) => `సరే, మీ ఫోన్ నంబర్ ${v}.`,
      askPurpose:
        "మీ రాక ఉద్దేశం ఏమిటి? ఉదాహరణకు ఫీజు చెల్లింపు, అడ్మిషన్ విచారణ, ప్రిన్సిపాల్ మీటింగ్, ఫ్యాకల్టీ మీటింగ్ లేదా సర్టిఫికెట్.",
      askPurposeRetry: "దయచేసి మీరు ఎందుకు వచ్చారో చెప్పండి.",
      purposeSaved: (purpose, dept) =>
        `మీ ఉద్దేశం ${purpose} గా నమోదు చేశాను. నేను ${dept} ను ఎంచుకున్నాను.`,
      askHost: "మీరు ఎవరిని కలవాలనుకుంటున్నారు? పేరు చెప్పండి, లేదా అవసరం లేకపోతే స్కిప్ అని చెప్పండి.",
      hostSaved: (v) => `కలవాల్సిన వ్యక్తి: ${v}.`,
      hostSkipped: "సరే, కలవాల్సిన వ్యక్తి పేరును ఖాళీగా ఉంచుతాను.",
      confirmPrompt: (data) =>
        `దయచేసి మీ వివరాలను నిర్ధారించండి. పేరు: ${data.full_name}. ఫోన్: ${data.phone}. ఉద్దేశం: ${data.purpose}. విభాగం: ${data.department}. ` +
        (data.host_name ? `కలవాల్సిన వ్యక్తి: ${data.host_name}. ` : "") +
        `${data.navText} నిర్ధారించడానికి అవును అని చెప్పండి, లేదా ఫారమ్‌లో మార్పులు చేయండి.`,
      confirmRetry:
        "రిజిస్ట్రేషన్ నిర్ధారించడానికి 'అవును' అని చెప్పండి, లేదా మార్చడానికి 'మార్చు' అని చెప్పండి.",
      editNotice:
        "తప్పకుండా! ఎడమ వైపు ఫారమ్‌లో మార్పులు చేసి, Confirm & Generate Visitor Pass బటన్ నొక్కండి.",
      submitting: "మీ వివరాలను సేవ్ చేసి విజిటర్ పాస్ కోడ్ రూపొందిస్తున్నాను.",
      success: (passCode, navText) =>
        `రిజిస్ట్రేషన్ పూర్తయింది! మీ విజిటర్ పాస్ కోడ్ ${passCode}. స్థితి PENDING. ${navText}`,
      missingFields: "దయచేసి పేరు, ఫోన్ నంబర్, ఉద్దేశం మరియు విభాగం పూర్తి చేయండి.",
      micUnsupported:
        "ఈ బ్రౌజర్‌లో వాయిస్ గుర్తింపు అందుబాటులో లేదు. Chrome/Edge వాడండి లేదా టైప్ చేసి ఫారమ్ పూర్తి చేయండి.",
      micDenied:
        "మైక్రోఫోన్ అనుమతి నిరాకరించబడింది. దయచేసి ఎడమ వైపు ఫారమ్‌ను నేరుగా నింపండి లేదా బ్రౌజర్ సెట్టింగ్స్‌లో మైక్రోఫోన్ అనుమతించండి.",
      micNotFound: "మైక్రోఫోన్ కనిపించలేదు. దయచేసి టైప్ చాట్ లేదా ఫారమ్ ద్వారా నమోదు చేయండి.",
      micNoSpeech: "ఏదీ వినిపించలేదు. మళ్లీ మాట్లాడటానికి Repeat నొక్కండి లేదా టైప్ చేయండి.",
      micError: "వాయిస్ గుర్తింపులో సమస్య వచ్చింది. దయచేసి టైప్ చేయండి లేదా ఫారమ్ వాడండి.",
      stopped: "సంభాషణ ఆపబడింది. మీరు మళ్లీ ప్రారంభించవచ్చు లేదా ఫారమ్‌ను నేరుగా పూర్తి చేయవచ్చు.",
      ttsNative: (name) => `వాయిస్: బ్రౌజర్ (${name})`,
      ttsFallback: (lang) => `వాయిస్: సర్వర్ TTS ఫాల్‌బ్యాక్ (${lang})`,
      ttsTextOnly: "ఆఫ్‌లైన్‌లో ఆడియో అందుబాటులో లేదు — టెక్స్ట్ మోడ్‌లో కొనసాగుతోంది.",
      skipWords: ["skip", "none", "no", "స్కిప్", "లేదు", "లేరు", "అవసరం లేదు", "ఎవరూ లేదు"],
      yesWords: ["yes", "confirm", "ok", "okay", "అవును", "సరే", "నిర్ధారించండి", "ఓకే", "సబ్మిట్", "ఖాయం"],
      editWords: ["no", "edit", "change", "cancel", "మార్చు", "వద్దు", "కాదు", "ఆపు"],
      namePrefixes: [/^నా\s+పేరు\s+/i, /^నేను\s+/i, /^my\s+name\s+is\s+/i],
      stateLabels: {
        idle: "సిద్ధంగా ఉంది",
        speaking: "మాట్లాడుతోంది...",
        listening: "వింటోంది...",
        processing: "ప్రాసెస్ చేస్తోంది...",
        confirm: "నిర్ధారించండి",
        done: "పాస్ సిద్ధం",
        error: "మాన్యువల్ మోడ్",
      },
    },
    hi: {
      code: "hi",
      speechLang: "hi-IN",
      label: "Hindi",
      startBtn: "वॉइस बातचीत शुरू करें",
      initialGreeting:
        "CampusConnect AI में आपका स्वागत है! अपनी भाषा चुनें और 'वॉइस बातचीत शुरू करें' दबाएँ — मैं चरण-दर-चरण आपके विवरण पूछकर फ़ॉर्म भर दूँगा।",
      placeholder: "अपना उत्तर या प्रश्न लिखें...",
      welcome: "CampusConnect AI में आपका स्वागत है। मैं आपके विज़िटर पंजीकरण में मदद करूँगा।",
      askName: "कृपया अपना पूरा नाम बताएँ।",
      askNameRetry: "आपका नाम स्पष्ट नहीं सुनाई दिया। कृपया अपना पूरा नाम फिर से बताएँ।",
      nameSaved: (v) => `धन्यवाद, ${v}।`,
      askPhone: "आपका फ़ोन नंबर क्या है?",
      askPhoneRetry: "कृपया कम से कम 10 अंकों का सही फ़ोन नंबर बताएँ।",
      phoneSaved: (v) => `ठीक है, फ़ोन नंबर ${v}।`,
      askPurpose:
        "आपके आने का उद्देश्य क्या है? जैसे फीस भुगतान, प्रवेश पूछताछ, प्रिंसिपल मीटिंग, फैकल्टी मीटिंग, या प्रमाणपत्र संग्रह।",
      askPurposeRetry: "कृपया अपने आने का कारण बताएँ।",
      purposeSaved: (purpose, dept) =>
        `उद्देश्य ${purpose} दर्ज किया गया। मैंने ${dept} चुना है।`,
      askHost: "आप किससे मिलना चाहते हैं? नाम बताएँ, या आवश्यक न हो तो स्किप कहें।",
      hostSaved: (v) => `मिलने वाले व्यक्ति: ${v}।`,
      hostSkipped: "ठीक है, मैं मिलने वाले व्यक्ति का नाम खाली रख रहा हूँ।",
      confirmPrompt: (data) =>
        `कृपया अपने विवरण की पुष्टि करें। नाम: ${data.full_name}। फ़ोन: ${data.phone}। उद्देश्य: ${data.purpose}। विभाग: ${data.department}। ` +
        (data.host_name ? `मिलना है: ${data.host_name}। ` : "") +
        `${data.navText} पास बनाने के लिए हाँ कहें, या फ़ॉर्म में मैन्युअल रूप से सुधार करें।`,
      confirmRetry: "पुष्टि करने के लिए 'हाँ' कहें, या बदलने के लिए 'बदलें' कहें।",
      editNotice:
        "बिल्कुल! बाएँ फ़ॉर्म में विवरण बदलें और Confirm & Generate Visitor Pass बटन दबाएँ।",
      submitting: "आपका पंजीकरण सहेजकर विज़िटर पास कोड बनाया जा रहा है।",
      success: (passCode, navText) =>
        `पंजीकरण पूरा हुआ! आपका विज़िटर पास कोड ${passCode} है। स्थिति PENDING है। ${navText}`,
      missingFields: "कृपया नाम, फ़ोन नंबर, उद्देश्य और विभाग पूरा करें।",
      micUnsupported:
        "इस ब्राउज़र में वॉइस पहचान उपलब्ध नहीं है। कृपया Chrome/Edge का उपयोग करें या फ़ॉर्म में टाइप करें।",
      micDenied:
        "माइक्रोफ़ोन अनुमति अस्वीकृत हो गई है। आप बाएँ फ़ॉर्म से मैन्युअल पंजीकरण जारी रख सकते हैं या ब्राउज़र सेटिंग में माइक्रोफ़ोन की अनुमति दें।",
      micNotFound: "कोई माइक्रोफ़ोन नहीं मिला। कृपया टाइप करके या फ़ॉर्म से पंजीकरण करें।",
      micNoSpeech: "कुछ सुनाई नहीं दिया। दोबारा बोलने के लिए Repeat दबाएँ या नीचे टाइप करें।",
      micError: "वॉइस पहचान में समस्या आई। कृपया टाइप करें या मैन्युअल फ़ॉर्म भरें।",
      stopped: "बातचीत रोक दी गई है। आप कभी भी फिर शुरू कर सकते हैं या फ़ॉर्म भर सकते हैं।",
      ttsNative: (name) => `आवाज़: ब्राउज़र (${name})`,
      ttsFallback: (lang) => `आवाज़: सर्वर TTS फ़ॉलबैक (${lang})`,
      ttsTextOnly: "ऑफ़लाइन होने के कारण ऑडियो उपलब्ध नहीं — टेक्स्ट मोड चालू है।",
      skipWords: ["skip", "none", "no", "स्किप", "नहीं", "कोई नहीं", "जरूरत नहीं", "ज़रूरत नहीं"],
      yesWords: ["yes", "confirm", "ok", "okay", "हाँ", "हां", "सही", "ठीक है", "पुष्टि", "ओके", "सबमिट"],
      editWords: ["no", "edit", "change", "cancel", "नहीं", "बदलें", "रद्द", "गलत", "रोको"],
      namePrefixes: [/^मेरा\s+नाम\s+/i, /^मैं\s+/i, /^my\s+name\s+is\s+/i],
      stateLabels: {
        idle: "तैयार",
        speaking: "बोल रहा है...",
        listening: "सुन रहा है...",
        processing: "प्रोसेसिंग...",
        confirm: "पुष्टि करें",
        done: "पास तैयार",
        error: "मैन्युअल मोड",
      },
    },
  };

  // Convert Telugu and Devanagari digits to ASCII digits
  function normalizeDigits(text) {
    const map = {
      "०": "0", "१": "1", "२": "2", "३": "3", "४": "4",
      "५": "5", "६": "6", "७": "7", "८": "8", "९": "9",
      "౦": "0", "౧": "1", "౨": "2", "౩": "3", "౪": "4",
      "౫": "5", "౬": "6", "౭": "7", "౮": "8", "౯": "9",
    };
    return String(text || "").replace(/[०-९౦-౯]/g, (ch) => map[ch] || ch);
  }

  function extractPhone(text) {
    let cleaned = normalizeDigits(text).toLowerCase();
    // Handle common spoken English number words
    const words = {
      zero: "0", oh: "0", one: "1", two: "2", three: "3", four: "4",
      five: "5", six: "6", seven: "7", eight: "8", nine: "9",
    };
    Object.entries(words).forEach(([word, digit]) => {
      cleaned = cleaned.replace(new RegExp(`\\b${word}\\b`, "g"), digit);
    });
    const digitsOnly = cleaned.replace(/\D/g, "");
    if (digitsOnly.length >= 10 && digitsOnly.length <= 13) {
      return digitsOnly.length > 10 ? `+${digitsOnly}` : digitsOnly;
    }
    if (digitsOnly.length > 13) {
      return digitsOnly.slice(-10);
    }
    return "";
  }

  function extractName(text, lang) {
    let cleaned = String(text || "").trim().replace(/[.?!,]+$/g, "");
    const cfg = LANG_CONFIG[lang] || LANG_CONFIG.en;
    cfg.namePrefixes.forEach((re) => {
      cleaned = cleaned.replace(re, "");
    });
    cleaned = cleaned.replace(/\s+(हूँ|है|అండి|గారు)$/i, "").trim();
    return cleaned.length >= 2 ? cleaned : "";
  }

  function matchesAnyWord(text, words) {
    const lower = String(text || "").toLowerCase().trim();
    return words.some((w) => lower === w || lower.includes(w));
  }

  document.addEventListener("DOMContentLoaded", () => {
    const panel = document.getElementById("voice-assistant-panel");
    if (!panel) return;

    // DOM elements
    const startBtn = document.getElementById("start-voice-btn");
    const startBtnLabel = document.getElementById("start-voice-label");
    const stopBtn = document.getElementById("stop-voice-btn");
    const repeatBtn = document.getElementById("repeat-voice-btn");
    const skipBtn = document.getElementById("skip-step-btn");
    const restartBtn = document.getElementById("restart-voice-btn");
    const statePill = document.getElementById("voice-state-pill");
    const aiAvatar = document.getElementById("ai-avatar");
    const aiMessages = document.getElementById("ai-messages");
    const initialGreeting = document.getElementById("initial-ai-greeting");
    const voiceStatus = document.getElementById("ai-voice-status");
    const ttsStatus = document.getElementById("tts-engine-status");
    const stepTracker = document.getElementById("step-tracker");
    const navCard = document.getElementById("nav-guidance-card");
    const navCode = document.getElementById("nav-guidance-code");
    const navTitle = document.getElementById("nav-guidance-title");
    const navTextEl = document.getElementById("nav-guidance-text");
    const speakDirBtn = document.getElementById("speak-directions-btn");
    const reviewCard = document.getElementById("review-confirm-card");
    const confirmRegisterBtn = document.getElementById("confirm-register-btn");
    const editDetailsBtn = document.getElementById("edit-details-btn");
    const chatForm = document.getElementById("ai-chat-form");
    const chatInput = document.getElementById("ai-chat-input");
    const singleMicBtn = document.getElementById("ai-mic-btn");
    const voiceLangBtns = document.querySelectorAll("[data-voice-lang]");

    // Form fields
    const form = document.getElementById("visitor-form");
    const fName = document.getElementById("full_name");
    const fPhone = document.getElementById("phone");
    const fEmail = document.getElementById("email");
    const fLang = document.getElementById("visitor-language");
    const fDept = document.getElementById("department");
    const fHost = document.getElementById("host_name");
    const fPurpose = document.getElementById("purpose");
    const fIdProof = document.getElementById("id_proof_type");

    // Pass card
    const dynPassCard = document.getElementById("dynamic-pass-card");
    const serverPassCard = document.getElementById("server-pass-card");

    // State
    let currentLang = fLang?.value || localStorage.getItem("cc_lang") || "en";
    if (!LANG_CONFIG[currentLang]) currentLang = "en";
    let currentStep = "idle"; // idle | full_name | phone | purpose | host_name | confirm | done
    let isConversationActive = false;
    let isSpeaking = false;
    let isListening = false;
    let sessionToken = 0; // incremented to cancel pending callbacks
    let lastSpokenPrompt = "";
    let lastNavigation = null;
    let activeAudio = null;
    let activeRecognition = null;
    let availableVoices = [];

    const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;

    function loadVoices() {
      if ("speechSynthesis" in window) {
        availableVoices = window.speechSynthesis.getVoices() || [];
      }
    }
    loadVoices();
    if ("speechSynthesis" in window) {
      window.speechSynthesis.onvoiceschanged = loadVoices;
    }

    function setLanguage(lang, announce = false) {
      if (!LANG_CONFIG[lang]) lang = "en";
      currentLang = lang;
      const cfg = LANG_CONFIG[lang];

      voiceLangBtns.forEach((btn) => {
        btn.classList.toggle("active", btn.getAttribute("data-voice-lang") === lang);
      });
      document.querySelectorAll(".lang-btn").forEach((btn) => {
        btn.classList.toggle("active", btn.getAttribute("data-lang") === lang);
      });
      if (fLang) fLang.value = lang;
      if (startBtnLabel) startBtnLabel.textContent = cfg.startBtn;
      if (chatInput) chatInput.placeholder = cfg.placeholder;
      if (initialGreeting && currentStep === "idle") {
        initialGreeting.textContent = cfg.initialGreeting;
      }
      setVoiceState(statePill?.getAttribute("data-state") || "idle");
      try {
        localStorage.setItem("cc_lang", lang);
      } catch {
        // ignore storage restrictions
      }
      if (announce && lastNavigation && fDept?.value) {
        refreshNavigation(fPurpose?.value || "", fHost?.value || "", fDept.value);
      }
    }

    function setVoiceState(state) {
      const cfg = LANG_CONFIG[currentLang];
      if (statePill) {
        statePill.setAttribute("data-state", state);
        statePill.textContent = cfg.stateLabels[state] || state;
      }
      if (aiAvatar) {
        aiAvatar.classList.toggle("speaking", state === "speaking");
        aiAvatar.classList.toggle("listening", state === "listening");
      }
      if (singleMicBtn) {
        singleMicBtn.classList.toggle("listening", state === "listening");
      }
      if (stopBtn) stopBtn.disabled = !isConversationActive && !isSpeaking && !isListening;
      if (repeatBtn) repeatBtn.disabled = !lastSpokenPrompt;
      if (skipBtn) skipBtn.hidden = currentStep !== "host_name";
    }

    function updateStepTracker(step) {
      const order = ["full_name", "phone", "purpose", "host_name", "confirm"];
      const activeIndex = order.indexOf(step);
      stepTracker?.querySelectorAll(".step-item").forEach((item) => {
        const s = item.getAttribute("data-step");
        const idx = order.indexOf(s);
        item.classList.toggle("active", step === s);
        item.classList.toggle("done", step === "done" || (activeIndex > -1 && idx < activeIndex));
      });
    }

    function appendMessage(text, sender) {
      if (!aiMessages || !text) return;
      const div = document.createElement("div");
      div.className = `chat-msg ${sender === "user" ? "chat-user" : "chat-ai"}`;
      div.textContent = text;
      aiMessages.appendChild(div);
      aiMessages.scrollTop = aiMessages.scrollHeight;
    }

    function flashField(el) {
      if (!el) return;
      el.classList.remove("field-autofilled");
      void el.offsetWidth;
      el.classList.add("field-autofilled");
      setTimeout(() => el.classList.remove("field-autofilled"), 1600);
    }

    function syncReviewCard() {
      document.getElementById("rev-name").textContent = fName?.value.trim() || "-";
      document.getElementById("rev-phone").textContent = fPhone?.value.trim() || "-";
      document.getElementById("rev-purpose").textContent = fPurpose?.value.trim() || "-";
      document.getElementById("rev-dept").textContent = fDept?.value.trim() || "-";
      document.getElementById("rev-host").textContent = fHost?.value.trim() || "Not specified";
    }

    function renderNavigationCard(nav) {
      lastNavigation = nav || null;
      if (!nav || !navCard) return;
      navCode.textContent = nav.code || "SEC-01";
      navTitle.textContent = `${nav.name} • ${nav.building}, ${nav.floor}`;
      navTextEl.textContent = nav.guidance_text || nav.directions || "";
      navCard.hidden = false;
    }

    function cancelSpeechAndListening() {
      sessionToken += 1;
      isSpeaking = false;
      isListening = false;
      if ("speechSynthesis" in window) {
        try {
          window.speechSynthesis.cancel();
        } catch {
          // ignore
        }
      }
      if (activeAudio) {
        try {
          activeAudio.pause();
          activeAudio.src = "";
        } catch {
          // ignore
        }
        activeAudio = null;
      }
      if (activeRecognition) {
        try {
          activeRecognition.abort();
        } catch {
          // ignore
        }
        activeRecognition = null;
      }
    }

    function findBestNativeVoice(lang) {
      loadVoices();
      const targetPrefix = lang === "en" ? "en" : lang;
      // Prefer exact Indian locale voice for en/te/hi
      const exactLocale = LANG_CONFIG[lang].speechLang.toLowerCase();
      return (
        availableVoices.find((v) => v.lang && v.lang.toLowerCase() === exactLocale) ||
        availableVoices.find((v) => v.lang && v.lang.toLowerCase().startsWith(`${targetPrefix}-`)) ||
        availableVoices.find((v) => v.lang && v.lang.toLowerCase() === targetPrefix) ||
        null
      );
    }

    /**
     * Speaks text using browser native voice when available for the target language,
     * falling back to /api/tts (gTTS MP3) for Telugu/Hindi (or English if no voice),
     * and gracefully falling back to text-only reading delay when offline.
     * Resolves strictly AFTER speech completes so mic never overlaps speaker output.
     */
    async function speak(text, lang, myToken) {
      if (!text || myToken !== sessionToken) return;
      const cfg = LANG_CONFIG[lang] || LANG_CONFIG.en;
      lastSpokenPrompt = text;
      isSpeaking = true;
      setVoiceState("speaking");

      const nativeVoice = findBestNativeVoice(lang);
      const requireServerFallback = !nativeVoice && (lang === "te" || lang === "hi");

      // 1. Try server gTTS fallback immediately when browser lacks Telugu/Hindi voice
      if (requireServerFallback) {
        const played = await tryServerTts(text, lang, myToken);
        if (played || myToken !== sessionToken) {
          isSpeaking = false;
          return;
        }
      }

      // 2. Try browser SpeechSynthesis (native voice if present, or fallback for English)
      if ("speechSynthesis" in window && (nativeVoice || lang === "en")) {
        await new Promise((resolve) => {
          let settled = false;
          const finish = () => {
            if (!settled) {
              settled = true;
              resolve();
            }
          };
          const safetyTimer = setTimeout(finish, Math.min(Math.max(text.length * 85, 4000), 18000));
          try {
            window.speechSynthesis.cancel();
            const utter = new SpeechSynthesisUtterance(text);
            utter.lang = cfg.speechLang;
            utter.rate = 0.96;
            if (nativeVoice) {
              utter.voice = nativeVoice;
              if (ttsStatus) ttsStatus.textContent = cfg.ttsNative(nativeVoice.name);
            } else if (ttsStatus) {
              ttsStatus.textContent = cfg.ttsNative("Default system voice");
            }
            utter.onend = () => {
              clearTimeout(safetyTimer);
              finish();
            };
            utter.onerror = () => {
              clearTimeout(safetyTimer);
              finish();
            };
            window.speechSynthesis.speak(utter);
          } catch {
            clearTimeout(safetyTimer);
            finish();
          }
        });
        isSpeaking = false;
        return;
      }

      // 3. Final fallback if neither native voice nor server TTS worked
      if (!requireServerFallback) {
        const played = await tryServerTts(text, lang, myToken);
        if (played || myToken !== sessionToken) {
          isSpeaking = false;
          return;
        }
      }
      if (ttsStatus) ttsStatus.textContent = cfg.ttsTextOnly;
      await delay(Math.min(Math.max(text.length * 35, 900), 2600));
      isSpeaking = false;
    }

    function tryServerTts(text, lang, myToken) {
      const cfg = LANG_CONFIG[lang] || LANG_CONFIG.en;
      return new Promise((resolve) => {
        if (myToken !== sessionToken) {
          resolve(false);
          return;
        }
        const url = `/api/tts?lang=${encodeURIComponent(lang)}&text=${encodeURIComponent(text.slice(0, 420))}`;
        const audio = new Audio(url);
        activeAudio = audio;
        let settled = false;
        const done = (ok) => {
          if (!settled) {
            settled = true;
            if (activeAudio === audio) activeAudio = null;
            resolve(ok);
          }
        };
        const safetyTimer = setTimeout(() => done(false), 20000);
        audio.onplaying = () => {
          if (ttsStatus) ttsStatus.textContent = cfg.ttsFallback(cfg.label);
        };
        audio.onended = () => {
          clearTimeout(safetyTimer);
          done(true);
        };
        audio.onerror = () => {
          clearTimeout(safetyTimer);
          done(false);
        };
        audio.play().catch(() => {
          clearTimeout(safetyTimer);
          done(false);
        });
      });
    }

    function delay(ms) {
      return new Promise((r) => setTimeout(r, ms));
    }

    function listenOnce(lang, myToken) {
      const cfg = LANG_CONFIG[lang] || LANG_CONFIG.en;
      if (!SpeechRecognition) {
        if (voiceStatus) voiceStatus.textContent = cfg.micUnsupported;
        setVoiceState("error");
        return Promise.resolve({ ok: false, error: "unsupported" });
      }

      return new Promise((resolve) => {
        if (myToken !== sessionToken) {
          resolve({ ok: false, error: "cancelled" });
          return;
        }
        let settled = false;
        const finish = (res) => {
          if (!settled) {
            settled = true;
            isListening = false;
            if (activeRecognition === recognition) activeRecognition = null;
            resolve(res);
          }
        };

        const recognition = new SpeechRecognition();
        activeRecognition = recognition;
        recognition.lang = cfg.speechLang;
        recognition.interimResults = false;
        recognition.maxAlternatives = 1;
        recognition.continuous = false;

        recognition.onstart = () => {
          if (myToken !== sessionToken) {
            recognition.abort();
            return;
          }
          isListening = true;
          setVoiceState("listening");
          if (voiceStatus) voiceStatus.textContent = `${cfg.stateLabels.listening} (${cfg.speechLang})`;
        };

        recognition.onresult = (event) => {
          const transcript = event.results?.[0]?.[0]?.transcript?.trim() || "";
          if (transcript) {
            if (voiceStatus) voiceStatus.textContent = `"${transcript}"`;
            finish({ ok: true, transcript });
          } else {
            finish({ ok: false, error: "no-speech" });
          }
        };

        recognition.onerror = (event) => {
          finish({ ok: false, error: event.error || "unknown" });
        };

        recognition.onend = () => {
          finish({ ok: false, error: "no-speech" });
        };

        try {
          recognition.start();
        } catch {
          finish({ ok: false, error: "start-failed" });
        }
      });
    }

    async function sayAndMaybeListen(text, expectReply = true) {
      const myToken = sessionToken;
      const cfg = LANG_CONFIG[currentLang];
      appendMessage(text, "ai");
      await speak(text, currentLang, myToken);
      if (myToken !== sessionToken) return;

      if (!expectReply || !isConversationActive) {
        setVoiceState(currentStep === "confirm" ? "confirm" : currentStep === "done" ? "done" : "idle");
        return;
      }

      // Brief echo-guard delay so microphone NEVER activates while speaker audio finishes
      await delay(280);
      if (myToken !== sessionToken || !isConversationActive) return;

      const res = await listenOnce(currentLang, myToken);
      if (myToken !== sessionToken) return;

      if (!res.ok) {
        handleMicError(res.error, cfg);
        return;
      }

      await processUserInput(res.transcript, true);
    }

    function handleMicError(errorCode, cfg) {
      if (errorCode === "cancelled") return;
      if (errorCode === "not-allowed" || errorCode === "service-not-allowed") {
        isConversationActive = false;
        if (voiceStatus) voiceStatus.textContent = cfg.micDenied;
        appendMessage(cfg.micDenied, "ai");
        setVoiceState("error");
      } else if (errorCode === "audio-capture") {
        isConversationActive = false;
        if (voiceStatus) voiceStatus.textContent = cfg.micNotFound;
        appendMessage(cfg.micNotFound, "ai");
        setVoiceState("error");
      } else if (errorCode === "no-speech") {
        if (voiceStatus) voiceStatus.textContent = cfg.micNoSpeech;
        setVoiceState(currentStep === "confirm" ? "confirm" : "idle");
      } else if (errorCode === "unsupported") {
        isConversationActive = false;
        appendMessage(cfg.micUnsupported, "ai");
        setVoiceState("error");
      } else {
        if (voiceStatus) voiceStatus.textContent = cfg.micError;
        setVoiceState("error");
      }
    }

    async function refreshNavigation(purpose, hostName, departmentOverride = "") {
      try {
        const res = await fetch("/api/assistant/analyze", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            purpose,
            host_name: hostName,
            department: departmentOverride,
            language: currentLang,
          }),
        });
        if (!res.ok) return null;
        const data = await res.json();
        if (data.navigation) {
          renderNavigationCard(data.navigation);
        }
        return data;
      } catch {
        return null;
      }
    }

    async function enterConfirmStep(prefix = "") {
      currentStep = "confirm";
      updateStepTracker("confirm");
      syncReviewCard();
      if (reviewCard) reviewCard.hidden = false;

      const cfg = LANG_CONFIG[currentLang];
      const navData = await refreshNavigation(
        fPurpose?.value || "",
        fHost?.value || "",
        fDept?.value || ""
      );
      const navText = navData?.navigation?.guidance_text || "";
      const summary = cfg.confirmPrompt({
        full_name: fName?.value.trim() || "-",
        phone: fPhone?.value.trim() || "-",
        purpose: fPurpose?.value.trim() || "-",
        department: fDept?.value.trim() || "-",
        host_name: fHost?.value.trim() || "",
        navText,
      });
      await sayAndMaybeListen(prefix ? `${prefix} ${summary}` : summary, isConversationActive);
    }

    async function submitVisitorViaApi() {
      const cfg = LANG_CONFIG[currentLang];
      const payload = {
        full_name: fName?.value.trim() || "",
        phone: fPhone?.value.trim() || "",
        email: fEmail?.value.trim() || "",
        purpose: fPurpose?.value.trim() || "",
        department: fDept?.value.trim() || "",
        host_name: fHost?.value.trim() || "",
        language: currentLang,
        id_proof_type: fIdProof?.value || "Government ID",
      };

      if (!payload.full_name || !payload.phone || !payload.purpose || !payload.department) {
        appendMessage(cfg.missingFields, "ai");
        if (isConversationActive) {
          await speak(cfg.missingFields, currentLang, sessionToken);
        }
        setVoiceState("confirm");
        return;
      }

      setVoiceState("processing");
      appendMessage(cfg.submitting, "ai");
      if (confirmRegisterBtn) confirmRegisterBtn.disabled = true;

      try {
        const res = await fetch("/api/visitor/register", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(payload),
        });
        const data = await res.json();
        if (!res.ok || !data.ok) {
          appendMessage(data.error || "Registration failed. Please use the form button.", "ai");
          setVoiceState("error");
          if (confirmRegisterBtn) confirmRegisterBtn.disabled = false;
          return;
        }

        const v = data.visitor;
        currentStep = "done";
        isConversationActive = false;
        updateStepTracker("done");
        if (reviewCard) reviewCard.hidden = true;
        if (serverPassCard) serverPassCard.hidden = true;

        // Show dynamic visitor pass card
        if (dynPassCard) {
          document.getElementById("pass-code-display").textContent = v.pass_code;
          document.getElementById("pass-name-display").textContent = v.full_name;
          const statusEl = document.getElementById("pass-status-display");
          statusEl.textContent = v.status;
          const statusLink = document.getElementById("dynamic-pass-status-link");
          if (statusLink && v.status_url) {
            statusLink.href = v.status_url;
            statusLink.hidden = false;
          }
          const latestPass = document.getElementById("latest-pass-link");
          if (latestPass && v.status_url) {
            latestPass.href = v.status_url;
            latestPass.hidden = false;
            latestPass.style.display = "";
          } else {
            const existingLatest = document.querySelector("[data-latest-pass-link]");
            if (existingLatest && v.status_url) existingLatest.href = v.status_url;
          }
          if (window.watchVisitorStatus) window.watchVisitorStatus(statusEl, v.status_api_url);
          document.getElementById("pass-purpose-display").textContent = v.purpose;
          document.getElementById("pass-dept-display").textContent = v.department;
          document.getElementById("pass-host-display").textContent = v.host_name;
          document.getElementById("pass-lang-display").textContent = v.language_label;
          const navEl = document.getElementById("pass-nav-display");
          if (navEl && v.navigation?.guidance_text) {
            navEl.textContent = v.navigation.guidance_text;
            navEl.hidden = false;
          }
          dynPassCard.hidden = false;
          dynPassCard.scrollIntoView({ behavior: "smooth", block: "nearest" });
        }

        if (v.navigation) renderNavigationCard(v.navigation);

        const doneMsg = cfg.success(v.pass_code, v.navigation?.guidance_text || "");
        appendMessage(doneMsg, "ai");
        await speak(doneMsg, currentLang, sessionToken);
        setVoiceState("done");
      } catch {
        appendMessage("Network error while saving. Please click the manual Submit button.", "ai");
        setVoiceState("error");
      } finally {
        if (confirmRegisterBtn) confirmRegisterBtn.disabled = false;
      }
    }

    async function processUserInput(rawText, fromVoice = false) {
      const text = String(rawText || "").trim();
      if (!text) return;
      const cfg = LANG_CONFIG[currentLang];
      appendMessage(text, "user");
      setVoiceState("processing");

      // If conversation hasn't started yet and visitor typed a general question, answer it smartly & pre-fill!
      if (currentStep === "idle" || currentStep === "done") {
        const analysis = await refreshNavigation(text, "");
        if (analysis) {
          if (fPurpose && !fPurpose.value) {
            fPurpose.value = analysis.suggested_purpose || text;
            flashField(fPurpose);
          }
          if (fDept && analysis.department) {
            fDept.value = analysis.department;
            flashField(fDept);
          }
          if (analysis.matched_faculty && fHost && !fHost.value) {
            fHost.value = analysis.matched_faculty.full_name;
            flashField(fHost);
          }
          const reply = analysis.navigation?.guidance_text
            ? `${analysis.department}: ${analysis.navigation.guidance_text}`
            : `Department set to ${analysis.department}.`;
          appendMessage(reply, "ai");
          if (fromVoice) {
            await speak(reply, currentLang, sessionToken);
          }
          syncReviewCard();
        }
        setVoiceState("idle");
        return;
      }

      if (currentStep === "full_name") {
        const name = extractName(text, currentLang);
        if (!name) {
          await sayAndMaybeListen(cfg.askNameRetry, fromVoice);
          return;
        }
        if (fName) {
          fName.value = name;
          flashField(fName);
        }
        currentStep = "phone";
        updateStepTracker("phone");
        syncReviewCard();
        await sayAndMaybeListen(`${cfg.nameSaved(name)} ${cfg.askPhone}`, fromVoice);
        return;
      }

      if (currentStep === "phone") {
        const phone = extractPhone(text);
        if (!phone) {
          await sayAndMaybeListen(cfg.askPhoneRetry, fromVoice);
          return;
        }
        if (fPhone) {
          fPhone.value = phone;
          flashField(fPhone);
        }
        currentStep = "purpose";
        updateStepTracker("purpose");
        syncReviewCard();
        await sayAndMaybeListen(`${cfg.phoneSaved(phone)} ${cfg.askPurpose}`, fromVoice);
        return;
      }

      if (currentStep === "purpose") {
        const analysis = await refreshNavigation(text, fHost?.value || "");
        const resolvedPurpose = analysis?.suggested_purpose || text;
        const resolvedDept = analysis?.department || "Administration Office";
        if (fPurpose) {
          fPurpose.value = resolvedPurpose;
          flashField(fPurpose);
        }
        if (fDept) {
          fDept.value = resolvedDept;
          flashField(fDept);
        }
        if (analysis?.matched_faculty && fHost) {
          fHost.value = analysis.matched_faculty.full_name;
          flashField(fHost);
        }
        syncReviewCard();

        const ack = cfg.purposeSaved(resolvedPurpose, resolvedDept);
        if (analysis?.ask_host && !analysis?.matched_faculty) {
          currentStep = "host_name";
          updateStepTracker("host_name");
          await sayAndMaybeListen(`${ack} ${cfg.askHost}`, fromVoice);
        } else if (analysis?.matched_faculty) {
          await enterConfirmStep(ack);
        } else {
          // Even for fee/admissions/certificate, still optionally ask host so requirement #3 is always complete!
          currentStep = "host_name";
          updateStepTracker("host_name");
          await sayAndMaybeListen(`${ack} ${cfg.askHost}`, fromVoice);
        }
        return;
      }

      if (currentStep === "host_name") {
        if (matchesAnyWord(text, cfg.skipWords)) {
          if (fHost) fHost.value = "";
          await enterConfirmStep(cfg.hostSkipped);
          return;
        }
        if (fHost) {
          fHost.value = text;
          flashField(fHost);
        }
        // Re-check department in case visitor named a registered faculty member!
        const analysis = await refreshNavigation(fPurpose?.value || "", text);
        if (analysis?.matched_faculty) {
          if (fHost) fHost.value = analysis.matched_faculty.full_name;
          if (fDept && analysis.department) {
            fDept.value = analysis.department;
            flashField(fDept);
          }
        }
        await enterConfirmStep(cfg.hostSaved(fHost?.value || text));
        return;
      }

      if (currentStep === "confirm") {
        if (matchesAnyWord(text, cfg.yesWords)) {
          await submitVisitorViaApi();
          return;
        }
        if (matchesAnyWord(text, cfg.editWords)) {
          isConversationActive = false;
          appendMessage(cfg.editNotice, "ai");
          await speak(cfg.editNotice, currentLang, sessionToken);
          setVoiceState("confirm");
          return;
        }
        await sayAndMaybeListen(cfg.confirmRetry, fromVoice);
      }
    }

    async function startConversation() {
      cancelSpeechAndListening();
      isConversationActive = true;
      currentStep = "full_name";
      updateStepTracker("full_name");
      if (reviewCard) reviewCard.hidden = true;
      if (dynPassCard) dynPassCard.hidden = true;

      const cfg = LANG_CONFIG[currentLang];
      if (!SpeechRecognition && voiceStatus) {
        voiceStatus.textContent = cfg.micUnsupported;
      }
      await sayAndMaybeListen(`${cfg.welcome} ${cfg.askName}`, true);
    }

    // Event bindings
    voiceLangBtns.forEach((btn) => {
      btn.addEventListener("click", () => {
        setLanguage(btn.getAttribute("data-voice-lang"), true);
      });
    });

    // Keep global navbar language switcher synced too
    document.querySelectorAll(".lang-btn").forEach((btn) => {
      btn.addEventListener("click", () => {
        setLanguage(btn.getAttribute("data-lang"), true);
      });
    });

    if (fLang) {
      fLang.addEventListener("change", () => setLanguage(fLang.value, true));
    }

    // Live-sync manual form edits into the Review & Confirm card & campus map card
    [fName, fPhone, fPurpose, fHost, fDept].forEach((el) => {
      if (!el) return;
      el.addEventListener("input", syncReviewCard);
      el.addEventListener("change", () => {
        syncReviewCard();
        if (el === fDept && fDept.value) {
          refreshNavigation(fPurpose?.value || "", fHost?.value || "", fDept.value);
        }
      });
    });

    if (startBtn) startBtn.addEventListener("click", startConversation);

    if (stopBtn) {
      stopBtn.addEventListener("click", () => {
        isConversationActive = false;
        cancelSpeechAndListening();
        const cfg = LANG_CONFIG[currentLang];
        if (voiceStatus) voiceStatus.textContent = cfg.stopped;
        setVoiceState(currentStep === "confirm" ? "confirm" : "idle");
      });
    }

    if (repeatBtn) {
      repeatBtn.addEventListener("click", async () => {
        if (!lastSpokenPrompt) return;
        cancelSpeechAndListening();
        const myToken = sessionToken;
        await speak(lastSpokenPrompt, currentLang, myToken);
        if (myToken !== sessionToken) return;
        if (isConversationActive && currentStep !== "done") {
          await delay(260);
          const res = await listenOnce(currentLang, myToken);
          if (myToken === sessionToken && res.ok) {
            await processUserInput(res.transcript, true);
          } else if (myToken === sessionToken) {
            handleMicError(res.error, LANG_CONFIG[currentLang]);
          }
        } else {
          setVoiceState(currentStep === "confirm" ? "confirm" : "idle");
        }
      });
    }

    if (skipBtn) {
      skipBtn.addEventListener("click", async () => {
        if (currentStep !== "host_name") return;
        cancelSpeechAndListening();
        const cfg = LANG_CONFIG[currentLang];
        if (fHost) fHost.value = "";
        await enterConfirmStep(cfg.hostSkipped);
      });
    }

    if (restartBtn) {
      restartBtn.addEventListener("click", () => {
        cancelSpeechAndListening();
        isConversationActive = false;
        currentStep = "idle";
        updateStepTracker("idle");
        if (reviewCard) reviewCard.hidden = true;
        if (navCard) navCard.hidden = true;
        if (aiMessages) {
          aiMessages.innerHTML = "";
          appendMessage(LANG_CONFIG[currentLang].initialGreeting, "ai");
        }
        if (voiceStatus) {
          voiceStatus.textContent =
            "Microphone starts only after the assistant finishes speaking. Typing and manual form entry always work.";
        }
        setVoiceState("idle");
      });
    }

    if (speakDirBtn) {
      speakDirBtn.addEventListener("click", async () => {
        if (!lastNavigation?.guidance_text) return;
        cancelSpeechAndListening();
        await speak(lastNavigation.guidance_text, currentLang, sessionToken);
        setVoiceState(currentStep === "confirm" ? "confirm" : "idle");
      });
    }

    if (confirmRegisterBtn) {
      confirmRegisterBtn.addEventListener("click", async () => {
        cancelSpeechAndListening();
        await submitVisitorViaApi();
      });
    }

    if (editDetailsBtn) {
      editDetailsBtn.addEventListener("click", () => {
        isConversationActive = false;
        cancelSpeechAndListening();
        fName?.focus();
        setVoiceState("confirm");
      });
    }

    if (chatForm && chatInput) {
      chatForm.addEventListener("submit", async (e) => {
        e.preventDefault();
        const msg = chatInput.value.trim();
        if (!msg) return;
        chatInput.value = "";
        cancelSpeechAndListening();
        await processUserInput(msg, false);
      });
    }

    if (singleMicBtn) {
      singleMicBtn.addEventListener("click", async () => {
        cancelSpeechAndListening();
        const myToken = sessionToken;
        const res = await listenOnce(currentLang, myToken);
        if (myToken !== sessionToken) return;
        if (res.ok) {
          await processUserInput(res.transcript, true);
        } else {
          handleMicError(res.error, LANG_CONFIG[currentLang]);
        }
      });
    }

    document.querySelectorAll(".prompt-chip").forEach((chip) => {
      chip.addEventListener("click", async () => {
        const prompt = chip.getAttribute("data-prompt") || chip.textContent;
        cancelSpeechAndListening();
        await processUserInput(prompt, false);
      });
    });

    // Preserve standard HTML form submit cleanly (cancels any active voice loop)
    if (form) {
      form.addEventListener("submit", () => {
        cancelSpeechAndListening();
        isConversationActive = false;
      });
    }

    // Initialize UI in selected language
    setLanguage(currentLang, false);
    updateStepTracker("idle");
  });
})();
