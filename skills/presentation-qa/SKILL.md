---
name: presentation-qa
description: Review untimed visual drafts, explainer storyboards, and rendered previews for audience-facing clarity, readability, composition, and purposeful motion. Use before storyboard approval and after preview rendering; keep technical media checks separate.
---

# Presentation QA

Review the actual storyboard frames and rendered preview for the intended audience and delivery format. Give specific, evidence-based recommendations while preserving the creator's theme and choices. Do not impose a house style or a fixed scene template.

## Preliminary visual draft — before narration

When the creator requests the optional pre-narration review, inspect its representative stills as untimed concept frames. Check focal point, composition, crop, and whether the proposed visual supports the approved script at phone size. Do not claim that captions, motion, duration, narration sync, or the final platform safe area have passed; those need the timed storyboard or rendered preview. Keep this review separate from storyboard approval and do not create delivery findings for a draft the creator skips.

## Storyboard review — before approval

Inspect representative key frames at the size and orientation viewers will use. If no frame or concrete visual is available, say which part cannot be verified; do not infer that it passes from a text description.

- Check that the opening earns attention and each scene has one clear focal point.
- Check that the visual explains or proves the spoken idea, and that essential labels, numbers, and evidence are readable at phone size for portrait work.
- Check contrast, alignment, spacing, hierarchy, and consistent placement across adjacent scenes without forcing them into identical layouts.
- Leave enough clear space for the presenter, face, captions, graphic, and platform controls. Check portrait safe areas against the intended platform guide.
- Check that planned movement directs attention and supports the narration rather than distracting from it.
- Check that the presenter points and looks at the explanatory graphic. Content above or below uses an up or down pose. The presenter does not point or look at their own speech bubble.

Report findings in chat before asking whether the user approves the storyboard. Never run `approve` or claim the storyboard is approved.

## Preview review — after storyboard approval

Inspect the rendered preview, contact sheet, and representative frames at the hook, scene changes, and any flagged moments. Sample actual motion around important transitions instead of relying on stills alone.

- Check composition in motion, visual continuity, readable proof and labels, caption placement, and presenter overlap.
- Check caption and lip-sync timing against narration, and whether speech remains intelligible over music or sound effects.
- Check that transitions support the explanation and that motion does not hide or rush important information.
- For portrait and landscape cuts, assess each cut at its own viewing size and intended platform bounds.

Use `explainer check` and AIVEE QA outputs as technical evidence. Do not repeat their media, sync, flicker, or bounds analysis. A green technical check does not establish that the presentation is clear or readable. Keep any technical failure distinct from editorial advice.

## Findings format

Give each finding a stable ID (`F-01`, `F-02`, …) and keep it when the finding is rechecked. Record the reviewed artifact revision (storyboard revision/hash when available, otherwise the dated board or render identifier) so a later inspection can be tied to the exact material. For each issue, report:

`ID | artifact revision | scene/frame/time | severity (high, medium, low) | type (technical or editorial) | original visible or audible evidence | specific fix | status (open, resolved, limitation)`

On recheck, append a dated entry to the same finding rather than replacing its original evidence:

`recheck date | revised artifact actually inspected (board/preview/final path or identifier) | affected timestamp and adjacent transition inspected | observed result | outcome (open, resolved, limitation)`

Keep a finding **open** when a still or corrected board looks fixed but the corresponding motion has not been checked, or the problem remains in any inspected version. A preview recheck records progress but does not resolve a finding. Mark it **resolved** only after inspecting the revised board and the actual delivered encode at the affected moment; record the exact file and timestamp. Mark **limitation** only when the creator accepts a specific remaining issue. Inspect the affected moment and nearby entrance, hold, or exit as appropriate. Use `stills <project> --video <delivered-file> --at <times> --sheet --json` to capture exact frames from the intended output, then play that file through the transition. Recheck phone-size space, bubble stability, crop, label legibility, and VO clarity where affected. The creator decides whether to accept the limitation or approve delivery.

Tie every recommendation to what is visible or audible. List automated failures separately from editorial recommendations. If no issues are found, state which materials and moments were inspected and note any unavailable evidence.

### Examples: technical checks pass, presentation needs revision

- `Portrait, scene 2, 00:08 | high | editorial | explainer check passes, but the proof chart is cropped at the right edge and its labels are too small to read on a phone | reframe the chart inside the portrait safe area and enlarge the two labels before asking for storyboard reapproval.`
- `Landscape, scene 4, 00:21 | medium | editorial | explainer check passes, but the evidence callout and two simultaneous caption lines compete for the same center area | move the callout beside the diagram and sequence the caption phrases across the narration beat.`

The user alone decides whether to revise, approve the storyboard, or accept the final render. Never approve a storyboard or final render automatically.
