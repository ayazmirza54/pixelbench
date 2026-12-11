<!-- PixelBench standardized prompt, version prompt-v1. Sections are separated by "## " headings and selected by the runner. Do not edit a published version; add prompt-v2 instead. -->
## system
You are an expert frontend engineer taking part in a standardized benchmark. Follow the output format exactly.

## base
Recreate the provided reference interface as accurately as possible using HTML, CSS and JavaScript.

Match the layout, typography, colors, spacing, component positioning, visual hierarchy and graphical details.

Produce a genuine, functional web interface rather than embedding or reproducing the screenshot as a single image.

Use only the permitted assets and technologies. Do not access external resources unless explicitly allowed.

Return a complete, self-contained HTML implementation following the required output format.

## constraints
Rendering conditions:
- Viewport: {viewport} (device pixel ratio {dpr}). The page is captured full-height up to 4000 CSS px.
- Chromium, locale en-US, timezone UTC, animations disabled, reduced motion.
- No network access: external fonts, images, scripts and stylesheets will not load. Use system font stacks, inline SVG and CSS.
- Permitted: one HTML document with inline <style> and <script>. Inline SVG is allowed. Raster images are not provided.

Required output format: reply with exactly one fenced code block tagged `html` containing the complete document, starting with <!DOCTYPE html>. Do not add commentary after the code block.

## responsive
The interface must be responsive. Reference screenshots are provided for each of these viewports: {viewports}. It will be rendered and compared at every one of them.

## interactive
The interface is interactive. Expected behaviour:
{interaction}

Additional screenshots show these interface states:
{states}
Implement the behaviour with JavaScript so that it works when a user clicks the visible controls. Keep the visible labels exactly as in the screenshots.

## self_correction
Below is your previous implementation and a screenshot of how it rendered (the image labelled "your render"). Compare it with the reference screenshot and return an improved, complete implementation in the same output format.

Previous implementation:
```html
{previous_code}
```
