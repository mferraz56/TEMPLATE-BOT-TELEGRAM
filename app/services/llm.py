import os
import logging
from typing import List, Dict, Optional
from pathlib import Path

try:
    from litellm import completion
except Exception:
    completion = None

logger = logging.getLogger(__name__)

# Diretório base para salvar os históricos
BASE_DATA_DIR = Path("data") / "conversations"


class LLMService:
    def __init__(self):
        self.provider = os.getenv("LLM_PROVIDER", "openai")
        self.model = os.getenv("LLM_MODEL", "gpt-4o-mini")
        self.api_key = os.getenv("LLM_API_KEY")
        self.api_base = os.getenv("LLM_API_BASE")
        self.system_prompt = os.getenv("LLM_SYSTEM_PROMPT", "You are a helpful assistant.")

        # Fallback
        self.fallback_provider = os.getenv("LLM_FALLBACK_PROVIDER")
        self.fallback_model = os.getenv("LLM_FALLBACK_MODEL")

        # Cria o diretório base se não existir
        BASE_DATA_DIR.mkdir(parents=True, exist_ok=True)

    def _get_model_string(self, provider: str, model: str) -> str:
        """Converte a nomenclatura para o padrão que o litellm entende."""
        if provider == "ollama":
            return f"ollama/{model}"
        elif provider == "gemini":
            return f"gemini/{model}"
        elif provider == "anthropic":
            return f"anthropic/{model}"
        return model

    def _get_user_dir(self, user_id: int) -> Path:
        """Retorna o caminho da pasta do usuário e a cria se não existir."""
        user_dir = BASE_DATA_DIR / str(user_id)
        user_dir.mkdir(parents=True, exist_ok=True)
        return user_dir

    def _load_history_from_md(self, user_id: int) -> List[Dict]:
        """Lê o arquivo Markdown e converte para o formato exigido pela API da LLM."""
        history_file = self._get_user_dir(user_id) / "history.md"
        
        # Estrutura padrão exigida pela API (sempre inicia com o System Prompt)
        messages = [{"role": "system", "content": self.system_prompt}]

        if not history_file.exists():
            return messages

        try:
            with open(history_file, "r", encoding="utf-8") as f:
                content = f.read()

            current_role = None
            current_text = []

            # Faz o parse linha por linha procurando os marcadores
            for line in content.split('\n'):
                if line.strip() == "# Usuario":
                    if current_role and current_text:
                        messages.append({"role": current_role, "content": "\n".join(current_text).strip()})
                    current_role = "user"
                    current_text = []
                elif line.strip() == "# LLM":
                    if current_role and current_text:
                        messages.append({"role": current_role, "content": "\n".join(current_text).strip()})
                    current_role = "assistant"
                    current_text = []
                else:
                    if current_role:
                        current_text.append(line)

            # Adiciona a última mensagem lida
            if current_role and current_text:
                messages.append({"role": current_role, "content": "\n".join(current_text).strip()})

            # Limita o contexto para as últimas 10 interações (20 mensagens + system)
            if len(messages) > 21:
                messages = [messages[0]] + messages[-20:]

            return messages
        except Exception as e:
            logger.error(f"Erro ao ler o histórico Markdown do user {user_id}: {e}")
            return [{"role": "system", "content": self.system_prompt}]

    def _append_to_md(self, user_id: int, user_message: str, assistant_message: str):
        """Salva a interação no arquivo Markdown do usuário usando Append (mais eficiente)."""
        history_file = self._get_user_dir(user_id) / "history.md"

        # Se o arquivo não existe, cria com o cabeçalho inicial
        if not history_file.exists():
            with open(history_file, "w", encoding="utf-8") as f:
                f.write("# Historico de Conversa\n\n")

        # Adiciona a interação no final do arquivo
        with open(history_file, "a", encoding="utf-8") as f:
            f.write(f"# Usuario\n{user_message}\n\n")
            f.write(f"# LLM\n{assistant_message}\n\n")

    async def generate_response(self, user_id: int, user_message: str) -> str:
        messages = self._load_history_from_md(user_id)
        
        # Adiciona a mensagem atual do usuário na memória para enviar à API
        messages.append({"role": "user", "content": user_message})

        primary_model = self._get_model_string(self.provider, self.model)
        fallbacks = []

        if self.fallback_provider and self.fallback_model:
            fallback_model = self._get_model_string(self.fallback_provider, self.fallback_model)
            api_base = os.getenv("OLLAMA_API_BASE") if self.fallback_provider == "ollama" else None
            fallbacks = [{"model": fallback_model, "api_key": self.api_key, "api_base": api_base}]

        try:
            if completion is None:
                logger.error("litellm completion function is not available in this environment")
                return "Desculpe, LLM não está disponível no ambiente."

            # build kwargs so we can optionally pass a custom api_base (OpenAI-compatible endpoints)
            call_kwargs = {
                "model": primary_model,
                "messages": messages,
                "api_key": self.api_key,
                "fallbacks": fallbacks,
                "timeout": 15.0,
            }
            if self.api_base:
                call_kwargs["api_base"] = self.api_base

            response = await completion(**call_kwargs)

            assistant_message = ""

            try:
                assistant_message = response.choices[0].message.content
            except Exception:
                try:
                    assistant_message = response["choices"][0]["message"]["content"]
                except Exception:
                    assistant_message = str(response)

            # Salva a interação completa no arquivo Markdown
            self._append_to_md(user_id, user_message, assistant_message)

            # Log de Uso de Tokens
            if hasattr(response, 'usage') and response.usage:
                logger.info(f"Token usage for user {user_id}: {getattr(response.usage, 'prompt_tokens', '?')}, {getattr(response.usage, 'completion_tokens', '?')}")

            return assistant_message

        except Exception as e:
            logger.error(f"LLM Error for user {user_id} (incluindo fallbacks): {str(e)}")
            return "Desculpe, estou com dificuldades para me conectar à minha inteligência artificial no momento."

    def clear_history(self, user_id: int):
        """Limpa o contexto da conversa do usuário deletando o arquivo Markdown."""
        history_file = self._get_user_dir(user_id) / "history.md"
        if history_file.exists():
            history_file.unlink()
