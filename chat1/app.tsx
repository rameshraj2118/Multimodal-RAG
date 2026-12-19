import React, { useState, useRef, useCallback } from 'react';
import { Upload, Search, FileText, Image, Mic, Play, Pause, Eye, Filter, Copy, Download, ChevronDown, ChevronUp, FileImage, FileAudio, File } from 'lucide-react';

// Mock data for demonstration
const mockData = {
  documents: [
    { id: 1, name: 'Business_Report_2024.pdf', type: 'pdf', uploadDate: '2024-09-20', size: '2.3 MB' },
    { id: 2, name: 'Meeting_Notes.docx', type: 'docx', uploadDate: '2024-09-19', size: '1.1 MB' },
    { id: 3, name: 'Strategy_Document.txt', type: 'txt', uploadDate: '2024-09-18', size: '0.5 MB' }
  ],
  images: [
    { id: 4, name: 'Dashboard_Screenshot.png', type: 'image', uploadDate: '2024-09-20', size: '0.8 MB' },
    { id: 5, name: 'Workflow_Diagram.jpg', type: 'image', uploadDate: '2024-09-19', size: '1.2 MB' }
  ],
  audio: [
    { id: 6, name: 'Client_Call_Recording.wav', type: 'audio', uploadDate: '2024-09-21', size: '15.2 MB', duration: '24:30' },
    { id: 7, name: 'Team_Meeting.mp3', type: 'audio', uploadDate: '2024-09-20', size: '8.7 MB', duration: '12:45' }
  ]
};

const mockSearchResults = [
  {
    id: 1,
    type: 'text',
    source: 'Business_Report_2024.pdf',
    page: 12,
    snippet: 'The Q3 revenue increased by 23% compared to the previous quarter, primarily driven by new client acquisitions in the enterprise segment.',
    relevanceScore: 0.92,
    highlights: ['Q3 revenue', '23%', 'enterprise segment']
  },
  {
    id: 2,
    type: 'image',
    source: 'Dashboard_Screenshot.png',
    description: 'Revenue dashboard showing quarterly growth metrics with charts and KPI indicators',
    relevanceScore: 0.87,
    highlights: ['revenue', 'quarterly growth', 'KPI']
  },
  {
    id: 3,
    type: 'audio',
    source: 'Client_Call_Recording.wav',
    timestamp: '05:23-05:47',
    transcript: 'We\'re particularly excited about the revenue growth this quarter. The numbers are showing strong momentum in our enterprise deals.',
    relevanceScore: 0.85,
    highlights: ['revenue growth', 'enterprise deals']
  }
];

const mockAnswer = {
  content: `Based on your uploaded documents, the Q3 revenue performance shows strong growth. The business report indicates a 23% increase in Q3 revenue compared to the previous quarter [1]. This growth was primarily driven by new client acquisitions in the enterprise segment. 

The dashboard screenshot [2] provides visual confirmation of these metrics through KPI indicators and growth charts. Additionally, the client call recording [3] mentions excitement about the revenue growth and strong momentum in enterprise deals, which aligns with the documented performance.`,
  citations: [
    { number: 1, source: 'Business_Report_2024.pdf', page: 12 },
    { number: 2, source: 'Dashboard_Screenshot.png', description: 'Revenue dashboard' },
    { number: 3, source: 'Client_Call_Recording.wav', timestamp: '05:23-05:47' }
  ]
};

const MultimodalRAGSystem = () => {
  const [activeTab, setActiveTab] = useState('dashboard');
  const [searchQuery, setSearchQuery] = useState('');
  const [searchResults, setSearchResults] = useState([]);
  const [generatedAnswer, setGeneratedAnswer] = useState(null);
  const [expandedCitations, setExpandedCitations] = useState({});
  const [filterType, setFilterType] = useState('all');
  const [isRecording, setIsRecording] = useState(false);
  const [isPlaying, setIsPlaying] = useState({});
  const fileInputRef = useRef(null);
  const audioInputRef = useRef(null);

  const handleFileUpload = useCallback((event, type) => {
    const files = Array.from(event.target.files);
    console.log(`Uploading ${type} files:`, files.map(f => f.name));
    // In real implementation, process files here
  }, []);

  const handleSearch = useCallback(() => {
    if (!searchQuery.trim()) return;
    
    // Simulate search processing
    setSearchResults(mockSearchResults);
    setGeneratedAnswer(mockAnswer);
    setActiveTab('results');
  }, [searchQuery]);

  const handleVoiceInput = useCallback(() => {
    setIsRecording(!isRecording);
    // In real implementation, handle speech-to-text
  }, [isRecording]);

  const toggleCitation = useCallback((citationNumber) => {
    setExpandedCitations(prev => ({
      ...prev,
      [citationNumber]: !prev[citationNumber]
    }));
  }, []);

  const playAudio = useCallback((audioId) => {
    setIsPlaying(prev => ({ ...prev, [audioId]: !prev[audioId] }));
    // In real implementation, control audio playback
  }, []);

  const getFileIcon = (type) => {
    switch (type) {
      case 'pdf':
      case 'docx':
      case 'txt':
        return <FileText className="w-4 h-4" />;
      case 'image':
        return <FileImage className="w-4 h-4" />;
      case 'audio':
        return <FileAudio className="w-4 h-4" />;
      default:
        return <File className="w-4 h-4" />;
    }
  };

  const filteredResults = searchResults.filter(result => 
    filterType === 'all' || result.type === filterType
  );

  return (
    <div className="min-h-screen bg-gray-50">
      {/* Header */}
      <header className="bg-white shadow-sm border-b">
        <div className="max-w-7xl mx-auto px-4 py-4">
          <h1 className="text-2xl font-bold text-gray-900">Offline Multimodal RAG System</h1>
          <p className="text-gray-600">Search across documents, images, and audio files</p>
        </div>
      </header>

      {/* Navigation */}
      <nav className="bg-white border-b">
        <div className="max-w-7xl mx-auto px-4">
          <div className="flex space-x-8">
            {[
              { id: 'dashboard', label: 'Dashboard', icon: FileText },
              { id: 'search', label: 'Search', icon: Search },
              { id: 'results', label: 'Results', icon: Eye }
            ].map(({ id, label, icon: Icon }) => (
              <button
                key={id}
                onClick={() => setActiveTab(id)}
                className={`flex items-center space-x-2 py-4 px-2 border-b-2 font-medium text-sm ${
                  activeTab === id
                    ? 'border-blue-500 text-blue-600'
                    : 'border-transparent text-gray-500 hover:text-gray-700'
                }`}
              >
                <Icon className="w-4 h-4" />
                <span>{label}</span>
              </button>
            ))}
          </div>
        </div>
      </nav>

      <main className="max-w-7xl mx-auto px-4 py-8">
        {/* Dashboard Tab */}
        {activeTab === 'dashboard' && (
          <div className="space-y-8">
            {/* Upload Section */}
            <div className="bg-white rounded-lg shadow p-6">
              <h2 className="text-xl font-semibold mb-4">Upload Files</h2>
              <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
                {[
                  { type: 'documents', label: 'Documents (PDF, DOCX, TXT)', icon: FileText, accept: '.pdf,.docx,.txt' },
                  { type: 'images', label: 'Images & Screenshots', icon: Image, accept: '.jpg,.jpeg,.png,.gif' },
                  { type: 'audio', label: 'Audio Recordings', icon: Mic, accept: '.wav,.mp3,.m4a' }
                ].map(({ type, label, icon: Icon, accept }) => (
                  <div key={type} className="border-2 border-dashed border-gray-300 rounded-lg p-6 text-center hover:border-gray-400 transition-colors">
                    <Icon className="w-8 h-8 text-gray-400 mx-auto mb-2" />
                    <h3 className="font-medium text-gray-900 mb-1">{label}</h3>
                    <p className="text-sm text-gray-500 mb-3">Drag & drop or click to upload</p>
                    <input
                      type="file"
                      multiple
                      accept={accept}
                      onChange={(e) => handleFileUpload(e, type)}
                      className="hidden"
                      ref={type === 'documents' ? fileInputRef : type === 'audio' ? audioInputRef : null}
                    />
                    <button
                      onClick={() => {
                        if (type === 'documents') fileInputRef.current?.click();
                        else if (type === 'audio') audioInputRef.current?.click();
                        else document.querySelector(`input[accept="${accept}"]`).click();
                      }}
                      className="inline-flex items-center px-3 py-2 border border-gray-300 shadow-sm text-sm font-medium rounded-md text-gray-700 bg-white hover:bg-gray-50"
                    >
                      <Upload className="w-4 h-4 mr-2" />
                      Upload
                    </button>
                  </div>
                ))}
              </div>
            </div>

            {/* File Overview */}
            <div className="bg-white rounded-lg shadow">
              <div className="p-6 border-b">
                <h2 className="text-xl font-semibold">Uploaded Files</h2>
              </div>
              <div className="p-6">
                {Object.entries(mockData).map(([category, files]) => (
                  <div key={category} className="mb-6 last:mb-0">
                    <h3 className="font-medium text-gray-900 mb-3 capitalize">{category}</h3>
                    <div className="space-y-2">
                      {files.map((file) => (
                        <div key={file.id} className="flex items-center justify-between p-3 bg-gray-50 rounded-lg">
                          <div className="flex items-center space-x-3">
                            {getFileIcon(file.type)}
                            <div>
                              <p className="font-medium text-gray-900">{file.name}</p>
                              <p className="text-sm text-gray-500">
                                {file.size} • {file.uploadDate}
                                {file.duration && ` • ${file.duration}`}
                              </p>
                            </div>
                          </div>
                          <button className="text-blue-600 hover:text-blue-800 text-sm font-medium">
                            View
                          </button>
                        </div>
                      ))}
                    </div>
                  </div>
                ))}
              </div>
            </div>
          </div>
        )}

        {/* Search Tab */}
        {activeTab === 'search' && (
          <div className="space-y-6">
            <div className="bg-white rounded-lg shadow p-6">
              <h2 className="text-xl font-semibold mb-4">Unified Query Interface</h2>
              
              {/* Search Input */}
              <div className="flex space-x-4 mb-4">
                <div className="flex-1 relative">
                  <input
                    type="text"
                    placeholder="Ask anything about your uploaded files..."
                    value={searchQuery}
                    onChange={(e) => setSearchQuery(e.target.value)}
                    onKeyPress={(e) => e.key === 'Enter' && handleSearch()}
                    className="w-full pl-10 pr-4 py-3 border border-gray-300 rounded-lg focus:ring-2 focus:ring-blue-500 focus:border-transparent"
                  />
                  <Search className="w-5 h-5 text-gray-400 absolute left-3 top-1/2 transform -translate-y-1/2" />
                </div>
                <button
                  onClick={handleVoiceInput}
                  className={`px-4 py-3 rounded-lg transition-colors ${
                    isRecording 
                      ? 'bg-red-100 text-red-700 border-2 border-red-300' 
                      : 'bg-gray-100 text-gray-700 border border-gray-300 hover:bg-gray-200'
                  }`}
                >
                  <Mic className="w-5 h-5" />
                </button>
                <button
                  onClick={handleSearch}
                  className="px-6 py-3 bg-blue-600 text-white rounded-lg hover:bg-blue-700 transition-colors"
                >
                  Search
                </button>
              </div>

              {/* Query Options */}
              <div className="flex flex-wrap gap-3">
                <span className="text-sm text-gray-600">Quick options:</span>
                {[
                  'Summarize recent documents',
                  'Find revenue information',
                  'Show meeting recordings',
                  'Extract key insights'
                ].map((option) => (
                  <button
                    key={option}
                    onClick={() => setSearchQuery(option)}
                    className="px-3 py-1 text-sm bg-blue-50 text-blue-700 rounded-full hover:bg-blue-100 transition-colors"
                  >
                    {option}
                  </button>
                ))}
              </div>
            </div>

            {/* Alternative Input Methods */}
            <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
              <div className="bg-white rounded-lg shadow p-6">
                <h3 className="font-semibold mb-3 flex items-center">
                  <Image className="w-5 h-5 mr-2" />
                  Image Query
                </h3>
                <div className="border-2 border-dashed border-gray-300 rounded-lg p-6 text-center">
                  <p className="text-gray-600 mb-3">Upload an image to find related content</p>
                  <button className="px-4 py-2 bg-blue-600 text-white rounded-lg hover:bg-blue-700">
                    Upload Image
                  </button>
                </div>
              </div>

              <div className="bg-white rounded-lg shadow p-6">
                <h3 className="font-semibold mb-3 flex items-center">
                  <Mic className="w-5 h-5 mr-2" />
                  Audio Query
                </h3>
                <div className="border-2 border-dashed border-gray-300 rounded-lg p-6 text-center">
                  <p className="text-gray-600 mb-3">Record or upload audio query</p>
                  <div className="flex justify-center space-x-2">
                    <button className="px-4 py-2 bg-red-600 text-white rounded-lg hover:bg-red-700">
                      Record
                    </button>
                    <button className="px-4 py-2 bg-blue-600 text-white rounded-lg hover:bg-blue-700">
                      Upload
                    </button>
                  </div>
                </div>
              </div>
            </div>
          </div>
        )}

        {/* Results Tab */}
        {activeTab === 'results' && (
          <div className="space-y-6">
            {/* Filters */}
            <div className="bg-white rounded-lg shadow p-4">
              <div className="flex items-center justify-between">
                <h2 className="text-lg font-semibold">Search Results</h2>
                <div className="flex items-center space-x-4">
                  <div className="flex items-center space-x-2">
                    <Filter className="w-4 h-4 text-gray-500" />
                    <select
                      value={filterType}
                      onChange={(e) => setFilterType(e.target.value)}
                      className="border border-gray-300 rounded px-3 py-1 text-sm"
                    >
                      <option value="all">All Types</option>
                      <option value="text">Documents</option>
                      <option value="image">Images</option>
                      <option value="audio">Audio</option>
                    </select>
                  </div>
                  <span className="text-sm text-gray-500">
                    {filteredResults.length} results found
                  </span>
                </div>
              </div>
            </div>

            {/* Generated Answer */}
            {generatedAnswer && (
              <div className="bg-blue-50 rounded-lg shadow p-6 border-l-4 border-blue-500">
                <h3 className="font-semibold text-blue-900 mb-3 flex items-center">
                  <Search className="w-5 h-5 mr-2" />
                  AI-Generated Answer
                </h3>
                <div className="prose text-gray-800 mb-4" dangerouslySetInnerHTML={{ __html: generatedAnswer.content.replace(/\[(\d+)\]/g, '<sup class="text-blue-600 font-medium cursor-pointer">[$1]</sup>') }} />
                
                {/* Citations */}
                <div className="border-t border-blue-200 pt-4">
                  <h4 className="font-medium text-blue-900 mb-2">Citations:</h4>
                  <div className="space-y-2">
                    {generatedAnswer.citations.map((citation) => (
                      <div key={citation.number} className="bg-white rounded p-3">
                        <button
                          onClick={() => toggleCitation(citation.number)}
                          className="flex items-center justify-between w-full text-left"
                        >
                          <span className="text-sm">
                            <strong>[{citation.number}]</strong> {citation.source}
                            {citation.page && ` - Page ${citation.page}`}
                            {citation.timestamp && ` - ${citation.timestamp}`}
                          </span>
                          {expandedCitations[citation.number] ? 
                            <ChevronUp className="w-4 h-4" /> : 
                            <ChevronDown className="w-4 h-4" />
                          }
                        </button>
                        {expandedCitations[citation.number] && (
                          <div className="mt-2 pt-2 border-t text-sm text-gray-600">
                            {citation.description || 'Click to view source content...'}
                          </div>
                        )}
                      </div>
                    ))}
                  </div>
                </div>

                <div className="flex space-x-2 mt-4">
                  <button className="flex items-center px-3 py-2 text-sm bg-white border border-blue-300 rounded hover:bg-blue-50">
                    <Copy className="w-4 h-4 mr-1" />
                    Copy Answer
                  </button>
                  <button className="flex items-center px-3 py-2 text-sm bg-white border border-blue-300 rounded hover:bg-blue-50">
                    <Download className="w-4 h-4 mr-1" />
                    Export
                  </button>
                </div>
              </div>
            )}

            {/* Search Results */}
            <div className="space-y-4">
              {filteredResults.map((result) => (
                <div key={result.id} className="bg-white rounded-lg shadow p-6">
                  <div className="flex items-start justify-between mb-3">
                    <div className="flex items-center space-x-3">
                      {getFileIcon(result.type)}
                      <div>
                        <h3 className="font-medium text-gray-900">{result.source}</h3>
                        <p className="text-sm text-gray-500">
                          {result.type === 'text' && result.page && `Page ${result.page}`}
                          {result.type === 'audio' && result.timestamp && `${result.timestamp}`}
                          {result.type === 'image' && 'Image content'}
                        </p>
                      </div>
                    </div>
                    <div className="flex items-center space-x-2">
                      <span className="px-2 py-1 bg-green-100 text-green-800 text-xs rounded-full">
                        {Math.round(result.relevanceScore * 100)}% match
                      </span>
                      {result.type === 'audio' && (
                        <button
                          onClick={() => playAudio(result.id)}
                          className="p-2 text-gray-600 hover:text-gray-800"
                        >
                          {isPlaying[result.id] ? <Pause className="w-4 h-4" /> : <Play className="w-4 h-4" />}
                        </button>
                      )}
                    </div>
                  </div>

                  <div className="text-gray-700 mb-3">
                    {result.type === 'text' && (
                      <p className="leading-relaxed">
                        {result.snippet.split(new RegExp(`(${result.highlights.join('|')})`, 'gi')).map((part, index) => 
                          result.highlights.some(highlight => part.toLowerCase() === highlight.toLowerCase()) ? (
                            <mark key={index} className="bg-yellow-200 px-1 rounded">{part}</mark>
                          ) : part
                        )}
                      </p>
                    )}
                    {result.type === 'image' && (
                      <p className="text-gray-600 italic">{result.description}</p>
                    )}
                    {result.type === 'audio' && (
                      <p className="leading-relaxed">
                        {result.transcript.split(new RegExp(`(${result.highlights.join('|')})`, 'gi')).map((part, index) => 
                          result.highlights.some(highlight => part.toLowerCase() === highlight.toLowerCase()) ? (
                            <mark key={index} className="bg-yellow-200 px-1 rounded">{part}</mark>
                          ) : part
                        )}
                      </p>
                    )}
                  </div>

                  <button className="text-blue-600 hover:text-blue-800 text-sm font-medium flex items-center">
                    <Eye className="w-4 h-4 mr-1" />
                    View Source
                  </button>
                </div>
              ))}
            </div>
          </div>
        )}
      </main>
    </div>
  );
};

export default MultimodalRAGSystem;