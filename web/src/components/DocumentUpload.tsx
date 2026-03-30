"use client";

import { useState, useRef } from 'react';
import { FileUp, CheckCircle, AlertCircle, Loader2, FileText, Upload } from 'lucide-react';
import axios from 'axios';

const API_BASE = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8020/api/v1";

interface UploadResult {
  document_id: string;
  filename: string;
  status: string;
  chunks_created: number;
  is_duplicate: boolean;
  message: string;
}

export default function DocumentUpload() {
  const [file, setFile] = useState<File | null>(null);
  const [loading, setLoading] = useState(false);
  const [result, setResult] = useState<UploadResult | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [dragOver, setDragOver] = useState(false);
  const fileInputRef = useRef<HTMLInputElement>(null);

  const handleUpload = async () => {
    if (!file || loading) return;

    setLoading(true);
    setResult(null);
    setError(null);

    try {
      const formData = new FormData();
      formData.append('file', file);

      const response = await axios.post(`${API_BASE}/documents/upload`, formData, {
        headers: { 'Content-Type': 'multipart/form-data' }
      });

      setResult(response.data);
      setFile(null);
    } catch (err: any) {
      console.error("Upload error:", err);
      setError(err.response?.data?.detail || "Failed to process document. Check backend logs.");
    } finally {
      setLoading(false);
    }
  };

  const handleDrop = (e: React.DragEvent) => {
    e.preventDefault();
    setDragOver(false);
    const droppedFile = e.dataTransfer.files[0];
    if (droppedFile) setFile(droppedFile);
  };

  return (
    <div className="flex flex-col h-full glass rounded-3xl p-8 space-y-6 animate-fade-in shadow-2xl">
      <div className="flex items-center gap-4">
        <div className="p-3 bg-violet-500/20 rounded-2xl">
          <FileUp className="text-violet-400" size={28} />
        </div>
        <div>
          <h2 className="font-bold text-xl">Document Pipeline</h2>
          <p className="text-sm text-secondary">Upload compliance frameworks & guidelines</p>
        </div>
      </div>

      {/* Drop Zone */}
      <div 
        className={`flex-1 border-2 border-dashed rounded-2xl flex flex-col items-center justify-center p-8 transition-all cursor-pointer ${
          dragOver 
            ? 'border-primary bg-primary/5' 
            : 'border-glass-border hover:border-primary/30'
        }`}
        onDragOver={(e) => { e.preventDefault(); setDragOver(true); }}
        onDragLeave={() => setDragOver(false)}
        onDrop={handleDrop}
        onClick={() => fileInputRef.current?.click()}
      >
        <input
          type="file"
          ref={fileInputRef}
          onChange={(e) => setFile(e.target.files?.[0] || null)}
          accept=".txt,.pdf,.docx"
          className="hidden"
        />

        {file ? (
          <div className="text-center space-y-3">
            <FileText className="text-primary mx-auto" size={48} />
            <p className="font-bold">{file.name}</p>
            <p className="text-xs text-secondary">{(file.size / 1024).toFixed(1)} KB</p>
          </div>
        ) : (
          <div className="text-center space-y-3 opacity-50">
            <Upload className="mx-auto" size={48} />
            <p className="font-semibold">Drop a document here</p>
            <p className="text-xs text-secondary">Supports .txt, .pdf, .docx</p>
          </div>
        )}
      </div>

      {/* Pipeline Info */}
      <div className="text-xs text-secondary/60 text-center">
        Documents run through the 15-step pipeline: Intake → Extraction → Cleaning → Normalization → Structure Detection → Citations → Metadata → Dedup → Chunking → Embedding → Indexing → Validation
      </div>

      {/* Result / Error */}
      {result && (
        <div className="p-4 rounded-xl bg-emerald-500/10 text-emerald-400 border border-emerald-500/20 space-y-2">
          <div className="flex items-center gap-2 font-bold">
            <CheckCircle size={18} />
            Pipeline Complete
          </div>
          <div className="text-xs space-y-1">
            <p>Status: {result.status}</p>
            <p>Chunks created: <span className="font-bold">{result.chunks_created}</span></p>
            {result.is_duplicate && <p className="text-amber-400">⚠ Document already exists (duplicate)</p>}
          </div>
        </div>
      )}

      {error && (
        <div className="p-4 rounded-xl bg-rose-500/10 text-rose-400 border border-rose-500/20 flex items-center gap-3 text-sm">
          <AlertCircle size={18} />
          {error}
        </div>
      )}

      {/* Upload Button */}
      <button
        onClick={handleUpload}
        disabled={!file || loading}
        className="w-full py-4 bg-primary hover:bg-primary/80 text-white font-bold rounded-2xl transition-all disabled:opacity-50 disabled:cursor-not-allowed flex items-center justify-center gap-2 shadow-lg shadow-primary/20"
      >
        {loading ? (
          <>
            <Loader2 className="animate-spin" size={20} />
            Running 15-Step Pipeline...
          </>
        ) : (
          <>
            <FileUp size={20} />
            Process Document
          </>
        )}
      </button>
    </div>
  );
}
