#!/usr/bin/env bash
# تشغيل الديمو كامل: سيرفر الهولوجرام + محاكي جلسة.
#   ./run_demo.sh            -> وضع mock (من غير باك-إند)
#   ./run_demo.sh real URL   -> بيوصل على gateway الخدمة 5
set -euo pipefail
cd "$(dirname "$0")"

MODE="${1:-mock}"
PY="${PYTHON:-python3}"

if [ "$MODE" = "real" ]; then
  export COGITO_GATEWAY_URL="${2:-http://127.0.0.1:8000}"
  export HOLOGRAM_MOCK=0
else
  export HOLOGRAM_MOCK=1
fi

echo "== محاكي الجلسة =="
"$PY" sim/simulate_session.py $( [ "$MODE" = "real" ] && echo "--url $COGITO_GATEWAY_URL" || echo "--mock" ) || true

echo
echo "== سيرفر الواجهات =="
echo "الصوت:        http://127.0.0.1:8100/static/voice.html"
echo "الأفاتار:     http://127.0.0.1:8100/static/avatar.html"
echo "الشاشة/الهرم: http://127.0.0.1:8100/static/hologram.html"
echo "التجميع:      http://127.0.0.1:8100/static/integration.html"
exec "$PY" -m hologram.server
