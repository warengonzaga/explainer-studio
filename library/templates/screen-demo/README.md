# Screen demo

Use this neutral starter to explain a real interface using a still or short screen capture supplied by the creator. Its labels are editable placeholders; replace them with wording and states confirmed by the source. A loading, progress, review, or completion state is only shown when the supplied capture supports it.

## Add and attach

1. Add the starter to a reviewed storyboard scene with `explainer add-template <project> screen-demo --scene <number> --set screen-title="..." --set state-progress="..." --json`.
2. Copy the supplied still into `compositions/scenes/screen-demo/screen.png`. Studio keeps the original file unchanged; the scene uses its own copy.
3. For a short clip, copy it into that folder as `screen.mp4`, then edit `index.html`: replace the `img#capture-still` element with a video element pointing to `screen.mp4`. The starter syncs the video position to its paused scene timeline. Use a local file with a supported browser codec.
4. Edit the timeline's `beats` values to match the storyboard scene. Times are fractions of that scene's duration, so state order, reveal times, and holds can follow the supplied workflow.
5. Edit `--target-x` and `--target-y` in the capture style as normalized percentages from 0 to 100. Set the pointer cue time in `beats.target`.
6. Set the crop with `object-fit` and `object-position`. Add or reposition `.redaction` blocks using percentage `left`, `top`, `width`, and `height` relative to the capture. Redactions are opaque by default; keep them large enough to fully cover private details.
7. Review the actual preview at every state and transition, including while the capture moves. Verify that each label is accurate, the target stays on the intended control, and every redaction remains fully opaque and registered before approving the storyboard.

Keep the source capture and all related files in this scene folder so storyboard review hashes the complete composition. The source file is not cropped or redacted in place. Do not use this starter to recreate a named product's look or to claim a state the source does not show.
