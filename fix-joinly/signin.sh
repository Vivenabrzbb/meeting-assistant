#!/bin/sh
# One-time dedicated Bobby Google sign-in, inside joinly container.
# Vishnu opens http://127.0.0.1:6080/vnc.html on his laptop and
# signs in himself. No password touches chat, code or logs.
set -e
export DISPLAY=:99
mkdir -p /profile
rm -f /profile/SingletonLock /profile/SingletonCookie /profile/SingletonSocket
Xvfb :99 -screen 0 1280x720x24 >/tmp/xvfb.log 2>&1 &
sleep 2
x11vnc -display :99 -localhost -nopw -forever -shared -rfbport 5900 >/tmp/x11vnc.log 2>&1 &
# noVNC web client (installed by signin.ps1 as root; fallback: VNC viewer on 5900)
if [ -d /usr/share/novnc ]; then
  websockify --web=/usr/share/novnc 6080 localhost:5900 >/tmp/websockify.log 2>&1 &
fi
CHROME=$(/app/.venv/bin/python -c "from playwright.sync_api import sync_playwright; p=sync_playwright().start(); print(p.chromium.executable_path); p.stop()")
echo "[bobby-signin] chromium: $CHROME"
echo "[bobby-signin] open http://127.0.0.1:6080/vnc.html and sign in dedicated Bobby account"
exec "$CHROME" \
  --user-data-dir=/profile \
  --no-sandbox --disable-dev-shm-usage --disable-gpu \
  --lang=en-GB --window-size=1280,720 \
  --use-fake-ui-for-media-stream \
  https://accounts.google.com/
