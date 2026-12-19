import { Card, CardContent, CardHeader, CardTitle } from './ui/card';

export function SampleDataLoader() {
  return (
    <Card className="border-dashed border-2 border-blue-300 bg-blue-50">
      <CardHeader>
        <CardTitle className="text-center text-blue-800">Get started</CardTitle>
      </CardHeader>
      <CardContent className="text-center">
        <p className="text-blue-700 mb-4">
          Upload a real PDF, DOCX, image, or audio file to index it locally and ask questions.
        </p>
        <p className="text-sm text-blue-600 mt-2">
          Requires the local API and Ollama embedding model; audio processing also requires FFmpeg.
        </p>
      </CardContent>
    </Card>
  );
}