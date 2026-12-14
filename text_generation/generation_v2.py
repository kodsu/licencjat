from huggingface_hub import hf_hub_download
from llama_cpp import Llama
import re


# ==========================================
# KONFIGURACJA MODELU
# ==========================================

MODEL_REPO = "speakleash/Bielik-Minitron-7B-v3.0-Instruct-GGUF"
MODEL_FILE = "minitron-Bielik-7B-v3.0-Instruct-GGUF.Q4_K_M.gguf"

N_CTX = 2048
N_THREADS = 6
N_BATCH = 256
re
# -1 oznacza próbę przeniesienia wszystkich warstw na GPU.
N_GPU_LAYERS = -1


# ==========================================
# POBIERANIE MODELU
# ==========================================

print("Pobieranie modelu...")

model_path = hf_hub_download(
    repo_id=MODEL_REPO,
    filename=MODEL_FILE
)


# ==========================================
# ŁADOWANIE MODELU
# ==========================================

print("Ładowanie Bielika z obsługą GPU (Vulkan)...")

llm = Llama(
    model_path=model_path,
    n_ctx=N_CTX,
    n_threads=N_THREADS,
    n_batch=N_BATCH,
    n_gpu_layers=N_GPU_LAYERS,
    verbose=True
)

print("\nModel gotowy!\n")


# ==========================================
# FUNKCJE POMOCNICZE
# ==========================================

def count_sentences(text):
    """
    Liczy zakończenia zdań.
    Zakłada standardową interpunkcję i brak skrótów
    kończących się kropką.
    """
    return len(re.findall(r'[.!?](?=\s|$)', text))


# ==========================================
# GENEROWANIE DYKTANDA
# ==========================================

def generate_dictation(
    topic="Jesienny spacer",
    sentences=5,
    difficulty="średni",
    target_rules=("rz/ż", "ó/u", "ch/h")
):
    if sentences < 1:
        raise ValueError("Liczba zdań musi być większa od zera.")

    rules = ", ".join(target_rules)

    prompt = f"""
Napisz dyktando w języku polskim.

Temat: {topic}
Liczba zdań: dokładnie {sentences}
Poziom trudności: {difficulty}
Uwzględnij trudności ortograficzne: {rules}.
- Nie dodawaj komentarzy ani wyjaśnień.
- Nie stosuj skrótów zakończonych kropką.

- Tekst ma być naturalny i spójny.
- Stosuj poprawną polszczyznę.
- Wykorzystuj różnorodne słownictwo.
- Wygeneruj dokładnie {sentences} zdań.
- Nie numeruj zdań.
- Nie oznaczaj trudnych wyrazów.

Zwróć wyłącznie treść dyktanda.
"""

    response = llm.create_chat_completion(
        messages=[
            {
                "role": "user",
                "content": prompt
            }
        ],
        temperature=0.7,
        top_p=0.9,
        max_tokens=min(500, sentences * 70 + 50),
        stream=True
    )

    generated_text = ""

    print("\n===== WYGENEROWANE DYKTANDO =====\n")

    for chunk in response:

        token = chunk["choices"][0]["delta"].get("content", "")

        if not token:
            continue

        generated_text += token

        # Szukamy zakończeń zdań.
        matches = list(
            re.finditer(r'[.!?](?=\s|$)', generated_text)
        )

        if len(matches) >= sentences:

            # Przycinamy tekst do wymaganej liczby zdań.
            generated_text = generated_text[
                :matches[sentences - 1].end()
            ]

            break

    generated_text = generated_text.strip()

    # Wyświetlamy dopiero gotowy, przycięty tekst.
    print(generated_text)

    print("\n=================================\n")

    return generated_text


# ==========================================
# URUCHOMIENIE
# ==========================================

if __name__ == "__main__":

    text = generate_dictation(
        topic="Powrót wiosny",
        sentences=5,
        difficulty="średni",
        target_rules=["rz/ż", "ó/u", "ch/h"]
    )

    print("Zwrócony tekst:")
    print(text)

    print("\nLiczba zdań:", count_sentences(text))