import os
import asyncio
import subprocess
import edge_tts
import yt_dlp

PASTA_TEMP = "temp_midia"

async def _gerar_locucao(texto: str, caminho_audio: str):
    comunicador = edge_tts.Communicate(texto, voice="pt-BR-AntonioNeural", rate="+12%")
    await comunicador.save(caminho_audio)

def buscar_video_referencia(termo_busca: str, caminho_saida: str) -> bool:
    """Busca e baixa um vídeo curto de demonstração/review do produto."""
    os.makedirs(PASTA_TEMP, exist_ok=True)
    if os.path.exists(caminho_saida):
        os.remove(caminho_saida)

    ydl_opts = {
        "format": "bestvideo[height<=1080][ext=mp4]+bestaudio[ext=m4a]/best[ext=mp4]/best",
        "outtmpl": caminho_saida,
        "noplaylist": True,
        "quiet": True,
        "max_downloads": 1,
        "match_filter": yt_dlp.utils.match_filter_func("duration <= 65 & duration >= 8")
    }

    consultas = [
        f"ytsearch3:{termo_busca} review shorts",
        f"ytsearch3:{termo_busca} unboxing"
    ]

    for query in consultas:
        try:
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                ydl.download([query])
            if os.path.exists(caminho_saida) and os.path.getsize(caminho_saida) > 100_000:
                return True
        except Exception as e:
            print(f"Tentativa de busca ({query}): {e}")
            continue

    return False

def produzir_video_viral(produto: dict, codigo_item: str) -> str:
    """
    Orquestra busca de referência + narração neural + edição vertical 1080x1920 com FFmpeg.
    Retorna o caminho do vídeo pronto ou None se não encontrar referência válida.
    """
    os.makedirs(PASTA_TEMP, exist_ok=True)
    video_bruto = os.path.join(PASTA_TEMP, f"bruto_{codigo_item}.mp4")
    audio_narracao = os.path.join(PASTA_TEMP, f"voz_{codigo_item}.mp3")
    video_final = os.path.join(PASTA_TEMP, f"pronto_{codigo_item}.mp4")

    # 1. Busca vídeo de demonstração
    sucesso = buscar_video_referencia(produto["termo_busca"], video_bruto)
    if not sucesso:
        return None

    # 2. Gera narração persuasiva (Gancho + Benefício + CTA Vitrine)
        roteiro_voz = (
        f"{produto['gancho_viral']} "
        f"Esse é o {produto['titulo']}, um dos produtos mais desejados do momento. "
        f"Quer garantir o seu com desconto? Clique no produto aqui embaixo ou acesse o link do perfil, item número {codigo_item}!"
    )

    asyncio.run(_gerar_locucao(roteiro_voz, audio_narracao))

    # 3. Edição FFmpeg: Formato 9:16 (1080x1920), espelhamento sutil, velocidade 1.03x e mixagem de áudio
    filtro_video = (
        "scale=1080:1920:force_original_aspect_ratio=increase,"
        "crop=1080:1920,"
        "hflip,"
        "eq=contrast=1.05:saturation=1.12,"
        "setpts=0.97*PTS"
    )

    comando_ffmpeg = [
        "ffmpeg", "-y",
        "-i", video_bruto,
        "-i", audio_narracao,
        "-filter_complex",
        f"[0:v]{filtro_video}[v];[0:a]volume=0.12[a0];[1:a]volume=1.35[a1];[a0][a1]amix=inputs=2:duration=shortest[a]",
        "-map", "[v]",
        "-map", "[a]",
        "-c:v", "libx264",
        "-preset", "fast",
        "-crf", "22",
        "-c:a", "aac",
        "-b:a", "128k",
        "-t", "22",
        video_final
    ]

    subprocess.run(comando_ffmpeg, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    if os.path.exists(video_final) and os.path.getsize(video_final) > 100_000:
        return video_final
    return None

if __name__ == "__main__":
    print("Agente Cacador & Editor (agentes/03_cacador_editor.py) pronto!")
