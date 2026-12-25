#!/bin/sh
# One-time dedicated Bobby Google sign-in, inside joinly container.
# No noVNC/apt: signin_server.py (stdlib + Playwright already in the
# container) serves a screenshot viewer on 6080, host 127.0.0.1 only.
# Vishnu signs in himself. No password touches chat, code or logs.
set -e
export DISPLAY=:99
mkdir -p /profile
rm -f /profile/SingletonLock /profile/SingletonCookie /profile/SingletonSocket
if command -v Xvfb >/dev/null 2>&1; then
  Xvfb :99 -screen 0 1280x720x24 >/tmp/xvfb.log 2>&1 &
  sleep 2
fi
echo "[bobby-signin] open http://127.0.0.1:6080/ and sign in dedicated Bobby account"
exec /app/.venv/bin/python /tmp/signin_server.py
