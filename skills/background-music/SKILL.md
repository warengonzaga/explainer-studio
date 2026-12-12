---
name: background-music
description: Plan, generate or import an optional instrumental bed for an Explainer Studio video, then mix it under narration with recorded rights metadata.
---

# Background music

Background music is optional and separate from timed sound effects. Skip it when the user wants narration only. Never add music to an existing project without asking; preserve the source track and use a new project for a new take.

## Plan and get approval

Use the film's approved topic, mood, runtime, and pacing to prepare a short instrumental brief. Include the intended duration, a few sound descriptors, instrumentation, energy changes, and exclusions. Keep narration intelligible: no vocals, no distracting lead, no sudden loud sections, and no artist imitation. Ask the user to approve the brief before generation.

Use Suno as the only built-in generation route. If this chat host exposes a callable Suno music-generation capability, tell the user before generation that it may spend account credits or quota and wait for approval. Request an instrumental track. Generation and downloading are separate steps; do not claim a track is ready to mix until an authorized download is available. If Suno is unavailable, give the user a paste-ready prompt and accept a user-supplied audio file without requiring a Suno account. Never obtain audio by recording or ripping a stream.

Example brief:

> Make a 60-second instrumental bed for a calm, curious science explainer. Warm plucked synth, soft pulse, and light percussion; begin sparse, add a gentle lift around the middle, and resolve quietly. No vocals, no prominent melody, no sharp impacts, and no abrupt ending. Keep it unobtrusive under speech.

The example is a starting point; adapt the mood and energy to the approved story and runtime.

## Review rights and import

Before import, audition the selected track and confirm its source, title, creation plan or license, usage limits, intended platforms/use, and any attribution requirement. Check the current provider terms and the license for that specific track; plan names alone do not establish that a particular file is cleared for the intended use. Suno's download and usage terms can change, so consult its [current terms](https://suno.com/terms), [rights guidance](https://help.suno.com/en/articles/9601601), and [download guidance](https://help.suno.com/en/articles/13876865) at creation time. A free or trial track must not be treated as a commercial soundtrack without checking its current restrictions. Do not assume a later subscription changes rights for earlier tracks.

Import the approved local audio file with:

```sh
explainer music-add <project> <audio-file> \
  --source "Suno" \
  --source-url "https://suno.com/song/..." \
  --license-or-plan "plan or license at creation" \
  --usage-limits "verified usage restrictions" \
  --intended-use "personal social video" \
  --attribution "required credit, or omit when none is required" \
  --title "Track title" --json
```

For a local file, use `--source "user-supplied"` and omit `--source-url`. The license or plan, usage limits, and intended use are required metadata; write `unknown` when they cannot be confirmed. `music-add` copies the audio into the project, preserves the source file, and records title, source, URL, license or plan, limits, intended use, and attribution in `studio-data/explainer/project.json`. It does not overwrite an existing bed. The recorded `rights_review` starts as `pending`; only pass `--rights-reviewed` after the user confirms that the specific track's terms cover the intended use. That records the user's confirmation, not a legal determination. Leave it pending when rights or intended use remain uncertain.

## Reuse a track from the local catalog

When a creator keeps a local catalog, search it by purpose with `music-catalog --purpose <tag> --json` (default `~/.explainer-studio/music-catalog.json`; use `--catalog <path>` for another location). Show matching purpose tags, source, terms, attribution, and whether the local audition file exists. Audition an available candidate at the returned `file` path before selecting it. If that path is missing, say so; an earlier project's imported copy remains self-contained. The catalog format and example are in [music-catalog-format.md](../../docs/music-catalog-format.md).

For the selected bed, call the existing `music-add` path with the returned file and its provenance, plus the new project's intended use. Confirm that intended use with the creator. Omit `--rights-reviewed` unless they explicitly confirm the specific track's recorded terms cover that use; otherwise the import correctly stays pending. Each project gets its own playable copy and its own rights-review state, so a moved or missing catalog source does not affect existing projects.

## Mix and review

The Studio render puts the music bed below narration, trims it to the film runtime, fades its ends, ducks it against the actual narration signal, and applies the existing AIVEE final-mix loudness and true-peak limits. It keeps the source track and previous renders. These defaults help the voice stay clear but do not replace listening to the encoded preview. Review the preview for speech intelligibility, abrupt cuts, masking, and clipping; adjust the track or omit it if the mix distracts from narration. Only the user approves the storyboard and final render.
