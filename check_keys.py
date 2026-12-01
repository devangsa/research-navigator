"""Check configured model access without printing keys or provider error bodies."""
import os
import sys
from dotenv import load_dotenv

load_dotenv()

def main():
    provider = os.getenv('MODEL_PROVIDER', 'openai').lower()
    if provider == 'openai':
        for target, alias in [('OPENAI_API_KEY', 'OPENLLM_API_KEY'), ('OPENAI_BASE_URL', 'OPENLLM_BASE_URL'), ('MODEL_NAME', 'OPENLLM_MODEL')]:
            if not os.getenv(target) and os.getenv(alias):
                os.environ[target] = os.environ[alias]
        os.environ.setdefault('OPENAI_BASE_URL', 'https://openllm.scilifelab.se/api')
        os.environ['MODEL_PROVIDER'] = 'openai'
    try:
        from navigator_agent.agent import Model
        key_name = 'ANTHROPIC_API_KEY' if provider == 'anthropic' else 'OPENAI_API_KEY'
        if not os.getenv(key_name):
            sys.exit('[FAIL] Add your provider API key to the local .env file.')
        # Listing needs credentials but does not require guessing a model ID.
        model = Model(provider, os.getenv('MODEL_NAME', ''))
        try:
            models = [entry.id for entry in model.client.models.list().data]
            print('[OK] Available models: ' + ', '.join(models))
            selected = os.getenv('MODEL_NAME')
            if not selected:
                print('[OK] Set MODEL_NAME in .env to an exact model ID above before running the live agent.')
                return
            if provider == 'openai':
                reply = model.client.chat.completions.create(model=selected, messages=[{'role': 'user', 'content': 'Reply with OK.'}])
            else:
                reply = model.client.messages.create(model=selected, max_tokens=50, messages=[{'role': 'user', 'content': 'Reply with OK.'}])
            print('[OK] Configured model responded.')
        finally:
            model.close()
    except Exception as error:
        sys.exit(f'[FAIL] {type(error).__name__}. Check credentials, endpoint, model name and network access.')

if __name__ == '__main__':
    main()
