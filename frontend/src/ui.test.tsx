import { act, cleanup, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router";
import { afterEach, beforeEach, describe, expect, test, vi } from "vitest";
import type { Answer, GrowthPoint, Session } from "./api";
import { App } from "./App";
import { AnswerBox } from "./components/AnswerBox";
import { Feedback } from "./components/Feedback";
import { GrowthChart } from "./components/GrowthChart";
import { Rich } from "./components/Rich";
import { areaText, changeText } from "./pages/Growth";

beforeEach(() => {
  sessionStorage.clear();
  localStorage.clear();
  window.matchMedia = vi.fn().mockReturnValue({
    matches: false,
    addEventListener: vi.fn(),
    removeEventListener: vi.fn(),
  });
  window.scrollTo = vi.fn();
});
afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  delete (window as unknown as Record<string, unknown>).SpeechRecognition;
});

const judged: Answer = {
  question_id: 1,
  position: 1,
  kind: "code",
  question: "What does `add` do?",
  area: "Code knowledge",
  text: "It saves a note.",
  follow_ups: [],
  status: "judged",
  verdict: "Partly clear",
  reason: "You missed the limit.",
  recommended_answer: "It saves a note after a length check.",
  source: { type: "code", path: "a.py", start: 7, end: 8, url: "https://github.com/a", snippet: "def add():\n    pass" },
  clarity: { starts_with_point: true, easy_to_follow: false, fixes: [], clearer_version: "It saves a note." },
  error: null,
  retry_at: null,
};

describe("text from the AI", () => {
  test("only backticks are formatted, never HTML", () => {
    const { container } = render(<Rich text={"Use `add` <img src=x onerror=alert(1)>"} />);
    expect(container.querySelector("code")?.textContent).toBe("add");
    expect(container.querySelector("img")).toBeNull();
  });
});

describe("feedback", () => {
  test("shows the verdict as a word, and the real line numbers", () => {
    const { container } = render(<Feedback answer={judged} />);
    expect(screen.getByText("Partly clear")).toBeTruthy();
    expect([...container.querySelectorAll(".code-line")].map((l) => l.getAttribute("data-line"))).toEqual(["7", "8"]);
  });

  test("a docs question links to the page and quotes it", () => {
    const docs = { library: "Chroma", title: "Collections", url: "https://docs.trychroma.com/x", quote: "Two distances." };
    render(<Feedback answer={{ ...judged, source: { ...judged.source!, type: "docs", docs } }} />);
    expect(screen.getByRole("link", { name: "Chroma docs" }).getAttribute("href")).toBe(docs.url);
    expect(screen.getByText("“Two distances.”")).toBeTruthy();
  });

  test("English is in its own region, after the technical feedback", () => {
    render(<Feedback answer={judged} />);
    const english = screen.getByRole("complementary", { name: "English and clarity" });
    expect(english.textContent).not.toContain("Partly clear");
    expect(english.textContent).toContain("Separate from the verdict");
  });
});

describe("answer box", () => {
  test("typing works without speech recognition, and says why there is no button", async () => {
    const onSubmit = vi.fn();
    render(<AnswerBox questionId="1" busy={false} onSubmit={onSubmit} />);
    expect(screen.queryByRole("button", { name: "Speak" })).toBeNull();
    expect(screen.getByText(/no speech recognition/)).toBeTruthy();
    await userEvent.type(screen.getByLabelText("Your answer"), "Typed answer");
    await userEvent.click(screen.getByRole("button", { name: "Submit answer" }));
    expect(onSubmit).toHaveBeenCalledWith("Typed answer", "typed");
  });

  test("a draft survives a reload", async () => {
    const first = render(<AnswerBox questionId="1" busy={false} onSubmit={vi.fn()} />);
    await userEvent.type(screen.getByLabelText("Your answer"), "Half an answer");
    first.unmount();
    render(<AnswerBox questionId="1" busy={false} onSubmit={vi.fn()} />);
    expect(screen.getByLabelText<HTMLTextAreaElement>("Your answer").value).toBe("Half an answer");
  });

  test("speech can be edited before it is submitted", async () => {
    let live: any;
    class FakeRecognition {
      start = () => void (live = this);
      stop = () => (this as any).onend();
      abort = () => {};
    }
    (window as any).SpeechRecognition = FakeRecognition;
    const onSubmit = vi.fn();
    render(<AnswerBox questionId="1" busy={false} onSubmit={onSubmit} />);
    await userEvent.click(screen.getByRole("button", { name: "Speak" }));
    const result = Object.assign([{ transcript: "it saves the boat" }], { isFinal: true });
    act(() => live.onresult({ resultIndex: 0, results: [result] }));
    await userEvent.click(screen.getByRole("button", { name: "Stop" }));
    const box = screen.getByLabelText<HTMLTextAreaElement>("Your answer");
    expect(box.value).toBe("it saves the boat");
    await userEvent.type(box, "{Backspace}{Backspace}{Backspace}{Backspace}note");
    await userEvent.click(screen.getByRole("button", { name: "Submit answer" }));
    expect(onSubmit).toHaveBeenCalledWith("it saves the note", "voice");
  });

  test("a blocked microphone is explained", async () => {
    let live: any;
    (window as any).SpeechRecognition = class {
      start = () => void (live = this);
      abort = () => {};
    };
    render(<AnswerBox questionId="1" busy={false} onSubmit={vi.fn()} />);
    await userEvent.click(screen.getByRole("button", { name: "Speak" }));
    act(() => {
      live.onerror({ error: "not-allowed" });
      live.onend();
    });
    expect(screen.getByRole("alert").textContent).toContain("microphone is blocked");
  });
});

describe("growth", () => {
  const points: GrowthPoint[] = [
    { id: 5, date: "2027-01-01", clear: 4, partly: 2, gap: 4, total: 10 },
    { id: 6, date: "2027-01-02", clear: 7, partly: 2, gap: 1, total: 10 },
  ];

  test("the chart has a table with the same numbers, and works with the keyboard", async () => {
    render(<GrowthChart points={points} />);
    expect(screen.getAllByRole("cell", { hidden: true }).map((c) => c.textContent)).toEqual(["4", "2", "4", "7", "2", "1"]);
    screen.getByRole("img").focus();
    await userEvent.keyboard("{ArrowRight}{ArrowRight}");
    expect(screen.getByRole("status").textContent).toContain("Interview 2");
  });

  test("words use counts only", () => {
    expect(changeText(1)).toBe("1 more clear answer than in your first interview.");
    expect(changeText(-2)).toBe("2 fewer clear answers than in your first interview.");
    const area = { area: "Code knowledge", first: { clear: 1, total: 4 }, latest: { clear: 3, total: 4 } };
    expect(areaText(area, false)).toBe("1 of 4 clear, now 3 of 4 clear");
    expect(areaText({ ...area, latest: { clear: 0, total: 0 }, first: { clear: 0, total: 0 } }, false)).toBe("Not asked yet");
  });
});

describe("interview screen", () => {
  const session: Session = {
    id: 3,
    project_id: 1,
    project_name: "demo/notes",
    role: "ai",
    level: "simple",
    status: "active",
    error: null,
    retry_at: null,
    created_at: "2027-01-01",
    total: 10,
    verdicts: ["Clear"],
    current: { id: 9, position: 2, kind: "code", text: "What does `add` do?", answer_text: null, answer_status: null, follow_ups: [] },
  };

  function serve(routes: Record<string, unknown>) {
    vi.stubGlobal(
      "fetch",
      vi.fn(async (url: string) => {
        const body = routes[url];
        return { ok: body !== undefined, status: body === undefined ? 404 : 200, json: async () => body ?? { detail: "Not found." } };
      }),
    );
  }
  function open(path: string) {
    render(
      <MemoryRouter initialEntries={[path]}>
        <App />
      </MemoryRouter>,
    );
  }

  test("shows one question and where I am", async () => {
    serve({ "/api/health": { mode: "real" }, "/api/sessions/3": session });
    open("/interviews/3");
    expect((await screen.findByRole("heading", { level: 1 })).textContent).toBe("What does add do?");
    expect(document.querySelector(".progress p")?.textContent).toBe("2 of 10");
  });

  test("an answer saved during a limit can be continued", async () => {
    const waiting = { ...judged, question_id: 9, position: 2, status: "pending", verdict: null, error: "The AI limit is used up.", retry_at: "2027-01-01T10:00:00Z" };
    serve({ "/api/health": { mode: "real" }, "/api/sessions/3": session, "/api/sessions/questions/9/answer": waiting });
    open("/interviews/3");
    await userEvent.type(await screen.findByLabelText("Your answer"), "It saves a note.");
    await userEvent.click(screen.getByRole("button", { name: "Submit answer" }));
    await waitFor(() => expect(screen.getByText(/limit is used up/)).toBeTruthy());
    expect(screen.getByText(/You can continue after/)).toBeTruthy();
    expect(screen.getByText("It saves a note.")).toBeTruthy();
    expect(screen.getByRole("button", { name: "Get feedback" })).toBeTruthy();
  });

  test("a follow-up hides the feedback until it is answered", async () => {
    const asked = { id: 7, text: "What if the write fails?", answer_text: null };
    const waiting = { ...judged, question_id: 9, position: 2, status: "follow_up", verdict: null, follow_ups: [asked] };
    serve({
      "/api/health": { mode: "real" },
      "/api/sessions/3": { ...session, level: "high" },
      "/api/sessions/questions/9/answer": waiting,
      "/api/sessions/questions/9/follow-up": { ...judged, question_id: 9, position: 2, follow_ups: [{ ...asked, answer_text: "I retry." }] },
    });
    open("/interviews/3");
    await userEvent.type(await screen.findByLabelText("Your answer"), "It saves a note.");
    await userEvent.click(screen.getByRole("button", { name: "Submit answer" }));
    await waitFor(() => expect(screen.getByRole("heading", { level: 1 }).textContent).toBe("What if the write fails?"));
    expect(screen.queryByText("Recommended answer")).toBeNull();
    expect(screen.getByLabelText<HTMLTextAreaElement>("Your answer").value).toBe("");
    await userEvent.type(screen.getByLabelText("Your answer"), "I retry.");
    await userEvent.click(screen.getByRole("button", { name: "Submit answer" }));
    expect(await screen.findByText("Recommended answer")).toBeTruthy();
    expect(screen.getByText("I retry.")).toBeTruthy();
  });

  test("a missing interview shows a clear error", async () => {
    serve({ "/api/health": { mode: "real" } });
    open("/interviews/99");
    expect((await screen.findByRole("alert")).textContent).toContain("Not found.");
  });
});
