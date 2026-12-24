import os
import asyncio
import subprocess
import requests
import edge_tts

PASTA_TEMP = "temp_midia"
ELEVENLABS_KEY = os.environ.get("ELEVENLABS_API_KEY", "").strip()

async def _gerar_locucao_edge(texto: str, caminho_audio: str):
    comunicador = edge_tts.Communicate(texto, voice="pt-BR-FranciscaNeural", rate="+2%", pitch="-2Hz")
    await comunicador.save(caminho_audio)

def gerar_audio_humano(texto: str, caminho_audio: str):
    if ELEVENLABS_KEY:
        try:
            voice_id = "21m00Tcm4TlvDq8ikWAM"
            host_el = "api." + "elevenlabs" + ".io"
            url = f"https://{host_el}/v1/text-to-speech/{voice_id}"
            headers = {"xi-api-key": ELEVENLABS_KEY, "Content-Type": "application/json"}
            payload = {
                "text": texto,
                "model_id": "eleven_multilingual_v2",
                "voice_settings": {"stability": 0.45, "similarity_boost": 0.78, "style": 0.35}
            }
            r = requests.post(url, json=payload, headers=headers, timeout=30)
            if r.status_code == 200 and len(r.content) > 5_000:
                with open(caminho_audio, "wb") as f:
                    f.write(r.content)
                return
        except Exception as e:
            print(f"Aviso ElevenLabs: {e}")
    asyncio.run(_gerar_locucao_edge(texto, caminho_audio))

def buscar_fotos_reais_api(termo_busca: str, qtd: int = 4) -> tuple:
    os.makedirs(PASTA_TEMP, exist_ok=True)
    imagens_salvas = []
    url_foto_vitrine = ""
    headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}

    # Fonte 1: API Oficial Mercado Livre
    try:
        termo_q = requests.utils.quote(termo_busca)
        host_ml = "api." + "mercadolibre" + ".com"
        url_api = f"https://{host_ml}/sites/MLB/search?q={termo_q}&limit=8"
        resp = requests.get(url_api, headers=headers, timeout=15).json()
        for item in resp.get("results", []):
            if len(imagens_salvas) >= qtd:
                break
            thumb = item.get("thumbnail", "")
            if not thumb:
                continue
            foto_hd = thumb.replace("-I.jpg", "-O.jpg").replace("http://", "https://")
            try:
                img_resp = requests.get(foto_hd, headers=headers, timeout=10)
                if img_resp.status_code == 200 and len(img_resp.content) > 8_000:
                    arq = os.path.join(PASTA_TEMP, f"prod_{len(imagens_salvas)}.jpg")
                    with open(arq, "wb") as f:
                        f.write(img_resp.content)
                    imagens_salvas.append(arq)
                    if not url_foto_vitrine:
                        url_foto_vitrine = foto_hd
            except Exception:
                continue
    except Exception as e:
        print(f"Aviso ML API: {e}")

    # Fonte 2 (Reserva): API Wikimedia Commons
    if len(imagens_salvas) < 2:
        try:
            termo_en = requests.utils.quote(termo_busca.split()[0])
            host_wk = "commons." + "wikimedia" + ".org"
            url_wiki = f"https://{host_wk}/w/api.php?action=query&generator=search&gsrsearch={termo_en}&gsrnamespace=6&gsrlimit=5&prop=imageinfo&iiprop=url&format=json"
            w_resp = requests.get(url_wiki, headers=headers, timeout=10).json()
            pages = w_resp.get("query", {}).get("pages", {})
            for p in pages.values():
                if len(imagens_salvas) >= qtd:
                    break
                u = p.get("imageinfo", [{}])[0].get("url", "")
                if u.lower().endswith((".jpg", ".jpeg", ".png")):
                    try:
                        r = requests.get(u, headers=headers, timeout=10)
                        if r.status_code == 200 and len(r.content) > 10_000:
                            arq = os.path.join(PASTA_TEMP, f"wiki_{len(imagens_salvas)}.jpg")
                            with open(arq, "wb") as f:
                                f.write(r.content)
                            imagens_salvas.append(arq)
                            if not url_foto_vitrine:
                                url_foto_vitrine = u
                    except Exception:
                        continue
        except Exception as e:
            print(f"Aviso Wiki: {e}")

    # Plano B visual caso ambas falhem
    while len(imagens_salvas) < 3:
        idx = len(imagens_salvas)
        arq = os.path.join(PASTA_TEMP, f"bg_{idx}.jpg")
        cor = ["0f172a", "1e293b", "172554"][idx % 3]
        subprocess.run(["ffmpeg", "-y", "-f", "lavfi", "-i", f"color=c=0x{cor}:s=1080x1920:d=1", "-frames:v", "1", arq], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        imagens_salvas.append(arq)

    return imagens_salvas, url_foto_vitrine

def produzir_video_viral(produto: dict, codigo_item: str) -> tuple:
    os.makedirs(PASTA_TEMP, exist_ok=True)
    audio_narracao = os.path.join(PASTA_TEMP, f"voz_{codigo_item}.mp3")
    video_final = os.path.join(PASTA_TEMP, f"pronto_{codigo_item}.mp4")
    imagens, foto_capa = buscar_fotos_reais_api(produto["titulo"], qtd=4)

    roteiro_voz = f"{produto['gancho_viral']}... Olha só esse {produto['titulo']}, está fazendo o maior sucesso agora. Quer garantir o seu com desconto? É só clicar no produto aqui embaixo, ou acessar o link do perfil e procurar pelo número {codigo_item}."
    gerar_audio_humano(roteiro_voz, audio_narracao)

    clipes = []
    filtro_limpo = "scale=1080:1920:force_original_aspect_ratio=decrease,pad=1080:1920:(ow-iw)/2:(oh-ih)/2:color=0x0f172a,eq=contrast=1.05:saturation=1.12"
    for i, img in enumerate(imagens):
        clipe_path = os.path.join(PASTA_TEMP, f"clipe_{i}.mp4")
        try:
            subprocess.run(["ffmpeg", "-y", "-loop", "1", "-i", img, "-vf", filtro_limpo, "-t", "3", "-r", "30", "-c:v", "libx264", "-pix_fmt", "yuv420p", clipe_path], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            if os.path.exists(clipe_path):
                clipes.append(clipe_path)
        except Exception:
            continue

    if not clipes:
        return None, foto_capa

    lista_txt = os.path.join(PASTA_TEMP, "lista_clipes.txt")
    with open(lista_txt, "w", encoding="utf-8") as f:
        for c in clipes:
            f.write(f"file '{os.path.abspath(c)}'\n")

    subprocess.run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", lista_txt, "-i", audio_narracao, "-c:v", "libx264", "-preset", "fast", "-crf", "22", "-c:a", "aac", "-b:a", "128k", "-shortest", video_final], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    caminho_ok = video_final if os.path.exists(video_final) and os.path.getsize(video_final) > 30_000 else None
    return caminho_ok, foto_capa
