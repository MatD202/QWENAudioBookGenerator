import { ChevronDown } from "lucide-react";
import { duration } from "../api";
type Props = {
  text: string;
  onText: (text: string) => void;
  segments: string[];
  loading: boolean;
  disabled: boolean;
  maximum: number;
};
export function TextPreview({
  text,
  onText,
  segments,
  loading,
  disabled,
  maximum,
}: Props) {
  const words = text.trim() ? text.trim().split(/\s+/).length : 0;
  return (
    <section className="panel">
      <div className="section-heading">
        <span className="step">02</span>
        <h2>Review the text</h2>
        <span className="tag">EDITABLE</span>
      </div>
      <p className="hint">
        Make it sound like your book. Remove contents pages, repeated headers or
        footnotes before you begin.
      </p>
      <textarea
        aria-label="Book text"
        value={text}
        onChange={(e) => onText(e.target.value)}
        placeholder="Your extracted book will appear here. You can also paste a short passage to get started."
        disabled={disabled}
      />
      <div className="text-stats">
        <span>
          <b>{words.toLocaleString()}</b> words
        </span>
        <span>
          <b>{duration((words / 150) * 60)}</b> estimated audio
        </span>
        <span>
          <b>{loading ? "…" : segments.length.toLocaleString()}</b> segments
        </span>
      </div>
      <details className="segment-preview">
        <summary>
          <ChevronDown size={16} />
          Preview text segments<span>Sentence-aware · max {maximum} words</span>
        </summary>
        <div className="preview-scroll">
          {segments.length ? (
            segments.map((text, i) => (
              <div className="preview-segment" key={i}>
                <span>
                  {String(i + 1).padStart(3, "0")} · {text.split(/\s+/).length}{" "}
                  words
                </span>
                <p>{text}</p>
              </div>
            ))
          ) : (
            <p className="hint">Add text to preview its segments.</p>
          )}
        </div>
      </details>
      <p className="micro">
        Duration assumes 150 words per minute. Generation time is measured
        separately.
      </p>
    </section>
  );
}
