# One-time sign-in: dedicated Bobby Google account, done by Vishnu himself.
# Opens container Chromium on local noVNC page. No password in chat/code.
# Prereq: apply-v5.ps1 already run (container joinly-bobby + volume).

Write-Host "Installing noVNC in container (one time, may take a minute)..."
docker exec -u root joinly-bobby sh -c "apt-get update -qq && apt-get install -y -qq --no-install-recommends novnc websockify >/tmp/apt.log 2>&1; echo apt-done"
docker cp signin.sh "joinly-bobby:/tmp/signin.sh"
docker exec -u root joinly-bobby chown -R app:app /profile
Write-Host ""
Write-Host "Starting sign-in browser..."
Write-Host "Open in your browser:  http://127.0.0.1:6080/vnc.html"
Write-Host "Click Connect. Create/sign in DEDICATED Bobby Google account yourself."
Write-Host "Do NOT use your main Vishnu account. Do NOT paste password in chat."
Write-Host "After sign-in shows account page, come back here and press Enter."
$job = Start-Job { docker exec joinly-bobby sh /tmp/signin.sh }
Start-Sleep -Seconds 6
Start-Process "http://127.0.0.1:6080/vnc.html"
Read-Host "Press Enter AFTER sign-in complete"
# pkill is not installed in the joinly container (procps missing), so
# stop the sign-in Chromium by scanning /proc instead. No extra package.
docker exec joinly-bobby sh -c 'for d in /proc/[0-9]*; do if grep -qa "user-data-dir=/profile" "$d/cmdline" 2>/dev/null; then kill "${d#/proc/}" 2>/dev/null || true; fi; done; true'
Start-Sleep -Seconds 3
docker restart joinly-bobby
Start-Sleep -Seconds 8
docker logs --tail 20 joinly-bobby
Write-Host "Sign-in profile saved in volume bobby-profile. Now run Meet join command."
