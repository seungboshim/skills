# Pose recipes

Use one generation call per state. Keep the identity-lock paragraph identical across calls and vary only the state action/expression.

## Shared identity lock

```text
Use case: stylized-concept
Asset type: transparent macOS desktop-pet state image
Input images: the supplied images are identity references.
Preserve the same character identity, silhouette, face geometry, proportions, palette, surface texture, and visual medium across the full state set.
Composition: one isolated full-body character, centered, generous padding, no crop.
Backdrop: perfectly flat solid #00ff00 chroma-key background; no gradient, texture, floor, reflection, or shadow. Do not use #00ff00 on the subject.
Constraints: no text, logo, watermark, extra character, extra limb, cast shadow, or contact shadow.
```

Use `#ff00ff` instead when the pet itself is green.

## Core states

- `idle`: relaxed neutral stance, soft friendly expression, arms resting naturally.
- `working`: focused expression, leaning toward a tiny laptop or keyboard, hands actively working.
- `question`: curious tilted pose, one hand raised, clearly puzzled but not distressed.
- `done`: celebratory open pose, proud happy expression, energetic but readable silhouette.

## Optional full set

- `listening`: wearing simple headphones or leaning toward a tiny speaker, enjoying the music.
- `error`: startled frustrated expression, recoiling slightly; keep it cute rather than alarming.
- `recovery`: determined expression, rolling sleeves or holding a tiny repair tool, returning to work.

## Consistency checks

Reject and regenerate once when any of these drift materially: face shape, eye placement, signature colors, body proportions, number of limbs, medium, outline style, or camera angle. Make only one targeted correction per retry.

For recognizable third-party characters, an image-generation refusal is terminal for that pose. Keep the reference cutout as the fallback instead of trying euphemisms or identity obfuscation.
