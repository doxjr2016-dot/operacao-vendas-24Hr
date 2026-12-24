import os
import re
import asyncio
import subprocess
import requests
import edge_tts
from io import BytesIO
from PIL import Image

PASTA_TEMP = "temp_midia"
PASTA_FOTOS_VITRINE = "docs/imagens"
ELEVENLABS_KEY = os.environ.get("ELEVENLABS_API_KEY", "").strip()
PIXABAY_KEY = os.environ.get("PIXABAY_API_KEY", "").strip()

def limpar_texto_para_voz(texto: str) -> str:
    texto = re.sub(r"R\$\s*(\d+)[,.]00", r"\1 reais", texto)
    texto = re.sub(r"R\$\s*(\d+)[,.](\d+)", r"\1 reais e \2 centavos", texto)
    texto = re.sub(r"R\$\s*(\d+)", r"\1 reais", texto)
    substituicoes = {
        "USB": "u ésse bê",
        "LED": "lédi",
        "Wi-Fi": "uai fai",
        "Bluetooth": "blútúf",
        "3D": "três dê",
        "HD": "agá dê",
        "#": ""
    }
    for k, v in substituicoes.items():
        texto = re.sub(re.escape(k), v, texto, flags=re.IGNORECASE)
    return texto

async def _gerar_locucao_edge(texto: str, caminho_audio: str):
    comunicador = edge_tts.Communicate(texto, voice="pt-BR-FranciscaNeural", rate="+5%")
    await comunicador.save(caminho_audio)

def gerar_audio_humano(texto: str, caminho_audio: str):
    texto_limpo = limpar_texto_para_voz(texto)
    if ELEVENLABS_KEY:
        try:
            voice_id = "pNInz6obpgDQGcFmaJgB"
            host_el = "api." + "elevenlabs" + ".io"
            url = f"https://{host_el}/v1/text-to-speech/{voice_id}"
            headers = {"xi-api-key": ELEVENLABS_KEY, "Content-Type": "application/json"}
            payload = {
                "text": texto_limpo,
                "model_id": "eleven_multilingual_v2",
                "voice_settings": {"stability": 0.55, "similarity_boost": 0.80, "style": 0.25}
            }
            r = requests.post(url, json=payload, headers=headers, timeout=20)
            if r.status_code == 200 and len(r.content) > 5_000:
                with open(caminho_audio, "wb") as f:
                    f.write(r.content)
                return
        except Exception as e:
            print(f"Aviso ElevenLabs: {e}")
    asyncio.run(_gerar_locucao_edge(texto_limpo, caminho_audio))

def buscar_videos_movimento_pixabay(produto: dict, codigo_item: str) -> tuple:
    os.makedirs(PASTA_TEMP, exist_ok=True)
    os.makedirs(PASTA_FOTOS_VITRINE, exist_ok=True)
    videos_baixados = []
    caminho_relativo_vitrine = ""

    if not PIXABAY_KEY:
        return videos_baixados, caminho_relativo_vitrine

    termo_en = produto.get("termo_ingles", "gadget")
    host_pb = "pixabay" + ".com"
    consultas = [termo_en, termo_en.split()[0], "technology gadget"]

    for q in consultas:
        if len(videos_baixados) >= 3:
            break
        try:
            q_enc = requests.utils.quote(q)
            url_vid = f"https://{host_pb}/api/videos/?key={PIXABAY_KEY}&q={q_enc}&per_page=5&safesearch=true"
            dados = requests.get(url_vid, timeout=12).json()
            for hit in dados.get("hits", []):
                if len(videos_baixados) >= 3:
                    break
                vid_url = hit.get("videos", {}).get("small", {}).get("url", "")
                if vid_url:
                    r = requests.get(vid_url, timeout=20)
                    if r.status_code == 200 and len(r.content) > 50_000:
                        arq_vid = os.path.join(PASTA_TEMP, f"mov_{len(videos_baixados)}.mp4")
                        with open(arq_vid, "wb") as f:
                            f.write(r.content)
                        videos_baixados.append(arq_vid)
        except Exception as e:
            print(f"Aviso Pixabay Video ({q}): {e}")

    try:
        q_enc = requests.utils.quote(termo_en.split()[0])
        url_img = f"https://{host_pb}/api/?key={PIXABAY_KEY}&q={q_enc}&image_type=photo&per_page=3&safesearch=true"
        dados_img = requests.get(url_img, timeout=10).json()
        hits_img = dados_img.get("hits", [])
        if hits_img:
            img_u = hits_img[0].get("webformatURL", "")
            if img_u:
                r_img = requests.get(img_u, timeout=10)
                if r_img.status_code == 200:
                    nome_vitrine = f"item_{codigo_item}.jpg"
                    arq_vitrine = os.path.join(PASTA_FOTOS_VITRINE, nome_vitrine)
                    Image.open(BytesIO(r_img.content)).convert("RGB").resize((600, 600)).save(arq_vitrine, "JPEG", quality=88)
                    caminho_relativo_vitrine = f"imagens/{nome_vitrine}"
    except Exception:
        pass

    return videos_baixados, caminho_relativo_vitrine

def produzir_video_viral(produto: dict, codigo_item: str) -> tuple:
    os.makedirs(PASTA_TEMP, exist_ok=True)
    audio_narracao = os.path.join(PASTA_TEMP, f"voz_{codigo_item}.mp3")
    video_final = os.path.join(PASTA_TEMP, f"pronto_{codigo_item}.mp4")

    videos_mov, foto_vitrine = buscar_videos_movimento_pixabay(produto, codigo_item)

    roteiro_voz = (
        f"{produto['gancho_viral']}. "
        f"Esse é o {produto['titulo']}, por apenas {produto['preco_estimado']}. "
        f"Clique aqui embaixo ou acesse o link do perfil para garantir o seu com desconto!"
    )
    gerar_audio_humano(roteiro_voz, audio_narracao)

    clipes = []
    filtro_vertical = "scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,eq=contrast=1.06:saturation=1.15"

    if videos_mov:
        for i, v_in in enumerate(videos_mov):
            clipe_path = os.path.join(PASTA_TEMP, f"clipe_v_{i}.mp4")
            try:
                subprocess.run([
                    "ffmpeg", "-y", "-i", v_in,
                    "-vf", filtro_vertical, "-t", "5", "-r", "30", "-an",
                    "-c:v", "libx264", "-pix_fmt", "yuv420p", clipe_path
                ], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                if os.path.exists(clipe_path):
                    clipes.append(clipe_path)
            except Exception:
                continue

    if not clipes:
        return None, foto_vitrine

    lista_txt = os.path.join(PASTA_TEMP, "lista_clipes.txt")
    with open(lista_txt, "w", encoding="utf-8") as f:
        for c in (clipes * 2):
            f.write(f"file '{os.path.abspath(c)}'\n")

    subprocess.run([
        "ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", lista_txt,
        "-i", audio_narracao, "-c:v", "libx264", "-preset", "fast", "-crf", "22",
        "-c:a", "aac", "-b:a", "128k", "-shortest", video_final
    ], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    caminho_ok = video_final if os.path.exists(video_final) and os.path.getsize(video_final) > 50_000 else None
    return caminho_ok, foto_vitrine
