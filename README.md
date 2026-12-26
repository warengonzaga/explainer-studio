![Explainer Studio — Make explainer videos from chat](https://ghrb.waren.build/render/banner?header=%21%5Bicon%20src%3D%22https%3A%2F%2Fraw.githubusercontent.com%2Fwarengonzaga%2Fexplainer-studio%2F3c4f7b0b9f34b5776c5fa0aac59de0558adb1467%2Fassets%2Fbrand%2Fmasters%2Fsymbol-dark-256.png%22%20w%3D%22125%25%22%5D%20Explainer%20Studio&subheader=Make%20explainer%20videos%20from%20chat&bg=211838-573DE5&color=F9F7FF&stats=false)

## 🎬 Overview

Explainer Studio is an agent plugin for creating narrated explainer videos from Codex or Claude Code. It guides the work from topic and script through narration timing, storyboard review, preview, and MP4 delivery. Studio owns the explainer workflow and original avatar assets. It depends on [AIVEE](https://github.com/warengonzaga/ai-video-editing-engine) for editable timeline composition and video rendering.

## ✨ Features

- Chat guided first run for brand, language, narration preference, and avatar.
- Use your own narration or connected ElevenLabs, Higgsfield, or Suno capabilities.
- Create and review word timed storyboards before rendering.
- Review storyboard and preview presentation quality with the standalone `presentation-qa` skill.
- Use custom per-scene HTML and GSAP compositions in Studio renders.
- Use the bundled Emo robot presenter or prepare a custom sprite pack.
- Start with the bundled presenter, a clean motion-graphics style, and phrase captions in a speech bubble beside the avatar.
- Compose scenes, avatar states, and narration in an editable AIVEE timeline.
- Optionally add a rights-tracked background music bed; Studio keeps it separate from narration and sound effects.
- Optionally render sound effects from an editable cue list as their own timed AIVEE audio track beside narration and music.
- Render landscape or portrait video through AIVEE and run basic media checks.
- Save each successful final render as a portable, native `.aivee` project and verify it by reopening it in a clean location.
- Keep prior narration and renders intact when creating a new take.

Supported narration sources are a recording file supplied by the user, or a connected ElevenLabs, Higgsfield, or Suno capability in Codex or Claude Code. Studio guides provider use but does not call their APIs directly or store provider credentials. Setup defaults to asking which source to use each time, or you can save a preferred source. Provider generation may consume paid credits; check the selected provider's account costs before generating. See the [voiceover skill](skills/voiceover/SKILL.md) and provider guides for setup. Local text-to-speech is not supported yet.

Rhubarb Lip Sync can provide phonetic mouth cues mapped to the five bundled mouth states. Closed-lip cues, including puckered W/UW/OW shapes, use the closed mouth. Without Rhubarb, mouth timing follows voice loudness at the project frame rate: the mouth opens on syllable peaks, closes in the valleys, and does not stay open for a long run. Automatic transcription requires its optional runtime.

For creative planning and animation authoring, our project recommendations are:

| Chat environment | Recommended for best results | Minimum recommended |
| --- | --- | --- |
| Codex | Astra | Sol |
| Claude Code | Opus | Sonnet |

Select the model in your chat environment. These recommendations guide creative work; rendering uses the locally installed AIVEE CLI. Every video still needs visual review.

Studio owns explainer pedagogy, narrative beats, storyboard and visual direction, caption copy, and creator review. AIVEE owns generic timeline editing, portable `.aivee` project I/O, audio and color processing, layout and render QA, and encoding. The installed engine's canonical skill/manual is `aivee guide`; discover actual installed capabilities with `aivee capabilities`. Studio references these engine entry points and does not duplicate their generic instructions. The visual quality baseline is a deliberately composed scene with readable artwork, narration-timed object movement, and coherent visual progression. By default, show short narration-synced phrases in a speech bubble beside the presenter, with its tail pointing toward the avatar; keep it clear of the main visual and Reels controls. AIVEE provides this as a configurable caption layout. See the [motion quality guide](skills/create-explainer/references/motion-quality.md) for authoring and review requirements.

The [`presentation-qa` skill](skills/presentation-qa/SKILL.md) reviews key storyboard frames before approval and rendered previews after storyboard approval. It reports visible evidence and specific fixes separately from automated media checks; only the creator approves a storyboard or final render. Its guidance adapts transferable hierarchy, readability, contrast, and purposeful motion ideas from [Clean Design](https://github.com/wgtechlabs/clean-design) and [Clean UI/UX](https://github.com/wgtechlabs/clean-ui-ux). Written for Explainer Studio by Waren Gonzaga / WG Technology Labs; those projects inspired the review principles, and their web-specific audits and plugins are not included.

For a reusable animated scene starter with timed signal movement, a counter, route change, and loop-back, see [`library/templates/reel-shot-plan`](library/templates/reel-shot-plan/README.md). It attaches to the existing storyboard approval and preview flow.

Generic starters for a hook, numbered steps, a before/after comparison, and a badge are in [`library/templates`](library/templates/README.md). `explainer templates` lists them. `explainer add-template <project> <starter> --scene <number>` fills the project theme, canvas, and that scene's duration, places the graphic clear of the avatar and captions, and attaches the scene. Use `--set key=value` for on-screen copy. Omit `--scene` and pass `--duration` to write the file without attaching it. The command does not replace an existing scene file.

Create a portrait project with `explainer init <project> --format reel`. This sets both the Studio project and AIVEE canvas to 1080 × 1920 at 30 fps. Rendering a Reel project automatically uses portrait placement and safe-zone checks; existing landscape projects can still opt in with `render --portrait`.

Sound effects are off until you opt in. `explainer sound-pack-install` writes a small synthesized pack (`whoosh`, `pop`, `click`, and `ding`) into `Sound Packs` beside the avatar packs in the AIVEE library. `explainer sfx-cues <project>` builds `sfx-cues.json` from storyboard and timeline events: scene changes and transitions become whooshes, element, badge, and step appearances become pops, and clicks or typing in a scene starter become clicks. Review and edit that cue list, then render with `render --sfx`. AIVEE places the cues on an independent `studio-sfx` audio track with their authored timeline positions, per-cue levels, fades, and optional voice sidechain ducking. `--duck-under-speech` and `--gain-cap-db` configure the native mix; no post-render SFX file replaces the timeline mix. The same choices can be saved on the project under `sfx` (`enabled`, `pack`, `duckUnderSpeech`, `gainCapDb`, `mapping`). `doctor` reports when the installed AIVEE is older than 0.3.0. `sound-pack-search` and `sound-pack-add` can pull a Creative Commons clip from Openverse into a pack and record its license and attribution. See the [sound pack format](docs/sound-pack-format.md).

Background music is optional and does not require a Suno account: a local audio file can be imported with `explainer music-add <project> <file> --source <name> --license-or-plan <value> --usage-limits <value> --intended-use <value>`. The command copies it into the project and records its title, source, license or plan, usage limits, intended use, and attribution in `studio-data/explainer/project.json`; rights review stays pending until the user confirms the specific track covers the intended use. Follow the [background music skill](skills/background-music/SKILL.md) for a Suno instrumental brief or connected generation, download, audition, rights review, and mix guidance. AIVEE trims the bed to the narration runtime, fades it in and out, ducks it under speech, and applies the existing final-mix loudness and true-peak limits. The original audio remains in place. Check the [current Suno terms](https://suno.com/terms) and track rights before using music in a public or monetized video.

Caption presets are saved once in the creator profile and applied by default to new and existing projects. The default uses bold white captions, a yellow keyword highlight, a soft shadow, and Bebas Neue for scene hooks. Set the caption font, keyword color, placement, or hook font with `setup --caption-font`, `--caption-keyword-color`, `--caption-x`, `--caption-y`, `--caption-width`, `--caption-height`, and `--hook-font`. Placement values are normalized from 0 to 1; portrait renders still enforce the Reels safe area. Studio warns when a configured font is missing or cannot be checked. Project and scene caption options can override the profile preset.

Portrait captions default to 32 px type, two words per line, six words per caption, and 22 px of padding. Landscape captions default to 48 px type, three words per line, and six words per caption. Either format can replace `fontSize`, `wordsPerLine`, `wordsPerCaption`, or `paddingPixels` on the project or scene `caption` object. AIVEE keeps a hyphenated word, such as `open-source`, on one line.

Keyword emphasis is on by default and needs AIVEE 0.3.0 or newer. Each scene may set `emphasis` to a list of words. A string is still read as one keyword. When `emphasis` is omitted, Studio picks the longest word in the headline, or in the scene body when the headline has no word of four or more characters. Equal lengths keep the earlier word. The picked word stays whole, including hyphens. An empty list adds no emphasis. The resting color is `caption.emphasisColor`, or the keyword highlight color when that is unset. Turn emphasis off with `setup --no-caption-emphasis`, or set `caption.keywordEmphasis` to false on the profile, project, or scene. `explainer doctor` names this requirement when the installed AIVEE is older.

## 🚀 Quick start

Requirements: Python 3.11+, Node.js 22+ with npm, FFmpeg, ffprobe, and Chrome or Edge. Studio uses npm's global AIVEE installation. When running from a source checkout, bootstrap Studio's managed Python environment:

```bash
python scripts/explainer.py bootstrap
```

`bootstrap --rhubarb` is optional. On x86_64 Linux and macOS it downloads Rhubarb Lip Sync 1.14.0 into the Studio home and later commands use that executable as `RHUBARB_PATH` unless you already set one. Other platforms can pass an existing binary with `setup --rhubarb-path`.

For normal use, install the plugin in Codex or Claude Code and invoke **Set up Explainer Studio**. Setup bootstraps Studio's Python dependencies, checks the machine, reuses a compatible global AIVEE CLI, or runs `npm install --global aivee@latest` when AIVEE is missing. The unscoped npm package currently publishes AIVEE 0.7.0; the owner-scoped name is hosted on GitHub Packages. AIVEE is shared globally with other Studios; Studio does not keep a private copy or silently replace an incompatible global installation. If an installed version is incompatible, update it with `npm install --global aivee@latest` and rerun setup. The default workspace is `~/AIVEE`; it contains `Studios/Explainer/Library/Avatar Packs` and `Studios/Explainer/Projects`. The starter profile defaults to the **Explainer Studio** brand, English, ask-before-generation voice selection, the bundled Emo robot avatar, and default colors. A Rhubarb executable is optional for phonetic mouth cues. Provider access is managed by the active Codex or Claude Code host and is not saved to the profile.

## Install and use in chat

### Codex

```text
codex plugin marketplace add warengonzaga/explainer-studio
codex plugin add explainer-studio@explainer-studio
```

Open a Codex chat with the plugin enabled and start with **Set up Explainer Studio** (or ask Codex to set it up). After setup, describe the video you want, for example: “Create a 60-second Reel explaining open source.” Codex guides you through the script, narration, storyboard approval, and render review in chat.

### Claude Code

In a Claude Code session, add the marketplace and install the plugin:

```text
/plugin marketplace add warengonzaga/explainer-studio
/plugin install explainer-studio@explainer-studio
```

Run `/explainer-studio:setup` for first-time setup. To make a video, run `/explainer-studio:create-explainer` or describe the video in chat and let the skill guide you through the workflow.

For local plugin development, Claude Code also supports `claude --plugin-dir <path-to-this-repo>`.

## 🎙️ Voice and avatars

Choose a narration recording file you provide, or a connected provider capability for ElevenLabs, Higgsfield, or Suno. Setup lets you save a preferred source or ask each time. Provider availability depends on the active Codex or Claude Code host; accounts and credits are managed by those services. Studio does not store provider API keys. Local text-to-speech is not supported yet. No voice clone is required.

Use the bundled **Emo** avatar by default, choose the **Waren** pack, or install your own sprite pack. Both bundled packs are in [`library/avatars`](library/avatars) and include MIT licenses. They use Avatar Pack Format v2, which requires up and down gaze and pointing frames alongside talking and emotion sprites. See the [avatar pack guide](skills/avatar/references/pack.md) for manifest and image requirements. Rendering and previews run locally.

## 🧭 Workflow

1. Choose a topic, audience, length, and language; review the script in chat.
2. Attach or generate narration, then transcribe it or import reviewed word timings.
3. Review the storyboard in chat. For a custom scene, author `compositions/scenes/<name>/index.html` in the AIVEE project and attach it with `scene-composition <project> <scene-number> compositions/scenes/<name>/index.html --json`; review and approve the updated storyboard.
4. Render a preview through AIVEE, request revisions, then render and inspect the final video. `check <project> <video>` reports ffprobe details, scans every encoded frame for one-frame A-B-A flashes, checks attached portrait compositions at 15 samples per second, and runs AIVEE region QA on the avatar and caption boxes. It also runs speech sync when faster-whisper is installed; otherwise run `sync-check` separately. AIVEE owns all composition and rendering.
5. Share the MP4 and AIVEE-owned project folder; the editable timeline, registered media, renders, and Studio workflow files are kept together in the project. Studio workflow files live under `studio-data/explainer/`.

`status <project>` reports whether voice, words, storyboard, approved, preview, and final are done, the path of each existing file, and the next safe command. Preview and final paths are the default files in `renders/` (`draft-engine.mp4`, `draft-portrait-engine.mp4`, `final-engine.mp4`, and `final-portrait-engine.mp4`).

`scene-composition <project> <scene-number> <html-path>` attaches a project-owned AIVEE HTML/GSAP composition to a storyboard scene. Keep the composition and its local assets in `compositions/scenes/<name>/`; it replaces that scene's `visual_cues` and renders on its narration timing under Studio's avatar and captions. The command records a hash of the scene folder and clears storyboard approval. Reattach and review the storyboard after changing any file in that folder. `templates` lists the bundled starters, and `add-template <project> <starter> --scene <number>` writes one into that folder before attaching it.

To continue an approved Studio avatar performance in a separate native AIVEE project, run `explainer export-avatar <studio-project> <aivee-project>`. Add `--scale 1.13` when the native scene needs larger sprite pixels than the Studio avatar box. Studio writes transparent pose/mouth/blink sprites, `timing.json`, `words.json`, and a narration copy under the target project's `studio-data/explainer/avatar-exports/`; it registers the narration and sprites with AIVEE. The command requires an approved storyboard and preserves the Studio canvas placement in `avatar_placement`. `sprite_scale` records the pixel multiplier.

`safe-check <project>` samples visible text and graphic bounds in every attached portrait HTML composition against the approved Reels safe area. `check <project> <video>` includes that composition check, scans decoded frames for isolated A-B-A flashes, and calls `aivee qa flicker` and `aivee qa safe-zone`. Those region checks use the same avatar box and caption placement as the render, scaled to the video width and height. A 9:16 frame uses the `vertical-social` preset. Other tall frames use `title-safe`. Wide frames use `full`, because the landscape avatar and caption sit in the outer margin. The JSON result includes `region_qa.pass`, the preset, and each AIVEE report. Region QA needs AIVEE 0.3.0 or newer. `explainer doctor` names the update command when the install is older. The checks do not replace watching the encoded video.

`stills <project> --at 0.6,4.9 --sheet` exports full-resolution PNGs at the requested seconds from the latest final render (or latest preview if no final exists). Pass `--video <path>` to choose a specific render, `--output <directory>` to choose a destination, and `--sheet` to add a timestamp-labeled contact sheet. Existing files are never overwritten.

`init <project> --theme-from <image...>` derives the new project's background, ink, and accent colors from one or more PNG, JPEG, or other Pillow-readable images. Transparent pixels are sampled over white. The palette is stored with the project and does not change the saved profile.

`transcribe <project> --model small --language en` creates word timings from narration. It uses the project's `studio-data/explainer/script.txt` as an optional recognition hint; pass `--script <path>` to use another text file. The script guides recognition but does not force words or timings to match it. Choose another faster-whisper model size with `--model` when accuracy or local compute needs differ.

Run `python scripts/explainer.py --help` for CLI commands. Projects preserve source media and never overwrite existing render outputs. Previous renders remain available for comparison; new takes use a separate project.

## JSON output

Add `--json` to a command to print one object on stdout. On `engine`, the flag may come before or after the engine arguments.

```json
{
  "ok": true,
  "command": "storyboard",
  "data": {"scenes": 4, "review_gate": "storyboard"},
  "next_steps": [],
  "error": null
}
```

`ok` is true when the command finished. `command` is the subcommand name. `data` is that command's result. `next_steps` lists shell-quoted commands that are safe to run now, and each one includes `--json`. `error` is null on success and a string when the command failed. A failed command still prints this object and exits non-zero. An unexpected error with `--json` prints the same object and exits 1, with no traceback. A usage error with `--json` prints the same object and exits 2.

`next_steps` never includes `init`, `approve`, `setup --avatar-pack`, or a final `render` (a render without `--preview`). Those wait for a chat review. `data.review_gate` is `storyboard` or `preview` while that review is open. A draft preview lists `contact-sheet` as its next step. `init` leaves `next_steps` empty when it did not receive a narration file (`data.voice_attached` is false). Without `--json`, commands print the same plain text as before, and errors go to stderr.

`status` uses the same object. `data.project` is the project path. `data.voice_attached` is true when the narration file is present. `data.stages` has `voice`, `words`, `storyboard`, `approved`, `preview`, and `final`. Each stage has `done` and `paths`. `paths` lists files that exist. The approved stage uses the storyboard file. While narration is missing, or a storyboard review is open, `next_steps` is empty. After approval, the next command is `check` when a final file exists, `contact-sheet` when only a preview exists (`review_gate` is `preview`), and `render --preview` when neither render exists.

## 🛠️ Development

```bash
python -m pip install -e ".[transcribe]"
python -m unittest discover -s tests -v
```

Releases follow Clean Flow: merge feature work into `dev`, then promote stable `dev` to `main`. A push to `main` runs the pinned [Release Build Flow Action](https://github.com/wgtechlabs/release-build-flow-action) (`v1.8.0`) to update the changelog, sync `pyproject.toml`, and publish a GitHub Release when the commit history calls for a version bump.

## 📋 Limitations

Studio guides story, narration timing, storyboard review, and explainer-specific assets; AIVEE handles editable timeline composition and rendering. Sound-effect mixing needs AIVEE 0.3.0 or later and stays off unless a render asks for it. It does not capture microphone audio or generate images inside the plugin. Automatic transcription downloads a model on first use. The five-state sample avatar groups related phonetic cues; a pack with dedicated Rhubarb A-H artwork can improve articulation detail. Full resolution renders depend on local CPU, memory, and FFmpeg performance.

## 📄 License

Explainer Studio is licensed under the [GNU General Public License v3.0 only](LICENSE). The avatar packs in [`library/avatars`](library/avatars) are separately licensed under MIT; each pack includes its own `LICENSE` file and manifest entry. Third-party tools, models, and media keep their own licenses and notices. AIVEE is an independent dependency and retains its MIT license.
