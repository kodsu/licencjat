from huggingface_hub import hf_hub_download
from llama_cpp import Llama

# Model
MODEL_REPO = "speakleash/Bielik-Minitron-7B-v3.0-Instruct-GGUF"
MODEL_FILE = "minitron-Bielik-7B-v3.0-Instruct-GGUF.Q4_K_M.gguf"

print("Pobieranie modelu...")

model_path = hf_hub_download(
    repo_id=MODEL_REPO,
    filename=MODEL_FILE
)

print("Ładowanie Bielika...")

llm = Llama(
    model_path=model_path,
    n_ctx=2048,
    n_threads=6,
    n_batch=128,
    verbose=False
)

print("Model gotowy!\n")


def generate_dictation(
    topic="Wycieczka do Oświęcimia",
    sentences=4,
    difficulty="wysoki",
    target_rules=("rz/ż", "ó/u", "ch/h")
):
    rules = ", ".join(target_rules)

    prompt = f"""
Napisz dyktando w języku polskim.

Temat: {topic}
Liczba zdań: dokładnie {sentences}
Poziom trudności: {difficulty}
Uwzględnij trudności ortograficzne: {rules}.

Wymagania:
- Tekst ma być naturalny i spójny.
- Wplataj trudne ortograficznie wyrazy naturalnie w tekst.
- Nie używaj bardzo długich zdań. 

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
        max_tokens=500
    )

    return response["choices"][0]["message"]["content"]


if __name__ == "__main__":
    text = generate_dictation(
        topic="Seks w autobusie",
        sentences=3,
        difficulty="średni",
        target_rules=["rz/ż", "ó/u", "ch/h"]
    )

    print("\n===== WYGENEROWANE DYKTANDO =====\n")
    print(text)
