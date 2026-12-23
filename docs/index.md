<style>
  :root {
    color-scheme: light dark;
    --hc-bg: #ffffff;
    --hc-fg: #0f172a;
    --hc-muted: #475569;
    --hc-card: #f8fafc;
    --hc-border: #cbd5e1;
    --hc-accent: #0f766e;
    --hc-accent-soft: #ccfbf1;
    --hc-accent-fg: #ffffff;
    --hc-warn-bg: #fff7ed;
    --hc-warn-border: #fdba74;
    --hc-warn-fg: #9a3412;
    --hc-code-bg: #0f172a;
    --hc-code-fg: #e2e8f0;
  }
  @media (prefers-color-scheme: dark) {
    :root {
      --hc-bg: #020617;
      --hc-fg: #e2e8f0;
      --hc-muted: #cbd5e1;
      --hc-card: #0f172a;
      --hc-border: #334155;
      --hc-accent: #2dd4bf;
      --hc-accent-soft: #115e59;
      --hc-accent-fg: #022c22;
      --hc-warn-bg: #431407;
      --hc-warn-border: #9a3412;
      --hc-warn-fg: #fdba74;
      --hc-code-bg: #0f172a;
      --hc-code-fg: #f1f5f9;
    }
    body { background: var(--hc-bg); color: var(--hc-fg); }
    .markdown-body { color: var(--hc-fg); }
    .markdown-body h1, .markdown-body h2, .markdown-body h3 { color: var(--hc-fg); border-bottom-color: var(--hc-border); }
    .markdown-body a { color: var(--hc-accent); }
    .markdown-body table tr { background: var(--hc-card); border-top-color: var(--hc-border); }
    .markdown-body table tr:nth-child(2n) { background: var(--hc-bg); }
    .markdown-body table th, .markdown-body table td { border-color: var(--hc-border); }
  }
  .hc-hero {
    border: 1px solid var(--hc-border);
    background: var(--hc-card);
    border-radius: 14px;
    padding: 1.75rem;
    margin: 0.75rem 0 1.5rem;
  }
  .hc-badge-row {
    display: flex;
    flex-wrap: wrap;
    gap: 0.5rem;
    margin-bottom: 0.9rem;
  }
  .hc-badge {
    display: inline-block;
    font-size: 0.78rem;
    font-weight: 600;
    padding: 0.2rem 0.65rem;
    border-radius: 999px;
    border: 1px solid var(--hc-border);
    background: var(--hc-bg);
    color: var(--hc-muted);
  }
  .hc-badge-accent {
    border-color: var(--hc-accent);
    color: var(--hc-accent);
  }
  .hc-title {
    margin: 0 0 0.5rem !important;
    border: 0 !important;
    font-size: 2rem !important;
    line-height: 1.2 !important;
  }
  .hc-lead {
    color: var(--hc-muted);
    font-size: 1.05rem;
    margin: 0 0 1.25rem;
    max-width: 68ch;
  }
  .hc-cta-row {
    display: flex;
    flex-wrap: wrap;
    gap: 0.65rem;
  }
  .hc-btn {
    display: inline-block;
    padding: 0.58rem 1rem;
    border-radius: 8px;
    font-weight: 600;
    font-size: 0.92rem;
    text-decoration: none !important;
    border: 1px solid var(--hc-border);
    background: var(--hc-bg);
    color: var(--hc-fg) !important;
  }
  .hc-btn-primary {
    background: var(--hc-accent);
    border-color: var(--hc-accent);
    color: var(--hc-accent-fg) !important;
  }
  .hc-btn:hover { opacity: 0.9; }
  .hc-grid {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(230px, 1fr));
    gap: 0.9rem;
    margin: 1rem 0 1.5rem;
  }
  .hc-card {
    border: 1px solid var(--hc-border);
    background: var(--hc-card);
    border-radius: 12px;
    padding: 1rem 1.1rem;
  }
  .hc-card h3 {
    margin: 0 0 0.35rem !important;
    font-size: 1rem !important;
    border: 0 !important;
  }
  .hc-card p {
    margin: 0 0 0.65rem;
    font-size: 0.9rem;
    color: var(--hc-muted);
  }
  .hc-card a {
    font-weight: 600;
    font-size: 0.88rem;
  }
  .hc-cli {
    background: var(--hc-code-bg);
    color: var(--hc-code-fg);
    border-radius: 10px;
    padding: 1rem 1.15rem;
    overflow-x: auto;
    font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
    font-size: 0.86rem;
    line-height: 1.55;
    margin: 0.75rem 0 1.25rem;
  }
  .hc-callout {
    border: 1px solid var(--hc-warn-border);
    background: var(--hc-warn-bg);
    color: var(--hc-warn-fg);
    border-radius: 10px;
    padding: 0.95rem 1.1rem;
    margin: 1.25rem 0;
    font-size: 0.92rem;
  }
  .hc-callout strong { color: inherit; }
  .hc-status-dot { font-weight: 700; color: var(--hc-accent); }
  @media (max-width: 600px) {
    .hc-hero { padding: 1.2rem; }
    .hc-title { font-size: 1.6rem !important; }
    .hc-cta-row { flex-direction: column; }
    .hc-btn { text-align: center; }
  }
</style>

<div class="hc-hero">
  <div class="hc-badge-row">
    <span class="hc-badge hc-badge-accent">Active Public Preview</span>
    <span class="hc-badge">Partial Implementation</span>
    <span class="hc-badge">Advisory-Only</span>
    <span class="hc-badge">Apache-2.0</span>
  </div>
  <h1 class="hc-title">HC-TRUST-LAYER</h1>
  <p class="hc-lead">Open verification protocol and provenance infrastructure for <code>HC://</code> records, offline Ed25519-signed evidence packages, review boundaries, and human-supervised validation. This GitHub Pages landing page is an active public navigation entrypoint for the repository.</p>
  <div class="hc-cta-row">
    <a class="hc-btn hc-btn-primary" href="/HC-TRUST-LAYER/self-service-verify.html">Try Browser-Side Preview</a>
    <a class="hc-btn" href="/HC-TRUST-LAYER/demo/mini-public-validator-demo.html">Open Public Validator Demo</a>
    <a class="hc-btn" href="https://github.com/yolculuk38-debug/HC-TRUST-LAYER">View on GitHub</a>
  </div>
</div>

<h2>Explore Public Surfaces</h2>

<div class="hc-grid">
  <div class="hc-card">
    <h3>Browser SHA-256 Preview</h3>
    <p>Hash a local file directly inside your browser with zero uploads. Preview only, not canonical registration.</p>
    <a href="/HC-TRUST-LAYER/self-service-verify.html">Open preview &rarr;</a>
  </div>
  <div class="hc-card">
    <h3>Public Validator Demo</h3>
    <p>Inspect bundled, public-safe scenarios including <code>banana</code>, <code>building</code>, <code>news</code>, and <code>qr-spoof</code>.</p>
    <a href="/HC-TRUST-LAYER/demo/public-validator-static-viewer.html?record_id=HC-DEMO-PV-FIXTURE-FOOD-0001#result-heading">View sample card &rarr;</a>
  </div>
  <div class="hc-card">
    <h3>Start Here Guide</h3>
    <p>First-click orientation for contributors, reviewers, and operators exploring the repository boundaries.</p>
    <a href="/HC-TRUST-LAYER/START_HERE.html">Read guide &rarr;</a>
  </div>
  <div class="hc-card">
    <h3>Core vs. Experimental Map</h3>
    <p>Clear breakdown of the active <code>src/hc_trust/</code> package, protected runtime, and top-level stub modules.</p>
    <a href="/HC-TRUST-LAYER/core-vs-experimental-inventory.html">Inspect inventory &rarr;</a>
  </div>
</div>

<h2>Verify Offline in 3 Steps</h2>

<p>From a Python 3.14+ checkout, install <code>hc-trust</code> and verify the bundled unsigned V1 sample (returns <code>INTEGRITY_ONLY</code>, exit code <code>3</code>). For signed V2 packages using SHA-256, BLAKE3, and an external Ed25519 trust anchor, follow the CLI quickstart.</p>

<pre class="hc-cli">python -m pip install .
hc-trust verify-package examples/verification-package/valid --summary
hc-trust verify-package &lt;path-to-v2-package&gt; --trusted-key &lt;publisher-pub.pem&gt;</pre>

<h2>Current Status at a Glance</h2>

<table>
  <thead>
    <tr>
      <th>Layer</th>
      <th>Status</th>
      <th>Scope</th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <td>Offline V2 Package CLI</td>
      <td><span class="hc-status-dot">Implemented</span></td>
      <td>SHA-256 + BLAKE3 + Ed25519 verification with external trusted key (<code>src/hc_trust/</code>).</td>
    </tr>
    <tr>
      <td>Static Browser Demos</td>
      <td><span class="hc-status-dot">Implemented</span></td>
      <td>Local SHA-256 preview and bundled-fixture Public Validator UI; no backend API calls.</td>
    </tr>
    <tr>
      <td>Witness, Explorer &amp; Scoring</td>
      <td>Partial</td>
      <td>Scoped prototypes and runtime lookup surfaces under active review.</td>
    </tr>
    <tr>
      <td>Federation &amp; Institutional Adapters</td>
      <td>Planned / Research</td>
      <td>Conceptual future layers; not live production guarantees.</td>
    </tr>
  </tbody>
</table>

<div class="hc-callout">
  <strong>What This Page Does Not Claim:</strong> This page is informational navigation only. It does not claim production readiness, guaranteed truth, legal or institutional finality, identity finality, forensic certainty, certification authority, autonomous system authority, or guaranteed correctness. HC-TRUST-LAYER materials are advisory until reviewed through repository-defined checks and human oversight. Human final authority remains required.
</div>

## What You Can Do Here

Use this page to inspect the official repository, start with the guide, try public-safe verification previews, review project status, and contribute or report issues through GitHub.

- [Try the public-safe demo](demo/mini-public-validator-demo.md)
- [Try browser-side preview](self-service-verify.html)
- [Start here](START_HERE.md)
- [Read README](https://github.com/yolculuk38-debug/HC-TRUST-LAYER#readme)
- [Open official GitHub repository](https://github.com/yolculuk38-debug/HC-TRUST-LAYER)
- [Review project status](project-control/project-state.md)
- [Core vs. experimental `src/` inventory](core-vs-experimental-inventory.md)
- [Report issues / contribute](https://github.com/yolculuk38-debug/HC-TRUST-LAYER/issues)
