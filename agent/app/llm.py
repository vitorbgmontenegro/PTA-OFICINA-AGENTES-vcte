"""✅ PRONTO — cria o modelo de chat a partir do .env (MODEL_PROVIDER, MODEL_NAME, MODEL_API_KEY).

Uso nos seus nós:
    from app.llm import modelo
    llm = modelo()
    llm.invoke([...])
"""
from functools import lru_cache

from langchain.chat_models import init_chat_model

from app import config

_ANTHROPIC_FIXED_TEMPERATURE = ("claude-sonnet-5-5", "claude-fable-5", "claude-mythos-5-2")


class ModeloNaoConfigurado(RuntimeError):
    pass


@lru_cache(maxsize=1)
def modelo(temperature: float | None = 0.2):
    faltando = [n for n, v in [("MODEL_PROVIDER", config.MODEL_PROVIDER), ("MODEL_NAME", config.MODEL_NAME),
                               ("MODEL_API_KEY", config.MODEL_API_KEY)] if not v]
    if faltando:
        raise ModeloNaoConfigurado(f"Preencha no .env: {', '.join(faltando)}")

    fixed_temperature = config.MODEL_PROVIDER == "anthropic" and config.MODEL_NAME.startswith(
        _ANTHROPIC_FIXED_TEMPERATURE
    )
    model_options = {"temperature": temperature} if temperature is not None and not fixed_temperature else {}
    return init_chat_model(
        config.MODEL_NAME,
        model_provider=config.MODEL_PROVIDER,
        api_key=config.MODEL_API_KEY,
        **model_options,
    )


if __name__ == "__main__":
    # Teste rápido da chave:  python -m app.llm
    print(modelo().invoke("Responda só: ok").content)
