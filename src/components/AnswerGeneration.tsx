import React, { useState } from 'react';
import { Card, CardContent, CardHeader, CardTitle } from './ui/card';
import { Button } from './ui/button';
import { Badge } from './ui/badge';
import { Separator } from './ui/separator';
import { 
  Brain, 
  Copy, 
  FileText,
  Image as ImageIcon,
  AudioLines,
  BookOpen
} from 'lucide-react';

interface Citation {
  id: string;
  source: string;
  doc_id?: string;
  location?: string;
  pageNumber?: number;
  timestamp?: string;
}

interface GeneratedAnswer {
  answer: string;
  citations: Citation[];
}

interface AnswerGenerationProps {
  answer: GeneratedAnswer | null;
  onViewSource: (source: any) => void;
  hasSearchResults: boolean;
  onBackToResults: () => void;
  onStartSearch: () => void;
  onGenerateAnswer: () => void;
  loading?: boolean;
}

export function AnswerGeneration({
  answer,
  onViewSource,
  hasSearchResults,
  onBackToResults,
  onStartSearch,
  onGenerateAnswer,
  loading = false,
}: AnswerGenerationProps) {
  const [copied, setCopied] = useState(false);

  const handleCopy = async () => {
    if (answer) {
      await navigator.clipboard.writeText(answer.answer);
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    }
  };

  const getSourceIcon = (source: string) => {
    const ext = source.split('.').pop()?.toLowerCase();
    if (['pdf', 'doc', 'docx', 'txt'].includes(ext || '')) {
      return <FileText className="w-4 h-4" />;
    } else if (['jpg', 'jpeg', 'png', 'gif', 'webp'].includes(ext || '')) {
      return <ImageIcon className="w-4 h-4" />;
    } else if (['mp3', 'wav', 'ogg', 'm4a'].includes(ext || '')) {
      return <AudioLines className="w-4 h-4" />;
    }
    return <FileText className="w-4 h-4" />;
  };

  const renderAnswerWithCitations = (text: string) => {
    const citationRegex = /\[(\d+|[^\[\]]+,\s*[^\[\]]+)\]/g;
    const parts = text.split(citationRegex);
    
    return parts.map((part, index) => {
      if (index % 2 === 1) {
        const citation = /^\d+$/.test(part)
          ? answer?.citations[Number(part) - 1]
          : answer?.citations.find(
              (item) => `${item.source}, ${item.location || ''}`.trim() === part.trim(),
            );
        
        return (
          <Badge
            key={index}
            variant="outline"
            className="mx-1 cursor-pointer hover:bg-blue-50 border-blue-300"
            onClick={() => citation && onViewSource(citation)}
          >
            [{part}]
          </Badge>
        );
      }
      
      return <span key={index}>{part}</span>;
    });
  };

  if (loading && (!answer || !answer.answer)) {
    return (
      <Card>
        <CardContent className="text-center py-8">
          <div className="w-12 h-12 mx-auto mb-4 animate-spin rounded-full border-4 border-gray-300 border-t-blue-600" />
          <p className="text-gray-600">Generating AI response...</p>
        </CardContent>
      </Card>
    );
  }

  if (!answer) {
    return (
      <Card>
        <CardContent className="text-center py-8">
          <Brain className="w-12 h-12 text-gray-400 mx-auto mb-4" />
          <h1 className="mb-2 text-xl font-semibold">No answer to show yet</h1>
          <p className="mx-auto max-w-lg text-gray-600">
            {hasSearchResults
              ? 'Generate an answer from the retrieved passages, or review the search results first.'
              : 'Search your uploaded documents first. An answer appears here after matching passages are found.'}
          </p>
          <div className="mt-4 flex flex-wrap justify-center gap-2">
            {hasSearchResults ? (
              <>
                <Button variant="outline" onClick={onBackToResults}>
                  Back to results
                </Button>
                <Button onClick={onGenerateAnswer} disabled={loading}>
                  Generate Answer
                </Button>
              </>
            ) : (
              <Button onClick={onStartSearch}>Start a Search</Button>
            )}
          </div>
        </CardContent>
      </Card>
    );
  }

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="text-2xl font-bold">Generated Answer</h1>
          <p className="text-gray-600">
            {loading ? 'Generating a grounded response…' : 'AI response grounded in retrieved sources'}
          </p>
        </div>
      </div>

      {/* Main Answer */}
      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2">
            <Brain className="w-5 h-5" />
            AI Response
          </CardTitle>
        </CardHeader>
        <CardContent className="space-y-4">
          <div className="text-lg leading-relaxed">
            {answer.answer
              ? renderAnswerWithCitations(answer.answer)
              : 'The model returned an empty answer. Try generating it again.'}
          </div>
          
          <Separator />
          
          {/* Action Buttons */}
          <div className="flex items-center justify-between">
            <div className="flex gap-2">
              <Button
                variant="outline"
                size="sm"
                onClick={handleCopy}
                className="flex items-center gap-1"
              >
                <Copy className="w-4 h-4" />
                {copied ? 'Copied!' : 'Copy'}
              </Button>
            </div>
            
          </div>
        </CardContent>
      </Card>

      {/* Citations */}
      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2">
            <BookOpen className="w-5 h-5" />
            Sources & Citations
          </CardTitle>
        </CardHeader>
        <CardContent>
          <div className="space-y-3">
            {answer.citations.length === 0 && (
              <p className="text-sm text-gray-600">
                No source citations were returned for this response.
              </p>
            )}
            {answer.citations.map((citation, index) => (
              <div
                key={citation.id}
                className="flex min-w-0 items-center justify-between gap-3 rounded-lg border p-3 hover:bg-gray-50 cursor-pointer"
                onClick={() => onViewSource(citation)}
              >
                <div className="flex min-w-0 items-center gap-3">
                  <Badge variant="outline" className="font-mono">
                    [{index + 1}]
                  </Badge>
                  {getSourceIcon(citation.source)}
                  <div className="min-w-0">
                    <p className="break-all font-medium">{citation.source}</p>
                    <div className="flex flex-wrap gap-2 text-sm text-gray-600">
                      {citation.location && <span>{citation.location}</span>}
                      {citation.pageNumber && (
                        <span>Page {citation.pageNumber}</span>
                      )}
                      {citation.timestamp && (
                        <span>Timestamp: {citation.timestamp}</span>
                      )}
                    </div>
                  </div>
                </div>
              </div>
            ))}
          </div>
          
          <Separator className="my-4" />
          
          <div className="text-sm text-gray-600 space-y-2">
            <p><strong>How citations work:</strong></p>
            <ul className="list-disc list-inside space-y-1 ml-4">
              <li>Source citations include the filename and page or timestamp</li>
              <li>Click any citation to view the original document</li>
              <li>Search results show the text retrieved from that source</li>
              <li>All information is traceable to source materials</li>
            </ul>
          </div>
        </CardContent>
      </Card>

    </div>
  );
}