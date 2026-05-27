export function getStyles(): string {
  return `
    <style>
      * { box-sizing: border-box; margin: 0; padding: 0; }

      body {
        background: #1e1e1e;
        color: #d4d4d4;
        font-family: -apple-system, 'Segoe UI', sans-serif;
        min-height: 100vh;
        display: flex;
        flex-direction: column;
        align-items: center;
        justify-content: flex-start;
        padding: 40px 24px;
        overflow-y: auto;
      }

      #screen {
        display: flex;
        flex-direction: column;
        align-items: center;
        width: 100%;
        max-width: 480px;
      }

      /* ── Progress bar ── */
      .progress-bar {
        width: 100%;
        max-width: 480px;
        margin-bottom: 28px;
      }

      .progress-label {
        display: flex;
        justify-content: space-between;
        margin-bottom: 8px;
      }

      .progress-label span {
        font-size: 11px;
        color: rgba(255,255,255,0.35);
        letter-spacing: 0.05em;
        text-transform: uppercase;
      }

      .progress-track {
        height: 2px;
        background: rgba(255,255,255,0.08);
        border-radius: 2px;
        overflow: hidden;
      }

      .progress-fill {
        height: 100%;
        background: #4fc1ff;
        border-radius: 2px;
        transition: width 0.3s ease;
      }

      .step-dots {
        display: flex;
        gap: 6px;
        margin-top: 8px;
        justify-content: center;
      }

      .step-dot {
        width: 6px;
        height: 6px;
        border-radius: 50%;
        background: rgba(255,255,255,0.15);
      }

      .step-dot.done { background: #4fc1ff; }
      .step-dot.active { background: #fff; }

      /* ── Welcome screen ── */
      .welcome-tag {
        font-size: 11px;
        letter-spacing: 0.1em;
        text-transform: uppercase;
        color: #4fc1ff;
        margin-bottom: 10px;
        font-weight: 500;
        text-align: center;
      }

      .welcome-title {
        font-size: 26px;
        font-weight: 500;
        color: rgba(255,255,255,0.92);
        margin-bottom: 12px;
        text-align: center;
        line-height: 1.3;
      }

      .welcome-desc {
        font-size: 13px;
        color: rgba(255,255,255,0.4);
        line-height: 1.7;
        max-width: 500px;
        width: 100%;
        text-align: center;
        margin-bottom: 32px;
      }

      .divider {
        width: 100%;
        max-width: 480px;
        height: 0.5px;
        background: rgba(255,255,255,0.07);
        margin-bottom: 28px;
      }

      .how-label {
        font-size: 10px;
        letter-spacing: 0.1em;
        text-transform: uppercase;
        color: rgba(255,255,255,0.2);
        margin-bottom: 16px;
      }

      .flow-row {
        display: flex;
        align-items: center;
        justify-content: center;
        margin-bottom: 28px;
        background: rgba(255,255,255,0.02);
        border: 0.5px solid rgba(255,255,255,0.06);
        border-radius: 6px;
        padding: 16px 24px;
        width: 100%;
        max-width: 480px;
      }

      .flow-step {
        display: flex;
        flex-direction: column;
        align-items: center;
        gap: 8px;
        flex: 1;
      }

      .flow-icon {
        width: 36px;
        height: 36px;
        border-radius: 50%;
        background: rgba(79,193,255,0.08);
        border: 0.5px solid rgba(79,193,255,0.2);
        display: flex;
        align-items: center;
        justify-content: center;
      }

      .flow-icon svg {
        width: 16px;
        height: 16px;
        stroke: #4fc1ff;
        fill: none;
        stroke-width: 1.5;
      }

      .flow-label {
        font-size: 11px;
        color: rgba(255,255,255,0.35);
        text-align: center;
      }

      .flow-arrow {
        font-size: 16px;
        color: rgba(255,255,255,0.1);
        padding: 0 4px;
        margin-bottom: 20px;
      }

      .breath-grid {
        display: grid;
        grid-template-columns: 1fr 1fr;
        gap: 10px;
        width: 100%;
        max-width: 480px;
        margin-bottom: 28px;
      }

      /* centre the 5th card when alone on its row */
      .breath-card:last-child:nth-child(odd) {
        grid-column: 1 / -1;
        max-width: calc(50% - 5px);
        margin: 0 auto;
      }

      .breath-card {
        background: rgba(255,255,255,0.03);
        border: 0.5px solid rgba(255,255,255,0.07);
        border-radius: 6px;
        padding: 14px;
        display: flex;
        gap: 12px;
        align-items: flex-start;
      }

      .breath-card-icon {
        width: 30px;
        height: 30px;
        border-radius: 50%;
        border: 1px solid rgba(79,193,255,0.25);
        background: rgba(79,193,255,0.07);
        display: flex;
        align-items: center;
        justify-content: center;
        flex-shrink: 0;
      }

      .breath-card-icon svg {
        width: 14px;
        height: 14px;
        stroke: #4fc1ff;
        fill: none;
        stroke-width: 1.5;
      }

      .breath-card-name {
        font-size: 12px;
        font-weight: 500;
        color: rgba(255,255,255,0.8);
        margin-bottom: 3px;
      }

      .breath-card-desc {
        font-size: 11px;
        color: rgba(255,255,255,0.3);
        line-height: 1.5;
      }

      .breath-card-command {
        font-size: 10px;
        font-family: 'Menlo', monospace;
        color: #9cdcfe;
        margin-top: 5px;
        opacity: 0.7;
      }

      /* ── Breath colour theming via data attribute ── */
      [data-colour="yellow"] { --breath-color: #ffd54f; --breath-rgb: 255,213,79; }
      [data-colour="orange"] { --breath-color: #ff9800; --breath-rgb: 255,152,0; }
      [data-colour="blue"]   { --breath-color: #64b5f6; --breath-rgb: 100,181,246; }
      [data-colour="purple"] { --breath-color: #b388fe; --breath-rgb: 179,136,254; }
      [data-colour="pink"]   { --breath-color: #f06292; --breath-rgb: 240,98,146; }

      .breath-card-icon[data-colour] {
        border-color: rgba(var(--breath-rgb), 0.25) !important;
        background: rgba(var(--breath-rgb), 0.07) !important;
      }
      .breath-card-icon[data-colour] svg { stroke: var(--breath-color) !important; }
      .breath-card-command[data-colour] { color: var(--breath-color) !important; opacity: 1; }

      .breath-icon[data-colour] {
        border-color: rgba(var(--breath-rgb), 0.3) !important;
        background: rgba(var(--breath-rgb), 0.08) !important;
      }
      .breath-icon[data-colour] svg { stroke: var(--breath-color) !important; }
      .command-badge[data-colour] {
        color: var(--breath-color) !important;
        background: rgba(var(--breath-rgb), 0.08) !important;
        border-color: rgba(var(--breath-rgb), 0.15) !important;
      }

      /* ── Fade-in sequence ── */
      .fade-in {
        opacity: 0;
        animation: fadeInUp 0.6s ease forwards;
      }

      .fade-in-1  { animation-delay: 1.0s; }   /* Welcome title and description */
      .fade-in-2  { animation-delay: 3.0s; }   /* How it works label */
      .fade-in-3  { animation-delay: 4.5s; }   /* Flow step 1 — You breathe */
      .fade-in-4  { animation-delay: 6.0s; }   /* Flow step 2 — ML detects */
      .fade-in-5  { animation-delay: 7.5s; }   /* Flow step 3 — Command fires */
      .fade-in-6  { animation-delay: 9.0s; }   /* Breath card 1 — Short exhale */
      .fade-in-7  { animation-delay: 11.0s; }  /* Breath card 2 — Two short exhales */
      .fade-in-8  { animation-delay: 13.0s; }  /* Breath card 3 — Long exhale */
      .fade-in-9  { animation-delay: 15.0s; }  /* Breath card 4 — Long inhale */
      .fade-in-10 { animation-delay: 17.0s; }  /* Breath card 5 — Short inhale */
      .fade-in-11 { animation-delay: 19.0s; }  /* Buttons */

      .cmd-row-0 { animation-delay: 0.5s; }   /* Header and table header */
      .cmd-row-1 { animation-delay: 2.5s; }   /* Short exhale */
      .cmd-row-2 { animation-delay: 4.5s; }   /* Two short exhales */
      .cmd-row-3 { animation-delay: 6.5s; }   /* Long exhale */
      .cmd-row-4 { animation-delay: 8.5s; }   /* Long inhale */
      .cmd-row-5 { animation-delay: 10.5s; }  /* Short inhale */

      @keyframes fadeInUp {
        from { opacity: 0; transform: translateY(10px); }
        to   { opacity: 1; transform: translateY(0); }
      }

      /* ── Bottom progress bar ── */
      .auto-advance-bar {
        position: fixed;
        bottom: 0;
        left: 0;
        width: 100%;
        height: 2px;
        background: rgba(255,255,255,0.06);
      }

      .auto-advance-fill {
        height: 100%;
        background: #4fc1ff;
        width: 100%;
        transition: width linear;
      }

      /* ── Shared buttons ── */
      button.btn-primary {
        flex: 1;
        height: 42px;
        padding: 0 24px;
        background-color: #0e639c !important;
        color: #ffffff !important;
        border: none !important;
        border-radius: 4px;
        font-size: 13px;
        font-family: inherit;
        cursor: pointer;
        font-weight: 500;
        -webkit-appearance: none;
        appearance: none;
      }

      button.btn-secondary {
        height: 42px;
        padding: 0 24px;
        background-color: transparent !important;
        color: rgba(255,255,255,0.35) !important;
        border: 0.5px solid rgba(255,255,255,0.1) !important;
        border-radius: 4px;
        font-size: 13px;
        font-family: inherit;
        cursor: pointer;
        -webkit-appearance: none;
        appearance: none;
      }

      .btn-row {
        display: flex;
        gap: 10px;
        width: 100%;
        max-width: 480px;
      }

      /* ── Practice screens ── */
      .section-tag {
        font-size: 11px;
        letter-spacing: 0.1em;
        text-transform: uppercase;
        color: #4fc1ff;
        margin-bottom: 8px;
        font-weight: 500;
      }

      .section-title {
        font-size: 26px;
        font-weight: 500;
        color: rgba(255,255,255,0.92);
        margin-bottom: 6px;
        text-align: center;
      }

      .section-desc {
        font-size: 13px;
        color: rgba(255,255,255,0.4);
        line-height: 1.7;
        max-width: 500px;
        width: 100%;
        text-align: center;
        margin-bottom: 32px;
      }

      .breath-visual {
        position: relative;
        width: 160px;
        height: 160px;
        display: flex;
        align-items: center;
        justify-content: center;
        margin: 0 auto 24px auto;
        flex-shrink: 0;
      }

      .ring {
        position: absolute;
        border-radius: 50%;
        border: 1.5px solid rgba(79,193,255,0.15);
        animation: pulse-ring 3s ease-in-out infinite;
      }

      .ring-1 { width: 160px; height: 160px; }
      .ring-2 { width: 130px; height: 130px; animation-delay: 0.3s; border-color: rgba(79,193,255,0.25); }

      .circle-core {
        width: 80px;
        height: 80px;
        border-radius: 50%;
        background: rgba(79,193,255,0.12);
        border: 1.5px solid rgba(79,193,255,0.5);
        display: flex;
        align-items: center;
        justify-content: center;
        z-index: 1;
      }

      .circle-inner-text {
        font-size: 11px;
        color: #4fc1ff;
        letter-spacing: 0.05em;
      }

      @keyframes pulse-ring {
        0%, 100% { transform: scale(0.95); opacity: 0.4; }
        50% { transform: scale(1.05); opacity: 1; }
      }

      .mapping-hint {
        display: flex;
        align-items: center;
        gap: 10px;
        background: rgba(255,255,255,0.04);
        border: 0.5px solid rgba(255,255,255,0.08);
        border-radius: 4px;
        padding: 10px 14px;
        margin: 0 auto 24px auto;
        width: 100%;
        max-width: 340px;
        flex-shrink: 0;
      }

      .mapping-key { font-size: 11px; color: rgba(255,255,255,0.35); }
      .mapping-arrow { color: rgba(255,255,255,0.2); font-size: 12px; }
      .mapping-value { font-size: 11px; color: #4fc1ff; font-family: 'Menlo', monospace; }

      /* ── Feedback message ── */
      .feedback-msg {
        font-size: 12px;
        letter-spacing: 0.04em;
        margin-bottom: 16px;
        height: 18px;
        text-align: center;
        color: rgba(255,255,255,0.3);
        transition: color 0.3s ease;
      }

      .feedback-msg.state-pass { color: #23d18b; }
      .feedback-msg.state-fail { color: #f44747; }

      /* ── Per-breath colour themes (practice screens) ── */
      .theme-yellow .circle-core  { border-color: rgba(255,213,79,0.6) !important; background: rgba(255,213,79,0.1) !important; }
      .theme-yellow .circle-inner-text { color: #ffd54f !important; }
      .theme-yellow .ring-1       { border-color: rgba(255,213,79,0.15) !important; }
      .theme-yellow .ring-2       { border-color: rgba(255,213,79,0.25) !important; }
      .theme-yellow .mapping-value { color: #ffd54f !important; }
      .theme-yellow .section-tag  { color: #ffd54f !important; }

      .theme-orange .circle-core  { border-color: rgba(255,152,0,0.6) !important; background: rgba(255,152,0,0.1) !important; }
      .theme-orange .circle-inner-text { color: #ff9800 !important; }
      .theme-orange .ring-1       { border-color: rgba(255,152,0,0.15) !important; }
      .theme-orange .ring-2       { border-color: rgba(255,152,0,0.25) !important; }
      .theme-orange .mapping-value { color: #ff9800 !important; }
      .theme-orange .section-tag  { color: #ff9800 !important; }

      .theme-blue .circle-core    { border-color: rgba(100,181,246,0.6) !important; background: rgba(100,181,246,0.1) !important; }
      .theme-blue .circle-inner-text { color: #64b5f6 !important; }
      .theme-blue .ring-1         { border-color: rgba(100,181,246,0.15) !important; }
      .theme-blue .ring-2         { border-color: rgba(100,181,246,0.25) !important; }
      .theme-blue .mapping-value  { color: #64b5f6 !important; }
      .theme-blue .section-tag    { color: #64b5f6 !important; }

      .theme-purple .circle-core  { border-color: rgba(179,136,254,0.6) !important; background: rgba(179,136,254,0.1) !important; }
      .theme-purple .circle-inner-text { color: #b388fe !important; }
      .theme-purple .ring-1       { border-color: rgba(179,136,254,0.15) !important; }
      .theme-purple .ring-2       { border-color: rgba(179,136,254,0.25) !important; }
      .theme-purple .mapping-value { color: #b388fe !important; }
      .theme-purple .section-tag  { color: #b388fe !important; }

      .theme-pink .circle-core  { border-color: rgba(240,98,146,0.6) !important; background: rgba(240,98,146,0.1) !important; }
      .theme-pink .circle-inner-text { color: #f06292 !important; }
      .theme-pink .ring-1       { border-color: rgba(240,98,146,0.15) !important; }
      .theme-pink .ring-2       { border-color: rgba(240,98,146,0.25) !important; }
      .theme-pink .mapping-value { color: #f06292 !important; }
      .theme-pink .section-tag  { color: #f06292 !important; }

      /* ── Pass / fail states — always override theme colour ── */
      .circle-core.state-pass {
        border-color: #23d18b !important;
        background: rgba(35,209,139,0.25) !important;
        animation: pulse-pass 0.6s ease-in-out 3 !important;
      }
      .circle-core.state-pass .circle-inner-text { color: #23d18b !important; }

      .circle-core.state-fail {
        border-color: #f44747 !important;
        background: rgba(244,71,71,0.15) !important;
        animation: pulse-fail 1s ease-in-out 2 !important;
      }
      .circle-core.state-fail .circle-inner-text { color: #f44747 !important; }

      .ring.state-pass { border-color: rgba(35,209,139,0.5) !important; }
      .ring.state-fail { border-color: rgba(244,71,71,0.3) !important; }

      @keyframes pulse-pass {
        0%, 100% { transform: scale(1); }
        50% { transform: scale(1.3); }
      }

      @keyframes pulse-fail {
        0%, 100% { transform: scale(1); }
        50% { transform: scale(0.9); }
      }

      /* ── Command map ── */
      .map-table {
        width: 100%;
        max-width: 480px;
        border-collapse: collapse;
        margin-bottom: 20px;
      }

      .map-table thead tr { border-bottom: 0.5px solid rgba(255,255,255,0.08); }

      .map-table th {
        font-size: 10px;
        letter-spacing: 0.08em;
        text-transform: uppercase;
        color: rgba(255,255,255,0.25);
        padding: 0 0 10px;
        text-align: left;
        font-weight: 400;
      }

      .map-table th:last-child { text-align: right; }
      .map-table tbody tr { border-bottom: 0.5px solid rgba(255,255,255,0.05); }
      .map-table tbody tr:last-child { border-bottom: none; }
      .map-table td { padding: 12px 0; vertical-align: middle; }

      .breath-cell { display: flex; align-items: center; gap: 10px; }

      .breath-icon {
        width: 28px;
        height: 28px;
        border-radius: 50%;
        border: 1px solid rgba(79,193,255,0.3);
        background: rgba(79,193,255,0.08);
        display: flex;
        align-items: center;
        justify-content: center;
        flex-shrink: 0;
      }

      .breath-icon svg { width: 14px; height: 14px; stroke: #4fc1ff; fill: none; stroke-width: 1.5; }
      .breath-label { font-size: 13px; color: rgba(255,255,255,0.85); font-weight: 500; }
      .breath-sublabel { font-size: 11px; color: rgba(255,255,255,0.3); margin-top: 1px; }

      .command-badge {
        font-size: 11px;
        font-family: 'Menlo', monospace;
        color: #9cdcfe;
        background: rgba(156,220,254,0.08);
        border: 0.5px solid rgba(156,220,254,0.15);
        border-radius: 3px;
        padding: 3px 8px;
        float: right;
      }

      /* ── Body border glow during active coding ── */
      body.breath-active {
        box-shadow: inset 0 0 0 2px rgba(79,193,255,0.6);
        transition: box-shadow 0.3s ease;
      }

      body.breath-idle {
        box-shadow: inset 0 0 0 2px transparent;
        transition: box-shadow 1s ease;
      }
    </style>
  `;
}
