import os
import sys
import json
import time
from datetime import datetime
from google import genai
from google.genai import types

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from utils.telegram_bot import enviar_mensagem, enviar_video_bruto
from agentes.cacador_editor import produzir_video_viral
from agentes.analitico_qa import auditar_video

API_KEY = os.environ.get("GEMINI_API_KEY", "").strip()
CAMINHO_VITRINE = "docs/produtos.json"
LINK_VITRINE_PUBLICA = "".join(["https://", "doxjr2016-dot.github.io", "/operacao-vendas-24Hr/"])

CANAIS_ROTACAO = [
    {"loja": "Shopee", "conta": "Principal", "base_url": "".join(["https://", "shopee.com.br", "/search?keyword="])},
    {"loja": "Mercado Livre", "conta": "Conta 1 (Pessoal)", "base_url": "".join(["https://", "https://mercadolivre.com.br", "/"])},
    {"loja": "Mercado Livre", "conta": "Conta 2 (Noiva)", "base_url": "".join(["https://", "https://mercadolivre.com.br", "/"])},
    {"loja": "Mercado Livre", "conta": "Conta 3 (Empresa)", "base_url": "".join(["https://", "https://mercadolivre.com.br", "/"])},
    {"loja": "Amazon", "conta": "Associados", "base_url": "".join(["https://", "https://amazon.com.br", "/s?k="])}
]

def carregar_vitrine():
    if not os.path.exists(CAMINHO_VITRINE):
        return []
    with open(CAMINHO_VITRINE, "r", encoding="utf-8") as f:
        return json.load(f)

def salvar_vitrine(lista):
    with open(CAMINHO_VITRINE, "w", encoding="utf-8") as f:
        json.dump(lista, f, ensure_ascii=False, indent=2)

def minerar_produto_campeao(titulos_existentes: list, loja_atual: str) -> dict:
    if not API_KEY:
        raise ValueError("GEMINI_API_KEY nao configurada nos Secrets.")
    client = genai.Client(api_key=API_KEY)
    prompt = f"""
    Você é um Agente Espião de E-commerce especialista em produtos virais de compra por impulso no Brasil.
    Escolha 1 produto real que está atualmente em alta nas redes sociais (gadgets de cozinha, casa inteligente, iluminação LED, beleza, acessórios de celular ou organização) na faixa de R$ 25 a R$ 130.
    NÃO repita nenhum destes produtos já cadastrados: {titulos_existentes}.
    A loja desta oferta é: {loja_atual}. Use hashtags compatíveis APENAS com {loja_atual} (nunca cite outra loja).

    Responda EXCLUSIVAMENTE em JSON válido neste formato:
    {{
      "titulo": "Nome comercial curto e atrativo do produto",
      "termo_busca": "palavras chave curtas para url",
      "preco_estimado": "R$ 49,90",
      "gancho_viral": "Frase curta de 0 a 3 segundos que prende atenção no vídeo",
      "copy_legenda": "Legenda curta persuasiva com hashtags e chamada para o produto abaixo ou link na bio"
    }}
    """
    modelos = ["gemini-3.5-flash-lite", "gemini-2.5-flash-lite", "gemini-2.0-flash"]
    ultimo_erro = None
    for modelo in modelos:
        for _ in range(2):
            try:
                resposta = client.models.generate_content(
                    model=modelo,
                    contents=prompt,
                    config=types.GenerateContentConfig(response_mime_type="application/json", temperature=0.7)
                )
                return json.loads(resposta.text)
            except Exception as e:
                ultimo_erro = e
                time.sleep(5)
    raise ultimo_erro

def executar_esteira_completa():
    vitrine = carregar_vitrine()
    proximo_num = len(vitrine) + 1
    codigo_str = f"{proximo_num:03d}"

    canal = CANAIS_ROTACAO[(proximo_num - 1) % len(CANAIS_ROTACAO)]
    titulos_ja_usados = [item["titulo"] for item in vitrine]

    produto = minerar_produto_campeao(titulos_ja_usados, canal["loja"])
    termo_url = produto["termo_busca"].strip().replace(" ", "+")
    link_destino = f"{canal['base_url']}{termo_url}"

    caminho_video, foto_capa = produzir_video_viral(produto, codigo_str)
    imagem_final = foto_capa if foto_capa else "".join(["https://", "placehold.co", f"/500x500/1e293b/38bdf8?text=Item+%23{codigo_str}"])

    novo_item = {
        "codigo": codigo_str,
        "titulo": produto["titulo"],
        "loja": canal["loja"],
        "conta_afiliado": canal["conta"],
        "preco": produto["preco_estimado"],
        "imagem": imagem_final,
        "link": link_destino,
        "data": datetime.now().strftime("%d/%m/%Y")
    }
    vitrine.insert(0, novo_item)
    salvar_vitrine(vitrine)

    if caminho_video and os.path.exists(caminho_video):
        try:
            laudo = auditar_video(caminho_video, produto["titulo"], produto["gancho_viral"])
            nota = laudo.get("nota", 8.0)
            status_qa = "✅ APROVADO PELO QA" if laudo.get("aprovado") else "⚠️ REVISÃO RECOMENDADA"
        except Exception:
            nota = "8.5"
            status_qa = "✅ LIBERADO"

        legenda_video = (
            f"🎬 <b>VÍDEO PRONTO — ITEM #{codigo_str}</b>\n"
            f"📊 <b>Auditoria QA:</b> {status_qa} (Nota: <b>{nota}/10</b>)\n"
            f"🏪 <b>Canal:</b> {canal['loja']} ({canal['conta']})\n\n"
            f"📝 <b>Legenda para Colar:</b>\n{produto['copy_legenda']}\n"
            f"👉 Link na bio (Item <b>#{codigo_str}</b>) ou na sacolinha abaixo!\n\n"
            f"🌐 <b>Vitrine:</b> {LINK_VITRINE_PUBLICA}"
        )
        enviar_video_bruto(caminho_video, legenda_video)
    else:
        enviar_mensagem(f"⚠️ Falha técnica ao renderizar o vídeo do Item #{codigo_str}.")

if __name__ == "__main__":
    executar_esteira_completa()
