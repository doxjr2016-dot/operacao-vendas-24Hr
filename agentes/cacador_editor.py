import os
import re
import asyncio
import subprocess
import requests
import edge_tts

PASTA_TEMP = "temp_midia"

async def _gerar_locucao(texto: str, caminho_audio: str):
    comunicador = edge_tts.Communicate(texto, voice="pt-BR-AntonioNeural", rate="+15%")
    await comunicador.save(caminho_audio)

def buscar_imagens_produto(termo_busca: str, qtd: int = 4) -> list:
    """Busca imagens reais do produto na web com URLs protegidas e fallback."""
    os.makedirs(PASTA_TEMP, exist_ok=True)
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36"
    }
    imagens_salvas = []
    termo_q = requests.utils.quote(termo_busca)

    # Tentativa 1: Busca de imagens via Bing
    try:
        url_bing = "https://" + "https://bing.com" + "/images/search?q=" + termo_q + "&first=1"
        html = requests.get(url_bing, headers=headers, timeout=15).text
        urls = re.findall(r'murl&quot;:&quot;(https?://[^&]+?\.(?:jpg|jpeg|png))&quot;', html)
        for u in urls:
            if len(imagens_salvas) >= qtd:
                break
            try:
                r = requests.get(u, headers=headers, timeout=8)
                if r.status_code == 200 and len(r.content) > 10_000:
                    arq = os.path.join(PASTA_TEMP, f"img_{len(imagens_salvas)}.jpg")
                    with open(arq, "wb") as f:
                        f.write(r.content)
                    imagens_salvas.append(arq)
            except Exception:
                continue
    except Exception as e:
        print(f"Aviso Bing: {e}")

    # Tentativa 2 (Fallback garantido): Gera cartoes visuais limpos se a busca bloquear IP
    while len(imagens_salvas) < 3:
        idx = len(imagens_salvas)
        arq = os.path.join(PASTA_TEMP, f"card_{idx}.jpg")
        cores = ["0f172a", "1e293b", "172554"]
        cor = cores[idx % len(cores)]
        cmd_bg = [
            "ffmpeg", "-y", "-f", "lavfi",
            "-i", f"color=c=0x{cor}:s=1080x1920:d=1",
            "-frames:v", "1", arq
        ]
        subprocess.run(cmd_bg, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        imagens_salvas.append(arq)

    return imagens_salvas

def produzir_video_viral(produto: dict, codigo_item: str) -> str:
    """Monta vídeo vertical 1080x1920 com zoom animado, cortes rápidos e voz neural."""
    os.makedirs(PASTA_TEMP, exist_ok=True)
    audio_narracao = os.path.join(PASTA_TEMP, f"voz_{codigo_item}.mp3")
    video_final = os.path.join(PASTA_TEMP, f"pronto_{codigo_item}.mp4")

    imagens = buscar_imagens_produto(produto["titulo"], qtd=4)

    roteiro_voz = (
        f"{produto['gancho_viral']} "
        f"Esse é o {produto['titulo']}, um dos produtos mais desejados do momento. "
        f"Quer garantir o seu com desconto? Clique no produto aqui embaixo ou acesse o link do perfil, item número {codigo_item}!"
    )
    asyncio.run(_gerar_locucao(roteiro_voz, audio_narracao))

    clipes = []
    for i, img in enumerate(imagens):
        clipe_path = os.path.join(PASTA_TEMP, f"clipe_{i}.mp4")
        filtro = (
            "scale=1200:2133:force_original_aspect_ratio=increase,"
            "crop=1200:2133,"
            "zoompan=z='min(zoom+0.002,1.15)':d=90:x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':s=1080x1920:fps=30,"
            "eq=contrast=1.06:saturation=1.15"
        )
        cmd = [
            "ffmpeg", "-y", "-loop", "1", "-i", img,
            "-vf", filtro, "-t", "3", "-c:v", "libx264", "-pix_fmt", "yuv420p",
            clipe_path
        ]
        try:
            subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            if os.path.exists(clipe_path):
                clipes.append(clipe_path)
        except Exception:
            continue

    if not clipes:
        return None

    lista_txt = os.path.join(PASTA_TEMP, "lista_clipes.txt")
    with open(lista_txt, "w", encoding="utf-8") as f:
        for c in clipes:
            f.write(f"file '{os.path.abspath(c)}'\n")

    cmd_final = [
        "ffmpeg", "-y",
        "-f", "concat", "-safe", "0", "-i", lista_txt,
        "-i", audio_narracao,
        "-c:v", "libx264", "-preset", "fast", "-crf", "22",
        "-c:a", "aac", "-b:a", "128k",
        "-shortest",
        video_final
    ]
    subprocess.run(cmd_final, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    if os.path.exists(video_final) and os.path.getsize(video_final) > 50_000:
        return video_final
    return None
