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
        "#": "número "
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
            r = requests.post(url, json=payload, headers=headers, timeout=30)
            if r.status_code == 200 and len(r.content) > 5_000:
                with open(caminho_audio, "wb") as f:
                    f.write(r.content)
                return
        except Exception as e:
            print(f"Aviso ElevenLabs: {e}")
    asyncio.run(_gerar_locucao_edge(texto_limpo, caminho_audio))

def criar_slide_visual(caminho_saida: str, titulo: str, destaque: str, subtexto: str, cor_fundo: tuple, foto_produto_path: str = ""):
    img = Image.new("RGB", (1080, 1920), color=cor_fundo)
    draw = ImageDraw.Draw(img)

    try:
        fonte_grande = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 64)
        fonte_media = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 48)
    except Exception:
        fonte_grande = fonte_media = ImageFont.load_default()

    # Faixa superior
    draw.rectangle([80, 180, 1000, 290], fill=(250, 204, 21))
    draw.text((120, 205), destaque[:26], fill=(15, 23, 42), font=fonte_media)

    # Se houver foto real do produto, cola no centro com borda branca elegante
    y_texto = 420
    if foto_produto_path and os.path.exists(foto_produto_path):
        try:
            foto = Image.open(foto_produto_path).convert("RGB")
            foto.thumbnail((720, 720))
            fx = (1080 - foto.width) // 2
            fy = 360
            draw.rounded_rectangle([fx - 14, fy - 14, fx + foto.width + 14, fy + foto.height + 14], radius=24, fill=(255, 255, 255))
            img.paste(foto, (fx, fy))
            y_texto = fy + foto.height + 60
        except Exception:
            pass

    palavras = titulo.split()
    linhas, linha_atual = [], ""
    for p in palavras:
        if len(linha_atual + " " + p) <= 22:
            linha_atual = (linha_atual + " " + p).strip()
        else:
            linhas.append(linha_atual)
            linha_atual = p
    if linha_atual:
        linhas.append(linha_atual)

    for l in linhas[:3]:
        draw.text((90, y_texto), l, fill=(255, 255, 255), font=fonte_grande)
        y_texto += 80

    # Botao visual na base
    draw.rounded_rectangle([110, 1520, 970, 1650], radius=30, fill=(37, 99, 235))
    draw.text((170, 1555), subtexto[:28], fill=(255, 255, 255), font=fonte_media)

    img.save(caminho_saida, "JPEG", quality=92)

def buscar_fotos_reais_api(produto: dict, qtd: int = 4) -> tuple:
    os.makedirs(PASTA_TEMP, exist_ok=True)
    imagens_salvas = []
    url_foto_vitrine = ""
    headers_wiki = {"User-Agent": "OperacaoVendasBot/1.0 (https://github.com; contato@vendas24h.local)"}

    # Busca na Wikimedia Commons usando o termo em ingles gerado pelo Espiao
    termo_en = produto.get("termo_ingles", produto.get("termo_busca", "gadget"))
    try:
        termo_q = requests.utils.quote(termo_en)
        host_wk = "commons." + "wikimedia" + ".org"
        url_wiki = f"https://{host_wk}/w/api.php?action=query&generator=search&gsrsearch={termo_q}&gsrnamespace=6&gsrlimit=10&prop=imageinfo&iiprop=url&format=json"
        w_resp = requests.get(url_wiki, headers=headers_wiki, timeout=12).json()
        pages = w_resp.get("query", {}).get("pages", {})
        for p in pages.values():
            if len(imagens_salvas) >= qtd:
                break
            u = p.get("imageinfo", [{}])[0].get("url", "")
            if u.lower().endswith((".jpg", ".jpeg", ".png")):
                try:
                    r = requests.get(u, headers=headers_wiki, timeout=10)
                    if r.status_code == 200 and len(r.content) > 10_000:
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

    return imagens_salvas, url_foto_vitrine

def produzir_video_viral(produto: dict, codigo_item: str) -> tuple:
    os.makedirs(PASTA_TEMP, exist_ok=True)
    audio_narracao = os.path.join(PASTA_TEMP, f"voz_{codigo_item}.mp3")
    video_final = os.path.join(PASTA_TEMP, f"pronto_{codigo_item}.mp4")

    fotos_reais, foto_capa = buscar_fotos_reais_api(produto, qtd=4)

    roteiro_voz = (
        f"{produto['gancho_viral']}. "
        f"Esse é o {produto['titulo']}, por apenas {produto['preco_estimado']}. "
        f"Clique aqui embaixo ou no link da bio, item {codigo_item}."
    )
    gerar_audio_humano(roteiro_voz, audio_narracao)

    # Monta 4 slides profissionais (embutindo as fotos reais encontradas dentro dos cards!)
    slides_info = [
        ("ACHADINHO VIRAL 🔥", produto["titulo"], f"ITEM #{codigo_item} NA BIO 👇", (15, 23, 42)),
        ("SUPER OFERTA ⚡", f"Por apenas {produto['preco_estimado']}", "CLIQUE NO LINK ABAIXO", (30, 41, 59)),
        ("MAIS VENDIDO ⭐", produto["titulo"], f"GARANTA O ITEM #{codigo_item}", (23, 37, 84)),
        ("CORRE QUE ACABA ⏳", f"Apenas {produto['preco_estimado']}", f"LINK NA BIO • #{codigo_item}", (15, 23, 42))
    ]

    clipes = []
    filtro_limpo = "scale=1080:1920,eq=contrast=1.04:saturation=1.10"
    for i, (destaque, tit, sub, cor) in enumerate(slides_info):
        slide_img = os.path.join(PASTA_TEMP, f"slide_final_{i}.jpg")
        foto_para_colar = fotos_reais[i % len(fotos_reais)] if fotos_reais else ""
        criar_slide_visual(slide_img, tit, destaque, sub, cor, foto_para_colar)

        clipe_path = os.path.join(PASTA_TEMP, f"clipe_{i}.mp4")
        try:
            # Cada clipe dura 5s (total 20s) para o audio nunca ser cortado antes do fim!
            subprocess.run(["ffmpeg", "-y", "-loop", "1", "-i", slide_img, "-vf", filtro_limpo, "-t", "5", "-r", "30", "-c:v", "libx264", "-pix_fmt", "yuv420p", clipe_path], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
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
