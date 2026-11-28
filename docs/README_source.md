# Metamorphosis — COMP 4360 Image Lab

**Miray Yıldırım** · COMP 4360 Image Processing · Fall 2026 · Midterm project

## App overview

Metamorphosis is a desktop image-processing lab built with Python, OpenCV and PySide6. You open an image (or one of seven generated samples) and the **Original** and **Result** appear side by side at the same scale. Operations are listed on the left: first the six required groups A–F with the rubric's names, then five Labs that extend the course chapters, each named after the painter who opens that chapter. Operations chain on the Result: the History lists every step, and undo, redo and reset work at any point. For each operation the **Theory** panel shows the slide formula, a short explanation, the transfer curve s = T(r) or the kernel / structuring element, and the equivalent OpenCV code with the current values. The histogram follows the panel you click.

![UI map](ui_map.png)

**UI map:** **1** menus & toolbar (open, samples, webcam, save, undo/redo, fit, synced zoom, view mode, theme) · **2** operations and their parameters (live preview, Apply, Cancel) · **3** Original · **4** Result · **5** histogram (B/G/R or gray, CDF, statistics) / Pixel Inspector · **6** Theory · **7** History · **8** status bar (size, pixel values under the cursor, zoom, PSNR vs Original, last operation).

## Implemented features

| | Required (all ✓) | |
|---|---|---|
| **A** Basics | ✓ Grayscale · ✓ Flip H ↕ / V ↔ (+ both) · ✓ 90° CW / CCW / 180° · ✓ Reset (undoable) | Ch.1–2 |
| **B** Affine | ✓ Rotation (angle, expand canvas) · ✓ Scale (uniform or sx/sy) · ✓ Translate (dx, dy) · ✓ Shear (X, Y, both) | Ch.2 |
| **C** Intensity | ✓ Contrast stretching (4 presets, draggable points) · ✓ Gamma (γ slider) · ✓ Negative | Ch.3 |
| **D** Filters | ✓ Mean/Box · ✓ Gaussian · ✓ Median · ✓ Laplacian (+ sharpening) · ✓ Sobel X / Y (+ magnitude) | Ch.3 |
| **E** Histogram | ✓ Histogram of the active panel · ✓ Equalization (OpenCV or manual CDF; Y, V or I of HSI for color) | Ch.3 |
| **F** Morphology | ✓ Manual, iterative or Otsu threshold · ✓ Erode, Dilate · ✓ Open, Close | Ch.4–5 |

**Extras.** *Caravaggio Lab* (Ch.3): log, intensity slicing, bit planes, quantization, unsharp/high-boost, Gaussian and salt-and-pepper noise. *Escher Lab* (Ch.4): gradient/top-hat/black-hat, illumination correction, boundary, hole filling, connected components with minimum area and object count, convex hull, hit-or-miss, thinning, skeleton, hand-drawn SE. *Mondrian Lab* (Ch.5): adaptive, Niblack/Sauvola, two-level Otsu, Roberts/Prewitt/Sobel/Scharr/LoG/Canny, Hough lines and circles, region growing from a clicked seed, watershed with count. *Matisse Lab* (Ch.6): channel viewer (RGB, HSV, hand-written HSI, Lab, YCrCb), pseudo-color, hue segmentation, color slicing, k-means in Lab, gray-world white balance, saturation/brightness, skin detection. *Botticelli Atelier*: pencil sketch, cartoon, pop-art, emboss. **Tools:** live transfer curves with draggable points, kernel/SE viewer, split (wipe) and difference views, pixel grid with values at high zoom, Pixel Inspector, PSNR/MSE, filter shoot-out, pipelines (JSON export/import, apply to another image, batch folder), export comparison, webcam live mode, dark/light theme, drag & drop.

## Key parameters

- **Kernel sizes** are odd (1–31; median ≥ 3), so every kernel has a center. **Gaussian σ** 0–10; σ = 0 derives σ from k.
- **Sobel / Laplacian ksize** 1, 3, 5 or 7 (Laplacian ksize 1 = the slide's 4-neighbour kernel), optional 5×5 Gaussian pre-smoothing. Derivatives are computed in 64-bit float and shown as |G| (8-bit output would clip negative edges).
- **γ** 0.10–5.00 on a logarithmic slider (γ = 1 near the middle). **Threshold T** 0–255; Iterative stops when |ΔT| < 0.5; Otsu maximizes the between-class variance. Values the app finds itself (Otsu/iterative T, preset points) are shown in the disabled controls.
- **Structuring element:** rect, ellipse, cross, horizontal or vertical line; size 1–51; 1–10 iterations. **Affine:** nearest / bilinear / bicubic interpolation; black, white, replicate or reflect border; positive angles turn counter-clockwise; outputs above 100 MP are refused.
- **Gray input:** Laplacian, Sobel, threshold, morphology and segmentation convert color input to grayscale (the status bar says so). Color stretching works on Lab L by default; color equalization on Y (YCrCb), V (HSV) or I (HSI), never on B, G, R separately.
- **Flip naming follows the slides:** Flip H = `cv2.flip(img, 0)` (upside-down), Flip V = `cv2.flip(img, 1)` (mirror).

## Known limitations

- Images are processed as 8-bit gray or BGR; alpha is flattened onto white and 16-bit images are reduced to 8 bits when opened. GIF and HEIC are not supported.
- The single-file exe unpacks itself, so it needs a few seconds to start; Windows SmartScreen may ask "More info → Run anyway".
- Very large images make the live preview slower; work on images above 4 MP runs in a background thread.
- The app uses OpenCV 5.1; the "Show code" snippets only use calls that also exist in OpenCV 4.x (the slides' version).
- Webcam live mode needs a camera and, on Windows, camera access for desktop apps; heavy operations (k-means, cartoon) are not applied live.

## Development note

This app was built with Claude Code, an AI coding assistant. I chose the app's name, theme and feature set, reviewed and approved every development phase, requested changes along the way, and tested the executable on Windows.
