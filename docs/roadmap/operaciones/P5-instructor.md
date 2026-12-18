# P5 · Optional instructor and adaptive learning

**Proposed owners** · Training, privacy and security teams. This phase depends on [P2](P2-formacion.md) and [P3](P3-web.md). It covers section 20.

`cyberforge/retired.py` marks the previous mentor as deprecated. Keep that decision in place until an architecture review approves a new integration. Exercise state and scoring must always work without an AI provider.

## Implemented without a provider

The browser labs use hints tied to unread commands and authored solution steps. The saved case studies offer three optional prompts in practice mode. Each is recorded with its timestamp and simulated minute. The server refuses requests for exam hints and withholds the reference sequence until submission. The debrief contrasts a competing cause with a second observation. Progress by competency suggests the next practice case. No model receives files, project data or decision text.

Run `python -m unittest discover -s tests -p test_inc1_operator_cases.py`. The suite checks all response strategies, cross-participant access, retries, pinned choices and hint timing. Instructor validation of the authored prompts and new provider integration are still open.

## Optional post-practice review

The deprecated mentor remains hidden. A separate question selector is disabled by default. Keep `CYBERFORGE_CASE_COACH` unset until the architecture and privacy reviewers approve the configured endpoint. In an isolated test environment, configure an explicitly tenant-allowed entry in `CYBERFORGE_AI_PROVIDERS_JSON` and set `CYBERFORGE_CASE_COACH=1`. Submit a practice case. Check the displayed competency, choose a provider, give one-time consent and select **Choose a reflection question**. Unset the flag and restart to remove the control.

The request contains one allowlisted competency and two predefined questions. The provider may return only a question identifier. No free text, identifiers, inventory, scores or answers are included. Invalid output, busy providers and timeouts select the local question. The selection is shown transiently and never changes the journal or assessment. Exams, abandoned runs, active runs and other users are denied. Provider operators can still observe the competency and request metadata. Verify their retention policy before enabling.

## Remaining work

1. Have specialists review explanations for the Windows, Oracle, Linux and network events in [P1](P1-operaciones.md). Link each hint to visible evidence and start with investigative questions.
2. Make assistance optional. Separate training from exams and withhold the solution during assessment. Record which help each participant requested and when.
3. Suggest alternative hypotheses, identify contradictions and recommend exercises based on recurring mistakes. Require human review and deterministic tests before adding generated scenarios.
4. Isolate permissions and context by tenant and session. Exclude local logs, secrets and imported files from model context. Treat log content as data that cannot change the exercise rules.

## Acceptance test

Repeat a case with AI disabled, with a working provider and with a provider timeout. Identical decisions must produce identical state and scores. Insert misleading text into a synthetic sample and demonstrate that it cannot change the rules or reveal the solution. An instructor and a privacy reviewer must validate the hints, check for data leakage and confirm that the recommendation is useful.
