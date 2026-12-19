export async function getApiErrorMessage(response: Response): Promise<string> {
  const body = await response.text();
  if (!body) return `Request failed (${response.status}).`;

  try {
    const parsed: unknown = JSON.parse(body);
    if (parsed && typeof parsed === 'object' && 'detail' in parsed) {
      const detail = parsed.detail;
      if (typeof detail === 'string') return detail;
    }
  } catch {
    return `Request failed (${response.status}): ${body}`;
  }

  return `Request failed (${response.status}): ${body}`;
}

export function formatAnswerGenerationError(message: string): string {
  if (message.includes('CLOUD_API_KEY is required')) {
    return 'Answer generation is unavailable: cloud mode is selected but CLOUD_API_KEY is not set. Add a provider key in api/.env, or install the local chat model and set LLM_MODE=local.';
  }

  const normalizedMessage = message.toLowerCase();
  if (
    normalizedMessage.includes('invalid_api_key') ||
    normalizedMessage.includes('invalid api key')
  ) {
    return 'The cloud provider rejected the API key. Check that the key is active and belongs to the provider configured by CLOUD_BASE_URL, then update api/.env and restart the API.';
  }

  if (message.toLowerCase().includes('model') && message.toLowerCase().includes('not found')) {
    return 'The configured local chat model is missing. Run "ollama pull llama3.2:1b" and retry.';
  }

  return `Answer generation failed: ${message}`;
}
