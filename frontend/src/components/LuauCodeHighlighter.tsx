import { Fragment } from "react";
import type { ScriptType } from "../services/apiClient";

const LUAU_KEYWORDS = new Set([
  "and",
  "break",
  "continue",
  "do",
  "else",
  "elseif",
  "end",
  "export",
  "false",
  "for",
  "function",
  "if",
  "in",
  "local",
  "nil",
  "not",
  "or",
  "repeat",
  "return",
  "then",
  "true",
  "type",
  "until",
  "while",
]);

const LUAU_GLOBALS = new Set([
  "game",
  "workspace",
  "script",
  "math",
  "string",
  "table",
  "task",
  "pcall",
  "xpcall",
  "typeof",
  "pairs",
  "ipairs",
  "next",
  "tostring",
  "tonumber",
  "assert",
  "error",
  "warn",
  "print",
  "require",
  "Instance",
  "Vector3",
  "CFrame",
  "Color3",
  "UDim2",
  "Enum",
]);

const LUAU_TOKEN_RE =
  /(--[^\n]*|"(?:\\.|[^"\\])*"|'(?:\\.|[^'\\])*'|\b\d+(?:\.\d+)?\b|::|\b[A-Za-z_][A-Za-z0-9_]*\b)/g;

const JSON_TOKEN_RE =
  /("(?:\\.|[^"\\])*"(?=\s*:)|"(?:\\.|[^"\\])*"|\b(?:true|false|null)\b|-?\d+(?:\.\d+)?)/g;

function renderLuauLine(line: string, lineIndex: number) {
  const tokens: Array<{ kind: string; text: string }> = [];
  let cursor = 0;
  LUAU_TOKEN_RE.lastIndex = 0;

  let match: RegExpExecArray | null;
  while ((match = LUAU_TOKEN_RE.exec(line)) !== null) {
    if (match.index > cursor) {
      tokens.push({ kind: "plain", text: line.slice(cursor, match.index) });
    }
    const text = match[0];
    if (text.startsWith("--!")) {
      tokens.push({ kind: "directive", text });
    } else if (text.startsWith("--")) {
      tokens.push({ kind: "comment", text });
    } else if (text.startsWith('"') || text.startsWith("'")) {
      tokens.push({ kind: "string", text });
    } else if (text === "::") {
      tokens.push({ kind: "keyword", text });
    } else if (/^\d/.test(text)) {
      tokens.push({ kind: "number", text });
    } else if (LUAU_KEYWORDS.has(text)) {
      tokens.push({ kind: "keyword", text });
    } else if (LUAU_GLOBALS.has(text)) {
      tokens.push({ kind: "builtin", text });
    } else {
      tokens.push({ kind: "plain", text });
    }
    cursor = match.index + text.length;
  }

  if (cursor < line.length) {
    tokens.push({ kind: "plain", text: line.slice(cursor) });
  }

  return (
    <Fragment key={lineIndex}>
      {tokens.length === 0 ? " " : tokens.map((tok, idx) =>
        tok.kind === "plain" ? (
          <Fragment key={idx}>{tok.text}</Fragment>
        ) : (
          <span key={idx} className={`tok tok--${tok.kind}`}>
            {tok.text}
          </span>
        )
      )}
    </Fragment>
  );
}

function renderJsonLine(line: string, lineIndex: number) {
  const tokens: Array<{ kind: string; text: string }> = [];
  let cursor = 0;
  JSON_TOKEN_RE.lastIndex = 0;

  let match: RegExpExecArray | null;
  while ((match = JSON_TOKEN_RE.exec(line)) !== null) {
    if (match.index > cursor) {
      tokens.push({ kind: "plain", text: line.slice(cursor, match.index) });
    }
    const text = match[0];
    const isKey = text.startsWith('"') && /^\s*:/.test(line.slice(match.index + text.length));
    if (isKey) {
      tokens.push({ kind: "builtin", text });
    } else if (text.startsWith('"')) {
      tokens.push({ kind: "string", text });
    } else if (text === "true" || text === "false" || text === "null") {
      tokens.push({ kind: "keyword", text });
    } else {
      tokens.push({ kind: "number", text });
    }
    cursor = match.index + text.length;
  }

  if (cursor < line.length) {
    tokens.push({ kind: "plain", text: line.slice(cursor) });
  }

  return (
    <Fragment key={lineIndex}>
      {tokens.length === 0 ? " " : tokens.map((tok, idx) =>
        tok.kind === "plain" ? (
          <Fragment key={idx}>{tok.text}</Fragment>
        ) : (
          <span key={idx} className={`tok tok--${tok.kind}`}>
            {tok.text}
          </span>
        )
      )}
    </Fragment>
  );
}

function renderMarkdownLine(line: string, lineIndex: number) {
  if (/^#{1,6}\s/.test(line)) {
    return (
      <span key={lineIndex} className="tok tok--directive">
        {line}
      </span>
    );
  }
  if (/^\s*[-*]\s/.test(line) || /^\s*\d+\.\s/.test(line)) {
    return (
      <span key={lineIndex} className="tok tok--builtin">
        {line}
      </span>
    );
  }
  if (/^>\s/.test(line)) {
    return (
      <span key={lineIndex} className="tok tok--comment">
        {line}
      </span>
    );
  }
  return <Fragment key={lineIndex}>{line || " "}</Fragment>;
}

interface LuauCodeHighlighterProps {
  code: string;
  path: string;
  scriptType?: ScriptType;
}

export function LuauCodeHighlighter({ code, path, scriptType }: LuauCodeHighlighterProps) {
  const lower = path.toLowerCase();
  const mode: "luau" | "json" | "md" =
    scriptType === "JSON" || lower.endsWith(".json")
      ? "json"
      : scriptType === "Markdown" || lower.endsWith(".md")
        ? "md"
        : "luau";

  const lines = code.split("\n");

  return (
    <div className="code-highlight-wrap" role="region" aria-label={`Highlighted source for ${path}`}>
      <pre className="code-block code-highlight-pre">
        <code>
          {lines.map((line, idx) => (
            <div key={idx} className="code-line">
              <span className="code-lineno" aria-hidden="true">
                {idx + 1}
              </span>
              <span className="code-line-text">
                {mode === "json"
                  ? renderJsonLine(line, idx)
                  : mode === "md"
                    ? renderMarkdownLine(line, idx)
                    : renderLuauLine(line, idx)}
              </span>
            </div>
          ))}
        </code>
      </pre>
    </div>
  );
}
