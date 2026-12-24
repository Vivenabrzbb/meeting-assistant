import sys; sys.path.insert(0,'.')
from src.core import Meeting, Consent
def test_consent_gate():
    m=Meeting("meet","x")
    try: m.join(); assert False
    except PermissionError: pass
def test_join_leave():
    m=Meeting("zoom","x",Consent(True,transcription=True)); m.join()
    m.hear("V","hello"); assert m.transcript
    assert "Leaving" in m.hear("V","Bobby leave")
