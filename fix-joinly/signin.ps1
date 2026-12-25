# One-time sign-in: dedicated Bobby Google account, done by Vishnu himself.
# Local screenshot viewer on http://127.0.0.1:6080/ (no noVNC, no apt
# install - that silently failed and nothing listened on 6080).
# Prereq: apply-v5.ps1 already run (container joinly-bobby + volume).

docker cp signin.sh "joinly-bobby:/tmp/signin.sh"
docker cp signin_server.py "joinly-bobby:/tmp/signin_server.py"
docker exec -u root joinly-bobby chown -R app:app /profile
Write-Host ""
Write-Host "Starting sign-in browser..."
$job = Start-Job { docker exec joinly-bobby sh /tmp/signin.sh }
# Wait until viewer really answers before opening it. If it never
# answers, show logs instead of a dead "fail to connect" page.
$ok = $false
foreach ($i in 1..30) {
  Start-Sleep -Seconds 2
  try {
    $r = Invoke-WebRequest -UseBasicParsing -TimeoutSec 3 "http://127.0.0.1:6080/health"
    if ($r.StatusCode -eq 200) { $ok = $true; break }
  } catch { }
}
if (-not $ok) {
  Write-Host "Sign-in viewer did not start. Container logs:"
  docker logs --tail 40 joinly-bobby
  Stop-Job $job -ErrorAction SilentlyContinue
  throw "signin viewer failed to start - paste logs above in chat"
}
Write-Host "Viewer ready: http://127.0.0.1:6080/"
Write-Host "Click the picture, then type. Create/sign in DEDICATED Bobby Google account yourself."
Write-Host "Do NOT use your main Vishnu account. Do NOT paste password in chat."
Write-Host "After sign-in shows account page, come back here and press Enter."
Start-Process "http://127.0.0.1:6080/"
Read-Host "Press Enter AFTER sign-in complete"
# Clean shutdown so Chromium flushes profile/cookies (no kill needed).
try { Invoke-RestMethod -Method Post -TimeoutSec 5 "http://127.0.0.1:6080/shutdown" -Body "{}" -ContentType "application/json" | Out-Null } catch { }
Wait-Job $job -Timeout 20 | Out-Null
Stop-Job $job -ErrorAction SilentlyContinue
Start-Sleep -Seconds 2
docker restart joinly-bobby
Start-Sleep -Seconds 8
docker logs --tail 20 joinly-bobby
Write-Host "Sign-in profile saved in volume bobby-profile. Now run Meet join command."
