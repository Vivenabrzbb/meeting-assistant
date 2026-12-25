# v5 dedicated Bobby account: persistent profile volume + signed-in voice join.
# Run in PowerShell in folder containing google_meet_v5.py etc.
# Profile volume bobby-profile survives container removal. Localhost only.

docker volume create bobby-profile | Out-Null
$old = docker ps -aq --filter "ancestor=ghcr.io/joinly-ai/joinly:latest"
if ($old) { docker rm -f $old | Out-Null }

docker run -d --name joinly-bobby `
  -p 127.0.0.1:8000:8000 `
  -p 127.0.0.1:5900:5900 `
  -p 127.0.0.1:6080:6080 `
  -v bobby-profile:/profile `
  -e TZ=Europe/London `
  -e LANG=en_GB.UTF-8 `
  -e LANGUAGE=en_GB `
  -e BOBBY_PROFILE_DIR=/profile `
  -e BOBBY_MEET_KNOCKS=2 `
  -e BOBBY_MEET_KNOCK_SPACING=25 `
  ghcr.io/joinly-ai/joinly:latest

Start-Sleep -Seconds 8
docker exec -u root joinly-bobby chown -R app:app /profile
$base = "/app/.venv/lib/python3.12/site-packages/joinly/providers/browser"
docker cp google_meet_v5.py "joinly-bobby:$base/platforms/google_meet.py"
docker cp browser_session_v5.py "joinly-bobby:$base/browser_session.py"
docker cp signin.sh "joinly-bobby:/tmp/signin.sh"
docker cp signin_server.py "joinly-bobby:/tmp/signin_server.py"
docker restart joinly-bobby
Start-Sleep -Seconds 8
docker logs --tail 20 joinly-bobby
Write-Host ""
Write-Host "v5 ready. FIRST TIME ONLY: run .\signin.ps1 and sign in dedicated Bobby account yourself."
Write-Host "Then fresh Meet host Open, run join command. Voice only, no chat."
Write-Host "Logs: docker logs --tail 160 joinly-bobby"
