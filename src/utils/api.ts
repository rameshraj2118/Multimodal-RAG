import { getApiErrorMessage } from './errors';

export interface SearchResult {
  id: string;
  chunk_id: string;
  doc_id: string;
  type: 'document' | 'spreadsheet' | 'image' | 'audio';
  title: string;
  content: string;
  source: string;
  relevanceScore: number;
  retrieval_sources: Array<'semantic' | 'lexical'>;
  modality: string;
  extraction_method: string;
  location: string;
  timestamp?: string;
  pageNumber?: number;
  sectionName?: string;
  sheetName?: string;
  rowNumber?: number;
  rowStart?: number;
  rowEnd?: number;
  imageReference?: string;
  keywords?: string[];
}

export interface UploadedFile {
  id: string;
  name: string;
  type: 'document' | 'spreadsheet' | 'image' | 'audio';
  size: number;
  uploadDate: string;
  processed: boolean;
  status: string;
}

export interface Citation {
  id: string;
  source: string;
  chunk_id?: string;
  pageNumber?: number;
  timestamp?: string;
  sheetName?: string;
  rowStart?: number;
  rowEnd?: number;
  doc_id: string;
  location: string;
}

export interface RetrievalOptions {
  retrieval_mode: 'hybrid' | 'vector';
  top_k: number;
  rerank: boolean;
}

export interface ApiCapabilities {
  supported_extensions: string[];
  retrieval_mode: 'hybrid';
  default_top_k: number;
  max_top_k: number;
  reranking_enabled: boolean;
  llm_mode: 'cloud' | 'local';
  cloud_api_key_configured: boolean;
  cloud_vision_enabled: boolean;
}

interface ApiDocument {
  doc_id: string;
  filename: string;
  file_type: string;
  size_bytes: number;
  status: string;
  created_at: string;
}

interface StreamAnswer {
  answer: string;
  citations: Citation[];
}

const API_BASE_URL = (import.meta.env.VITE_API_BASE_URL || '/api').replace(/\/$/, '');

function classifyFile(fileType: string): UploadedFile['type'] {
  if (['png', 'jpg', 'jpeg'].includes(fileType)) return 'image';
  if (['mp3', 'wav', 'm4a'].includes(fileType)) return 'audio';
  if (['csv', 'xlsx'].includes(fileType)) return 'spreadsheet';
  if (['pdf', 'docx'].includes(fileType)) return 'document';
  throw new Error(`Unsupported document type returned by the API: ${fileType}`);
}

function mapDocument(document: ApiDocument): UploadedFile {
  return {
    id: document.doc_id,
    name: document.filename,
    type: classifyFile(document.file_type),
    size: document.size_bytes || 0,
    uploadDate: document.created_at,
    processed: document.status === 'ready',
    status: document.status,
  };
}

async function readSseEvent(eventText: string): Promise<{
  event: string;
  data: string;
} | null> {
  const lines = eventText.split(/\r?\n/);
  const event = lines.find((line) => line.startsWith('event:'))?.slice(6).trim() || 'message';
  const data = lines
    .filter((line) => line.startsWith('data:'))
    .map((line) => line.slice(5).trim())
    .join('\n');
  return data ? { event, data } : null;
}

class APIClient {
  private async request<T>(endpoint: string, options: RequestInit = {}): Promise<T> {
    const response = await fetch(`${API_BASE_URL}${endpoint}`, {
      ...options,
      headers: {
        ...(options.body instanceof FormData ? {} : { 'Content-Type': 'application/json' }),
        ...options.headers,
      },
    });

    if (!response.ok) {
      throw new Error(await getApiErrorMessage(response));
    }

    return response.json() as Promise<T>;
  }

  async uploadFile(file: File): Promise<{ metadata: UploadedFile }> {
    const formData = new FormData();
    formData.append('file', file);
    const result = await this.request<{ document: ApiDocument & { doc_id: string } }>(
      '/upload',
      { method: 'POST', body: formData },
    );
    return { metadata: mapDocument(result.document) };
  }

  async getFiles(): Promise<{ files: UploadedFile[] }> {
    const result = await this.request<{ documents: ApiDocument[] }>('/documents');
    return { files: result.documents.map(mapDocument) };
  }

  async search(
    query: string,
    filters: string[] = [],
    options: RetrievalOptions = {
      retrieval_mode: 'hybrid',
      top_k: 4,
      rerank: false,
    },
  ): Promise<{ results: SearchResult[]; retrieval_mode: string; reranked: boolean }> {
    return this.request('/search', {
      method: 'POST',
      body: JSON.stringify({ query, filters, ...options }),
    });
  }

  async generateAnswer(
    query: string,
    searchResults: SearchResult[],
    onToken?: (token: string) => void,
    filters: string[] = [],
    options: RetrievalOptions = {
      retrieval_mode: 'hybrid',
      top_k: 4,
      rerank: false,
    },
  ): Promise<StreamAnswer> {
    const response = await fetch(`${API_BASE_URL}/chat`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', Accept: 'text/event-stream' },
      body: JSON.stringify({
        query,
        doc_ids: [...new Set(searchResults.map((result) => result.doc_id).filter(Boolean))],
        filters,
        ...options,
      }),
    });

    if (!response.ok) {
      throw new Error(await getApiErrorMessage(response));
    }
    if (!response.body) {
      throw new Error('Chat response did not include a readable stream.');
    }

    const reader = response.body.getReader();
    const decoder = new TextDecoder();
    let buffer = '';
    let answer = '';
    let citations: Citation[] = [];

    const handleEvent = async (eventText: string): Promise<void> => {
      const event = await readSseEvent(eventText);
      if (!event) return;
      const payload = event.data === '[DONE]' ? null : JSON.parse(event.data);
      if (event.event === 'token' && payload?.token) {
        answer += payload.token as string;
        onToken?.(payload.token as string);
      } else if (event.event === 'sources' && Array.isArray(payload?.citations)) {
        citations = payload.citations.map(
          (
            source: {
              doc_id: string;
              filename: string;
              location: string;
              chunk_id?: string;
            },
            index: number,
          ) => {
            const sheetLocation = /^Sheet (.+), rows (\d+)(?:-(\d+))?$/.exec(
              source.location,
            );
            return {
              id: String(index + 1),
              source: source.filename,
              doc_id: source.doc_id,
              chunk_id: source.chunk_id,
              location: source.location,
              ...(source.location.startsWith('page ')
                ? { pageNumber: Number(source.location.slice(5)) }
                : {}),
              ...(source.location.startsWith('timestamp ')
                ? { timestamp: source.location.slice(10) }
                : {}),
              ...(sheetLocation
                ? {
                    sheetName: sheetLocation[1],
                    rowStart: Number(sheetLocation[2]),
                    rowEnd: Number(sheetLocation[3] || sheetLocation[2]),
                  }
                : {}),
            };
          },
        );
      } else if (event.event === 'error') {
        throw new Error(String(payload?.error || 'Chat generation failed.'));
      }
    };

    try {
      while (true) {
        const { done, value } = await reader.read();
        buffer += decoder.decode(value || new Uint8Array(), { stream: !done });
        const events = buffer.split(/\r?\n\r?\n/);
        buffer = events.pop() || '';
        for (const eventText of events) await handleEvent(eventText);
        if (done) break;
      }
      if (buffer.trim()) await handleEvent(buffer);
    } finally {
      reader.releaseLock();
    }
    return { answer, citations };
  }

  async deleteFile(fileId: string): Promise<void> {
    await this.request(`/documents/${encodeURIComponent(fileId)}`, { method: 'DELETE' });
  }

  async getDocumentObjectUrl(fileId: string): Promise<string> {
    const response = await fetch(
      `${API_BASE_URL}/documents/${encodeURIComponent(fileId)}/file`,
    );
    if (!response.ok) {
      throw new Error(`Could not load document (${response.status}): ${await response.text()}`);
    }
    return URL.createObjectURL(await response.blob());
  }

  async healthCheck(): Promise<{ status: string }> {
    return this.request('/health');
  }

  async getCapabilities(): Promise<ApiCapabilities> {
    return this.request('/capabilities');
  }
}

export const apiClient = new APIClient();

