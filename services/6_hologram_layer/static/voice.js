// الصوت والمحادثة (تاسك نور).
// 1) إذن الميكروفون  2) تحويل الكلام لنص  3) استدعاء الRAG  4) نطق الإجابة
// 5) حالات Listening / Thinking / Speaking  6) معالجة الأخطاء والمقاطعة
const pState = document.getElementById('p-state');
const pMic = document.getElementById('p-mic');
const pStt = document.getElementById('p-stt');
const pTts = document.getElementById('p-tts');
const log = document.getElementById('log');
const txt = document.getElementById('txt');
const btnTalk = document.getElementById('btn-talk');
const btnStop = document.getElementById('btn-stop');
const btnSend = document.getElementById('btn-send');

let state = 'idle';
let recognition = null;
let speaking = false;
let stream = null;

function setState(next, cls) {
  state = next;
  pState.textContent = next;
  pState.className = 'pill' + (cls ? ' ' + cls : '');
}

function pill(el, text, cls) {
  el.textContent = text;
  el.className = 'pill' + (cls ? ' ' + cls : '');
}

function addTurn(kind, text, meta) {
  const div = document.createElement('div');
  div.className = 'turn ' + kind;
  div.textContent = text;
  if (meta) {
    const m = document.createElement('div');
    m.className = 'meta';
    m.textContent = meta;
    div.appendChild(m);
  }
  log.prepend(div);
}

async function ensureMic() {
  if (stream) return true;
  try {
    stream = await navigator.mediaDevices.getUserMedia({ audio: true });
    pill(pMic, 'ميكروفون: تمام', 'on');
    return true;
  } catch (err) {
    pill(pMic, 'ميكروفون: مرفوض', 'err');
    addTurn('a', 'مش قادر أوصل للميكروفون: ' + err.message + '\nاكتب السؤال في الخانة تحت، الديمو هيكمل عادي.');
    return false;
  }
}

const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
function buildRecognition() {
  if (!SR) {
    pill(pStt, 'تحويل الكلام: مش مدعوم', 'err');
    return null;
  }
  const rec = new SR();
  rec.lang = 'ar-EG';
  rec.interimResults = true;
  rec.continuous = false;
  rec.maxAlternatives = 1;

  rec.onstart = () => { setState('listening', 'on'); };
  rec.onresult = (ev) => {
    let finalText = '';
    for (let i = ev.resultIndex; i < ev.results.length; i++) {
      if (ev.results[i].isFinal) finalText += ev.results[i][0].transcript;
      else txt.value = ev.results[i][0].transcript;
    }
    if (finalText.trim()) {
      txt.value = '';
      ask(finalText.trim(), 'voice');
    }
  };
  rec.onerror = (ev) => {
    pill(pStt, 'تحويل الكلام: ' + ev.error, 'err');
    if (ev.error !== 'no-speech') {
      addTurn('a', 'خطأ في تحويل الكلام: ' + ev.error + ' — اكتب السؤال بدل الكلام.');
    }
    setState('idle');
  };
  rec.onend = () => { if (state === 'listening') setState('idle'); };
  pill(pStt, 'تحويل الكلام: تمام', 'on');
  return rec;
}
recognition = buildRecognition();

function speak(text) {
  if (!('speechSynthesis' in window)) {
    pill(pTts, 'نطق: مش مدعوم', 'err');
    setState('idle');
    return;
  }
  speechSynthesis.cancel();
  const u = new SpeechSynthesisUtterance(text);
  u.lang = 'ar-EG';
  u.rate = 1.0;
  const ar = speechSynthesis.getVoices().find((v) => v.lang && v.lang.startsWith('ar'));
  if (ar) u.voice = ar;
  u.onstart = () => { speaking = true; setState('speaking', 'on'); };
  u.onend = () => { speaking = false; setState('idle'); };
  u.onerror = () => { speaking = false; setState('idle'); };
  speechSynthesis.speak(u);
  pill(pTts, 'نطق: تمام', 'on');
}

async function ask(question, source) {
  if (!question) return;
  addTurn('q', question, source === 'voice' ? 'بالصوت' : 'بالكتابة');
  setState('thinking', 'on');
  const started = performance.now();
  try {
    const res = await fetch('/api/ask', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ question: question, lecture_id: 'default', student_id: 'demo' }),
    });
    const data = await res.json();
    if (!res.ok) throw new Error(data.detail || ('HTTP ' + res.status));
    const ms = Math.round(performance.now() - started);
    const srcs = (data.sources || []).join(', ') || '-';
    const meta = 'مصادر: ' + srcs + ' · ' + ms + ' ms' +
      (data.abstained ? ' · امتناع (' + (data.abstain_reason || 'no_evidence') + ')' : '');
    addTurn('a', data.answer, meta);
    speak(data.answer);
  } catch (err) {
    setState('error', 'err');
    addTurn('a', 'فشل استدعاء الباك-إند: ' + err.message);
    setTimeout(() => setState('idle'), 1200);
  }
}

btnTalk.onclick = async () => {
  if (!recognition) {
    addTurn('a', 'المتصفح مش بيدعم تحويل الكلام. استخدم خانة الكتابة.');
    return;
  }
  if (speaking) { speechSynthesis.cancel(); speaking = false; setState('idle'); }
  if (!(await ensureMic())) return;
  try { recognition.start(); } catch (e) { /* كان شغال */ }
};

btnStop.onclick = () => {
  if (speechSynthesis) speechSynthesis.cancel();
  if (recognition) { try { recognition.stop(); } catch (e) {} }
  speaking = false;
  setState('idle');
};

btnSend.onclick = () => {
  const q = txt.value.trim();
  txt.value = '';
  ask(q, 'text');
};

txt.addEventListener('keydown', (e) => { if (e.key === 'Enter') btnSend.click(); });

addEventListener('keydown', (e) => {
  if (e.code === 'Space' && document.activeElement !== txt) {
    e.preventDefault();
    btnTalk.click();
  }
});

const wsProto = location.protocol === 'https:' ? 'wss' : 'ws';
const ws = new WebSocket(wsProto + '://' + location.host + '/ws');
ws.onmessage = (ev) => {
  try {
    const e = JSON.parse(ev.data);
    if (['listening', 'thinking', 'speaking'].indexOf(e.state) >= 0) setState(e.state, 'on');
    else if (e.state === 'error') setState('error', 'err');
    else setState('idle');
  } catch (err) {}
};
ws.onclose = () => setTimeout(() => location.reload(), 4000);

fetch('/api/health').then((r) => r.json()).then((h) => {
  if (!h.gateway_reachable) {
    addTurn('a', 'الباك-إند مش راد دلوقتي: ' + (h.gateway.error || '') +
      '\nشغّل الخدمة 5 أو HOLOGRAM_MOCK=1 وهيكمل الديمو بإجابات تجريبية.');
  }
}).catch(() => {});
