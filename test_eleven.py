import os
from elevenlabs.client import ElevenLabs
from elevenlabs import VoiceSettings
from dotenv import load_dotenv

load_dotenv(dotenv_path=".env.local")
client = ElevenLabs(api_key=os.getenv("ELEVENLABS_API_KEY"))
response = client.text_to_speech.convert(
    text="Wczoraj wybraliśmy się na długi spacer po lesie. Wśród pożółkłych liści dostrzegliśmy niewielkiego jeża.",
    voice_id="hIssydxXZ1WuDorjx6Ic",
    model_id="eleven_v4",
  )
with open("output.mp3", "wb") as f:
  f.write(b"".join(response))
print("Saved output.mp3")

