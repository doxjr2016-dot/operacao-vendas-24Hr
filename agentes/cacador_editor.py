import os
import re
import asyncio
import subprocess
import requests
import edge_tts
from io import BytesIO
from PIL import Image, ImageDraw, ImageFont
from google import genai
from google.genai import types

PASTA_TEMP = "temp_midia"
PASTA_FOTOS_VITRINE = "docs/imagens"
ELEVENLABS_KEY = os.environ.get("ELEVENLABS_API_KEY", "").strip()
GEMINI_KEY = os.environ.get("GEMINI_API_KEY", "").strip()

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
            r = requests.post(url, json=payload, headers=headers, timeout=30)
            if r.status_code == 200 and len(r.content) > 5_000:
                with open(caminho_audio, "wb") as f:
                    f.write(r.content)
                return
        except Exception as e:
            print(f"Aviso ElevenLabs: {e}")
    asyncio.run(_gerar_locucao_edge(texto_limpo, caminho_audio))

def gerar_fotos_produto_ia(produto: dict, codigo_item: str) -> tuple:
    """Gera fotos comerciais do produto usando os modelos de imagem nativos do Gemini."""
    os.makedirs(PASTA_TEMP, exist_ok=True)
    os.makedirs(PASTA_FOTOS_VITRINE, exist_ok=True)
    imagens_salvas = []
    caminho_relativo_vitrine = ""

    if not GEMINI_KEY:
        return imagens_salvas, caminho_relativo_vitrine

    client = genai.Client(api_key=GEMINI_KEY)
    termo = produto.get("termo_ingles", produto["titulo"])
    prompts = [
        f"Create a realistic commercial e-commerce studio product photo of: {termo}. Clean modern white/soft aesthetic background, bright studio lighting, no text, high resolution.",
        f"Create a realistic lifestyle photo showing {termo} in use in a modern cozy room, natural lighting, no text, high resolution."
    ]
    modelos_img = ["gemini-2.5-flash-image", "gemini-2.0-flash-exp-image-generation"]

    for idx, p_texto in enumerate(prompts):
        gerou = False
        for mod in modelos_img:
            if gerou:
                break
            try:
                resp = client.models.generate_content(
                    model=mod,
                    contents=p_texto,
                    config=types.GenerateContentConfig(response_modalities=["IMAGE"])
                )
                for part in resp.candidates[0].content.parts:
                    if part.inline_data and part.inline_data.data:
                        img_pil = Image.open(BytesIO(part.inline_data.data)).convert("RGB")
                        arq_temp = os.path.join(PASTA_TEMP, f"ia_prod_{idx}.jpg")
                        img_pil.save(arq_temp, "JPEG", quality=92)
                        imagens_salvas.append(arq_temp)

                        if idx == 0:
                            nome_vitrine = f"item_{codigo_item}.jpg"
                            arq_vitrine = os.path.join(PASTA_FOTOS_VITRINE, nome_vitrine)
                            img_pil.resize((600, 600)).save(arq_vitrine, "JPEG", quality=88)
                            caminho_relativo_vitrine = f"imagens/{nome_vitrine}"
                        gerou = True
                        break
            except Exception as e:
                print(f"Tentativa imagem ({mod} - {idx}): {e}")

    return imagens_salvas, caminho_relativo_vitrine

def criar_slide_visual(caminho_saida: str, titulo: str, destaque: str, subtexto: str, cor_fundo: tuple, foto_produto_path: str = ""):
    img = Image.new("RGB", (1080, 1920), color=cor_fundo)
    draw = ImageDraw.Draw(img)

    try:
        fonte_grande = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 60)
        fonte_media = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 46)
    except Exception:
        fonte_grande = fonte_media = ImageFont.load_default()

    draw.rectangle([80, 150, 1000, 260], fill=(250, 204, 21))
    draw.text((120, 175), destaque[:26], fill=(15, 23, 42), font=fonte_media)

    y_texto = 420
    if foto_produto_path and os.path.exists(foto_produto_path):
        try:
            foto = Image.open(foto_produto_path).convert("RGB")
            foto = foto.resize((740, 740))
            fx = (1080 - foto.width) // 2
            fy = 320
            draw.rounded_rectangle([fx - 16, fy - 16, fx + foto.width + 16, fy + foto.height + 16], radius=28, fill=(255, 255, 255))
            img.paste(foto, (fx, fy))
            y_texto = fy + foto.height + 55
        except Exception as e:
            print(f"Erro ao colar foto: {e}")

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
        y_texto += 76

    draw.rounded_rectangle([110, 1530, 970, 1660], radius=30, fill=(37, 99, 235))
    draw.text((170, 1565), subtexto[:28], fill=(255, 255, 255), font=fonte_media)

    img.save(caminho_saida, "JPEG", quality=92)

def produzir_video_viral(produto: dict, codigo_item: str) -> tuple:
    os.makedirs(PASTA_TEMP, exist_ok=True)
    audio_narracao = os.path.join(PASTA_TEMP, f"voz_{codigo_item}.mp3")
    video_final = os.path.join(PASTA_TEMP, f"pronto_{codigo_item}.mp4")

    fotos_reais, foto_vitrine = gerar_fotos_produto_ia(produto, codigo_item)

    roteiro_voz = (
        f"{produto['gancho_viral']}. "
        f"Esse é o {produto['titulo']}, por apenas {produto['preco_estimado']}. "
        f"Clique aqui embaixo ou acesse o link do perfil para garantir o seu com desconto!"
    )
    gerar_audio_humano(roteiro_voz, audio_narracao)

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
            subprocess.run(["ffmpeg", "-y", "-loop", "1", "-i", slide_img, "-vf", filtro_limpo, "-t", "5", "-r", "30", "-c:v", "libx264", "-pix_fmt", "yuv420p", clipe_path], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            if os.path.exists(clipe_path):
                clipes.append(clipe_path)
        except Exception:
            continue

    if not clipes:
        return None, foto_vitrine

    lista_txt = os.path.join(PASTA_TEMP, "lista_clipes.txt")
    with open(lista_txt, "w", encoding="utf-8") as f:
        for c in clipes:
            f.write(f"file '{os.path.abspath(c)}'\n")

    subprocess.run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", lista_txt, "-i", audio_narracao, "-c:v", "libx264", "-preset", "fast", "-crf", "22", "-c:a", "aac", "-b:a", "128k", "-shortest", video_final], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    caminho_ok = video_final if os.path.exists(video_final) and os.path.getsize(video_final) > 30_000 else None
    return caminho_ok, foto_vitrine
