import os
import requests

TOKEN = os.environ.get("TELEGRAM_TOKEN", "").strip()
CHAT_ID = os.environ.get("TELEGRAM_CHAT_ID", "").strip()
BASE_URL = "".join(["https://api.", "telegram.org/bot", TOKEN])

def enviar_mensagem(texto: str):
    if not TOKEN or not CHAT_ID:
        raise ValueError("TELEGRAM_TOKEN ou TELEGRAM_CHAT_ID nao configurados nos Secrets.")
    url = f"{BASE_URL}/sendMessage"
    payload = {
        "chat_id": CHAT_ID,
        "text": texto,
        "parse_mode": "HTML"
    }
    resp = requests.post(url, json=payload, timeout=30)
    resp.raise_for_status()
    return resp.json()

def enviar_video_bruto(caminho_video: str, legenda: str = ""):
    if not os.path.exists(caminho_video):
        raise FileNotFoundError(f"Arquivo nao encontrado: {caminho_video}")

    url = f"{BASE_URL}/sendDocument"
    with open(caminho_video, "rb") as arquivo:
        files = {"document": arquivo}
        data = {
            "chat_id": CHAT_ID,
            "caption": legenda[:1024],
            "parse_mode": "HTML"
        }
        resp = requests.post(url, data=data, files=files, timeout=120)
        resp.raise_for_status()
        return resp.json()

if __name__ == "__main__":
    enviar_mensagem(
        "✅ <b>Conexão Nuvem → iPhone Ativada!</b>\n\n"
        "O <b>@Vendas_24hr_bot</b> está pronto para entregar seus vídeos aprovados em qualidade original."
    )
    print("Mensagem de teste enviada com sucesso!")
