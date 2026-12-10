# Accessibility (target: WCAG 2.2 AA)

Automated: `frontend/e2e/a11y.spec.ts` runs axe-core in the **dark theme (English and Hindi) and the light theme** (tags wcag2a, wcag2aa, wcag21a, wcag21aa, wcag22aa) on **every page in English and Hindi**: zero violations.
It also checks the skip link, landmarks, and that no page scrolls horizontally at 390 px.

What is implemented
- Skip link, `main`/`nav`/`header`/`footer` landmarks, one `h1` per page, labelled form controls, `lang` switches to `hi`.
- Contrast: text #F5F5F5 and muted #9A9A9A on #050505/#0D0D0D (>= 4.5:1); status colours are used with icons and text.
- **No status relies on colour alone**: every pill, meter and badge pairs an icon with a text label (unit-tested).
- Visible focus rings (2 px) on everything keyboard-reachable; scrollable regions are focusable with labels.
- `aria-live` on the run-status chip and on the 6-step pipeline stepper; `role="meter"` on limit meters with `aria-valuetext`.
- Keyboard-operable tabs (arrow keys, Home/End), native `<dialog>` modals and drawer (focus trap, Esc).
- **A text equivalent for every chart**: price chart, stress-test chart, reliability diagram and limit meters each have a collapsible data table.
- `prefers-reduced-motion` disables animation. Layout works from 390 px to 1440 px.
- Hindi toggle swaps the headline, thesis/explanation and disclaimer; "Listen" uses the browser's `speechSynthesis` with an `hi-IN` or `en-IN` voice and tells the user when none is installed.

- The Sigi help panel is a labelled dialog with a live-region log, a labelled input, Escape to close and keyboard-reachable actions; the mascot is decorative (`aria-hidden`). It is covered by the same axe run on every page.

Not yet done: a manual screen-reader pass (NVDA/VoiceOver) and a native-speaker review of the Hindi copy.
