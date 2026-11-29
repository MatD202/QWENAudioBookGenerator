import { useRef } from "react";
import { Download, Headphones, RefreshCw } from "lucide-react";
import { duration } from "../api";
import type { Job } from "../types";
type Props = { job: Job | null; busy: boolean; onRebuild: () => void };
export function AudioPlayer({ job, busy, onRebuild }: Props) {
  const audio = useRef<HTMLAudioElement>(null);
  const assembly = job?.assembly;
  return (
    <section className="panel finished-panel">
      <div className="section-heading">
        <Headphones size={22} />
        <h2>Your audiobook</h2>
        {assembly && (
          <span className="tag">{assembly.format.toUpperCase()}</span>
        )}
      </div>
      {assembly && job && !busy ? (
        <>
          <div className="audio-meta">
            <strong>
              {job.original_filename.replace(/\.(pdf|epub)$/i, "")}
            </strong>
            <span>
              {duration(assembly.duration)} · {assembly.segment_count} /{" "}
              {assembly.total_segments} segments
            </span>
          </div>
          <audio
            ref={audio}
            controls
            preload="metadata"
            aria-label="Finished audiobook"
            src={`/api/jobs/${job.id}/audio?v=${assembly.token}`}
          />
          <div className="player-actions">
            <label>
              Playback speed{" "}
              <select
                aria-label="Playback speed"
                defaultValue="1"
                onChange={(e) => {
                  if (audio.current)
                    audio.current.playbackRate = Number(e.target.value);
                }}
              >
                {[0.75, 1, 1.25, 1.5, 1.75, 2].map((v) => (
                  <option key={v} value={v}>
                    {v}×
                  </option>
                ))}
              </select>
            </label>
            <a
              className="primary"
              download
              href={`/api/jobs/${job.id}/download`}
            >
              <Download size={16} />
              Download {assembly.format.toUpperCase()}
            </a>
          </div>
          {assembly.segment_count < assembly.total_segments && (
            <p className="micro">
              This file contains only the completed segments. Resume generation
              to finish the book.
            </p>
          )}
        </>
      ) : (
        <p className="hint">
          {busy
            ? "Audio playback becomes available after the current operation finishes or pauses."
            : "Your finished audiobook will appear here. After regenerating a segment, rebuild to update the combined file."}
        </p>
      )}
      <button
        className="secondary"
        disabled={!job?.completed_segments || busy}
        onClick={onRebuild}
      >
        <RefreshCw size={16} />
        {assembly ? "Rebuild audiobook" : "Combine completed segments"}
      </button>
      <p className="micro">
        Rebuild uses the pause and output format selected above. Existing speech
        is reused.
      </p>
    </section>
  );
}
