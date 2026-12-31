// Local panel coordinates in metres. The diffusing lens sits under the
// topcoat, so it shares the curved normals, shadowing and specular lobe.
fn v4_bar(p: vec2f, half_size: vec2f) -> f32 {
    let d = abs(p) - half_size;
    return length(max(d, vec2f(0.0))) + min(0.0, max(d.x, d.y));
}

// Return stroke coverage and local spill. Shared by the visible surface,
// water mirror and overhead light cache. No screen-space decal.
fn v4_sample(panel: vec2f, pixel: f32) -> vec2f {
    // Millimetres, positive y down, origin at the centre of the word.
    let p = vec2f(panel.x, 1.61 - panel.y) * 1000.0;
    if (abs(p.y) > 62.0 || abs(p.x) > 246.0) { return vec2f(0.0); }
    let glyph = clamp(round(p.x / 89.0), -2.0, 2.0);
    let x = (p.x - glyph * 89.0) * 1.32;
    let y = p.y * 1.41;
    // Clipped outer tips and the tapered stem distinguish the letters
    // even when the whole word is only a few dozen pixels across.
    let width = 31.5;
    let tip = max(0.0, 0.52 * (-18.4 - y));
    let top = v4_bar(vec2f(x, y + 24.0), vec2f(width, 5.6));
    let mid = v4_bar(vec2f(x, y), vec2f(width, 5.6));
    let bottom = v4_bar(vec2f(x, y - 24.0), vec2f(width, 5.6));
    var d = top;
    if (glyph < -1.5) {
        let stem = v4_bar(vec2f(x, y - 4.0), vec2f(6.4 - 0.045 * y, 25.6));
        d = min(max(top, abs(x) - width + 0.68 * (y + 29.6)), stem);
    } else if (glyph < -0.5) {
        let cut = abs(x) - width + 0.68 * (y + 29.6);
        d = min(max(top, cut), min(max(mid, cut - 16.32), max(bottom, cut - 32.64)));
    } else if (glyph < 0.5) {
        let left = v4_bar(vec2f(x + 26.0, y + 12.0), vec2f(5.5, 14.0));
        let right = v4_bar(vec2f(x - 26.0, y - 12.0), vec2f(5.5, 14.0));
        d = min(min(top, bottom), min(mid, min(left, right)));
        d = max(d, max(-x - y, x + y) - 56.0);
    } else if (glyph < 1.5) {
        let vertical = v4_bar(vec2f(x + 25.7, y), vec2f(5.8, 29.6));
        d = max(min(vertical, bottom), x + 0.68 * (y - 18.4) - width);
    } else {
        let legs = v4_bar(vec2f(abs(x) - 25.8, y - 12.0), vec2f(5.7, 17.6));
        d = min(max(top, abs(x) - width + tip), min(mid, legs));
    }
    let aa = clamp(pixel * 690.0, 0.35, 18.0);
    let resolved = 1.0 - smoothstep(0.021, 0.043, pixel);
    let ink = 1.0 - smoothstep(-aa, aa, d);
    // Soften the scattered light independently of the crisp stroke.
    let edge = max(0.0, d);
    let spill = exp(-edge * edge * 0.010) * (1.0 - smoothstep(40., 58., abs(x)));
    return vec2f(ink, spill) * resolved;
}

// Integrate the actual pixel footprint when strokes approach a pixel.
// An oblique camera sees different horizontal and vertical footprints.
// Keep close details analytic and skip the extra taps outside the badge.
fn v4_lens(panel: vec2f, dx: vec2f, dy: vec2f) -> vec2f {
    let pixel = max(length(dx), length(dy));
    if (abs(panel.x) > 0.26 || abs(panel.y - 1.61) > 0.08 || pixel >= 0.043) {
        return vec2f(0.);
    }
    if (pixel < 0.0025) { return v4_sample(panel, pixel); }
    let a = 0.25 * (dx + dy);
    let b = 0.25 * (dx - dy);
    let width = pixel * 0.61;
    let samples = v4_sample(panel - a, width) + v4_sample(panel + a, width)
        + v4_sample(panel - b, width) + v4_sample(panel + b, width);
    // A single-pixel stroke otherwise loses most of its contrast when
    // the HDR image is filtered again at resolve. Compensate partial
    // coverage only, leaving close-ups and the spill radius untouched.
    let area = 0.25 * samples;
    let thin = smoothstep(0.003, 0.007, pixel) * (1.0 - smoothstep(0.017, 0.033, pixel));
    let ink = area.x + 0.56 * thin * area.x * (1.0 - area.x);
    return vec2f(ink, area.y) * (1.0 - smoothstep(0.021, 0.043, pixel));
}

fn v4_diffuse(base: vec3f, lens: vec2f) -> vec3f {
    return mix(base, vec3f(0.405, 0.043, 0.066), lens.x);
}

fn v4_light(lens: vec2f) -> vec3f {
    // The same lamp control as the map's backlit signs. Illuminate only
    // the red inserts, with a short scattering tail through the surround.
    let power = 0.038 + 1.85 * frame.sunlight.w;
    return vec3f(1., 0.009, 0.021) * power * (lens.x + 0.055 * lens.y);
}
