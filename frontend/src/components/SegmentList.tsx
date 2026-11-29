import { useState } from "react";
import { ChevronDown, Play, RotateCcw } from "lucide-react";
import type { Job, Segment } from "../types";
type Props = {
  job: Job | null;
  segments: Segment[];
  busy: boolean;
  onRegenerate: (number: number) => void;
};
export function SegmentList({ job, segments, busy, onRegenerate }: Props) {
  const [playing, setPlaying] = useState<number | null>(null);
  return (
    <section className="panel segment-list">
      <details>
        <summary>
          <ChevronDown size={17} />
          <h2>Audio segments</h2>
          <span className="tag">{job?.completed_segments ?? 0} GENERATED</span>
        </summary>
        <div className="segment-scroll">
          {segments.length ? (
            segments.map((s) => {
              const done = job?.completed_numbers.includes(s.number);
              const active =
                job?.current_segment === s.number &&
                ["running", "regenerating"].includes(job.status);
              return (
                <article key={s.number}>
                  <div className="segment-row">
                    <strong>Segment {String(s.number).padStart(3, "0")}</strong>
                    <span className="segment-state">
                      {active ? "Generating…" : done ? "Completed" : "Pending"}
                    </span>
                  </div>
                  <p>{s.text}</p>
                  <div className="segment-buttons">
                    <button
                      className="text-button"
                      disabled={!done || busy}
                      onClick={() =>
                        setPlaying(playing === s.number ? null : s.number)
                      }
                    >
                      <Play size={14} />
                      Listen
                    </button>
                    <button
                      className="text-button"
                      disabled={!done || busy}
                      onClick={() => {
                        setPlaying(null);
                        onRegenerate(s.number);
                      }}
                    >
                      <RotateCcw size={14} />
                      Regenerate
                    </button>
                  </div>
                  {playing === s.number && !busy && job && (
                    <audio
                      controls
                      autoPlay
                      aria-label={`Segment ${s.number} audio`}
                      src={`/api/jobs/${job.id}/segments/${s.number}/audio?v=${job.audio_version}`}
                    />
                  )}
                </article>
              );
            })
          ) : (
            <p className="hint">
              Generated segments will appear here. You can listen and regenerate
              them when generation is paused or finished.
            </p>
          )}
        </div>
      </details>
    </section>
  );
}
