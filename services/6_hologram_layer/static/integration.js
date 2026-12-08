// التجميع والاختبار (تاسك يمنى): اختبار آلي للمسار الكامل + شيك ليست التجميع.
const QUESTIONS = [
  'اشرح الattention في المحاضرة',
  'إيه مستويات بلوم الستة؟',
  'الطقس بكرة هيكون عامل إيه؟',
];

const STEPS = [
  'تركيب الهرم الشفاف',
  'وضع التابلت في المكان المناسب',
  'ضبط عرض الصور الأربع',
  'اختبار انعكاس الشخصية',
  'تجربة الأسئلة والإجابات',
  'إصلاح أخطاء الصوت والعرض',
  'تجهيز الديمو النهائي',
];
const KEY = 'cogito.integration.checklist.v1';
let done = JSON.parse(localStorage.getItem(KEY) || '[]');

const tbody = document.querySelector('#tbl tbody');
const btn = document.getElementById('run');
const checks = document.getElementById('checks');

STEPS.forEach((step, i) => {
  const label = document.createElement('label');
  const cb = document.createElement('input');
  cb.type = 'checkbox';
  cb.checked = done.indexOf(i) >= 0;
  cb.onchange = () => {
    if (cb.checked) { if (done.indexOf(i) < 0) done.push(i); }
    else { done = done.filter((x) => x !== i); }
    localStorage.setItem(KEY, JSON.stringify(done));
  };
  label.appendChild(cb);
  label.appendChild(document.createTextNode((i + 1) + '. ' + step));
  checks.appendChild(label);
});

btn.onclick = async () => {
  btn.disabled = true;
  tbody.innerHTML = '';
  for (const q of QUESTIONS) {
    const started = performance.now();
    let ok = false, sources = '-', note = '';
    try {
      const res = await fetch('/api/ask', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ question: q, lecture_id: 'default', student_id: 'test' }),
      });
      const data = await res.json();
      ok = res.ok && !!data.answer;
      sources = (data.sources || []).join(', ') || '-';
      if (data.abstained) { note = ' (امتناع صحيح)'; ok = true; }
    } catch (err) {
      note = err.message;
    }
    const ms = Math.round(performance.now() - started);
    const tr = document.createElement('tr');
    const cls = ok ? 'ok' : 'bad';
    tr.innerHTML = '<td>' + q + '</td><td class="' + cls + '">' + (ok ? 'نجح' : 'فشل') +
      note + '</td><td>' + ms + ' ms</td><td>' + sources + '</td>';
    tbody.appendChild(tr);
  }
  btn.disabled = false;
};
