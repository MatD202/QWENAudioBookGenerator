export type Segment = { number: number; text: string; status: string };
export type Assembly = {
  format: "wav" | "mp3";
  duration: number;
  token: string;
  segment_count: number;
  total_segments: number;
};
export type Job = {
  id: string;
  signature: string;
  text?: string;
  settings: { speaker: string; language: string; seed?: number };
  target_words: number;
  pause_ms: number;
  output_format: "wav" | "mp3";
  original_filename: string;
  upload_id: string | null;
  upload_size: number;
  status: string;
  current_segment: number | null;
  total_segments: number;
  completed_segments: number;
  completed_numbers: number[];
  percentage: number;
  elapsed_seconds: number;
  estimated_remaining_seconds: number | null;
  average_segment_seconds: number | null;
  audio_seconds: number;
  real_time_factor: number | null;
  audio_version: number;
  error: string | null;
  assembly: Assembly | null;
  segment_list?: Segment[];
};
export type Form = {
  seed: number;
  text: string;
  speaker: string;
  language: string;
  target_words: number;
  pause_ms: number;
  output_format: "wav" | "mp3";
  original_filename: string;
  upload_id: string | null;
  upload_size: number;
};
export type VoicePreview = {
  status: string;
  error: string | null;
  token?: string;
};
export const activeStatuses = [
  "running",
  "regenerating",
  "assembling",
  "pausing",
  "cancelling",
];
