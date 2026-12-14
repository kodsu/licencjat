from dotenv import load_dotenv
from google import genai
from pathlib import Path
import os

# Load environment variables from .env
PROJECT_ROOT = Path(__file__).resolve().parent.parent
load_dotenv(PROJECT_ROOT / ".env.local")

api_key = os.getenv("GEMINI_API_KEY")

if not api_key:
    raise ValueError("Missing GEMINI_API_KEY")

client = genai.Client(api_key=api_key)

response = client.models.generate_content(
    model="gemini-3.5-flash-lite",
    contents="""
Napisz naturalny, spójny tekst w języku polskim o długości 300–400 słów na dowolny temat.

WAŻNE: Tekst MUSI zawierać liczne, celowo wprowadzone błędy ortograficzne. Nie pisz poprawnego tekstu. Nie ignoruj tego wymagania.

Wymagania dotyczące błędów:
- Co najmniej 20 błędów ortograficznych w całym tekście.
- Błędy powinny występować regularnie w różnych częściach tekstu.
- Wykorzystuj przede wszystkim:
  * zamiany ó/u (np. król → krul, ogórek → ogurek),
  * zamiany rz/ż (np. rzeka → żeka),
  * zamiany ch/h (np. hałas → chałas),
  * błędną pisownię ą i ę,
  * błędną pisownię nie z różnymi częściami mowy,
  * błędną pisownię łączną i rozdzielną,
  * błędną wielkość liter.
- Rozkładaj błędy nierównomiernie. Niektóre zdania mogą być poprawne, inne mogą zawierać kilka błędów.
- Błędy mają być realistyczne i przypominać pomyłki popełniane przez rodzimych użytkowników języka polskiego.

Zachowaj naturalną składnię, gramatykę, interpunkcję i sens wypowiedzi. Nie wprowadzaj celowych błędów stylistycznych ani losowych literówek.

Wygeneruj wyłącznie tekst. Nie dodawaj komentarzy, wyjaśnień ani listy błędów.

Przed zwróceniem odpowiedzi sprawdź, czy rzeczywiście zawiera ona minimum 20 błędów ortograficznych. Jeśli nie, popraw tekst.
"""
)

print(response.text)