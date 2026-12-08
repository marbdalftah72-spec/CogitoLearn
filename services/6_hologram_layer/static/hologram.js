// الشاشة والهرم (تاسك محمد علاء).
// بيعرض الشخصية 4 مرات في الاتجاهات الأربعة حوالين قاعدة الهرم، بخلفية سوداء،
// وكل نسخة مقلوبة رأسياً ومدارة عشان تبان صح في الانعكاس.
// الحساب: S = min(عرض الشاشة, ارتفاع الشاشة / 2) — نفس معادلة hologram/pyramid.py
const board = document.getElementById('board');
const guides = document.getElementById('guides');
const sizeEl = document.getElementById('size');
const stateEl = document.getElementById('state');
const qs = new URLSearchParams(location.search);

// إعدادات قابلة للمعايرة على الهرم الحقيقي (تتحفظ في المتصفح)
const CAL_KEY = 'cogito.hologram.calibration.v1';
const defaultCal = [
  { rot: 0,   flip: true },  // فوق
  { rot: 90,  flip: true },  // يمين
  { rot: 180, flip: true },  // تحت
  { rot: -90, flip: true },  // شمال
];
let cal = JSON.parse(localStorage.getItem(CAL_KEY) || 'null') || defaultCal;

function computeLayout() {
  const W = window.innerWidth, H = window.innerHeight;
  const S = Math.min(W, H / 2);          // ضلع قاعدة الهرم بالبكسل
  const viewW = S;                        // عرض الصورة
  const viewH = S / 2;                    // عمق الصورة (بُعد الانعكاس)
  const cx = W / 2, cy = H / 2;
  return {
    S, viewW, viewH, cx, cy,
    centers: [
      [cx, cy - S / 2 - viewH / 2],        // فوق
      [cx + S / 2 + viewW / 2, cy],        // يمين
      [cx, cy + S / 2 + viewH / 2],        // تحت
      [cx - S / 2 - viewW / 2, cy],        // شمال
    ],
  };
}

function build() {
  board.innerHTML = '';
  guides.innerHTML = '';
  const { S, viewW, viewH, cx, cy, centers } = computeLayout();
  sizeEl.textContent = `S=${Math.round(S)}px · صورة ${Math.round(viewW)}×${Math.round(viewH)}`;

  const names = ['north', 'east', 'south', 'west'];
  centers.forEach(([x, y], i) => {
    const wrap = document.createElement('div');
    wrap.className = 'view';
    wrap.style.width = viewW + 'px';
    wrap.style.height = viewH + 'px';
    wrap.style.left = (x - viewW / 2) + 'px';
    wrap.style.top = (y - viewH / 2) + 'px';
    const c = cal[i] || defaultCal[i];
    const flip = c.flip ? -1 : 1;
    wrap.style.transform = `rotate(${c.rot}deg) scaleY(${flip})`;
    const frame = document.createElement('iframe');
    frame.src = `avatar.html?view=${names[i]}&v=${Date.now()}`;
    frame.setAttribute('scrolling', 'no');
    frame.title = `avatar-${names[i]}`;
    wrap.appendChild(frame);
    board.appendChild(wrap);
  });

  // إرشادات: مربع القاعدة + مكان كل وش
  const sq = document.createElement('div');
  sq.className = 'sq';
  sq.style.width = S + 'px';
  sq.style.height = S + 'px';
  sq.style.left = (cx - S / 2) + 'px';
  sq.style.top = (cy - S / 2) + 'px';
  guides.appendChild(sq);
  const lbl = document.createElement('div');
  lbl.className = 'lbl';
  lbl.textContent = 'قاعدة الهرم — حط الهرم جوه المربع ده';
  lbl.style.left = (cx - S / 2) + 'px';
  lbl.style.top = (cy - S / 2 - 18) + 'px';
  guides.appendChild(lbl);
}

build();
addEventListener('resize', build);

// معايرة على الأرض: 1-4 تختار النسخة، [ و ] بتلف 90°، F بتقلب
let selected = 0;
addEventListener('keydown', (e) => {
  if (e.key === 'g' || e.key === 'G') {
    guides.style.display = guides.style.display === 'none' ? 'block' : 'none';
  }
  if (['1', '2', '3', '4'].includes(e.key)) selected = Number(e.key) - 1;
  if (e.key === '[') cal[selected].rot -= 90;
  if (e.key === ']') cal[selected].rot += 90;
  if (e.key === 'f' || e.key === 'F') cal[selected].flip = !cal[selected].flip;
  if (['[', ']', 'f', 'F'].includes(e.key)) {
    localStorage.setItem(CAL_KEY, JSON.stringify(cal));
    build();
  }
});

// حالة الجلسة على الشاشة
const ws = new WebSocket(`${location.protocol === 'https:' ? 'wss' : 'ws'}://${location.host}/ws`);
ws.onmessage = (ev) => {
  try { stateEl.textContent = JSON.parse(ev.data).state; } catch (_) {}
};
ws.onclose = () => setTimeout(() => location.reload(), 4000);
