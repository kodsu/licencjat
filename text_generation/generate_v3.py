from huggingface_hub import hf_hub_download
from llama_cpp import Llama

import json
import re
import unicodedata
from pathlib import Path


# ==========================================
# KONFIGURACJA POD RYZEN 5 4500U (CPU AVX2)
# ==========================================

# Opcja 1 (Polecana - najszybsza i najczystsza polszczyzna w 4B):
MODEL_REPO = "bartowski/google_gemma-3-4b-it-GGUF"
MODEL_FILE = "google_gemma-3-4b-it-Q4_K_M.gguf"

# Opcja 2 (Polski Bielik 4.5B w wersji Q4_K_M - odkomentuj jeśli wolisz Bielika):
# MODEL_REPO = "second-state/Bielik-4.5B-v3.0-Instruct-GGUF"
# MODEL_FILE = "Bielik-4.5B-v3.0-Instruct-Q4_K_M.gguf"

N_CTX = 512
N_THREADS = 6       # Dokładnie 6 fizycznych rdzeni Ryzena 5 4500U
N_BATCH = 256       # Optymalne przetwarzanie promptu na AVX2
N_GPU_LAYERS = 0    # Wyłączamy Vega 6 (Vulkan daje błędy FP16 i spowalnia)


# ==========================================
# KONFIGURACJA ZAPISU
# ==========================================

OUTPUT_JSON = (
    Path(__file__).resolve().parents[1]
    / "dyktanda.json"
)


# ==========================================
# POBIERANIE I ŁADOWANIE MODELU
# ==========================================

print(f"Pobieranie modelu {MODEL_FILE}...")
model_path = hf_hub_download(
    repo_id=MODEL_REPO,
    filename=MODEL_FILE
)

print("Ładowanie modelu na CPU (Ryzen AVX2)...")
llm = Llama(
    model_path=model_path,
    n_ctx=N_CTX,
    n_threads=N_THREADS,
    n_threads_batch=N_THREADS,
    n_batch=N_BATCH,
    n_gpu_layers=N_GPU_LAYERS,
    use_mmap=True,
    verbose=False
)

print("Model gotowy!\n")


# ==========================================
# FUNKCJE POMOCNICZE
# ==========================================

def clean_markdown(text):
    text = text.replace("*", "").replace("#", "").replace("_", "")
    text = re.sub(r"^\s*[-•\d.)]+\s*", "", text, flags=re.MULTILINE)
    return text.strip()


def split_sentences(text):
    text = clean_markdown(text)
    raw_sentences = re.split(r"(?<=[.!?])\s+", text)
    return [
        s.strip()
        for s in raw_sentences
        if s.strip() and s.strip()[-1] in ".!?"
    ]


def make_slug(text):
    text = text.lower()
    polish_chars = {
        "ą": "a", "ć": "c", "ę": "e",
        "ł": "l", "ń": "n", "ó": "o",
        "ś": "s", "ź": "z", "ż": "z"
    }
    for char, replacement in polish_chars.items():
        text = text.replace(char, replacement)

    text = unicodedata.normalize("NFKD", text)
    text = text.encode("ascii", "ignore").decode("ascii")
    text = re.sub(r"[^a-z0-9]+", "-", text)
    return text.strip("-")


def load_dictations():
    if not OUTPUT_JSON.exists():
        return {"version": 1, "dictations": []}

    with open(OUTPUT_JSON, "r", encoding="utf-8") as file:
        data = json.load(file)

    if "version" not in data or "dictations" not in data:
        raise ValueError("Nieprawidłowy format pliku JSON.")

    return data


def save_dictation(title, sentences):
    data = load_dictations()
    existing_dictations = data["dictations"]

    numbers = [item.get("number", 0) for item in existing_dictations]
    next_number = max(numbers, default=0) + 1

    slug = make_slug(title)
    dictation_id = f"{next_number}-{slug}"

    new_dictation = {
        "id": dictation_id,
        "number": next_number,
        "title": title,
        "sentences": sentences
    }

    data["dictations"].append(new_dictation)
    OUTPUT_JSON.parent.mkdir(parents=True, exist_ok=True)

    with open(OUTPUT_JSON, "w", encoding="utf-8") as file:
        json.dump(data, file, ensure_ascii=False, indent=2)

    print(f"Zapisano dyktando: {dictation_id}")
    print(f"Plik: {OUTPUT_JSON}")

    return new_dictation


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

    # Instrukcja w jednej wiadomości user (działa identycznie dobrze na Gemma 3 i Bieliku)
    prompt = f"""Jesteś nauczycielem języka polskiego. Napisz sensowne, spójne dyktando na temat: {topic}.
Poziom trudności: {difficulty}. Wpleć naturalnie słowa z trudnościami ortograficznymi.

Zasady:
Napisz dokładnie {sentences} zdań.
Pomiń numerację zdań. 
Każde zdanie umieść w osobnej linii.
Pisz zwykłym tekstem, bez tytułu, bez numeracji i bez formatowania.

Przykład formatu (dla 2 zdań):
Wczoraj wieczorem mój przyjaciel zauważył na drzewie rzadkiego puszczyka.
Głośne pohukiwanie ptaka rozbrzmiewało w całym ciemnym lesie.

Dyktando:"""

    response = llm.create_chat_completion(
        messages=[{"role": "user", "content": prompt}],
        temperature=0.65,
        top_p=0.9,
        max_tokens=min(400, sentences * 65 + 40),
        stream=True
    )

    generated_text = ""
    print("\n===== WYGENEROWANE DYKTANDO =====\n")

    for chunk in response:
        token = chunk["choices"][0]["delta"].get("content", "")
        if not token:
            continue

        generated_text += token

        complete_sentences = split_sentences(generated_text)
        if len(complete_sentences) > sentences:
            break

    sentence_list = split_sentences(generated_text)[:sentences]

    print("\n".join(sentence_list))
    print("\n=================================\n")

    if len(sentence_list) != sentences:
        print(
            f"UWAGA: Oczekiwano {sentences} zdań, "
            f"ale wygenerowano {len(sentence_list)}."
        )
        return None

    return sentence_list


# ==========================================
# URUCHOMIENIE
# ==========================================

if __name__ == "__main__":
    topic = "stare biurko"

    sentence_list = generate_dictation(
        topic=topic,
        sentences=4,
        difficulty="średni",
        target_rules=["rz/ż", "ó/u", "ch/h"]
    )

    if sentence_list:
        print("Zdania do zapisania:")
        for i, sentence in enumerate(sentence_list, start=1):
            print(f"{i}. {sentence}")

        saved = save_dictation(
            title=topic,
            sentences=sentence_list
        )
        print("\nLiczba zdań:", len(saved["sentences"]))