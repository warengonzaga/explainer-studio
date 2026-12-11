# Local music catalog

Studio can search a small, optional JSON index of reusable local music beds. By default, save it at `~/.explainer-studio/music-catalog.json` (or the directory set by `EXPLAINER_STUDIO_HOME`). You can keep it elsewhere and pass `--catalog <path>` to `music-catalog`. The catalog stores references to source files; each project import still makes its own copy.

Use `format_version: 1` and key each entry in `tracks` by a stable ID. Paths may be absolute or relative to the catalog file. Relative paths make a catalog and its source folder easy to move together.

```json
{
  "format_version": 1,
  "tracks": {
    "quiet-focus": {
      "purpose_tags": ["calm", "tutorial", "under-speech"],
      "file": "beds/quiet-focus.wav",
      "title": "Quiet Focus",
      "source": "synthetic studio sample",
      "license_or_plan": "synthetic fixture; verify terms before publication",
      "usage_limits": "synthetic test use",
      "attribution": "",
      "source_url": ""
    },
    "bright-reveal": {
      "purpose_tags": ["reveal", "upbeat"],
      "file": "beds/bright-reveal.wav",
      "title": "Bright Reveal",
      "source": "synthetic studio sample",
      "license_or_plan": "synthetic fixture; verify terms before publication",
      "usage_limits": "synthetic test use"
    }
  }
}
```

`purpose_tags`, `file`, `source`, `license_or_plan`, and `usage_limits` are required. `title`, `source_url`, and `attribution` are optional. `source_url`, when supplied, must use HTTPS. The catalog search checks the supported audio extension and reports if the source file is currently missing.

```sh
explainer music-catalog --purpose tutorial --json
explainer music-catalog --json
```

Use the returned local file path to audition a candidate, then import the chosen file into the target project through `music-add`, supplying that project's intended use and the catalog provenance. The imported copy and metadata are stored with that project; rights review remains `pending` by default. Only pass `--rights-reviewed` after the creator explicitly confirms the specific track's terms for that project's intended use. A catalog entry does not carry review approval between projects.
