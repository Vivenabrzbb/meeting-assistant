# Apply patched google_meet.py into running joinly container.
# Run in PowerShell, in the folder containing google_meet.py + apply.ps1
# No keys. Server stays localhost only.

$cid = docker ps -q --filter "ancestor=ghcr.io/joinly-ai/joinly:latest"
if (-not $cid) { Write-Host "Joinly container not running. Start it first:"; Write-Host "docker run --rm -p 127.0.0.1:8000:8000 ghcr.io/joinly-ai/joinly:latest"; exit 1 }

docker cp google_meet.py "${cid}:/app/.venv/lib/python3.12/site-packages/joinly/providers/browser/platforms/google_meet.py"
docker restart $cid
Start-Sleep -Seconds 5
docker logs --tail 20 $cid
Write-Host ""
Write-Host "Patched + restarted. Now stay in Meet as host, quick access ON, run:"
Write-Host "python -m src.run_meet https://meet.google.com/nff-nkqo-esr --host-approved --transcription-approved --brain echo"
Write-Host "Admit Bobby from lobby within 90 seconds."
Write-Host "If it fails, paste: docker logs --tail 120 $cid"
Write-Host "Debug screenshot/html: docker cp ${cid}:/tmp . then look for joinly-meet-*.png"
