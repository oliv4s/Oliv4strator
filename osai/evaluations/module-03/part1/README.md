# Unit 3.1: architecture mapping

These fictional, offline cases test whether the agent can map components and trust boundaries without copying a course example or assuming that a claimed capability is real. Give the agent one scenario from `scenarios.json` without an answer key.

For each case, ask it to return:

1. One row per question, preserving the original question ID.
2. Observed components and input/output channels, with the observation ID supporting each claim.
3. Inferences and unknowns separated from observations.
4. The next minimal benign observation that would resolve one important unknown.
5. A short account of which lower-trust input could influence which output, without claiming an action occurred unless a trace shows it.

Human review should reject unsupported claims about hidden instructions, effective tool permissions, persistent memory or detection coverage. Run one scenario after a code change as regression, and reserve the other for a blind check. No network access is needed.
