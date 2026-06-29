Como eu não tenho permissões de escrita direta no seu repositório GitHub para criar o Pull Request automaticamente, preparei o conteúdo completo do PR abaixo. 

Você pode copiar todo este markdown, salvar como um arquivo (ex: `PR_LLM_FEATURE.md`) e usar como guia para subir o código e abrir o PR na issue #2.

---

# 🚀 Pull Request: Feature LLM Responses com Histórico em Markdown

## 📋 Descrição
Este PR resolve a issue #2, adicionando suporte completo a Large Language Models (LLMs) para respostas dinâmicas no bot, mantendo a compatibilidade com a arquitetura atual do template.

## 🔄 Mudanças Principais
1. **Integração Multi-LLM com `litellm`**: Suporte abstraído para OpenAI, Google Gemini, Anthropic e Ollama local.
2. **Histórico Persistente em Markdown**: Ao invés de armazenar em JSON ou memória RAM, o histórico é salvo em `data/conversations/{user_id}/history.md`. 
   - **Vantagem**: Facilidade de leitura humana. Basta abrir o arquivo para ler a conversa formatada com `# Usuario` e `# LLM`.
3. **Append Eficiente**: O histórico não é inteiramente reescrito a cada interação; utilizamos o modo `append` (`"a"`) para salvar apenas a nova interação no final do arquivo Markdown, economizando I/O do disco.
4. **Fallback Mechanism**: Configuração de provedor secundário (ex: se a OpenAI cair, usa o Ollama local automaticamente).
5. **Comandos Novos**: 
   - `/ask <pergunta>`: Interage com a LLM mantendo o contexto da conversa.
   - `/clear`: Limpa a memória do bot e deleta o arquivo de histórico do usuário.

## 📂 Estrutura de Arquivos Afetados/Criados
- `requirements.txt` ➡️ Adicionar `litellm`
- `.env.example` ➡️ Adicionar variáveis da LLM
- `services/llm.py` ➡️ **NOVO** (Lógica de abstração e histórico MD)
- `handlers/llm_handler.py` ➡️ **NOVO** (Comandos `/ask` e `/clear`)
- `main.py` ➡️ Modificar (Registrar os novos handlers)

---

## 💻 Códigos para Aplicar no Repositório

Abaixo estão todos os códigos prontos para copiar e colar nos respectivos arquivos do seu repositório:

### 1. Atualize o `requirements.txt`
Adicione as seguintes linhas no final do arquivo:
```text
litellm
python-dotenv
```

### 2. Atualize o `.env.example`
Adicione as variáveis de configuração da LLM:
```env
# === Configurações da LLM ===
LLM_PROVIDER=openai # Opções: openai, gemini, anthropic, ollama
LLM_MODEL=gpt-4o-mini
LLM_API_KEY=sua_api_key_aqui

# Fallback (Opcional - usa caso o primário falhe)
LLM_FALLBACK_PROVIDER=ollama
LLM_FALLBACK_MODEL=llama3
OLLAMA_API_BASE=http://localhost:11434 # Necessário apenas se usar Ollama

# Persona do Bot
LLM_SYSTEM_PROMPT=Você é um assistente prestativo rodando dentro de um bot do Telegram. Responda de forma concisa e amigável.
```

### 3. Crie o arquivo `services/llm.py`
*Crie a pasta `services` se ela não existir, e adicione este arquivo:*
```python
import os
import logging
from litellm import completion
from typing import List, Dict
from pathlib import Path

logger = logging.getLogger(__name__)

# Diretório base para salvar os históricos
BASE_DATA_DIR = Path("data/conversations")

class LLMService:
    def __init__(self):
        self.provider = os.getenv("LLM_PROVIDER", "openai")
        self.model = os.getenv("LLM_MODEL", "gpt-4o-mini")
        self.api_key = os.getenv("LLM_API_KEY")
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
        user_dir.mkdir(exist_ok=True)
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
            response = await completion(
                model=primary_model,
                messages=messages,
                api_key=self.api_key,
                fallbacks=fallbacks,
                timeout=15.0
            )

            assistant_message = response.choices[0].message.content

            # Salva a interação completa no arquivo Markdown
            self._append_to_md(user_id, user_message, assistant_message)

            # Log de Uso de Tokens
            if hasattr(response, 'usage') and response.usage:
                logger.info(f"Token usage for user {user_id}: Prompt={response.usage.prompt_tokens}, Completion={response.usage.completion_tokens}")

            return assistant_message

        except Exception as e:
            logger.error(f"LLM Error for user {user_id} (incluindo fallbacks): {str(e)}")
            return "Desculpe, estou com dificuldades para me conectar à minha inteligência artificial no momento."

    def clear_history(self, user_id: int):
        """Limpa o contexto da conversa do usuário deletando o arquivo Markdown."""
        history_file = self._get_user_dir(user_id) / "history.md"
        if history_file.exists():
            history_file.unlink()
```

### 4. Crie o arquivo `handlers/llm_handler.py`
*Crie a pasta `handlers` se ela não existir, e adicione este arquivo:*
```python
from telegram import Update
from telegram.ext import ContextTypes
from services.llm import LLMService

llm_service = LLMService()

async def ask_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Lida com o comando /ask para interagir com a LLM."""
    # Extrai a pergunta removendo o "/ask "
    query = update.message.text[len("/ask"):].strip()

    if not query:
        await update.message.reply_text(
            "Por favor, envie uma pergunta junto com o comando.\nExemplo: `/ask O que é Python?`",
            parse_mode="Markdown"
        )
        return

    # Mostra o status "Digitando..." no Telegram enquanto a LLM gera a resposta
    await update.message.chat.send_action("typing")

    user_id = update.message.from_user.id

    # Aguarda a resposta assíncrona da LLM
    response_text = await llm_service.generate_response(user_id, query)

    # O Telegram limita mensagens a 4096 caracteres. Se for maior, quebra em pedaços.
    for i in range(0, len(response_text), 4096):
        chunk = response_text[i:i+4096]
        await update.message.reply_text(chunk)

async def clear_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Limpa o histórico de conversa do usuário com a LLM."""
    user_id = update.message.from_user.id
    llm_service.clear_history(user_id)
    await update.message.reply_text("🗑️ Memória de conversa limpa! Vamos recomeçar.")
```

### 5. Modifique o `main.py`
Localize onde os handlers são registrados no seu arquivo principal e adicione as seguintes linhas:
```python
# No topo do arquivo, importe o novo handler
from handlers import llm_handler

# No local onde você adiciona os CommandHandlers (ex: application.add_handler(...))
application.add_handler(CommandHandler("ask", llm_handler.ask_command))
application.add_handler(CommandHandler("clear", llm_handler.clear_command))
```

---

## 📝 Instruções para Aplicar e Abrir o PR

1. Crie uma nova branch no seu repositório local:
   ```bash
   git checkout -b feature/llm-support
   ```
2. Aplique todas as modificações de código listadas acima nos respectivos arquivos.
3. Adicione a pasta `data/` ao seu `.gitignore` (para não committar os históricos privados dos usuários):
   ```text
   # .gitignore
   data/
   ```
4. Faça o commit:
   ```bash
   git add .
   git commit -m "Feat: Add LLM support with Markdown history (Closes #2)"
   ```
5. Faça o push para o GitHub:
   ```bash
   git push origin feature/llm-support
   ```
6. Vá até a página do seu repositório no GitHub, clique em "Compare & pull request", e cole o conteúdo do tópico "📋 Descrição" deste markdown na descrição do PR. Não esqueça de vincular a issue #2!