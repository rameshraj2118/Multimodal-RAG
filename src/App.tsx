import React, { useState, useEffect, useCallback } from 'react';
import { Dashboard } from './components/Dashboard';
import { QueryInterface } from './components/QueryInterface';
import { SearchResults } from './components/SearchResults';
import { AnswerGeneration } from './components/AnswerGeneration';
import { FileExplorer } from './components/FileExplorer';
import {
  apiClient,
  type ApiCapabilities,
  type Citation,
  type RetrievalOptions,
  type SearchResult,
} from './utils/api';
import { formatAnswerGenerationError } from './utils/errors';
import { Sidebar } from './components/ui/sidebar';
import { 
  SidebarContent, 
  SidebarGroup, 
  SidebarGroupContent, 
  SidebarGroupLabel, 
  SidebarMenu, 
  SidebarMenuButton, 
  SidebarMenuItem,
  SidebarProvider,
  SidebarTrigger 
} from './components/ui/sidebar';
import { 
  Home, 
  Search, 
  FileText, 
  Brain, 
  FolderOpen,
  Upload,
  MessageSquare
} from 'lucide-react';

type ViewType = 'dashboard' | 'query' | 'results' | 'answer' | 'explorer';

interface GeneratedAnswer {
  answer: string;
  citations: Citation[];
}

export default function App() {
  const [currentView, setCurrentView] = useState<ViewType>('dashboard');
  const [searchResults, setSearchResults] = useState<SearchResult[]>([]);
  const [generatedAnswer, setGeneratedAnswer] = useState<GeneratedAnswer | null>(null);
  const [selectedFile, setSelectedFile] = useState<any>(null);
  const [query, setQuery] = useState('');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [capabilities, setCapabilities] = useState<ApiCapabilities | null>(null);
  const [retrievalOptions, setRetrievalOptions] = useState<RetrievalOptions>({
    retrieval_mode: 'hybrid',
    top_k: 4,
    rerank: false,
  });
  const [searchFilters, setSearchFilters] = useState<string[]>([]);

  const loadCapabilities = useCallback(async () => {
    try {
      setCapabilities(await apiClient.getCapabilities());
      setError((current) => current === 'Could not load API retrieval and privacy capabilities.' ? null : current);
    } catch (cause) {
      console.error('Failed to load API capabilities:', cause);
      setError('Could not load API retrieval and privacy capabilities.');
    }
  }, []);

  useEffect(() => {
    void loadCapabilities();
  }, [loadCapabilities]);

  const handleSearch = async (
    searchQuery: string,
    filters: string[],
    options: RetrievalOptions,
  ) => {
    setQuery(searchQuery);
    setCurrentView('results');
    setSearchFilters(filters);
    setRetrievalOptions(options);
    setLoading(true);
    setError(null);
    
    try {
      const response = await apiClient.search(searchQuery, filters, options);
      setSearchResults(response.results || []);
      setRetrievalOptions((previous) => ({
        ...previous,
        rerank: response.reranked,
      }));
    } catch (error) {
      console.error('Search failed:', error);
      setError('Search failed. Please try again.');
      setSearchResults([]);
    } finally {
      setLoading(false);
    }
  };

  const handleGenerateAnswer = async (results: SearchResult[] = searchResults) => {
    if (results.length === 0) {
      setError('No search results available for answer generation');
      return;
    }

    setCurrentView('answer');
    setLoading(true);
    setError(null);
    setGeneratedAnswer({ answer: '', citations: [] });
    
    try {
      const response = await apiClient.generateAnswer(
        query,
        results,
        (token) => {
          setGeneratedAnswer((previous) => ({
            answer: `${previous?.answer || ''}${token}`,
            citations: previous?.citations || [],
          }));
        },
        searchFilters,
        retrievalOptions,
      );
      setGeneratedAnswer({
        answer: response.answer,
        citations: response.citations
      });
    } catch (error) {
      console.error('Answer generation failed:', error);
      setGeneratedAnswer(null);
      const message = error instanceof Error ? error.message : 'Unknown error.';
      setError(formatAnswerGenerationError(message));
    } finally {
      setLoading(false);
    }
  };

  const renderCurrentView = () => {
    switch (currentView) {
      case 'dashboard':
        return (
          <Dashboard
            onNavigateToQuery={() => setCurrentView('query')}
            cloudVisionEnabled={capabilities?.cloud_vision_enabled ?? false}
            capabilitiesLoaded={capabilities !== null}
            loading={loading}
          />
        );
      case 'query':
        return (
          <QueryInterface
            onSearch={handleSearch}
            defaultTopK={capabilities?.default_top_k ?? 4}
            rerankingEnabled={capabilities?.reranking_enabled ?? false}
            loading={loading}
          />
        );
      case 'results':
        return (
          <SearchResults 
            results={searchResults} 
            query={query}
            onGenerateAnswer={handleGenerateAnswer}
            onViewFile={setSelectedFile}
            onStartSearch={() => setCurrentView('query')}
            retrievalMode={retrievalOptions.retrieval_mode}
            reranked={retrievalOptions.rerank}
            loading={loading}
          />
        );
      case 'answer':
        return (
          <AnswerGeneration 
            answer={generatedAnswer} 
            hasSearchResults={searchResults.length > 0}
            onBackToResults={() => setCurrentView('results')}
            onStartSearch={() => setCurrentView('query')}
            onGenerateAnswer={() => void handleGenerateAnswer()}
            onViewSource={(source) => {
              const matchingResult = searchResults.find(
                (result) =>
                  (source.chunk_id && result.chunk_id === source.chunk_id) ||
                  (result.doc_id === source.doc_id &&
                    result.location === source.location),
              );
              setSelectedFile(matchingResult || source);
              setCurrentView('explorer');
            }}
            loading={loading}
          />
        );
      case 'explorer':
        return <FileExplorer file={selectedFile} onBack={() => setCurrentView('answer')} />;
      default:
        return (
          <Dashboard
            onNavigateToQuery={() => setCurrentView('query')}
            cloudVisionEnabled={capabilities?.cloud_vision_enabled ?? false}
            capabilitiesLoaded={capabilities !== null}
            loading={loading}
          />
        );
    }
  };

  return (
    <SidebarProvider>
      <div className="flex min-h-screen w-full bg-gray-50">
        <Sidebar>
          <SidebarContent>
            <SidebarGroup>
              <SidebarGroupLabel>Multi-Modal RAG System</SidebarGroupLabel>
              <SidebarGroupContent>
                <SidebarMenu>
                  <SidebarMenuItem>
                    <SidebarMenuButton 
                      onClick={() => setCurrentView('dashboard')}
                      isActive={currentView === 'dashboard'}
                    >
                      <Home className="w-4 h-4" />
                      Dashboard
                    </SidebarMenuButton>
                  </SidebarMenuItem>
                  <SidebarMenuItem>
                    <SidebarMenuButton 
                      onClick={() => setCurrentView('query')}
                      isActive={currentView === 'query'}
                    >
                      <Search className="w-4 h-4" />
                      Query Interface
                    </SidebarMenuButton>
                  </SidebarMenuItem>
                  <SidebarMenuItem>
                    <SidebarMenuButton
                      onClick={() => setCurrentView('results')}
                      isActive={currentView === 'results'}
                    >
                      <FileText className="w-4 h-4" />
                      Search Results
                    </SidebarMenuButton>
                  </SidebarMenuItem>
                  <SidebarMenuItem>
                    <SidebarMenuButton
                      onClick={() => setCurrentView('answer')}
                      isActive={currentView === 'answer'}
                    >
                      <Brain className="w-4 h-4" />
                      Generated Answer
                    </SidebarMenuButton>
                  </SidebarMenuItem>
                  <SidebarMenuItem>
                    <SidebarMenuButton
                      onClick={() => setCurrentView('explorer')}
                      isActive={currentView === 'explorer'}
                    >
                      <FolderOpen className="w-4 h-4" />
                      File Explorer
                    </SidebarMenuButton>
                  </SidebarMenuItem>
                </SidebarMenu>
              </SidebarGroupContent>
            </SidebarGroup>
            
            <SidebarGroup>
              <SidebarGroupLabel>Quick Actions</SidebarGroupLabel>
              <SidebarGroupContent>
                <SidebarMenu>
                  <SidebarMenuItem>
                    <SidebarMenuButton onClick={() => setCurrentView('dashboard')}>
                      <Upload className="w-4 h-4" />
                      Upload Files
                    </SidebarMenuButton>
                  </SidebarMenuItem>
                  <SidebarMenuItem>
                    <SidebarMenuButton onClick={() => setCurrentView('query')}>
                      <MessageSquare className="w-4 h-4" />
                      Ask Question
                    </SidebarMenuButton>
                  </SidebarMenuItem>
                </SidebarMenu>
              </SidebarGroupContent>
            </SidebarGroup>
          </SidebarContent>
        </Sidebar>
        
        <div className="min-w-0 flex-1">
          <header className="flex items-center justify-between border-b bg-white px-3 py-3 sm:px-6 sm:py-4">
            <div className="flex items-center gap-4">
              <SidebarTrigger />
              <h1 className="text-sm font-semibold sm:text-base">Multi-Modal RAG System</h1>
            </div>
          </header>
          
          <main className="min-w-0 p-3 sm:p-6">
            {error && (
              <div className="mb-4 flex flex-col gap-3 rounded-lg border border-red-200 bg-red-50 p-4 text-red-700 sm:flex-row sm:items-center sm:justify-between">
                <span className="break-words">{error}</span>
                <div className="ml-4 flex gap-3">
                  {capabilities === null && (
                    <button onClick={() => void loadCapabilities()} className="underline">
                      Retry settings
                    </button>
                  )}
                  {capabilities !== null && (
                    <button onClick={() => setError(null)} className="underline">
                      Dismiss
                    </button>
                  )}
                </div>
              </div>
            )}
            {capabilities &&
              capabilities.llm_mode === 'cloud' &&
              !capabilities.cloud_api_key_configured &&
              !error && (
              <div className="mb-4 rounded-lg border border-amber-300 bg-amber-50 p-4 text-sm text-amber-900">
                Chat answer generation is not configured. Cloud mode needs
                <code className="mx-1 rounded bg-amber-100 px-1">CLOUD_API_KEY</code>
                in <code>api/.env</code>; local mode needs a pulled Ollama chat model.
              </div>
            )}
            {renderCurrentView()}
          </main>
        </div>
      </div>
    </SidebarProvider>
  );
}