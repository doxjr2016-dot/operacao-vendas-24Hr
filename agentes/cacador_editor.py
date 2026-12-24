import os
import re
import asyncio
import subprocess
import requests
import edge_tts
from PIL import Image, ImageDraw, ImageFont

PASTA_TEMP = "temp_midia"
ELEVENLABS_KEY = os.environ.get("ELEVENLABS_API_KEY", "").strip()

def limpar_texto_para_voz(texto: str) -> str:
    """Corrige pronuncia de simbolos, siglas e valores para a IA falar como brasileiro."""
    texto = re.sub(r"R\$\s*(\d+)[,.](\d+)", r"\1 reais e \2 centavos", texto)
    texto = re.sub(r"R\$\s*(\d+)", r"\1 reais", texto)
    substituicoes = {
        "USB": "u ésse bê",
        "LED": "lédi",
        "Wi-Fi": "uai fai",
        "Bluetooth": "blútúf",
        "3D": "três dê",
        "HD": "agá dê",
        "#": "número "
    }
    for k, v in substituicoes.items():
        texto = re.sub(re.escape(k), v, texto, flags=re.IGNORECASE)
    return texto

async def _gerar_locucao_edge(texto: str, caminho_audio: str):
    comunicador = edge_tts.Communicate(texto, voice="pt-BR-FranciscaNeural", rate="+4%")
    await comunicador.save(caminho_audio)

def gerar_audio_humano(texto: str, caminho_audio: str):
    texto_limpo = limpar_texto_para_voz(texto)
    if ELEVENLABS_KEY:
        try:
            # Voz Adam / Antoni ou voz multilíngue limpa
            voice_id = "pNInz6obpgDQGcFmaJgB"
            host_el = "api." + "elevenlabs" + ".io"
            url = f"https://{host_el}/v1/text-to-speech/{voice_id}"
            headers = {"xi-api-key": ELEVENLABS_KEY, "Content-Type": "application/json"}
            payload = {
                "text": texto_limpo,
                "model_id": "eleven_multilingual_v2",
                "voice_settings": {"stability": 0.55, "similarity_boost": 0.80, "style": 0.25}
            }
            r = requests.post(url, json=payload, headers=headers, timeout=30)
            if r.status_code == 200 and len(r.content) > 5_000:
                with open(caminho_audio, "wb") as f:
                    f.write(r.content)
                return
        except Exception as e:
            print(f"Aviso ElevenLabs: {e}")
    asyncio.run(_gerar_locucao_edge(texto_limpo, caminho_audio))

def criar_slide_visual(caminho_saida: str, titulo: str, destaque: str, subtexto: str, cor_fundo: tuple):
    """Gera um slide 1080x1920 profissional com texto legivel caso faltem fotos externas."""
    img = Image.new("RGB", (1080, 1920), color=cor_fundo)
    draw = ImageDraw.Draw(img)

    try:
        fonte_grande = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 72)
        fonte_media = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 54)
        fonte_peq = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 42)
    except Exception:
        fonte_grande = fonte_media = fonte_peq = ImageFont.load_default()

    # Faixa superior de destaque
    draw.rectangle([80, 260, 1000, 380], fill=(250, 204, 21))
    draw.text((120, 290), destaque[:26], fill=(15, 23, 42), font=fonte_media)

    # Quebra o titulo em linhas curtas
    palavras = titulo.split()
    linhas, linha_atual = [], ""
    for p in palavras:
        if len(linha_atual + " " + p) <= 20:
            linha_atual = (linha_atual + " " + p).strip()
        else:
            linhas.append(linha_atual)
            linha_atual = p
    if linha_atual:
        linhas.append(linha_atual)

    y = 520
    for l in linhas[:5]:
        draw.text((90, y), l, fill=(255, 255, 255), font=fonte_grande)
        y += 95

    # Botao visual na base
    draw.rounded_rectangle([120, 1420, 960, 1560], radius=30, fill=(37, 99, 235))
    draw.text((190, 1460), subtexto[:28], fill=(255, 255, 255), font=fonte_media)

    img.save(caminho_saida, "JPEG", quality=92)

def buscar_fotos_reais_api(produto: dict, codigo_item: str, qtd: int = 4) -> tuple:
    os.makedirs(PASTA_TEMP, exist_ok=True)
    imagens_salvas = []
    url_foto_vitrine = ""
    # User-Agent oficial exigido pela Wikimedia Commons API
    headers_wiki = {"User-Agent": "OperacaoVendasBot/1.0 (https://github.com; contato@vendas24h.local)"}

    # Busca fotos reais via Wikimedia Commons API (aceita IP de nuvem sem bloqueio)
    try:
        palavras_busca = " ".join(produto.get("termo_busca", produto["titulo"]).split()[:2])
        termo_q = requests.utils.quote(palavras_busca)
        host_wk = "commons." + "wikimedia" + ".org"
        url_wiki = f"https://{host_wk}/w/api.php?action=query&generator=search&gsrsearch={termo_q}&gsrnamespace=6&gsrlimit=8&prop=imageinfo&iiprop=url&format=json"
        w_resp = requests.get(url_wiki, headers=headers_wiki, timeout=12).json()
        pages = w_resp.get("query", {}).get("pages", {})
        for p in pages.values():
            if len(imagens_salvas) >= qtd:
                break
            u = p.get("imageinfo", [{}])[0].get("url", "")
            if u.lower().endswith((".jpg", ".jpeg", ".png")):
                try:
                    r = requests.get(u, headers=headers_wiki, timeout=10)
                    if r.status_code == 200 and len(r.content) > 12_000:
                        arq = os.path.join(PASTA_TEMP, f"foto_{len(imagens_salvas)}.jpg")
                        with open(arq, "wb") as f:
                            f.write(r.content)
                        imagens_salvas.append(arq)
                        if not url_foto_vitrine:
                            url_foto_vitrine = u
                except Exception:
                    continue
    except Exception as e:
        print(f"Aviso Wiki: {e}")

    # Completa com slides visuais profissionais do produto (nunca tela vazia!)
    slides_info = [
        ("ACHADINHO VIRAL 🔥", produto["titulo"], f"ITEM #{codigo_item} NA BIO 👇", (15, 23, 42)),
        ("SUPER OFERTA ⚡", f"Por apenas {produto['preco_estimado']}", "CLIQUE NO LINK ABAIXO", (30, 41, 59)),
        ("ESTOQUE LIMITADO ⏳", produto["titulo"], f"GARANTA O ITEM #{codigo_item}", (23, 37, 84))
    ]
    idx_slide = 0
    while len(imagens_salvas) < 4:
        arq = os.path.join(PASTA_TEMP, f"slide_{len(imagens_salvas)}.jpg")
        destaque, tit, sub, cor = slides_info[idx_slide % len(slides_info)]
        criar_slide_visual(arq, tit, destaque, sub, cor)
        imagens_salvas.append(arq)
        idx_slide += 1

    return imagens_salvas, url_foto_vitrine

def produzir_video_viral(produto: dict, codigo_item: str) -> tuple:
    os.makedirs(PASTA_TEMP, exist_ok=True)
    audio_narracao = os.path.join(PASTA_TEMP, f"voz_{codigo_item}.mp3")
    video_final = os.path.join(PASTA_TEMP, f"pronto_{codigo_item}.mp4")
    imagens, foto_capa = buscar_fotos_reais_api(produto, codigo_item, qtd=4)

    roteiro_voz = f"{produto['gancho_viral']}. Olha só esse {produto['titulo']}, está fazendo o maior sucesso agora por {produto['preco_estimado']}. Quer garantir o seu? Clique no produto aqui embaixo ou acesse o link do perfil e procure pelo item número {codigo_item}."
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
