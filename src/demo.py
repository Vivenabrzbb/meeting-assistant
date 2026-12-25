from .core import Meeting, Consent
from .adapters.base import EchoAdapter
m=Meeting("zoom","https://zoom.us/j/example",Consent(host_approved=True,transcription=True))
print(m.join()); a=EchoAdapter()
for line in ["Bobby, check my work please","Bobby leave"]:
    print("Vishnu:",line); print(m.hear("Vishnu",line) or a.reply(m.transcript,line))
print("Transcript saved:",m.transcript)
