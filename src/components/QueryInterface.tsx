import React, { useEffect, useState } from 'react';
import { Card, CardContent, CardHeader, CardTitle } from './ui/card';
import { Button } from './ui/button';
import { Badge } from './ui/badge';
import { Textarea } from './ui/textarea';
import { Search } from 'lucide-react';
import type { RetrievalOptions } from '../utils/api';

interface QueryInterfaceProps {
  onSearch: (
    query: string,
    filters: string[],
    options: RetrievalOptions,
  ) => void;
  defaultTopK?: number;
  rerankingEnabled?: boolean;
  loading?: boolean;
}

const exampleQueries = [
  'What does the uploaded document say?',
  'Summarize the main points',
  'Find the section about project risks',
];

const typeFilters = [
  { value: 'document', label: 'PDF and DOCX' },
  { value: 'spreadsheet', label: 'CSV and XLSX' },
  { value: 'image', label: 'Images' },
  { value: 'audio', label: 'Audio' },
];

export function QueryInterface({
  onSearch,
  defaultTopK = 4,
  rerankingEnabled = false,
  loading = false,
}: QueryInterfaceProps) {
  const [textQuery, setTextQuery] = useState('');
  const [filters, setFilters] = useState<string[]>([]);
  const [retrievalMode, setRetrievalMode] =
    useState<RetrievalOptions['retrieval_mode']>('hybrid');
  const [topK, setTopK] = useState(4);
  const [rerank, setRerank] = useState(false);

  useEffect(() => {
    setTopK(defaultTopK);
  }, [defaultTopK]);

  const toggleFilter = (filter: string) => {
    setFilters((selected) =>
      selected.includes(filter)
        ? selected.filter((item) => item !== filter)
        : [...selected, filter],
    );
  };

  const submitQuery = (query: string) => {
    const normalizedQuery = query.trim();
    if (normalizedQuery && !loading) {
      onSearch(normalizedQuery, filters, {
        retrieval_mode: retrievalMode,
        top_k: topK,
        rerank,
      });
    }
  };

  return (
    <div className="mx-auto max-w-4xl space-y-6">
      <div className="space-y-2 text-center">
        <h1 className="text-3xl font-bold">Ask your documents</h1>
        <p className="text-gray-600">
          Search text extracted from PDF, DOCX, CSV, XLSX, images, and audio uploads.
        </p>
      </div>

      <Card>
        <CardHeader>
          <CardTitle>Text query</CardTitle>
        </CardHeader>
        <CardContent className="space-y-4">
          <Textarea
            placeholder="Ask a question about your uploaded documents..."
            value={textQuery}
            onChange={(event) => setTextQuery(event.target.value)}
            className="min-h-[120px]"
            onKeyDown={(event) => {
              if (event.key === 'Enter' && !event.shiftKey) {
                event.preventDefault();
                submitQuery(textQuery);
              }
            }}
          />
          <fieldset className="space-y-2">
            <legend className="text-sm font-medium">Limit file types (optional)</legend>
            <div className="flex flex-wrap gap-4">
              {typeFilters.map((filter) => (
                <label key={filter.value} className="flex items-center gap-2 text-sm">
                  <input
                    type="checkbox"
                    checked={filters.includes(filter.value)}
                    onChange={() => toggleFilter(filter.value)}
                  />
                  {filter.label}
                </label>
              ))}
            </div>
            <p className="text-xs text-gray-500">
              No selected filters means search all supported file types.
            </p>
          </fieldset>
          <details className="rounded-md border p-3">
            <summary className="cursor-pointer text-sm font-medium">
              Advanced retrieval settings
            </summary>
            <div className="mt-3 grid gap-3 sm:grid-cols-2">
              <label className="flex flex-col gap-1 text-sm">
                Retrieval strategy
                <select
                  value={retrievalMode}
                  onChange={(event) => {
                    setRetrievalMode(
                      event.target.value === 'vector' ? 'vector' : 'hybrid',
                    );
                  }}
                  className="rounded-md border p-2"
                >
                  <option value="hybrid">Hybrid (semantic + keyword)</option>
                  <option value="vector">Semantic only</option>
                </select>
              </label>
              <label className="flex flex-col gap-1 text-sm">
                Results to retrieve (1-40)
                <input
                  type="number"
                  min={1}
                  max={40}
                  value={topK}
                  onChange={(event) => {
                    const value = Number(event.target.value);
                    if (Number.isInteger(value) && value >= 1 && value <= 40) {
                      setTopK(value);
                    }
                  }}
                  className="rounded-md border p-2"
                />
              </label>
              <label className="flex items-center gap-2 text-sm sm:col-span-2">
                <input
                  type="checkbox"
                  checked={rerank}
                  onChange={(event) => setRerank(event.target.checked)}
                  disabled={!rerankingEnabled}
                />
                Apply lightweight token-overlap reranking
                {!rerankingEnabled && (
                  <span className="text-xs text-gray-500">
                    (disabled in backend configuration)
                  </span>
                )}
              </label>
            </div>
          </details>
          <Button
            onClick={() => submitQuery(textQuery)}
            className="w-full"
            disabled={!textQuery.trim() || loading}
          >
            {loading ? (
              <>
                <span className="mr-2 h-4 w-4 animate-spin rounded-full border-2 border-gray-300 border-t-white" />
                Searching...
              </>
            ) : (
              <>
                <Search className="mr-2 h-4 w-4" />
                Search documents
              </>
            )}
          </Button>

          <div className="space-y-2">
            <p className="text-sm font-medium">Example questions</p>
            <div className="flex flex-wrap gap-2">
              {exampleQueries.map((example) => (
                <Badge
                  key={example}
                  variant="outline"
                  className="cursor-pointer hover:bg-gray-100"
                  onClick={() => setTextQuery(example)}
                >
                  {example}
                </Badge>
              ))}
            </div>
          </div>

          <p className="text-sm text-gray-500">
            Voice or image-based questions are not enabled. Uploaded audio is transcribed
            and uploaded images are OCR-processed for text search.
          </p>
        </CardContent>
      </Card>
    </div>
  );
}
