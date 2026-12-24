from dataclasses import dataclass, field

@dataclass
class Consent:
    host_approved: bool=False
    announced: bool=False
    transcription: bool=False
    def can_transcribe(self): return self.host_approved and self.announced and self.transcription

@dataclass
class Meeting:
    platform: str; url: str; consent: Consent=field(default_factory=Consent)
    joined: bool=False; transcript: list=field(default_factory=list)
    def join(self):
        if not self.consent.host_approved: raise PermissionError("Host consent needed before joining")
        self.joined=True; self.consent.announced=True
        return "Hi, I am Bobby, an AI assistant invited by the host. Say 'Bobby leave' anytime."
    def hear(self, speaker, text):
        if not self.joined: raise RuntimeError("Not joined")
        if "bobby leave" in text.lower(): self.joined=False; return "Leaving now. Thanks."
        if self.consent.can_transcribe(): self.transcript.append((speaker,text))
        return None
