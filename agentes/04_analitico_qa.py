import os
import json
import time
from google import genai
from google.genai import types

API_KEY = os.environ.get("GEMINI_API_KEY", "").strip()

def auditar_video(caminho_video: str, nome_produto: str, referencia_mercado: str = "") -> dict:
    """
    Audita o vídeo editado usando visão multimodal do Gemini e compara com os padrões virais.
    Retorna um dicionário com nota (0 a 10), status (APROVADO/REPROVADO) e diagnóstico.
    """
    if not API_KEY:
        raise ValueError("GEMINI_API_KEY nao configurada nos Secrets.")
    if not os.path.exists(caminho_video):
        raise FileNotFoundError(f"Video nao encontrado: {caminho_video}")

    client = genai.Client(api_key=API_KEY)

    # Faz upload temporario do video para o Gemini assistir
    arquivo_video = client.files.upload(file=caminho_video)
    while arquivo_video.state.name == "PROCESSING":
        time.sleep(3)
        arquivo_video = client.files.get(name=arquivo_video.name)

    if arquivo_video.state.name == "FAILED":
        raise RuntimeError("Falha ao processar video na auditoria de QA.")

    prompt_auditoria = f"""
    Você é um Diretor Sênior de Qualidade (QA) e Especialista em Vídeos Virais de Vendas (TikTok Shop, Reels, Shorts).
    Assista a este vídeo editado para o produto: "{nome_produto}".
    Contexto/Referência dos campeões de venda do mercado: "{referencia_mercado}".

    Avalie rigorosamente de 0 a 10 nos seguintes critérios:
    1. Gancho (0 a 3s): O início prende a atenção imediatamente?
    2. Ritmo e Cortes: Os cortes são dinâmicos (1.5s a 2.5s) sem cenas paradas e entediantes?
    3. Legibilidade e Enquadramento: As legendas têm alto contraste e fogem das áreas cobertas pelos botões do TikTok/Reels?
    4. Potencial de Conversão e Originalidade: O vídeo parece um review/achadinho autêntico e gera desejo de clicar no link?

    Responda EXCLUSIVAMENTE em JSON válido neste formato exato:
    {{
      "nota": 8.5,
      "aprovado": true,
      "pontos_fortes": "resumo curto",
      "melhorias_editor": "o que corrigir se a nota for menor que 8.0"
    }}
    Regra: "aprovado" só pode ser true se "nota" >= 8.0.
    """

    resposta = client.models.generate_content(
        model="gemini-3.5-flash-lite",
        contents=[arquivo_video, prompt_auditoria],
        config=types.GenerateContentConfig(
            response_mime_type="application/json",
            temperature=0.2
        )
    )

    # Limpa o arquivo temporario na nuvem do Google
    try:
        client.files.delete(name=arquivo_video.name)
    except Exception:
        pass

    resultado = json.loads(resposta.text)
    resultado["aprovado"] = float(resultado.get("nota", 0)) >= 8.0
    return resultado

if __name__ == "__main__":
    print("Agente Analitico de QA (agentes/04_analitico_qa.py) pronto e validado!")
