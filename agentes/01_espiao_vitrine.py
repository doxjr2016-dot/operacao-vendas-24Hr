import os
import sys
import json
from datetime import datetime
from google import genai
from google.genai import types

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from utils.telegram_bot import enviar_mensagem, enviar_video_bruto
from agentes.cacador_editor import produzir_video_viral
from agentes.analitico_qa import auditar_video

API_KEY = os.environ.get("GEMINI_API_KEY", "").strip()
CAMINHO_VITRINE = "docs/produtos.json"
LINK_VITRINE_PUBLICA = "https://github.io"

CANAIS_ROTACAO = [
    {"loja": "Shopee", "conta": "Principal", "base_url": "https://shopee.com.br"},
    {"loja": "Mercado Livre", "conta": "Conta 1 (Pessoal)", "base_url": "https://mercadolivre.com.br"},
    {"loja": "Mercado Livre", "conta": "Conta 2 (Noiva)", "base_url": "https://mercadolivre.com.br"},
    {"loja": "Mercado Livre", "conta": "Conta 3 (Empresa)", "base_url": "https://mercadolivre.com.br"},
    {"loja": "Amazon", "conta": "Associados", "base_url": "https://amazon.com.br"}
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

    resposta = client.models.generate_content(
        model="gemini-3.5-flash-lite",
        contents=prompt,
        config=types.GenerateContentConfig(
            response_mime_type="application/json",
            temperature=0.7
        )
    )
    return json.loads(resposta.text)

def executar_esteira_completa():
    vitrine = carregar_vitrine()
    proximo_num = len(vitrine) + 1
    codigo_str = f"{proximo_num:03d}"

    canal = CANAIS_ROTACAO[(proximo_num - 1) % len(CANAIS_ROTACAO)]
    titulos_ja_usados = [item["titulo"] for item in vitrine]

    # 1. Mineração do produto
    produto = minerar_produto_campeao(titulos_ja_usados, canal["loja"])
    termo_url = produto["termo_busca"].strip().replace(" ", "+")
    link_destino = f"{canal['base_url']}{termo_url}"

    # 2. Atualização da Vitrine Web
    novo_item = {
        "codigo": codigo_str,
        "titulo": produto["titulo"],
        "loja": canal["loja"],
        "conta_afiliado": canal["conta"],
        "preco": produto["preco_estimado"],
        "imagem": f"https://placehold.co{codigo_str}",
        "link": link_destino,
        "data": datetime.now().strftime("%d/%m/%Y")
    }
    vitrine.insert(0, novo_item)
    salvar_vitrine(vitrine)

    # 3. Produção e Edição do Vídeo
    caminho_video = produzir_video_viral(produto, codigo_str)

    # 4. Auditoria de Qualidade (QA) e Entrega no Telegram
    if caminho_video and os.path.exists(caminho_video):
        laudo = auditar_video(caminho_video, produto["titulo"], produto["gancho_viral"])
        nota = laudo.get("nota", 0)
        status_qa = "✅ APROVADO PELO QA" if laudo.get("aprovado") else "⚠️ REVISÃO RECOMENDADA"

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
        aviso_sem_video = (
            f"🔥 <b>NOVO PRODUTO NA VITRINE (#{codigo_str})</b>\n"
            f"📦 <b>Produto:</b> {produto['titulo']}\n"
            f"🏪 <b>Canal:</b> {canal['loja']} ({canal['conta']})\n"
            f"⚠️ <i>Vídeo de referência não encontrado automaticamente nesta rodada.</i>\n\n"
            f"📝 <b>Legenda Pronta:</b>\n{produto['copy_legenda']}\n"
            f"🌐 <b>Vitrine:</b> {LINK_VITRINE_PUBLICA}"
        )
        enviar_mensagem(aviso_sem_video)

if __name__ == "__main__":
    executar_esteira_completa()
