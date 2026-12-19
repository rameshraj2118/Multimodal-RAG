import React, { useEffect, useState } from 'react';
import { Card, CardContent, CardHeader } from './ui/card';
import { Button } from './ui/button';
import { Badge } from './ui/badge';
import { ArrowLeft, Download, FileText, Loader2 } from 'lucide-react';
import { apiClient } from '../utils/api';

interface FileExplorerProps {
  file: any;
  onBack: () => void;
}

export function FileExplorer({ file, onBack }: FileExplorerProps) {
  const [fileUrl, setFileUrl] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    let objectUrl: string | null = null;
    const docId = file?.doc_id || file?.id;
    setFileUrl(null);

    if (!docId) {
      setError('This source is not linked to an uploaded document.');
      return () => {
        active = false;
      };
    }

    setLoading(true);
    setError(null);
    apiClient.getDocumentObjectUrl(docId)
      .then((url) => {
        objectUrl = url;
        if (active) setFileUrl(url);
        else URL.revokeObjectURL(url);
      })
      .catch((cause: unknown) => {
        if (active) setError(cause instanceof Error ? cause.message : 'Could not load source file.');
      })
      .finally(() => {
        if (active) setLoading(false);
      });

    return () => {
      active = false;
      if (objectUrl) URL.revokeObjectURL(objectUrl);
    };
  }, [file?.doc_id, file?.id]);

  if (!file) {
    return (
      <Card>
        <CardContent className="text-center py-8">
          <FileText className="w-12 h-12 text-gray-400 mx-auto mb-4" />
          <p className="text-gray-600">No source selected for viewing.</p>
          <Button onClick={onBack} className="mt-4">
            <ArrowLeft className="w-4 h-4 mr-2" />
            Go Back
          </Button>
        </CardContent>
      </Card>
    );
  }

  const fileName = file.source || file.title || file.name || 'Source document';
  const extension = fileName.split('.').pop()?.toLowerCase();
  const excerpt = file.content || 'The selected source has no extracted text excerpt.';
  const isImage = ['jpg', 'jpeg', 'png'].includes(extension || '');
  const isAudio = ['mp3', 'wav', 'm4a'].includes(extension || '');
  const isPdf = extension === 'pdf';
  const timestampSeconds = file.timestamp
    ? file.timestamp.split(':').reduce(
        (total: number, part: string) => total * 60 + Number(part),
        0,
      )
    : null;
  const previewUrl = fileUrl
    ? isPdf && file.pageNumber
      ? `${fileUrl}#page=${file.pageNumber}`
      : isAudio && timestampSeconds !== null
        ? `${fileUrl}#t=${timestampSeconds}`
        : fileUrl
    : null;

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
        <div className="flex min-w-0 items-start gap-3 sm:items-center sm:gap-4">
          <Button variant="outline" onClick={onBack}>
            <ArrowLeft className="w-4 h-4 mr-2" />
            Back
          </Button>
          <div className="min-w-0">
            <h1 className="break-words text-xl font-bold sm:text-2xl">{fileName}</h1>
            <div className="flex items-center gap-2">
              <Badge>{extension || 'file'}</Badge>
              {file.pageNumber && <span className="text-sm text-gray-600">Page {file.pageNumber}</span>}
              {file.timestamp && <span className="text-sm text-gray-600">Timestamp: {file.timestamp}</span>}
              {file.sheetName && (
                <span className="text-sm text-gray-600">
                  {file.sheetName}
                  {file.rowStart && `, rows ${file.rowStart}-${file.rowEnd ?? file.rowStart}`}
                </span>
              )}
              {file.sectionName && (
                <span className="text-sm text-gray-600">{file.sectionName}</span>
              )}
            </div>
          </div>
        </div>
        
        {fileUrl && (
          <div className="flex flex-wrap gap-2">
            <a
              href={previewUrl || fileUrl}
              target="_blank"
              rel="noreferrer"
              className="inline-flex items-center gap-2 rounded-md border px-3 py-2 text-sm"
            >
              Open original
            </a>
            <a href={fileUrl} download={fileName} className="inline-flex items-center gap-2 rounded-md border px-3 py-2 text-sm">
              <Download className="w-4 h-4" />
              Download
            </a>
          </div>
        )}
      </div>

      <Card>
        <CardContent className="p-6">
          {loading && <div className="flex items-center gap-2 text-gray-600"><Loader2 className="h-4 w-4 animate-spin" />Loading original file…</div>}
          {error && <p className="text-red-600">{error}</p>}
          {!loading && fileUrl && isImage && (
            <img src={fileUrl} alt={fileName} className="mx-auto max-h-[70vh] max-w-full object-contain" />
          )}
          {!loading && fileUrl && isPdf && (
            <iframe src={previewUrl || fileUrl} title={fileName} className="h-[75vh] w-full rounded border" />
          )}
          {!loading && fileUrl && isAudio && (
            <audio controls src={previewUrl || fileUrl} className="w-full">
              Your browser cannot play this audio format.
            </audio>
          )}
          {!loading && fileUrl && !isImage && !isPdf && !isAudio && (
            <p className="text-gray-600">
              An in-page preview is not available. Use Open original or Download to inspect the source.
            </p>
          )}
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <h2 className="text-lg font-semibold">Retrieved text excerpt</h2>
        </CardHeader>
        <CardContent>
          <pre className="whitespace-pre-wrap break-words font-sans text-sm leading-6">{excerpt}</pre>
        </CardContent>
      </Card>
    </div>
  );
}