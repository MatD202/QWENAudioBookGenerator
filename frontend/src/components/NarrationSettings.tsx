import { Volume2, LoaderCircle } from "lucide-react";
import type { Form, VoicePreview } from "../types";
type Props = {
  form: Form;
  setForm: (patch: Partial<Form>) => void;
  voices: { speakers: string[]; languages: string[] };
  disabled: boolean;
  preview: VoicePreview;
  onPreview: () => void;
};
export function NarrationSettings({
  form,
  setForm,
  voices,
  disabled,
  preview,
  onPreview,
}: Props) {
  return (
    <section className="panel">
      <div className="section-heading">
        <span className="step">03</span>
        <h2>Narration</h2>
      </div>
      <div className="settings-grid">
        <label>
          Narrator
          <select
            value={form.speaker}
            onChange={(e) => setForm({ speaker: e.target.value })}
            disabled={disabled}
          >
            {voices.speakers.map((v) => (
              <option key={v} value={v}>
                {v.replaceAll("_", " ")}
              </option>
            ))}
          </select>
        </label>
        <label>
          Language
          <select
            value={form.language}
            onChange={(e) => setForm({ language: e.target.value })}
            disabled={disabled}
          >
            {voices.languages.map((v) => (
              <option key={v} value={v}>
                {v === "auto" ? "Auto detect" : v}
              </option>
            ))}
          </select>
        </label>
      </div>
      <label className="format-label" htmlFor="voice-seed">
        Voice seed
      </label>
      <input
        id="voice-seed"
        type="number"
        min="1"
        max="2147483647"
        step="1"
        value={form.seed}
        disabled={disabled}
        onChange={(e) => {
          const seed = Number(e.target.value);
          if (Number.isInteger(seed) && seed >= 1 && seed <= 2147483647)
            setForm({ seed });
        }}
      />
      <p className="micro">
        The same seed is used for the preview and every segment. It improves
        repeatability, but does not lock pitch or style. Generate applies seed
        changes; Resume uses saved settings.
      </p>
      <button
        className="secondary wide"
        disabled={disabled}
        onClick={onPreview}
      >
        {preview.status === "running" ? (
          <LoaderCircle className="spin" size={17} />
        ) : (
          <Volume2 size={17} />
        )}{" "}
        {preview.status === "running"
          ? "Generating voice preview…"
          : "Listen to voice preview"}
      </button>
      {preview.status === "completed" && !disabled && (
        <audio
          className="preview-audio"
          aria-label="Voice preview"
          controls
          src={"/api/preview/audio?v=" + preview.token}
        />
      )}
      <div className="slider-label">
        <label htmlFor="target">Words per segment</label>
        <b>{form.target_words}</b>
      </div>
      <input
        id="target"
        type="range"
        min="40"
        max="150"
        step="5"
        value={form.target_words}
        onChange={(e) => setForm({ target_words: Number(e.target.value) })}
        disabled={disabled}
      />
      <div className="range-ends">
        <span>40 · shorter</span>
        <span>150 · longer</span>
      </div>
      <div className="slider-label">
        <label htmlFor="pause">Pause between segments</label>
        <b>{form.pause_ms} ms</b>
      </div>
      <input
        id="pause"
        type="range"
        min="0"
        max="1000"
        step="50"
        value={form.pause_ms}
        onChange={(e) => setForm({ pause_ms: Number(e.target.value) })}
        disabled={disabled}
      />
      <div className="range-ends">
        <span>No pause</span>
        <span>1 second</span>
      </div>
      <label className="format-label">Output format</label>
      <div className="format-options">
        {(["wav", "mp3"] as const).map((v) => (
          <button
            key={v}
            aria-pressed={form.output_format === v}
            className={form.output_format === v ? "selected" : ""}
            onClick={() => setForm({ output_format: v })}
            disabled={disabled}
          >
            <strong>{v.toUpperCase()}</strong>
            <span>
              {v === "wav" ? "Uncompressed" : "96 kbps · smaller file"}
            </span>
          </button>
        ))}
      </div>
      <p className="micro">
        One narrator and language for the entire book. The model stays in memory
        between segments.
      </p>
    </section>
  );
}
