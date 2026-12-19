import { describe, expect, it } from 'vitest';
import { formatAnswerGenerationError, getApiErrorMessage } from '../src/utils/errors';

describe('answer-generation errors', () => {
  it('explains that cloud mode needs a provider key', () => {
    expect(formatAnswerGenerationError('CLOUD_API_KEY is required when LLM_MODE=cloud.'))
      .toContain('Add a provider key in api/.env');
  });

  it('offers the local model command when Ollama cannot find the chat model', () => {
    expect(formatAnswerGenerationError('model llama3.2:1b not found'))
      .toContain('ollama pull llama3.2:1b');
  });

  it('explains when the cloud provider rejects the configured API key', () => {
    expect(formatAnswerGenerationError('Error code: 401 invalid_api_key'))
      .toContain('provider rejected the API key');
  });

  it('preserves useful provider errors', () => {
    expect(formatAnswerGenerationError('Provider returned an error'))
      .toBe('Answer generation failed: Provider returned an error');
  });

  it('extracts FastAPI detail strings from failed requests', async () => {
    const response = new Response(
      JSON.stringify({ detail: 'CLOUD_API_KEY is required when LLM_MODE=cloud.' }),
      { status: 503 },
    );

    await expect(getApiErrorMessage(response))
      .resolves.toBe('CLOUD_API_KEY is required when LLM_MODE=cloud.');
  });
});
