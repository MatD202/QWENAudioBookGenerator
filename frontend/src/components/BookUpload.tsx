import { useRef, useState } from "react";
import { UploadCloud, FileText, X, LoaderCircle } from "lucide-react";

type Props = {
  filename: string;
  size: number;
  busy: boolean;
  onUpload: (file: File) => void;
  onRemove: () => void;
};
export function BookUpload({
  filename,
  size,
  busy,
  onUpload,
  onRemove,
}: Props) {
  const input = useRef<HTMLInputElement>(null);
  const [drag, setDrag] = useState(false);
  return (
    <section className="panel">
      <div className="section-heading">
        <span className="step">01</span>
        <h2>Your book</h2>
        <span className="tag">PDF / EPUB</span>
      </div>
      <input
        ref={input}
        type="file"
        accept=".pdf,.epub"
        className="sr-only"
        aria-label="Choose a PDF or EPUB book"
        onChange={(e) => {
          const file = e.target.files?.[0];
          if (file) onUpload(file);
          e.target.value = "";
        }}
        disabled={busy}
      />
      <button
        className={`dropzone ${drag ? "drag" : ""}`}
        disabled={busy}
        onClick={() => input.current?.click()}
        onDragOver={(e) => {
          e.preventDefault();
          setDrag(true);
        }}
        onDragLeave={() => setDrag(false)}
        onDrop={(e) => {
          e.preventDefault();
          setDrag(false);
          const file = e.dataTransfer.files[0];
          if (file && !busy) onUpload(file);
        }}
      >
        {busy ? (
          <LoaderCircle className="spin" size={28} />
        ) : (
          <UploadCloud size={28} />
        )}
        <strong>
          {busy ? "Extracting your book…" : "Drop your book here, or browse"}
        </strong>
        <span>PDF or EPUB · up to 50 MB · processed on your computer</span>
      </button>
      {filename && (
        <div className="file-row">
          <FileText size={20} />
          <div>
            <strong>{filename}</strong>
            <span>
              {size ? (size / 1024 / 1024).toFixed(2) + " MB" : "Current book"}
            </span>
          </div>
          <button
            className="icon-button"
            title="Remove uploaded book from editor"
            aria-label="Remove book"
            disabled={busy}
            onClick={onRemove}
          >
            <X size={18} />
          </button>
        </div>
      )}
    </section>
  );
}
