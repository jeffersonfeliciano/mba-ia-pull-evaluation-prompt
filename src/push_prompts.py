"""
Script para fazer push de prompts otimizados ao LangSmith Prompt Hub.

Este script:
1. Lê os prompts otimizados de prompts/bug_to_user_story_v2.yml
2. Valida os prompts
3. Faz push PÚBLICO para o LangSmith Hub
4. Adiciona metadados (tags, descrição, técnicas utilizadas)

SIMPLIFICADO: Código mais limpo e direto ao ponto.
"""

import os
import sys
from dotenv import load_dotenv
from langchain import hub
from langchain_core.prompts import ChatPromptTemplate
from utils import load_yaml, check_env_vars, print_section_header

load_dotenv()

# Mapeamento entre o arquivo local e o nome do prompt no Hub
PROMPTS_TO_PUSH = [
    {
        "local_file": "prompts/bug_to_user_story_v2.yml",
        "prompt_key": "bug_to_user_story_v2",
        "hub_short_name": "bug_to_user_story_v2",
    }
]


def validate_prompt(prompt_data: dict) -> tuple[bool, list]:
    """
    Valida estrutura básica de um prompt (versão simplificada).

    Args:
        prompt_data: Dados do prompt

    Returns:
        (is_valid, errors) - Tupla com status e lista de erros
    """
    errors = []

    if not isinstance(prompt_data, dict):
        return False, ["Prompt não é um dicionário."]

    system_prompt = (prompt_data.get("system_prompt") or "").strip()
    user_prompt = (prompt_data.get("user_prompt") or "").strip()

    if not system_prompt:
        errors.append("Campo 'system_prompt' vazio ou ausente.")
    if not user_prompt:
        errors.append("Campo 'user_prompt' vazio ou ausente.")

    if "TODO" in system_prompt or "[TODO]" in system_prompt:
        errors.append("O system_prompt ainda contém '[TODO]'.")
    if "TODO" in user_prompt or "[TODO]" in user_prompt:
        errors.append("O user_prompt ainda contém '[TODO]'.")

    techniques = prompt_data.get("techniques_applied") or []
    if len(techniques) < 2:
        errors.append(
            f"É necessário listar no mínimo 2 técnicas em 'techniques_applied' "
            f"(encontradas: {len(techniques)})."
        )

    # O placeholder de entrada precisa existir em algum lugar do prompt
    combined = f"{system_prompt}\n{user_prompt}"
    if "{bug_report}" not in combined:
        errors.append("O placeholder '{bug_report}' precisa estar presente no prompt.")

    return (len(errors) == 0, errors)


def _build_chat_prompt(prompt_data: dict) -> ChatPromptTemplate:
    """Monta um ChatPromptTemplate a partir dos campos do YAML."""
    system_prompt = prompt_data["system_prompt"]
    user_prompt = prompt_data.get("user_prompt") or "{bug_report}"

    return ChatPromptTemplate.from_messages(
        [
            ("system", system_prompt),
            ("human", user_prompt),
        ]
    )


def push_prompt_to_langsmith(prompt_name: str, prompt_data: dict) -> bool:
    """
    Faz push do prompt otimizado para o LangSmith Hub (PÚBLICO).

    Args:
        prompt_name: Nome do prompt (formato `<username>/<prompt_name>`)
        prompt_data: Dados do prompt carregados do YAML

    Returns:
        True se sucesso, False caso contrário
    """
    print(f"\n→ Push: {prompt_name}")

    is_valid, errors = validate_prompt(prompt_data)
    if not is_valid:
        print("   ❌ Prompt inválido:")
        for error in errors:
            print(f"      - {error}")
        return False

    try:
        chat_prompt = _build_chat_prompt(prompt_data)
    except Exception as e:
        print(f"   ❌ Erro ao montar ChatPromptTemplate: {e}")
        return False

    description = prompt_data.get("description", "")
    tags = prompt_data.get("tags", []) or []
    techniques = prompt_data.get("techniques_applied", []) or []

    if techniques:
        techniques_line = "Técnicas aplicadas: " + ", ".join(techniques)
        description = f"{description.strip()}\n\n{techniques_line}" if description else techniques_line

    try:
        # `hub.push` publica o prompt. `new_repo_is_public=True` garante que
        # o repositório seja criado como público no LangSmith Hub, conforme
        # exigido pelo desafio. Parâmetros `new_repo_description` e `tags`
        # só têm efeito na criação inicial do repo.
        url = hub.push(
            prompt_name,
            chat_prompt,
            new_repo_is_public=True,
            new_repo_description=(description or None),
            tags=(tags or None),
        )
        print(f"   ✓ Publicado em: {url}")
        return True
    except TypeError:
        # Fallback para versões antigas da API que não aceitem todos os kwargs.
        try:
            url = hub.push(prompt_name, chat_prompt, new_repo_is_public=True)
            print(f"   ✓ Publicado em: {url}")
            print("   ⚠️  Descrição/tags não foram enviadas (versão do LangChain antiga).")
            return True
        except Exception as e:
            print(f"   ❌ Falha ao publicar: {e}")
            return False
    except Exception as e:
        print(f"   ❌ Falha ao publicar: {e}")
        return False


def main() -> int:
    """Função principal"""
    print_section_header("PUSH DE PROMPTS OTIMIZADOS AO LANGSMITH HUB")

    required_vars = ["LANGSMITH_API_KEY", "USERNAME_LANGSMITH_HUB"]
    if not check_env_vars(required_vars):
        return 1

    username = os.getenv("USERNAME_LANGSMITH_HUB", "").strip()

    success = 0
    for config in PROMPTS_TO_PUSH:
        data = load_yaml(config["local_file"])
        if not data:
            print(f"❌ Não foi possível ler {config['local_file']}")
            continue

        prompt_payload = data.get(config["prompt_key"])
        if not prompt_payload:
            print(
                f"❌ Chave '{config['prompt_key']}' não encontrada em "
                f"{config['local_file']}"
            )
            continue

        prompt_name = f"{username}/{config['hub_short_name']}"

        if push_prompt_to_langsmith(prompt_name, prompt_payload):
            success += 1

    print("\n" + "=" * 50)
    if success == len(PROMPTS_TO_PUSH):
        print(f"✅ Todos os {success} prompts foram publicados com sucesso.")
        print("\nPróximo passo: execute a avaliação:")
        print("  python src/evaluate.py")
        return 0

    print(f"⚠️  {success}/{len(PROMPTS_TO_PUSH)} prompts publicados.")
    return 1


if __name__ == "__main__":
    sys.exit(main())
