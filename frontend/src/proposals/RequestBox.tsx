/**
 * The request box (UI-005 §5): the disclosure, the text, Send, waiting, request keys, and the create
 * route's errors. Keys (D109) live here, in memory only: one per (text, follow-up) pair until the server
 * stores an answer; retries and Try again reuse it; editing the text or the follow-up target drops it.
 */

import { useEffect, useRef, useState, type KeyboardEvent, type RefObject } from "react";

import { ApiError, type Api } from "../api/client";
import type { AiStatus, ProposalRecord } from "../api/types";
import { ErrorNotice } from "../app/ErrorNotice";
import { codePoints, REQUEST_COUNTER_FROM, REQUEST_TEXT_LIMIT } from "./steps";

export interface FollowTarget {
  proposalId: string;
  threadId: string;
  requestText: string;
}

/** Network failures are retried with the same key, up to 3 attempts in all, as commits are (UI-001 §5). */
const ATTEMPTS = 3;

/** "12 minutes 34 seconds" for a `Retry-After` of 754 (§5.5). */
export function formatWait(seconds: number): string {
  const minutes = Math.floor(seconds / 60);
  const rest = seconds % 60;
  const part = (n: number, unit: string) => `${n} ${unit}${n === 1 ? "" : "s"}`;
  if (minutes === 0) return part(rest, "second");
  return rest === 0 ? part(minutes, "minute") : `${part(minutes, "minute")} ${part(rest, "second")}`;
}

/** The disclosure line (§5.2; D096): what is sent, and to whom, from the status route as served. */
export function Disclosure({ status }: { status: AiStatus }) {
  const limit = `Up to ${status.requests_per_hour ?? "?"} requests per hour.`;
  const line =
    status.engine === "scripted"
      ? `Answered by the scripted test engine on this server: nothing is sent elsewhere, and it knows only a fixed set of requests. ${limit}`
      : `Your request and this project's design data (records and a summary; not your price book) are sent to ${status.provider ?? status.engine ?? "the AI"}${
          status.model ? ` (${status.model})` : ""
        } to write a proposal. Nothing changes until you approve it. ${limit}`;
  return (
    <div className="disclosure" data-testid="ai-disclosure">
      <p>{line}</p>
      <details>
        <summary>What is sent?</summary>
        <ul>
          <li>The project's authored records (the design data you edit).</li>
          <li>A summary of its walls, openings, and supported ranges.</li>
          <li>The catalog of commands the AI may use.</li>
          <li>Your request.</li>
          <li>The earlier requests and answers of the thread you follow up on.</li>
        </ul>
        <p>Never your price book, your other projects, or your account details.</p>
      </details>
    </div>
  );
}

type Failure =
  | { kind: "message"; text: string; error: ApiError; tryAgain: boolean; retryAt?: number | null; newRequest?: boolean }
  | { kind: "generic"; error: unknown; tryAgain: boolean };

export interface RequestBoxProps {
  api: Api;
  projectId: string;
  status: AiStatus;
  text: string;
  setText: (text: string) => void;
  follow: FollowTarget | null;
  setFollow: (follow: FollowTarget | null) => void;
  inputRef: RefObject<HTMLTextAreaElement>;
  /** A stored answer (201, or 200 replayed): the panel refreshes the list and opens its card. */
  onStored: (record: ProposalRecord) => void;
  /** After a 503: re-read the status route (§9). */
  onUnavailable: () => void;
  /** After PROPOSAL_NOT_LATEST: refresh the list and return the thread's latest entry (§5.5). */
  onNotLatest: (follow: FollowTarget) => Promise<FollowTarget | null>;
  /** 401 and 404, as elsewhere (`Workspace.onError`). */
  onError: (error: unknown) => void;
}

export function RequestBox({ api, projectId, status, text, setText, follow, setFollow, inputRef, onStored, onUnavailable, onNotLatest, onError }: RequestBoxProps) {
  const [pending, setPending] = useState<{ text: string; follows: string | null; key: string } | null>(null);
  const [startedAt, setStartedAt] = useState<number | null>(null);
  const [now, setNow] = useState(() => Date.now());
  const [failure, setFailure] = useState<Failure | null>(null);
  const follows = follow?.proposalId ?? null;

  // Editing the text or changing the follow-up target drops the pending key (§5.4).
  useEffect(() => {
    setPending((p) => (p && (p.text !== text || p.follows !== follows) ? null : p));
  }, [text, follows]);

  // Whole seconds since Send, and the 429 wait, updated each second.
  const ticking = startedAt !== null || (failure?.kind === "message" && !!failure.retryAt && failure.retryAt > now);
  useEffect(() => {
    if (!ticking) return;
    const timer = setInterval(() => setNow(Date.now()), 1000);
    return () => clearInterval(timer);
  }, [ticking]);

  const waiting = startedAt !== null;

  async function send() {
    const requestText = text;
    if (waiting || requestText.trim() === "") return;
    const key = pending && pending.text === requestText && pending.follows === follows ? pending.key : crypto.randomUUID();
    setPending({ text: requestText, follows, key });
    setFailure(null);
    const started = Date.now();
    setStartedAt(started);
    setNow(started);
    for (let attempt = 1; ; attempt++) {
      try {
        const { body } = await api.createProposal(projectId, { request_key: key, request_text: requestText, follows_proposal_id: follows });
        setStartedAt(null);
        setPending(null);
        setText("");
        setFollow(null);
        onStored(body);
        return;
      } catch (error) {
        if (error instanceof ApiError && error.isNetwork && attempt < ATTEMPTS) continue;
        setStartedAt(null);
        await fail(error, follow);
        return;
      }
    }
  }

  async function fail(error: unknown, target: FollowTarget | null) {
    if (!(error instanceof ApiError)) {
      setFailure({ kind: "generic", error, tryAgain: true });
      return;
    }
    if (error.status === 401 || error.status === 404) onError(error);
    const detail = (code: string, path: string) => error.details.find((d) => d.code === code && d.path === path);
    if (error.code === "AI_UNAVAILABLE") {
      setFailure({ kind: "message", error, tryAgain: true, text: "The AI is unavailable right now. Nothing was saved. Try again in a moment." });
      onUnavailable();
    } else if (error.code === "AI_RATE_LIMITED") {
      const wait = error.retryAfterSeconds;
      const limit = status.requests_per_hour;
      setFailure({
        kind: "message",
        error,
        tryAgain: true,
        retryAt: wait === null ? null : Date.now() + wait * 1000,
        text: `You have reached the limit of ${limit ?? "your"} AI requests per hour. ${wait === null ? "Try again later." : `Try again in ${formatWait(wait)}.`}`,
      });
    } else if (detail("PAYLOAD_LIMIT_EXCEEDED", "request_text")) {
      const value = detail("PAYLOAD_LIMIT_EXCEEDED", "request_text")!.value;
      setFailure({ kind: "message", error, tryAgain: false, text: `The request is too long: ${String(value)} characters. Shorten it to ${REQUEST_TEXT_LIMIT.toLocaleString("en-US")} or fewer.` });
    } else if (detail("PAYLOAD_LIMIT_EXCEEDED", "follows_proposal_id")) {
      setFailure({ kind: "message", error, tryAgain: false, newRequest: true, text: "This thread has reached 10 requests. Start a new request instead." });
    } else if (detail("EMPTY_TEXT", "request_text")) {
      setFailure({ kind: "message", error, tryAgain: false, text: "Type a request first." });
    } else if (detail("INVALID_CHARACTER", "request_text")) {
      setFailure({ kind: "message", error, tryAgain: false, text: "The request contains a character that cannot be stored (U+0000). Remove it and send again." });
    } else if (detail("PROPOSAL_NOT_LATEST", "follows_proposal_id") && target) {
      setFailure({ kind: "message", error, tryAgain: false, text: "This thread has a newer request. Follow up on that one." });
      const latest = await onNotLatest(target);
      if (latest) setFollow(latest);
    } else if (detail("DANGLING_REFERENCE", "follows_proposal_id")) {
      setFailure({ kind: "message", error, tryAgain: false, text: "The proposal you were following no longer exists in this project." });
      setFollow(null);
    } else {
      // 409 IDEMPOTENCY_CONFLICT cannot happen with these keys; if it does, the key is discarded.
      if (error.code === "IDEMPOTENCY_CONFLICT") setPending(null);
      setFailure({ kind: "generic", error, tryAgain: error.status !== 401 && error.status !== 404 && error.code !== "IDEMPOTENCY_CONFLICT" });
    }
  }

  function onKey(event: KeyboardEvent<HTMLTextAreaElement>) {
    if (event.key === "Enter" && (event.ctrlKey || event.metaKey)) {
      event.preventDefault();
      void send();
    }
  }

  const count = codePoints(text);
  const blocked = failure?.kind === "message" && !!failure.retryAt && failure.retryAt > now;
  const label = follow ? `Follow up on: “${follow.requestText}”` : "Describe a change";
  return (
    <div className="request-box" data-testid="request-box">
      <Disclosure status={status} />
      <label htmlFor="proposal-request">{label}</label>
      {follow && (
        <button type="button" className="link" onClick={() => setFollow(null)} disabled={waiting}>
          New request instead
        </button>
      )}
      <textarea
        id="proposal-request"
        ref={inputRef}
        rows={3}
        value={text}
        disabled={waiting}
        placeholder="For example: make it 40 feet wide, or switch to stud infill"
        onChange={(e) => setText(e.target.value)}
        onKeyDown={onKey}
      />
      {count >= REQUEST_COUNTER_FROM && (
        <p className="hint" data-testid="request-counter">
          {count.toLocaleString("en-US")} / {REQUEST_TEXT_LIMIT.toLocaleString("en-US")}
        </p>
      )}
      {waiting ? (
        <p className="waiting" role="status" data-testid="proposal-waiting">
          Waiting for the AI… {Math.max(0, Math.floor((now - startedAt) / 1000))} s. If you change the project before it answers, its proposal will be out of date.
        </p>
      ) : (
        <div className="actions">
          <button type="button" onClick={() => void send()} disabled={text.trim() === ""}>
            Send
          </button>
        </div>
      )}
      {failure && !waiting && (
        <div className="request-error" data-testid="request-error">
          {failure.kind === "message" ? (
            <p className="error" role="alert">
              {failure.text} <span className="request-id">({failure.error.details[0]?.code ?? failure.error.code})</span>
            </p>
          ) : (
            <ErrorNotice error={failure.error} />
          )}
          <div className="actions">
            {failure.tryAgain && (
              <button type="button" onClick={() => void send()} disabled={blocked || text.trim() === ""}>
                Try again
              </button>
            )}
            {failure.kind === "message" && failure.newRequest && (
              <button type="button" onClick={() => (setFollow(null), setFailure(null))}>
                New request
              </button>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
