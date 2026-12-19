import React, { useState } from 'react';
import { Card, CardContent, CardHeader, CardTitle } from './ui/card';
import { Button } from './ui/button';
import { Badge } from './ui/badge';
import { Separator } from './ui/separator';
import { 
  Filter, 
  FileText, 
  FileSpreadsheet,
  Image as ImageIcon, 
  AudioLines, 
  Search,
  Eye,
  Star,
  Brain,
  ChevronDown,
  ChevronUp
} from 'lucide-react';
import type { SearchResult } from '../utils/api';

interface SearchResultsProps {
  results: SearchResult[];
  query: string;
  onGenerateAnswer: (results: SearchResult[]) => void;
  onViewFile: (file: SearchResult) => void;
  onStartSearch: () => void;
  retrievalMode: 'hybrid' | 'vector';
  reranked: boolean;
  loading?: boolean;
}

export function SearchResults({
  results,
  query,
  onGenerateAnswer,
  onViewFile,
  onStartSearch,
  retrievalMode,
  reranked,
  loading = false,
}: SearchResultsProps) {
  const [selectedFilters, setSelectedFilters] = useState<string[]>([]);
  const [sortBy, setSortBy] = useState<'relevance' | 'type'>('relevance');
  const [expandedResults, setExpandedResults] = useState<Set<string>>(new Set());

  const toggleFilter = (filter: string) => {
    setSelectedFilters(prev =>
      prev.includes(filter)
        ? prev.filter(f => f !== filter)
        : [...prev, filter]
    );
  };

  const toggleExpanded = (resultId: string) => {
    setExpandedResults(prev => {
      const newSet = new Set(prev);
      if (newSet.has(resultId)) {
        newSet.delete(resultId);
      } else {
        newSet.add(resultId);
      }
      return newSet;
    });
  };

  const getFilteredResults = () => {
    let filtered = results;
    
    if (selectedFilters.length > 0) {
      filtered = results.filter(result => selectedFilters.includes(result.type));
    }
    
    return [...filtered].sort((a, b) => {
      switch (sortBy) {
        case 'relevance':
          return b.relevanceScore - a.relevanceScore;
        case 'type':
          return a.type.localeCompare(b.type);
        default:
          return 0;
      }
    });
  };

  const getTypeIcon = (type: string) => {
    switch (type) {
      case 'document': return <FileText className="w-4 h-4" />;
      case 'spreadsheet': return <FileSpreadsheet className="w-4 h-4" />;
      case 'image': return <ImageIcon className="w-4 h-4" />;
      case 'audio': return <AudioLines className="w-4 h-4" />;
      default: return <FileText className="w-4 h-4" />;
    }
  };

  const getTypeColor = (type: string) => {
    switch (type) {
      case 'document': return 'bg-blue-100 text-blue-800';
      case 'spreadsheet': return 'bg-amber-100 text-amber-800';
      case 'image': return 'bg-green-100 text-green-800';
      case 'audio': return 'bg-purple-100 text-purple-800';
      default: return 'bg-gray-100 text-gray-800';
    }
  };

  const highlightKeywords = (text: string, query: string) => {
    const keywords = [...new Set(query.toLowerCase().split(/\s+/).filter(word => word.length > 2))];
    if (keywords.length === 0) return text;
    const escaped = keywords.map(word => word.replace(/[.*+?^${}()|[\]\\]/g, '\\$&'));
    const regex = new RegExp(`(${escaped.join('|')})`, 'gi');
    return text.split(regex).map((part, index) =>
      keywords.includes(part.toLowerCase())
        ? <mark key={index} className="rounded bg-yellow-200 px-1">{part}</mark>
        : part
    );
  };

  const filteredResults = getFilteredResults();
  const resultCounts = {
    document: results.filter(r => r.type === 'document').length,
    spreadsheet: results.filter(r => r.type === 'spreadsheet').length,
    image: results.filter(r => r.type === 'image').length,
    audio: results.filter(r => r.type === 'audio').length
  };

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
        <div className="min-w-0">
          <h1 className="text-2xl font-bold">Search Results</h1>
          <p className="text-gray-600">
            {query
              ? `Found ${results.length} results for: `
              : 'No search has been run yet.'}
            {query && <span className="break-words font-medium">"{query}"</span>}
          </p>
          <div className="mt-2 flex flex-wrap gap-2">
            <Badge variant="outline">
              {retrievalMode === 'hybrid' ? 'Hybrid: semantic + keyword' : 'Semantic only'}
            </Badge>
            {reranked && <Badge variant="outline">Lightweight reranking</Badge>}
          </div>
        </div>
        <Button 
          onClick={() => onGenerateAnswer(filteredResults)}
          className="flex items-center gap-2"
          disabled={loading || filteredResults.length === 0}
        >
          {loading ? (
            <>
              <div className="w-4 h-4 animate-spin rounded-full border-2 border-gray-300 border-t-white" />
              Generating...
            </>
          ) : (
            <>
              <Brain className="w-4 h-4" />
              Generate Answer
            </>
          )}
        </Button>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-4 gap-6">
        {/* Filters Sidebar */}
        <div className="lg:col-span-1 space-y-4">
          <Card>
            <CardHeader>
              <CardTitle className="flex items-center gap-2">
                <Filter className="w-4 h-4" />
                Filters
              </CardTitle>
            </CardHeader>
            <CardContent className="space-y-4">
              {/* File Type Filter */}
              <div>
                <p className="font-medium mb-2">File Type</p>
                <div className="space-y-2">
                  <label className="flex items-center gap-2">
                    <input
                      type="checkbox"
                      checked={selectedFilters.includes('document')}
                      onChange={() => toggleFilter('document')}
                    />
                    <FileText className="w-4 h-4" />
                    <span>Documents ({resultCounts.document})</span>
                  </label>
                  <label className="flex items-center gap-2">
                    <input
                      type="checkbox"
                      checked={selectedFilters.includes('spreadsheet')}
                      onChange={() => toggleFilter('spreadsheet')}
                    />
                    <FileSpreadsheet className="w-4 h-4" />
                    <span>Tables ({resultCounts.spreadsheet})</span>
                  </label>
                  <label className="flex items-center gap-2">
                    <input
                      type="checkbox"
                      checked={selectedFilters.includes('image')}
                      onChange={() => toggleFilter('image')}
                    />
                    <ImageIcon className="w-4 h-4" />
                    <span>Images ({resultCounts.image})</span>
                  </label>
                  <label className="flex items-center gap-2">
                    <input
                      type="checkbox"
                      checked={selectedFilters.includes('audio')}
                      onChange={() => toggleFilter('audio')}
                    />
                    <AudioLines className="w-4 h-4" />
                    <span>Audio ({resultCounts.audio})</span>
                  </label>
                </div>
              </div>

              <Separator />

              {/* Sort Options */}
              <div>
                <p className="font-medium mb-2">Sort By</p>
                <select
                  value={sortBy}
                  onChange={(e) => setSortBy(e.target.value as any)}
                  className="w-full p-2 border rounded-md"
                >
                  <option value="relevance">Relevance</option>
                  <option value="type">File Type</option>
                </select>
              </div>

              {/* Clear Filters */}
              {selectedFilters.length > 0 && (
                <Button 
                  variant="outline" 
                  size="sm" 
                  onClick={() => setSelectedFilters([])}
                  className="w-full"
                >
                  Clear Filters
                </Button>
              )}
            </CardContent>
          </Card>
        </div>

        {/* Results */}
        <div className="lg:col-span-3 space-y-4">
          {filteredResults.length === 0 ? (
            <Card>
              <CardContent className="text-center py-8">
                <Search className="w-12 h-12 text-gray-400 mx-auto mb-4" />
                <p className="text-gray-700 font-medium">
                  {results.length === 0
                    ? query
                      ? 'No matching passages were found in your uploaded documents.'
                      : 'Run a search to see matching passages here.'
                    : 'No results match the selected file-type filters.'}
                </p>
                <div className="mt-4 flex flex-wrap justify-center gap-2">
                  {results.length > 0 ? (
                    <Button
                      variant="outline"
                      onClick={() => setSelectedFilters([])}
                    >
                      Clear Filters
                    </Button>
                  ) : (
                    <Button variant="outline" onClick={onStartSearch}>
                      Start a Search
                    </Button>
                  )}
                </div>
              </CardContent>
            </Card>
          ) : (
            filteredResults.map((result) => (
              <Card key={result.id} className="min-w-0 overflow-hidden hover:shadow-md transition-shadow">
                <CardHeader>
                  <div className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
                    <div className="flex min-w-0 items-start gap-3 sm:flex-1">
                      <div className="flex items-center gap-2">
                        {getTypeIcon(result.type)}
                        <Badge className={getTypeColor(result.type)}>
                          {result.type}
                        </Badge>
                      </div>
                      <div className="min-w-0 sm:flex-1">
                        <h3 className="break-words font-semibold">{result.title}</h3>
                        <p className="break-all text-sm text-gray-600">{result.source}</p>
                        <p className="text-xs text-gray-500">{result.location}</p>
                        <p className="text-xs text-gray-500">
                          Extracted by {result.extraction_method}
                        </p>
                      </div>
                    </div>
                    <div className="flex flex-wrap items-center gap-2 sm:justify-end">
                      {result.retrieval_sources.map((source) => (
                        <Badge key={source} variant="secondary">
                          {source === 'semantic' ? 'Semantic' : 'Keyword'}
                        </Badge>
                      ))}
                      <Badge variant="outline" className="flex items-center gap-1">
                        <Star className="w-3 h-3" />
                        {(result.relevanceScore * 100).toFixed(0)}%
                      </Badge>
                      <Button
                        variant="ghost"
                        size="sm"
                        onClick={() => toggleExpanded(result.id)}
                      >
                        {expandedResults.has(result.id) ? (
                          <ChevronUp className="w-4 h-4" />
                        ) : (
                          <ChevronDown className="w-4 h-4" />
                        )}
                      </Button>
                    </div>
                  </div>
                </CardHeader>
                <CardContent>
                  <div className="mb-4 whitespace-pre-wrap text-sm">
                    {highlightKeywords(
                      expandedResults.has(result.id)
                        ? result.content
                        : result.content.substring(0, 200) + (result.content.length > 200 ? '...' : ''),
                      query
                    )}
                  </div>
                  
                  {result.keywords && (
                    <div className="flex flex-wrap gap-1 mb-3">
                      {result.keywords.map((keyword, index) => (
                        <Badge key={index} variant="secondary" className="text-xs">
                          {keyword}
                        </Badge>
                      ))}
                    </div>
                  )}
                  
                  <div className="flex gap-2">
                    <Button
                      variant="outline"
                      size="sm"
                      onClick={() => onViewFile(result)}
                      className="flex items-center gap-1"
                    >
                      <Eye className="w-4 h-4" />
                      View
                    </Button>
                  </div>
                </CardContent>
              </Card>
            ))
          )}
        </div>
      </div>
    </div>
  );
}