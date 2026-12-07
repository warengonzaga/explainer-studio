# Explainer Studio agent notes

- Keep the product usable from Codex and Claude Code chat. Explainer Studio is an agent plugin for Codex and Claude Code. It owns explainer workflow, guidance, avatar-pack interpretation, and original avatar assets. AIVEE is its required generic editor and sole owner of the AIVEE home, project folders, registered media, timelines, and renders. Studio asks AIVEE to create workspaces/projects, stores its own workflow files in the returned `studio-data/explainer` namespace, selects avatar packs from the AIVEE Library, and passes media paths to AIVEE for registration and editing.
- Keep implementation and assets original. Do not copy scripts, artwork, fonts, templates, or example films from other projects.
- Do not write credentials to project files, the creator profile, logs, or command arguments. Provider voice generation uses the connected capabilities of the active chat host; Studio does not collect provider API keys.
- Preserve source narration and existing renders. New takes go into a new project; commands must refuse to overwrite user output.
- Treat the narration as the timing source. Script and storyboard review gates must be visible in chat before a final render.
- Follow `skills/create-explainer/references/motion-quality.md` for the approved visual quality baseline. Author expressive motion in an editable AIVEE composition and review actual encoded transitions. Keep video composition and rendering in AIVEE.
- Use the bundled original presenter, adaptable v6-inspired visual style, and avatar-anchored speech-bubble captions as the out-of-box creation defaults. Keep the 3D Waren replacement pack and custom packs optional.
- Recommend Astra in Codex and Opus in Claude Code for best creative results; Sol and Sonnet are the respective minimum recommendations. Model selection belongs to the user's chat environment.
- Use the global Clean Commit and Clean Flow rules provided by the user. Run the CLI smoke test, skill-reference checks, and available Codex/Claude plugin validators before sharing changes.

## Clean Flow

- Keep `main` stable and use `dev` for integration.
- Create short-lived `feature/*`, `fix/*`, `docs/*`, `chore/*`, `test/*`, or `refactor/*` branches from `dev`.
- Open feature pull requests against `dev` and squash merge them.
- Promote stable `dev` to `main` with a regular merge commit and a release title following Clean Commit.
- Do not commit directly to `main` or `dev`; delete feature branches after merge.
- Apply only existing repository labels to pull requests.
- Use Clean Commit naming for issue titles: `<emoji> <type> (<scope>): <description>` when a scope fits. Use the matching emoji and lowercase Clean Commit type, present-tense lowercase description, no final period, and keep titles under 72 characters when practical. Use `📦 new` for new capabilities and `🔧 update` for changes or bug fixes.

## Release workflow

- `.github/workflows/release.yml` runs only on pushes to `main` after a `dev` to `main` release merge.
- Pin `actions/checkout` and `wgtechlabs/release-build-flow-action` by full commit SHA, with the release tag in a trailing comment. Keep the Release Build Flow Action's `main-branch` input aligned with the production branch.
- The action may update `CHANGELOG.md`, `pyproject.toml`, tags, and GitHub Releases. It does not rewrite plugin manifests. Review its permissions and configuration before changing them.
