#!/usr/bin/env bash
# Mac / Linux: botni ishga tushirish
cd "$(dirname "$0")"

echo "1/3 Python tekshirilmoqda..."
python3 --version || { echo "XATO: python3 topilmadi. https://www.python.org dan o'rnating."; exit 1; }

if [ ! -x .venv/bin/python ]; then
  rm -rf .venv
  python3 -m venv .venv || { echo "XATO: virtual muhit yaratilmadi"; exit 1; }
fi

echo "2/3 Kutubxonalar o'rnatilmoqda (birinchi marta 1-2 daqiqa)..."
.venv/bin/python -m pip install --upgrade pip >/dev/null 2>&1
if ! .venv/bin/python -m pip install -r requirements.txt; then
  echo ""
  echo "XATO: kutubxonalar o'rnatilmadi. Yuqoridagi qizil yozuvlarni Claude'ga yuboring."
  exit 1
fi

[ -f .env ] || cp .env.example .env

echo "3/3 Bot ishga tushmoqda... (to'xtatish: Ctrl+C)"
.venv/bin/python bot.py 2>&1 | tee -a bot.log
