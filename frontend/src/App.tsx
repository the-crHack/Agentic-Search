import { useState } from "react";
import { searchTopic } from "./api";
import { ResultTable } from "./components/ResultTable";
import type { TableResponse } from "./types";
import "./App.css";

const EXAMPLES = [
  "AI startups in healthcare",
  "top pizza places in Brooklyn",
  "open source database tools",
  "electric vehicle companies 2024",
];

const STEPS = ["Searching the web...", "Scraping pages...", "Extracting entities...", "Building table..."];
const HIDDEN_COLUMNS = new Set(["category", "founded", "key_people"]);

function ErrorBox({ message }: { message: string }) {
  const parts = message.split(/(https?:\/\/[^\s]+)/g);
  return (
    <div className="error">
      <span className="error-mark">!</span>
      <span>
        {parts.map((part, index) =>
          part.startsWith("http") ? (
            <a key={index} href={part} target="_blank" rel="noopener noreferrer">
              {part}
            </a>
          ) : (
            part
          ),
        )}
      </span>
    </div>
  );
}

function EmptyState() {
  return (
    <div className="empty">
      <div className="empty-top">
        <div className="empty-copy">
          <p className="empty-kicker">Start With A Topic</p>
          <p className="empty-title">Search once and get an organized table instead of a pile of links.</p>
          <p className="empty-sub">
            Try a niche market, a local recommendation list, or a company landscape. Each row stays attached to a
            source page.
          </p>
        </div>
        <div className="empty-meta">
          <strong>Preview query</strong>
          <span>top pizza places in Brooklyn</span>
        </div>
      </div>

      <div className="preview-table">
        <div className="preview-head">
          <span>Name</span>
          <span>Description</span>
          <span>Highlights</span>
          <span>Source</span>
        </div>
        {[
          [
            "Di Fara Pizza",
            "Coal-fired pies, same dough recipe since 1965, olive oil and fresh basil finish",
            "One of the most consistently cited legacy spots in Brooklyn pizza lists",
            "foodieflashpacker.com",
          ],
          [
            "Lucali",
            "Whole pies only, BYOB, cash only, with an intentionally small menu",
            "Frequently named among New York City's strongest sit-down pizza destinations",
            "theinfatuation.com",
          ],
          [
            "L&B Spumoni Gardens",
            "Square Sicilian slices with the sauce layered above the cheese",
            "Long-running neighborhood institution known for its distinct slice style",
            "eater.com",
          ],
        ].map(([name, desc, high, src]) => (
          <div className="preview-row" key={name}>
            <span className="pname">{name}</span>
            <span>{desc}</span>
            <span>{high}</span>
            <span className="psrc">{src}</span>
          </div>
        ))}
      </div>
    </div>
  );
}

export default function App() {
  const [query, setQuery] = useState("");
  const [numResults, setNumResults] = useState(5);
  const [loading, setLoading] = useState(false);
  const [step, setStep] = useState(0);
  const [result, setResult] = useState<TableResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [elapsed, setElapsed] = useState<number | null>(null);

  async function run(q?: string) {
    const sq = (q ?? query).trim();
    if (!sq) return;
    if (q) setQuery(q);
    setLoading(true);
    setError(null);
    setResult(null);
    setElapsed(null);
    setStep(0);
    const iv = setInterval(() => setStep((s) => Math.min(s + 1, STEPS.length - 1)), 1800);
    const t0 = Date.now();

    try {
      const data = await searchTopic(sq, numResults);
      setResult(data);
      setElapsed(Date.now() - t0);
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : "Something went wrong");
    } finally {
      clearInterval(iv);
      setLoading(false);
    }
  }

  function exportJSON() {
    if (!result) return;
    const a = document.createElement("a");
    a.href = URL.createObjectURL(new Blob([JSON.stringify(result, null, 2)], { type: "application/json" }));
    a.download = `topic-table-${result.query.replace(/\s+/g, "-")}.json`;
    a.click();
  }

  return (
    <>
      <nav className="navbar">
        <div className="navbar-left">
          <div className="navbar-icon">TT</div>
          <span className="navbar-name">Topic Table</span>
        </div>
        <div className="navbar-right">
          <span className="live-dot" />
          Live extraction
        </div>
      </nav>

      <div className="page">
        <section className="hero">
          <div className="hero-copy">
            <div className="hero-pill">Topic Table</div>
            <h1 className="hero-title">
              Turn any topic into a <em>simple, source-backed table.</em>
            </h1>
            <p className="hero-desc">
              Search a topic, collect the important entities, and keep each row tied to a real page. Topic Table is
              built to help you scan results quickly without extra UI clutter.
            </p>

            <div className="pipeline">
              {["Search", "Scrape", "Extract", "Merge"].map((label, i, arr) => (
                <span key={label} style={{ display: "contents" }}>
                  <div className="pipeline-step">
                    <div className="pipeline-num">{i + 1}</div>
                    {label}
                  </div>
                  {i < arr.length - 1 && <span className="pipeline-arrow">→</span>}
                </span>
              ))}
            </div>
          </div>
        </section>

        <section className="search-card">
          <div className="search-card-header">
            <div>
              <p className="search-label">Query Builder</p>
              <h2 className="search-heading">Describe the topic you want structured.</h2>
              <p className="search-sub">
                The search box is the main action, and everything else is secondary. That keeps the UI fast to scan.
              </p>
            </div>
            <div className="search-badge">Traceable results</div>
          </div>

          <div className="search-row">
            <div className="search-field">
              <span className="search-field-icon">⌕</span>
              <input
                className="search-input"
                type="text"
                placeholder='e.g. "AI startups in healthcare", "best ramen in NYC"...'
                value={query}
                onChange={(e) => setQuery(e.target.value)}
                onKeyDown={(e) => e.key === "Enter" && run()}
                disabled={loading}
              />
            </div>

            <button className="search-btn" onClick={() => run()} disabled={loading || !query.trim()}>
              {loading ? "Searching..." : "Build table"}
            </button>
          </div>

          <div className="card-bottom">
            <label className="control-group">
              Pages to search
              <input
                type="range"
                min={1}
                max={10}
                value={numResults}
                onChange={(e) => setNumResults(Number(e.target.value))}
                disabled={loading}
              />
              <span className="control-val">{numResults}</span>
            </label>

            <div className="chips">
              <span className="chips-label">Try one of these</span>
              {EXAMPLES.map((ex) => (
                <button key={ex} className="chip" onClick={() => run(ex)} disabled={loading}>
                  {ex}
                </button>
              ))}
            </div>
          </div>
        </section>

        {loading && (
          <section className="loading">
            <div className="loading-top">
              <div className="spinner">
                <div className="ring" />
                <div className="ring2" />
              </div>
              <div>
                <p className="loading-kicker">Processing</p>
                <p className="loading-text">{STEPS[step]}</p>
              </div>
            </div>

            <div className="steps">
              {STEPS.map((s, i) => (
                <div key={s} className={`step ${i < step ? "done" : i === step ? "active" : ""}`}>
                  {i < step ? "Done" : i === step ? "Now" : "Next"} · {s}
                </div>
              ))}
            </div>
          </section>
        )}

        {error && <ErrorBox message={error} />}
        {!loading && !result && !error && <EmptyState />}

        {result && (
          <>
            <div className="results-header">
              <div className="pills">
                <div className="pill">
                  <strong>{result.entities.length}</strong> entities
                </div>
                <div className="pill">
                  <strong>{result.columns.filter((col) => !HIDDEN_COLUMNS.has(col)).length}</strong> attributes
                </div>
                {elapsed && (
                  <div className="pill">
                    <strong>{(elapsed / 1000).toFixed(1)}s</strong> runtime
                  </div>
                )}
              </div>

              <button className="export-btn" onClick={exportJSON}>
                Export JSON
              </button>
            </div>

            <section className="results-shell">
              <ResultTable data={result} />
            </section>
          </>
        )}

        <footer className="footer">
          <a href="https://app.tavily.com" target="_blank" rel="noopener noreferrer">
            Tavily
          </a>
          <span className="footer-sep">·</span>
          <a href="https://console.groq.com" target="_blank" rel="noopener noreferrer">
            Groq
          </a>
          <span className="footer-sep">·</span>
          <span>Llama 3.3 70B</span>
        </footer>
      </div>
    </>
  );
}
