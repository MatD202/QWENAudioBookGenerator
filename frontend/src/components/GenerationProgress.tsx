import {
  Play,
  Pause,
  Square,
  RotateCcw,
  LoaderCircle,
  ArrowRight,
} from "lucide-react";
import { duration } from "../api";
import type { Job } from "../types";
type Props = {
  job: Job | null;
  busy: boolean;
  canGenerate: boolean;
  onGenerate: () => void;
  onControl: (action: string) => void;
};
export function GenerationProgress({
  job,
  busy,
  canGenerate,
  onGenerate,
  onControl,
}: Props) {
  const inference = !!job && ["running", "regenerating"].includes(job.status);
  return (
    <section className="panel generation-panel">
      <div className="section-heading">
        <span className="step">04</span>
        <h2>Make it an audiobook</h2>
        <span className={"status " + (busy ? "working" : "")}>
          {job ? job.status.replaceAll("_", " ") : "Ready"}
        </span>
      </div>
      <div className="generation-actions">
        <button
          className="primary"
          disabled={!canGenerate || busy}
          onClick={onGenerate}
        >
          {busy ? (
            <LoaderCircle className="spin" size={18} />
          ) : (
            <Play size={18} />
          )}
          Generate Audiobook
          <ArrowRight size={18} />
        </button>
        <div className="small-actions">
          <button
            className="secondary"
            disabled={!inference}
            onClick={() => onControl("pause")}
          >
            <Pause size={16} />
            Pause
          </button>
          <button
            className="secondary"
            disabled={!job || busy || job.status === "completed"}
            onClick={() => onControl("resume")}
          >
            <RotateCcw size={16} />
            Resume
          </button>
          <button
            className="secondary"
            disabled={
              !inference &&
              (!job ||
                busy ||
                ![
                  "paused",
                  "interrupted",
                  "failed",
                  "ready_to_assemble",
                ].includes(job.status))
            }
            onClick={() => onControl("cancel")}
          >
            <Square size={15} />
            Cancel
          </button>
        </div>
      </div>
      <div className="progress-label">
        <span>
          {job
            ? `${job.completed_segments} of ${job.total_segments} segments completed`
            : "Your next listening session starts here."}
        </span>
        <b>{job ? job.percentage.toFixed(1) : "0"}%</b>
      </div>
      <progress
        aria-label="Generation progress"
        max="100"
        value={job?.percentage || 0}
      />
      <div className="generation-metrics">
        <div>
          <span>Current segment</span>
          <strong>
            {job?.current_segment ?? "—"}{" "}
            <small>/ {job?.total_segments ?? "—"}</small>
          </strong>
        </div>
        <div>
          <span>Elapsed</span>
          <strong>{duration(job?.elapsed_seconds ?? 0)}</strong>
        </div>
        <div>
          <span>Estimated remaining</span>
          <strong>
            {job ? duration(job.estimated_remaining_seconds) : "—"}
          </strong>
        </div>
        <div>
          <span>Audio generated</span>
          <strong>{duration(job?.audio_seconds ?? 0)}</strong>
        </div>
      </div>
      {job && (
        <p className="micro">
          Average per segment: {duration(job.average_segment_seconds)} ·
          Real-time factor: {job.real_time_factor?.toFixed(2) ?? "—"}×
        </p>
      )}
      <p className="micro">
        CPU generation takes time. Pause and cancel finish the current segment,
        then save your place. Resume uses the saved text and narrator settings.
      </p>
    </section>
  );
}
