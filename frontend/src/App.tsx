import { useCallback, useEffect, useRef, useState } from "react";
import {
  AudioLines,
  Cpu,
  ShieldCheck,
  AlertCircle,
  LoaderCircle,
} from "lucide-react";
import { api } from "./api";
import {
  activeStatuses,
  type Form,
  type Job,
  type Segment,
  type VoicePreview,
} from "./types";
import { BookUpload } from "./components/BookUpload";
import { TextPreview } from "./components/TextPreview";
import { NarrationSettings } from "./components/NarrationSettings";
import { GenerationProgress } from "./components/GenerationProgress";
import { SegmentList } from "./components/SegmentList";
import { AudioPlayer } from "./components/AudioPlayer";

const initial: Form = {
  seed: 42,
  text: "",
  speaker: "ryan",
  language: "english",
  target_words: 90,
  pause_ms: 200,
  output_format: "wav",
  original_filename: "",
  upload_id: null,
  upload_size: 0,
};
export default function App() {
  const [form, setForm] = useState<Form>(initial),
    [job, setJob] = useState<Job | null>(null),
    [voices, setVoices] = useState({
      speakers: [] as string[],
      languages: [] as string[],
    });
  const [segments, setSegments] = useState<string[]>([]),
    [jobSegments, setJobSegments] = useState<Segment[]>([]),
    [segmentLoading, setSegmentLoading] = useState(false);
  const [uploading, setUploading] = useState(false),
    [requesting, setRequesting] = useState(false),
    [loading, setLoading] = useState(true),
    [error, setError] = useState(""),
    [warnings, setWarnings] = useState<string[]>([]),
    [fileSize, setFileSize] = useState(0);
  const [preview, setPreview] = useState<VoicePreview>({
    status: "idle",
    error: null,
  });
  const pollBusy = useRef(false);
  const [runtime, setRuntime] = useState({
    backend: "unknown",
    label: "Checking inference backend…",
    device: "",
    precision: "",
  });
  const busy =
    requesting ||
    uploading ||
    preview.status === "running" ||
    (!!job && activeStatuses.includes(job.status));
  const patch = (patch: Partial<Form>) => setForm((f) => ({ ...f, ...patch }));
  const action = async (fn: () => Promise<void>) => {
    setError("");
    setRequesting(true);
    try {
      await fn();
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setRequesting(false);
    }
  };
  const restore = useCallback(async () => {
    const current = await api<Job | null>("current");
    setJob(current);
    if (current) {
      setForm({
        seed: current.settings.seed ?? 42,
        text: current.text || "",
        speaker: current.settings.speaker,
        language: current.settings.language,
        target_words: current.target_words,
        pause_ms: current.pause_ms,
        output_format: current.output_format,
        original_filename: current.original_filename,
        upload_id: current.upload_id,
        upload_size: current.upload_size,
      });
      setFileSize(current.upload_size);
      setJobSegments(current.segment_list || []);
    }
  }, []);
  useEffect(() => {
    Promise.all([
      api<typeof voices>("voices").then(setVoices),
      restore(),
      api<typeof runtime>("runtime")
        .then(setRuntime)
        .catch((error) => {
          // The original CPU server predates the runtime endpoint.
          if (error.message !== "Not Found") throw error;
          setRuntime({
            backend: "cpu",
            label: "Local · CPU only",
            device: "CPU",
            precision: "float32 PyTorch",
          });
        }),
    ])
      .catch((e) => setError(e.message))
      .finally(() => setLoading(false));
  }, [restore]);
  useEffect(() => {
    if (!form.text.trim()) {
      setSegments([]);
      setSegmentLoading(false);
      return;
    }
    let cancelled = false;
    setSegmentLoading(true);
    const timer = setTimeout(() => {
      api<{ segments: string[] }>("segments", {
        text: form.text,
        target_words: form.target_words,
      })
        .then((result) => {
          if (!cancelled) setSegments(result.segments);
        })
        .catch((e) => {
          if (!cancelled) {
            setError(e.message);
            setSegments([]);
          }
        })
        .finally(() => {
          if (!cancelled) setSegmentLoading(false);
        });
    }, 500);
    return () => {
      cancelled = true;
      clearTimeout(timer);
    };
  }, [form.text, form.target_words]);
  useEffect(() => {
    const timer = setInterval(async () => {
      if (pollBusy.current) return;
      pollBusy.current = true;
      try {
        const nextPreview = await api<VoicePreview>("preview");
        setPreview(nextPreview);
        if (nextPreview.error) setError(nextPreview.error);
        if (job) {
          const next = await api<Job>("progress/" + job.id);
          setJob((previous) =>
            previous?.id === next.id ? { ...previous, ...next } : previous,
          );
          if (next.error) setError(next.error);
          if (
            activeStatuses.includes(job.status) &&
            !activeStatuses.includes(next.status)
          )
            setJobSegments(await api<Segment[]>(`jobs/${job.id}/segments`));
        }
      } catch (e) {
        setError((e as Error).message);
      } finally {
        pollBusy.current = false;
      }
    }, 2000);
    return () => clearInterval(timer);
  }, [job?.id, job?.status]);
  async function upload(file: File) {
    if (busy) return;
    setError("");
    setUploading(true);
    try {
      const data = new FormData();
      data.append("file", file);
      const result = await api<{
        text: string;
        original_filename: string;
        upload_id: string;
        size: number;
        warnings: string[];
      }>("upload", data);
      patch({
        text: result.text,
        original_filename: result.original_filename,
        upload_id: result.upload_id,
        upload_size: result.size,
      });
      setFileSize(result.size);
      setWarnings(result.warnings);
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setUploading(false);
    }
  }
  const generate = () =>
    action(async () => {
      const next = await api<Job>("generate", {
        ...form,
        original_filename: form.original_filename || "Pasted text",
      });
      setJob(next);
      setJobSegments(await api<Segment[]>(`jobs/${next.id}/segments`));
    });
  const control = (command: string) =>
    action(async () => {
      if (!job) return;
      const next = await api<Job>(`jobs/${job.id}/${command}`, {});
      setJob((old) => ({ ...old!, ...next }));
    });
  const regenerate = (number: number) =>
    action(async () => {
      if (!job) return;
      const next = await api<Job>(
        `jobs/${job.id}/segments/${number}/regenerate`,
        {},
      );
      setJob((old) => ({ ...old!, ...next }));
    });
  const rebuild = () =>
    action(async () => {
      if (!job) return;
      const next = await api<Job>(`jobs/${job.id}/assemble`, {
        pause_ms: form.pause_ms,
        output_format: form.output_format,
      });
      setJob((old) => ({ ...old!, ...next }));
    });
  return (
    <>
      <header>
        <div className="brand">
          <div className="brand-icon">
            <AudioLines size={24} />
          </div>
          <div>
            <strong>
              QWEN{" "}
              <span>
                Audio Books{runtime.backend === "vulkan" ? " · GPU" : ""}
              </span>
            </strong>
            <p>Convert your books into audiobooks using local AI.</p>
          </div>
        </div>
        <div
          className={
            "cpu-badge " + (runtime.backend === "vulkan" ? "gpu-badge" : "")
          }
          title={`${runtime.device} · ${runtime.precision}`}
        >
          <span />
          <Cpu size={14} />
          {runtime.label}
        </div>
      </header>
      <main>
        <div className="intro">
          <div>
            <p className="eyebrow">YOUR BOOK. YOUR NARRATOR. YOUR PACE.</p>
            <h1>
              A new way to
              <br />
              get lost in a book.
            </h1>
            <p>
              From the page to your headphones.
              <br />
              Bring a PDF or EPUB. Let local AI do the reading.
            </p>
          </div>
          <div className="intro-note">
            <AudioLines size={45} strokeWidth={1} />
            <span>
              Stories stay with you.
              <br />
              <b>Your files stay here.</b>
            </span>
          </div>
        </div>
        {loading ? (
          <div className="notice">
            <LoaderCircle className="spin" size={18} />
            Opening your workspace…
          </div>
        ) : (
          <>
            {error && (
              <div className="error" role="alert">
                <AlertCircle size={18} />
                <span>{error}</span>
                <button onClick={() => setError("")} aria-label="Dismiss error">
                  ×
                </button>
              </div>
            )}
            <div className="workspace-grid">
              <div className="book-column">
                <BookUpload
                  filename={form.original_filename}
                  size={fileSize}
                  busy={busy}
                  onUpload={upload}
                  onRemove={() => {
                    patch({ text: "", original_filename: "", upload_id: null });
                    setWarnings([]);
                    setFileSize(0);
                  }}
                />
                {warnings.length > 0 && (
                  <div className="import-notes">
                    {warnings.map((w) => (
                      <p key={w}>{w}</p>
                    ))}
                  </div>
                )}
                <TextPreview
                  text={form.text}
                  onText={(text) => patch({ text })}
                  segments={segments}
                  loading={segmentLoading}
                  disabled={busy}
                  maximum={form.target_words + 10}
                />
              </div>
              <NarrationSettings
                form={form}
                setForm={patch}
                voices={voices}
                disabled={busy}
                preview={preview}
                onPreview={() =>
                  action(async () => {
                    setPreview(
                      await api<VoicePreview>("preview", {
                        speaker: form.speaker,
                        language: form.language,
                        seed: form.seed,
                      }),
                    );
                  })
                }
              />
            </div>
            <GenerationProgress
              job={job}
              busy={busy}
              canGenerate={!!segments.length && !segmentLoading}
              onGenerate={generate}
              onControl={control}
            />
            <SegmentList
              job={job}
              segments={jobSegments}
              busy={busy}
              onRegenerate={regenerate}
            />
            <AudioPlayer job={job} busy={busy} onRebuild={rebuild} />
          </>
        )}
        <footer>
          <span>
            <ShieldCheck size={15} />
            Your books never leave this computer.
          </span>
          <span>
            Qwen3-TTS · 0.6B CustomVoice ·{" "}
            {runtime.device || "Detecting device"} · {runtime.precision}
          </span>
        </footer>
      </main>
    </>
  );
}
