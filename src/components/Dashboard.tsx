import React, { useState, useCallback, useEffect } from 'react';
import { Card, CardContent, CardHeader, CardTitle } from './ui/card';
import { Button } from './ui/button';
import { Badge } from './ui/badge';
import { Tabs, TabsContent, TabsList, TabsTrigger } from './ui/tabs';
import { Skeleton } from './ui/skeleton';
import { 
  Upload, 
  FileText, 
  Image, 
  AudioLines, 
  File,
  FileSpreadsheet,
  Calendar,
  HardDrive,
  Search,
  Plus,
  Loader2,
  Trash2
} from 'lucide-react';
import { apiClient } from '../utils/api';
import { SampleDataLoader } from './SampleDataLoader';

interface DashboardProps {
  onNavigateToQuery: () => void;
  cloudVisionEnabled: boolean;
  capabilitiesLoaded: boolean;
  loading?: boolean;
}

interface UploadedFile {
  id: string;
  name: string;
  type: 'document' | 'spreadsheet' | 'image' | 'audio';
  size: number;
  uploadDate: Date;
  processed: boolean;
  status?: string;
}

export function Dashboard({
  onNavigateToQuery,
  cloudVisionEnabled,
  capabilitiesLoaded,
  loading = false,
}: DashboardProps) {
  const [dragActive, setDragActive] = useState(false);
  const [uploadedFiles, setUploadedFiles] = useState<UploadedFile[]>([]);
  const [uploading, setUploading] = useState(false);
  const [loadingFiles, setLoadingFiles] = useState(true);
  const [error, setError] = useState<string | null>(null);
  useEffect(() => {
    loadFiles();
  }, []);

  const loadFiles = async () => {
    try {
      setLoadingFiles(true);
      const response = await apiClient.getFiles();
      setUploadedFiles(response.files.map((file: any) => ({
        ...file,
        uploadDate: new Date(file.uploadDate)
      })));
      setError(null);
    } catch (error) {
      console.error('Failed to load files:', error);
      setError('Could not load documents from the local API.');
    } finally {
      setLoadingFiles(false);
    }
  };

  const handleDrag = useCallback((e: React.DragEvent) => {
    e.preventDefault();
    e.stopPropagation();
    if (e.type === "dragenter" || e.type === "dragover") {
      setDragActive(true);
    } else if (e.type === "dragleave") {
      setDragActive(false);
    }
  }, []);

  const handleDrop = useCallback((e: React.DragEvent) => {
    e.preventDefault();
    e.stopPropagation();
    setDragActive(false);

    if (e.dataTransfer.files && e.dataTransfer.files[0]) {
      handleFiles(e.dataTransfer.files);
    }
  }, []);

  const handleFiles = async (files: FileList) => {
    if (!capabilitiesLoaded) {
      setError('Upload is disabled until local API capabilities and privacy settings load.');
      return;
    }
    setUploading(true);
    setError(null);
    const uploadedFilesData: UploadedFile[] = [];
    let failedCount = 0;
    for (const file of Array.from(files)) {
      try {
        const response = await apiClient.uploadFile(file);
        uploadedFilesData.push({
          ...response.metadata,
          uploadDate: new Date()
        });
      } catch (error) {
        console.error(`Failed to upload ${file.name}:`, error);
        failedCount += 1;
      }
    }
    if (uploadedFilesData.length > 0) {
      setUploadedFiles(prev => [...prev, ...uploadedFilesData]);
    }
    if (failedCount > 0) {
      setError(
        `${failedCount} file(s) failed. Check the API/Ollama status and document processing logs.`,
      );
    }
    setUploading(false);
  };

  const handleDeleteFile = async (fileId: string) => {
    try {
      await apiClient.deleteFile(fileId);
      setUploadedFiles(prev => prev.filter(file => file.id !== fileId));
    } catch (error) {
      console.error('Failed to delete file:', error);
      setError('Failed to delete file');
    }
  };

  const formatFileSize = (bytes: number) => {
    if (bytes === 0) return '0 Bytes';
    const k = 1024;
    const sizes = ['Bytes', 'KB', 'MB', 'GB'];
    const i = Math.floor(Math.log(bytes) / Math.log(k));
    return parseFloat((bytes / Math.pow(k, i)).toFixed(2)) + ' ' + sizes[i];
  };

  const getFileIcon = (type: string) => {
    switch (type) {
      case 'document': return <FileText className="w-4 h-4" />;
      case 'spreadsheet': return <FileSpreadsheet className="w-4 h-4" />;
      case 'image': return <Image className="w-4 h-4" />;
      case 'audio': return <AudioLines className="w-4 h-4" />;
      default: return <File className="w-4 h-4" />;
    }
  };

  const filesByType = {
    document: uploadedFiles.filter(f => f.type === 'document'),
    spreadsheet: uploadedFiles.filter(f => f.type === 'spreadsheet'),
    image: uploadedFiles.filter(f => f.type === 'image'),
    audio: uploadedFiles.filter(f => f.type === 'audio'),
  };

  const totalSize = uploadedFiles.reduce((acc, file) => acc + file.size, 0);
  const processedFiles = uploadedFiles.filter(f => f.processed).length;

  if (loadingFiles) {
    return (
      <div className="space-y-6">
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
          {[...Array(4)].map((_, i) => (
            <Card key={i}>
              <CardContent className="p-6">
                <Skeleton className="h-20 w-full" />
              </CardContent>
            </Card>
          ))}
        </div>
        <Card>
          <CardContent className="p-6">
            <Skeleton className="h-40 w-full" />
          </CardContent>
        </Card>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      {error && (
        <div className="bg-red-50 border border-red-200 rounded-lg p-4">
          <p className="text-red-600">{error}</p>
          <Button
            variant="outline" 
            size="sm" 
            onClick={() => void loadFiles()}
            disabled={loadingFiles}
            className="mt-2"
          >
            {loadingFiles ? 'Retrying...' : 'Retry'}
          </Button>
        </div>
      )}
      {cloudVisionEnabled && (
        <div className="rounded-lg border border-amber-300 bg-amber-50 p-4 text-sm text-amber-900">
          Cloud vision is enabled by the API configuration. Uploaded image bytes may be
          sent to the configured provider for optional captions; local OCR remains enabled.
        </div>
      )}

      {/* Overview Cards */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <Card>
          <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
            <CardTitle className="text-sm font-medium">Total Files</CardTitle>
            <File className="h-4 w-4 text-muted-foreground" />
          </CardHeader>
          <CardContent>
            <div className="text-2xl font-bold">{uploadedFiles.length}</div>
            <p className="text-xs text-muted-foreground">
              Across all modalities
            </p>
          </CardContent>
        </Card>
        
        <Card>
          <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
            <CardTitle className="text-sm font-medium">Storage Used</CardTitle>
            <HardDrive className="h-4 w-4 text-muted-foreground" />
          </CardHeader>
          <CardContent>
            <div className="text-2xl font-bold">{formatFileSize(totalSize)}</div>
          </CardContent>
        </Card>
        
        <Card>
          <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
            <CardTitle className="text-sm font-medium">Processed</CardTitle>
            <Calendar className="h-4 w-4 text-muted-foreground" />
          </CardHeader>
          <CardContent>
            <div className="text-2xl font-bold">{processedFiles}/{uploadedFiles.length}</div>
            <p className="text-xs text-muted-foreground">
              Ready for search
            </p>
          </CardContent>
        </Card>
        
        <Card>
          <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
            <CardTitle className="text-sm font-medium">Quick Action</CardTitle>
            <Search className="h-4 w-4 text-muted-foreground" />
          </CardHeader>
          <CardContent>
            <Button onClick={onNavigateToQuery} className="w-full">
              Ask Question
            </Button>
          </CardContent>
        </Card>
      </div>

      {/* Upload Section */}
      <Card>
        <CardHeader>
          <CardTitle>Upload New Files</CardTitle>
        </CardHeader>
        <CardContent>
          <div
            className={`border-2 border-dashed rounded-lg p-8 text-center transition-colors ${
              dragActive ? 'border-blue-500 bg-blue-50' : 'border-gray-300'
            }`}
            onDragEnter={handleDrag}
            onDragLeave={handleDrag}
            onDragOver={handleDrag}
            onDrop={handleDrop}
          >
            <Upload className="mx-auto h-12 w-12 text-gray-400 mb-4" />
            <p className="text-lg mb-2">Drag & drop files here, or click to select</p>
            <p className="text-sm text-gray-500 mb-4">
              Supports PDF, DOCX, CSV, XLSX, PNG, JPG, JPEG, MP3, WAV, and M4A
            </p>
            <input
              type="file"
              multiple
              accept=".pdf,.docx,.csv,.xlsx,.png,.jpg,.jpeg,.mp3,.wav,.m4a"
              className="hidden"
              id="file-upload"
              onChange={(e) => {
                if (e.target.files) handleFiles(e.target.files);
                e.target.value = '';
              }}
            />
            <label htmlFor="file-upload">
              <Button disabled={uploading || !capabilitiesLoaded} asChild>
                <span>
                  {uploading && <Loader2 className="w-4 h-4 mr-2 animate-spin" />}
                  {uploading ? 'Uploading...' : 'Choose Files'}
                </span>
              </Button>
            </label>
          </div>
          
        </CardContent>
      </Card>

      {/* Sample Data Loader */}
      {uploadedFiles.length === 0 && <SampleDataLoader />}

      {/* File Overview */}
      <Card>
        <CardHeader>
          <CardTitle>Uploaded Files</CardTitle>
        </CardHeader>
        <CardContent>
          <Tabs defaultValue="all" className="w-full">
            <TabsList className="grid w-full grid-cols-5">
              <TabsTrigger value="all">All ({uploadedFiles.length})</TabsTrigger>
              <TabsTrigger value="document">Docs ({filesByType.document.length})</TabsTrigger>
              <TabsTrigger value="spreadsheet">Tables ({filesByType.spreadsheet.length})</TabsTrigger>
              <TabsTrigger value="image">Images ({filesByType.image.length})</TabsTrigger>
              <TabsTrigger value="audio">Audio ({filesByType.audio.length})</TabsTrigger>
            </TabsList>
            
            <TabsContent value="all" className="space-y-2 mt-4">
              {uploadedFiles.length === 0 ? (
                <div className="text-center py-8 text-gray-500">
                  <FileText className="w-12 h-12 mx-auto mb-4 text-gray-300" />
                  <p>No files uploaded yet</p>
                  <p className="text-sm">Upload your first document, image, or audio file to get started</p>
                </div>
              ) : (
                uploadedFiles.map(file => (
                  <div key={file.id} className="flex items-center justify-between p-3 border rounded-lg">
                    <div className="flex items-center gap-3">
                      {getFileIcon(file.type)}
                      <div>
                        <p className="font-medium">{file.name}</p>
                        <p className="text-sm text-gray-500">
                          {formatFileSize(file.size)} • {file.uploadDate.toLocaleDateString()}
                        </p>
                      </div>
                    </div>
                    <div className="flex items-center gap-2">
                      <Badge variant={file.status === 'failed' ? 'destructive' : file.processed ? "default" : "secondary"}>
                        {file.status === 'failed' ? 'Failed' : file.processed ? "Processed" : "Processing"}
                      </Badge>
                      <Button
                        variant="ghost"
                        size="sm"
                        onClick={() => handleDeleteFile(file.id)}
                        className="text-red-600 hover:text-red-700"
                      >
                        <Trash2 className="w-4 h-4" />
                      </Button>
                    </div>
                  </div>
                ))
              )}
            </TabsContent>
            
            {Object.entries(filesByType).map(([type, files]) => (
              <TabsContent key={type} value={type} className="space-y-2 mt-4">
                {files.length === 0 ? (
                  <div className="text-center py-8 text-gray-500">
                    <div className="w-12 h-12 mx-auto mb-4 text-gray-300">
                      {getFileIcon(type)}
                    </div>
                    <p>No {type} files uploaded yet</p>
                  </div>
                ) : (
                  files.map(file => (
                    <div key={file.id} className="flex items-center justify-between p-3 border rounded-lg">
                      <div className="flex items-center gap-3">
                        {getFileIcon(file.type)}
                        <div>
                          <p className="font-medium">{file.name}</p>
                          <p className="text-sm text-gray-500">
                            {formatFileSize(file.size)} • {file.uploadDate.toLocaleDateString()}
                          </p>
                        </div>
                      </div>
                      <div className="flex items-center gap-2">
                        <Badge variant={file.status === 'failed' ? 'destructive' : file.processed ? "default" : "secondary"}>
                          {file.status === 'failed' ? 'Failed' : file.processed ? "Processed" : "Processing"}
                        </Badge>
                        <Button
                          variant="ghost"
                          size="sm"
                          onClick={() => handleDeleteFile(file.id)}
                          className="text-red-600 hover:text-red-700"
                        >
                          <Trash2 className="w-4 h-4" />
                        </Button>
                      </div>
                    </div>
                  ))
                )}
              </TabsContent>
            ))}
          </Tabs>
        </CardContent>
      </Card>
    </div>
  );
}