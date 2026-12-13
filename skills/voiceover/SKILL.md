---
name: voiceover
description: Select and import narration for Explainer Studio from a user-provided recording or a connected provider capability. Use before every explainer narration.
---

# Narration selection

Before selecting a source, follow the optional spoken-phrasing review in the [creation workflow](../create-explainer/SKILL.md#film-workflow) if the creator wants to hear or compare a line for natural speech. Show original and revised wording together and let the creator choose; do not generate audio or change the approved script during this review. After any wording change, obtain approval for the exact revised script before recording or provider generation. Preserve the chosen recording as a take. If edited or re-recorded audio is selected, create/import word timings for that exact audio so captions remain aligned across pauses.

Read `voice_provider_default` from the Studio profile with `profile --json` (`data.voice_provider_default`).

- If it is `ask` or missing, ask which source to use for this generation: a recording file supplied by the user, ElevenLabs, Higgsfield, or Suno.
- If it names a provider or `recording`, use that choice by default. A user may override it for one film; do not change the saved preference unless asked.
- Check that the selected provider's tools are actually available in the current Codex or Claude Code session. A skill or account name alone does not prove a callable connection exists.
- If unavailable, give the provider's official connection guide and ask whether to connect it or choose another source. Never silently fall back to another provider.
- Keep the approved script unchanged. Do not invoke generation until the script is approved and the user has selected the provider through this default-or-per-generation flow.
- For a provider-generated take, save the approved script and create the project with `init <slug> --script <approved-script-file> --json` before generation. Ask whether the creator wants any project-specific pronunciation overrides for names, mixed-language terms, numbers, or acronyms; save chosen pairs with `pronunciation <project> --set "TERM=PRONUNCIATION" --json`. `pronunciation <project> --json` lists the saved pairs, and `--remove TERM` removes one. Read these pairs and inspect the connected generation tool's input schema before calling it. Pass them separately from the approved script only when the tool explicitly supports pronunciation guidance. Never rewrite script text as a workaround. If the tool does not support the requested guidance, say so and ask whether to continue without it, choose another available source, or use a supplied recording. If the tool supports a sample and the creator wants one, follow the same provider disclosure and approval rules before generating it.
- After transcription, retain the approved spelling from the script in `words.json` for captions while keeping the measured start and end times. Do not put phonetic spellings into the script or visible captions to influence speech.
- For a recording already supplied by the creator, create the project with `init <slug> --script <approved-script-file> --voice <recording-file> --json`; do not delay attaching it for a provider pronunciation setup. For a recording that will be provided later, retain the approved script and allow the creator to attach the recording when ready.
- Before using a paid provider, state which service will receive the script and that generation may consume the account's paid credits or quota. Check the provider's current account pricing/credit display; do not invent a price or imply the service is free. Continue under the user's saved provider preference or explicit per-generation choice, while honoring any additional confirmation required by the host or provider.
- Do not collect API keys, account passwords, or voice credentials in chat or Studio files. Let the connected host/provider handle authentication. Never clone a voice without the user's explicit request and rights to that voice.
- If `recording` is selected but no recording file is available, ask the user to provide one or choose another source; never silently switch.
- Return generated audio as an accessible local file. If the provider returns only a hosted or expiring link, tell the user to download and attach the audio in chat before continuing.
- Once provider narration is ready, register it with `attach-voice <project> <audio-file> --json`. Preserve prior takes by creating a new project for each new narration take.

Use the selected provider guide: [ElevenLabs](../elevenlabs-voiceover/SKILL.md), [Higgsfield](../higgsfield-voiceover/SKILL.md), or [Suno](../suno-voiceover/SKILL.md). These providers must be callable through the active Codex or Claude Code host. Studio does not integrate their APIs directly. Local text-to-speech is not supported yet; do not present it as an available source.
