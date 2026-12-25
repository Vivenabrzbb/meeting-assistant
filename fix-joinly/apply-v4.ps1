# Apply voice-first v4 controller into joinly, with UK locale/timezone.
# Run in PowerShell in the folder containing google_meet_v4.py.
# Recreates the container (env cannot change on restart), localhost only.

$old = docker ps -aq --filter "ancestor=ghcr.io/joinly-ai/joinly:latest"
if ($old) { docker rm -f $old | Out-Null }

docker run -d --name joinly-bobby `
  -p 127.0.0.1:8000:8000 `
  -e TZ=Europe/London `
  -e LANG=en_GB.UTF-8 `
  -e LANGUAGE=en_GB `
  -e BOBBY_MEET_KNOCKS=4 `
  -e BOBBY_MEET_KNOCK_SPACING=25 `
  ghcr.io/joinly-ai/joinly:latest

Start-Sleep -Seconds 8
docker cp google_meet_v4.py "joinly-bobby:/app/.venv/lib/python3.12/site-packages/joinly/providers/browser/platforms/google_meet.py"
docker restart joinly-bobby
Start-Sleep -Seconds 8
docker logs --tail 20 joinly-bobby
Write-Host ""
Write-Host "v4 voice bridge ready. Fresh Meet, host Open, stay in call."
Write-Host "Then run the join command from VOICE-BRIDGE.md."
Write-Host "Bobby may knock up to 4 times, 25s apart. Admit if lobby shows."
Write-Host "Logs: docker logs --tail 160 joinly-bobby"
