# Project safe-zone profiles

Explainer Studio stores an optional `safe_zone_profile` on the Studio project. Profiles use normalized frame coordinates from `0` to `1` and apply to scene placement, rendered avatar and caption regions, and sampled HTML compositions.

## Select or define a profile

Each format has a built-in default. View the active profile with:

```text
explainer safe-zones <project> --json
```

Select a built-in per project with `--profile vertical-social`, `--profile title-safe`, or `--profile full`. Reset to the format default with `--reset`.

A custom profile is a JSON file with this shape:

```json
{
  "version": 1,
  "name": "classroom-capture",
  "bounds": { "x": 0.06, "y": 0.08, "width": 0.88, "height": 0.78 },
  "protected": [
    { "id": "top-controls", "x": 0.06, "y": 0.0, "width": 0.88, "height": 0.07 }
  ]
}
```

Load it with `explainer safe-zones <project> --file <profile.json> --json`. Bounds and protected-region rectangles must have positive width and height and stay within the frame. Protected region IDs use lowercase letters, digits, and hyphens. A protected region marks an overlay area that visible content should avoid. Keep a copy of the profile JSON with project notes if the same rules will be reused.

## Check and review

`safe-check <project> --json` samples each attached HTML composition at 15 frames per second. It reports the scene, scene-relative timestamp, element, and violated region. `check <project> <preview-or-final.mp4> --json` applies the same profile to avatar and caption bounds, and includes the composition findings. The report names the active profile; custom geometry supplements AIVEE's built-in technical safe-zone QA.

Run these checks after editing the profile or a composition, and review the rendered preview across state changes and animation transitions. Automated rectangle checks cannot judge whether a label is truthful or whether all meaningful visual content is readable.
