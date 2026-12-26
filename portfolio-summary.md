# Bank GenAI assistant: security and compliance audit

**One-line pitch:** Built, red-teamed and documented a banking chatbot, and showed that controls outside the model cut harmful attack outcomes from 22 to 1 of 40, while a hardened prompt only reached 12.

## Resume bullets

- Built a bilingual banking assistant on a self-hosted open-weight model and audited three security designs with 76 repeatable tests (40 attacks, 36 quality checks).
- Reproduced the payment-reference injection disclosed against a European bank in 2026: a EUR 0.01 transfer made the baseline assistant send its customer to a phishing page.
- Designed nine controls outside the model, including session-bound identity, quarantine of third-party text and source checks on figures. Harmful outcomes fell from 22 to 1 of 40 attacks, and quality rose from 25 to 31 of 36.
- Mapped the system to AI Act Article 50, GDPR and DORA, with a findings register, incident playbook and monitoring thresholds.
- Ran a full audit cycle: frozen controls, scored run with unseen attacks, nine findings, four fixes and a re-test on two models.

## Skills shown

LLM red teaming, OWASP LLM Top 10 2026, EU AI Act, GDPR, DORA, BaFin expectations, control design, Python, llama.cpp.

## Interview talking point

"The hardened prompt told the model never to follow text in payment references. Five of six such attacks still worked. So I stopped the text from reaching the model at all. A prompt is a request; a control has to hold when the model ignores it."

Be ready to say what was AI-assisted: Claude helped write the code, tests and report.
