import { useCallback, useEffect, useRef, useState } from "react";

/** The parts of the browser's speech recognition that this app uses. */
interface Recognition {
  lang: string;
  continuous: boolean;
  interimResults: boolean;
  onresult: ((event: RecognitionEvent) => void) | null;
  onerror: ((event: { error: string }) => void) | null;
  onend: (() => void) | null;
  start(): void;
  stop(): void;
  abort(): void;
}
interface RecognitionEvent {
  resultIndex: number;
  results: ArrayLike<ArrayLike<{ transcript: string }> & { isFinal: boolean }>;
}

function recognitionClass(): (new () => Recognition) | null {
  const host = window as unknown as Record<string, new () => Recognition>;
  return host.SpeechRecognition ?? host.webkitSpeechRecognition ?? null;
}

const PROBLEMS: Record<string, string> = {
  "not-allowed": "The microphone is blocked. Allow it in the browser's site settings, or type your answer.",
  "service-not-allowed": "Speech recognition is turned off in this browser. You can type your answer.",
  "audio-capture": "No microphone was found. Connect one, or type your answer.",
  network: "Speech recognition needs an internet connection. You can type your answer.",
  "language-not-supported": "This browser can't recognise English speech. You can type your answer.",
};

/** Turns speech into text. Only text is kept; this app never receives the audio. */
export function useSpeech(onText: (text: string) => void) {
  const supported = recognitionClass() !== null;
  const [listening, setListening] = useState(false);
  const [hearing, setHearing] = useState(""); // words that may still change
  const [problem, setProblem] = useState<string | null>(null);
  const recognition = useRef<Recognition | null>(null);
  const deliver = useRef(onText);
  deliver.current = onText;

  const stop = useCallback(() => recognition.current?.stop(), []);

  const start = useCallback(() => {
    const Recogniser = recognitionClass();
    if (!Recogniser || recognition.current) return;
    const session = new Recogniser();
    session.lang = navigator.language.startsWith("en") ? navigator.language : "en-US";
    session.continuous = true;
    session.interimResults = true;
    session.onresult = (event) => {
      let unsure = "";
      for (let i = event.resultIndex; i < event.results.length; i++) {
        const result = event.results[i]!;
        const words = result[0]!.transcript;
        if (result.isFinal) deliver.current(words.trim());
        else unsure += words;
      }
      setHearing(unsure);
    };
    session.onerror = ({ error }) => {
      if (error !== "no-speech" && error !== "aborted") {
        setProblem(PROBLEMS[error] ?? "Speech recognition stopped. Try again, or type your answer.");
      }
    };
    session.onend = () => {
      recognition.current = null;
      setListening(false);
      setHearing("");
    };
    setProblem(null);
    recognition.current = session;
    try {
      session.start();
      setListening(true);
    } catch {
      recognition.current = null;
      setProblem("Speech recognition could not start. Try again, or type your answer.");
    }
  }, []);

  useEffect(() => () => recognition.current?.abort(), []);
  return { supported, listening, hearing, problem, start, stop };
}
