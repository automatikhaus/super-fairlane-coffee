"""Shared OpenRouter configuration. No hidden provider/model fallback."""
from openai import OpenAI

DEFAULT_MODEL = 'nvidia/nemotron-3.5-lightning:free'

def configuration(setting):
    return str(setting('OPENROUTER_API_KEY', '')), str(setting('OPENROUTER_MODEL', DEFAULT_MODEL))

def enabled(setting):
    return bool(configuration(setting)[0])

def complete(setting, system, user, max_tokens=1500):
    key, model = configuration(setting)
    if not key:
        raise ValueError('Configure OPENROUTER_API_KEY to enable live AI.')
    response = OpenAI(api_key=key, base_url='https://openrouter.ai/api/v1', timeout=40, max_retries=1).chat.completions.create(
        model=model, messages=[{'role':'system','content':system},{'role':'user','content':user}], max_tokens=max_tokens)
    text = response.choices[0].message.content
    if not text:
        raise ValueError('The model returned no text. Try again or choose another model.')
    return text

def stream_chat(setting, system, messages):
    key, model = configuration(setting)
    stream = OpenAI(api_key=key, base_url='https://openrouter.ai/api/v1', timeout=40, max_retries=1).chat.completions.create(
        model=model, messages=[{'role':'system','content':system}] + messages[-12:], max_tokens=800, stream=True)
    try:
        for chunk in stream:
            if chunk.choices and chunk.choices[0].delta.content:
                yield chunk.choices[0].delta.content
    finally:
        stream.close()
