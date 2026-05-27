import { getStyles } from './styles';

const TOTAL_STEPS = 7;

// generates the step indicator dots for the progress bar
function getProgressDots(currentStep: number): string {
  let dots = '';
  for (let i = 1; i <= TOTAL_STEPS; i++) {
    if (i < currentStep) {
      dots += `<div class="step-dot done"></div>`;
    } else if (i === currentStep) {
      dots += `<div class="step-dot active"></div>`;
    } else {
      dots += `<div class="step-dot"></div>`;
    }
  }
  return dots;
}

// returns the full progress bar HTML including label, fill and dots
function getProgressBar(currentStep: number, label: string): string {
  const percent = Math.round((currentStep / TOTAL_STEPS) * 100);
  return `
    <div class="progress-bar">
      <div class="progress-label">
        <span>${label}</span>
        <span>Step ${currentStep} of ${TOTAL_STEPS}</span>
      </div>
      <div class="progress-track">
        <div class="progress-fill" style="width: ${percent}%"></div>
      </div>
      <div class="step-dots">
        ${getProgressDots(currentStep)}
      </div>
    </div>
  `;
}

// step 1 — welcome and how it works overview
function getWelcomeScreen(): string {
  return `
    <div class="fade-in fade-in-1">
      <div class="welcome-tag">Welcome</div>
      <div class="welcome-title">Control VS Code<br>with your breath</div>
      <div class="welcome-desc">
        Breath Control maps inhales and exhales to editor commands —
        letting you code hands-free. This short setup will walk you through
        each breath type.
      </div>
    </div>

    <div class="fade-in fade-in-2">
      <div class="divider"></div>
      <div class="how-label">How it works</div>
    </div>

    <div class="flow-row">
      <div class="flow-step fade-in fade-in-3">
        <div class="flow-icon">
          <svg viewBox="0 0 24 24">
            <path d="M12 4c0 4-4 6-4 10a4 4 0 008 0c0-4-4-6-4-10z"
              stroke-linecap="round" stroke-linejoin="round"/>
          </svg>
        </div>
        <div class="flow-label">You breathe</div>
      </div>
      <div class="flow-arrow fade-in fade-in-3">›</div>
      <div class="flow-step fade-in fade-in-4">
        <div class="flow-icon">
          <svg viewBox="0 0 24 24">
            <path d="M3 12h4l3-8 4 16 3-8h4" stroke-linecap="round" stroke-linejoin="round"/>
          </svg>
        </div>
        <div class="flow-label">ML detects type</div>
      </div>
      <div class="flow-arrow fade-in fade-in-4">›</div>
      <div class="flow-step fade-in fade-in-5">
        <div class="flow-icon">
          <svg viewBox="0 0 24 24">
            <rect x="3" y="3" width="18" height="18" rx="2"/>
            <path d="M8 12h8M12 8v8" stroke-linecap="round"/>
          </svg>
        </div>
        <div class="flow-label">Command fires</div>
      </div>
    </div>

    <div class="breath-grid">
      <div class="breath-card fade-in fade-in-6">
        <div class="breath-card-icon" data-colour="yellow">
          <svg viewBox="0 0 24 24">
            <path d="M5 12h14M12 5l7 7-7 7" stroke-linecap="round" stroke-linejoin="round"/>
          </svg>
        </div>
        <div>
          <div class="breath-card-name">Short exhale</div>
          <div class="breath-card-desc">Quick burst of air outward</div>
          <div class="breath-card-command" data-colour="yellow">→ save file</div>
        </div>
      </div>
      <div class="breath-card fade-in fade-in-7">
        <div class="breath-card-icon" data-colour="orange">
          <svg viewBox="0 0 24 24">
            <path d="M5 12h14M12 5l7 7-7 7" stroke-linecap="round" stroke-linejoin="round"/>
          </svg>
        </div>
        <div>
          <div class="breath-card-name">Two short exhales</div>
          <div class="breath-card-desc">Two quick bursts outward</div>
          <div class="breath-card-command" data-colour="orange">→ comment line</div>
        </div>
      </div>
      <div class="breath-card fade-in fade-in-8">
        <div class="breath-card-icon" data-colour="blue">
          <svg viewBox="0 0 24 24">
            <path d="M12 5v14M5 12l7 7 7-7" stroke-linecap="round" stroke-linejoin="round"/>
          </svg>
        </div>
        <div>
          <div class="breath-card-name">Long exhale</div>
          <div class="breath-card-desc">Steady breath out through the mouth</div>
          <div class="breath-card-command" data-colour="blue">→ page down</div>
        </div>
      </div>
      <div class="breath-card fade-in fade-in-9">
        <div class="breath-card-icon" data-colour="purple">
          <svg viewBox="0 0 24 24">
            <path d="M12 19V5M5 12l7-7 7 7" stroke-linecap="round" stroke-linejoin="round"/>
          </svg>
        </div>
        <div>
          <div class="breath-card-name">Long inhale</div>
          <div class="breath-card-desc">Steady breath in through the mouth</div>
          <div class="breath-card-command" data-colour="purple">→ page up</div>
        </div>
      </div>
      <div class="breath-card fade-in fade-in-10">
        <div class="breath-card-icon" data-colour="pink">
          <svg viewBox="0 0 24 24">
            <path d="M19 12H5M12 19l-7-7 7-7" stroke-linecap="round" stroke-linejoin="round"/>
          </svg>
        </div>
        <div>
          <div class="breath-card-name">Short inhale</div>
          <div class="breath-card-desc">Quick burst of air inward</div>
          <div class="breath-card-command" data-colour="pink">→ collapse block</div>
        </div>
      </div>
    </div>

    <div class="auto-advance-bar">
      <div class="auto-advance-fill" id="welcome-progress-bar"></div>
    </div>
  `;
}

// steps 2–6 — animated breath practice screens
// theme sets the colour scheme, duration sets the animation speed in seconds
function getPracticeScreen(
  step: number,
  breathNumber: number,
  breathName: string,
  breathDesc: string,
  breathLabel: string,
  command: string,
  animationType: string,
  theme: string,
  duration: number
): string {
  return `
    ${getProgressBar(step, `Breath type ${breathNumber} of 5`)}

    <div class="theme-${theme}" style="display:flex; flex-direction:column; align-items:center; width:100%; text-align:center;">
      <div class="section-tag">Breath type ${breathNumber} of 5</div>
      <div class="section-title">${breathName}</div>
      <div class="section-desc">${breathDesc}</div>

      <div class="feedback-msg" id="feedback-msg">Listening...</div>

      <div class="breath-visual">
        <div class="ring ring-1"></div>
        <div class="ring ring-2"></div>
        <div class="circle-core" id="breath-circle" style="animation: breathe-${animationType} ${duration}s ease-in-out infinite">
          <span class="circle-inner-text">${breathLabel}</span>
        </div>
      </div>

      <div class="mapping-hint">
        <span class="mapping-key">${breathName}</span>
        <span class="mapping-arrow">→</span>
        <span class="mapping-value">${command}</span>
      </div>

    </div>
  `;
}

// step 7 — command map with fade-in sequence, non-table elements fade out after reading
function getCommandMapScreen(): string {
  return `
    <div id="cmd-header" class="fade-in cmd-row-0">
      <div class="section-title">Your command map</div>
      <div class="section-desc">Here's every breath type and what it does. Keep this panel open while you code as a reference.</div>
    </div>

    <table class="map-table">
      <thead>
        <tr class="fade-in cmd-row-0">
          <th>Breath type</th>
          <th style="text-align:right;">VS Code command</th>
        </tr>
      </thead>
      <tbody>
        <tr class="fade-in cmd-row-1">
          <td>
            <div class="breath-cell">
              <div class="breath-icon" data-colour="yellow">
                <svg viewBox="0 0 24 24"><path d="M5 12h14M12 5l7 7-7 7" stroke-linecap="round" stroke-linejoin="round"/></svg>
              </div>
              <div>
                <div class="breath-label">Short exhale</div>
                <div class="breath-sublabel">Quick burst out</div>
              </div>
            </div>
          </td>
          <td><span class="command-badge" data-colour="yellow">save file</span></td>
        </tr>
        <tr class="fade-in cmd-row-2">
          <td>
            <div class="breath-cell">
              <div class="breath-icon" data-colour="orange">
                <svg viewBox="0 0 24 24"><path d="M5 12h14M12 5l7 7-7 7" stroke-linecap="round" stroke-linejoin="round"/></svg>
              </div>
              <div>
                <div class="breath-label">Two short exhales</div>
                <div class="breath-sublabel">Two quick bursts out</div>
              </div>
            </div>
          </td>
          <td><span class="command-badge" data-colour="orange">comment line</span></td>
        </tr>
        <tr class="fade-in cmd-row-3">
          <td>
            <div class="breath-cell">
              <div class="breath-icon" data-colour="blue">
                <svg viewBox="0 0 24 24"><path d="M12 5v14M5 12l7 7 7-7" stroke-linecap="round" stroke-linejoin="round"/></svg>
              </div>
              <div>
                <div class="breath-label">Long exhale</div>
                <div class="breath-sublabel">Steady, 3–4 sec</div>
              </div>
            </div>
          </td>
          <td><span class="command-badge" data-colour="blue">page down</span></td>
        </tr>
        <tr class="fade-in cmd-row-4">
          <td>
            <div class="breath-cell">
              <div class="breath-icon" data-colour="purple">
                <svg viewBox="0 0 24 24"><path d="M12 19V5M5 12l7-7 7 7" stroke-linecap="round" stroke-linejoin="round"/></svg>
              </div>
              <div>
                <div class="breath-label">Long inhale</div>
                <div class="breath-sublabel">Steady, 3–4 sec</div>
              </div>
            </div>
          </td>
          <td><span class="command-badge" data-colour="purple">page up</span></td>
        </tr>
        <tr class="fade-in cmd-row-5">
          <td>
            <div class="breath-cell">
              <div class="breath-icon" data-colour="pink">
                <svg viewBox="0 0 24 24"><path d="M19 12H5M12 19l-7-7 7-7" stroke-linecap="round" stroke-linejoin="round"/></svg>
              </div>
              <div>
                <div class="breath-label">Short inhale</div>
                <div class="breath-sublabel">Quick burst in</div>
              </div>
            </div>
          </td>
          <td><span class="command-badge" data-colour="pink">collapse block</span></td>
        </tr>
      </tbody>
    </table>

    <div id="redo-hint" style="width:100%; max-width:480px; margin-bottom: 16px;">
      <div style="font-size:11px; color:rgba(255,255,255,0.3); text-align:center; margin-bottom:8px; letter-spacing:0.03em;">
        Perform two short exhales to redo practice
      </div>
      <div style="height:1.5px; background:rgba(255,255,255,0.06); border-radius:2px; overflow:hidden;">
        <div id="redo-progress-bar" style="height:100%; width:100%; background:#4fc1ff;"></div>
      </div>
    </div>
  `;
}

// routes each step number to its corresponding screen function
export function getScreenContent(step: number): string {
  switch (step) {
    case 1: return getWelcomeScreen();
    case 2: return getPracticeScreen(
      2, 1, 'Short exhale',
      'Push a short, quick burst of air out through your mouth',
      'exhale', 'save file', 'out', 'yellow', 2
    );
    case 3: return getPracticeScreen(
      3, 2, 'Two short exhales',
      'Push two short, quick bursts of air out through your mouth',
      'exhale', 'comment line', 'out', 'orange', 2
    );
    case 4: return getPracticeScreen(
      4, 3, 'Long exhale',
      'Breathe out slowly and steadily through your mouth for 3–4 seconds',
      'exhale', 'page down', 'out', 'blue', 4
    );
    case 5: return getPracticeScreen(
      5, 4, 'Long inhale',
      'Breathe in slowly and steadily through your mouth for 3–4 seconds',
      'inhale', 'page up', 'in', 'purple', 4
    );
    case 6: return getPracticeScreen(
      6, 5, 'Short inhale',
      'Take a short, quick burst of air in through your mouth',
      'inhale', 'collapse block', 'in', 'pink', 2
    );
    case 7: return getCommandMapScreen();
    default: return getWelcomeScreen();
  }
}

// returns the full webview HTML shell — styles, layout and message handling script
export function getWebviewContent(): string {
  return `<!DOCTYPE html>
  <html lang="en">
  <head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Breath Control</title>
    ${getStyles()}
    <style>
      /* Button overrides — needed here to override VS Code's webview default styles */
      button.btn-primary {
        background-color: #0e639c !important;
        color: #ffffff !important;
        border: none !important;
        height: 42px !important;
        padding: 0 24px !important;
        -webkit-appearance: none !important;
      }
      button.btn-secondary {
        background-color: transparent !important;
        color: rgba(255,255,255,0.35) !important;
        border: 0.5px solid rgba(255,255,255,0.1) !important;
        height: 42px !important;
        padding: 0 24px !important;
        -webkit-appearance: none !important;
      }
      /* Breath animations defined here because they are referenced dynamically
         via the animationType parameter passed into getPracticeScreen() */
      @keyframes breathe-in {
        0%, 100% { transform: scale(1); }
        50% { transform: scale(1.25); }
      }
      @keyframes breathe-out {
        0%, 100% { transform: scale(1.25); }
        50% { transform: scale(1); }
      }
      @keyframes fadeOut {
        from { opacity: 1; }
        to   { opacity: 0; pointer-events: none; }
      }
      .fade-out {
        animation: fadeOut 0.8s ease forwards;
      }
    </style>
  </head>
  <body>
    <div id="screen"></div>

    <script>
      const vscode = acquireVsCodeApi();
      let currentStep = 1;

      function goToStep(step) {
        currentStep = step;
        vscode.postMessage({ type: 'goToStep', step: step });
      }

      function finishOnboarding() {
        vscode.postMessage({ type: 'finished' });
      }

      window.addEventListener('message', event => {
        const message = event.data;

        // replace screen content when extension sends a new step
        if (message.type === 'renderStep') {
          document.getElementById('screen').innerHTML = message.html;

          // welcome screen — start progress bar after fade-ins complete, then auto-advance
          if (message.step === 1) {
            const READING_TIME_MS = 8000;
            const bar = document.getElementById('welcome-progress-bar');
            setTimeout(() => {
              if (bar) {
                bar.style.transition = 'width ' + (READING_TIME_MS / 1000) + 's linear';
                bar.style.width = '0%';
              }
              setTimeout(() => goToStep(2), READING_TIME_MS);
            }, 18000);
          }

            if (message.step === 7) {
            const REDO_WINDOW_MS = 14000;

            // start depleting the redo bar after the last row appears at 10.5s
            const redoBar = document.getElementById('redo-progress-bar');
            setTimeout(() => {
              if (redoBar) {
                redoBar.style.transition = 'width ' + (REDO_WINDOW_MS / 1000) + 's linear';
                redoBar.style.width = '0%';
              }
              // fade out header, redo hint and buttons all together when bar finishes
              setTimeout(() => {
                const header = document.getElementById('cmd-header');
                const buttons = document.getElementById('cmd-buttons');
                const redoHint = document.getElementById('redo-hint');
                if (header) header.classList.add('fade-out');
                if (buttons) buttons.classList.add('fade-out');
                if (redoHint) redoHint.classList.add('fade-out');
              }, REDO_WINDOW_MS);
            }, 11000);
          }
        }     

        // correct breath detected — turn circle green, show countdown, then auto-advance
        if (message.type === 'breathPass') {
          const circle = document.getElementById('breath-circle');
          const feedback = document.getElementById('feedback-msg');
          const rings = document.querySelectorAll('.ring');
          const breathVisual = document.querySelector('.breath-visual');

          if (circle) {
            circle.classList.remove('state-fail');
            circle.classList.add('state-pass');
          }
          rings.forEach(r => {
            r.classList.remove('state-fail');
            r.classList.add('state-pass');
          });

          // fade out the breath visual after 2 seconds
          setTimeout(() => {
            if (breathVisual) {
              breathVisual.style.opacity = '0';
              breathVisual.style.transition = 'opacity 0.5s ease';
            }
          }, 2000);

          // countdown message then advance to next step
          let countdown = 4;
          const buildMessage = () => message.confidence
            ? 'Great job! ' + Math.round(message.confidence * 100) + '% confidence — moving on in ' + countdown + '...'
            : 'Great job! Moving on in ' + countdown + '...';

          if (feedback) {
            feedback.textContent = buildMessage();
            feedback.className = 'feedback-msg state-pass';
          }

          const countdownInterval = setInterval(() => {
            countdown--;
            if (countdown <= 0) {
              clearInterval(countdownInterval);
              goToStep(currentStep === 6 ? 7 : currentStep + 1);
            } else {
              const feedbackEl = document.getElementById('feedback-msg');
              if (feedbackEl) feedbackEl.textContent = buildMessage();
            }
          }, 1000);
        }

        // wrong breath detected — turn circle red
        if (message.type === 'breathFail') {
          const circle = document.getElementById('breath-circle');
          const feedback = document.getElementById('feedback-msg');
          const rings = document.querySelectorAll('.ring');
          if (circle) {
            circle.classList.remove('state-pass');
            circle.classList.add('state-fail');
          }
          rings.forEach(r => {
            r.classList.remove('state-pass');
            r.classList.add('state-fail');
          });
          if (feedback) {
            feedback.textContent = "Let's try that again";
            feedback.className = 'feedback-msg state-fail';
          }
        }

        // any breath detected during coding — pulse the border glow
        if (message.type === 'breathActive') {
          document.body.classList.add('breath-active');
          document.body.classList.remove('breath-idle');
          setTimeout(() => {
            document.body.classList.remove('breath-active');
            document.body.classList.add('breath-idle');
          }, 1000);
        }
      });

      // signal to extension that webview is ready to receive the first screen
      vscode.postMessage({ type: 'ready' });
    </script>
  </body>
  </html>`;
}