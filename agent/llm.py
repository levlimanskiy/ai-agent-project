from openai import OpenAI

from .config import LLM_BASE_URL, LLM_MODEL, LLM_API_KEY


def make_client() -> OpenAI:
    return OpenAI(base_url=LLM_BASE_URL, api_key=LLM_API_KEY)


def chat(client: OpenAI, messages, tools=None, model=None, **kwargs):
    params = {"model": model or LLM_MODEL, "messages": messages}
    if tools is not None:
        params["tools"] = tools
    params.update(kwargs)
    return client.chat.completions.create(**params)
