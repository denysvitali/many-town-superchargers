// Local panel coordinates in metres. The lettering is pigment in the
// topcoat, so it shares the curved normals, shadowing and specular lobe.
fn v4_bar(p: vec2f, half_size: vec2f) -> f32 {
    let d = abs(p) - half_size;
    return max(d.x, d.y);
}

fn v4_ink(panel: vec2f, pixel: f32) -> f32 {
    // Millimetres, positive y down, origin at the centre of the word.
    let p = vec2f(panel.x, 1.594 - panel.y) * 1000.0;
    if (abs(p.y) > 62.0 || abs(p.x) > 246.0) { return 0.0; }
    let glyph = clamp(round(p.x / 88.0), -2.0, 2.0);
    let x = p.x - glyph * 88.0;
    let y = p.y;
    // Clipped outer tips and the tapered stem distinguish the letters
    // even when the whole word is only a few dozen pixels across.
    let width = 31.5;
    let tip = max(0.0, 4.6 - 0.55 * abs(y + 28.0));
    let top = v4_bar(vec2f(x, y + 24.0), vec2f(width, 5.6));
    let mid = v4_bar(vec2f(x, y), vec2f(width, 5.6));
    let bottom = v4_bar(vec2f(x, y - 24.0), vec2f(width, 5.6));
    var d = top;
    if (glyph < -1.5) {
        let stem = v4_bar(vec2f(x, y - 4.0), vec2f(6.4 - 0.045 * y, 25.6));
        d = min(max(top, abs(x) - width + 0.68 * (y + 29.6)), stem);
    } else if (glyph < -0.5) {
        d = max(min(top, min(mid, bottom)), abs(x) - width + 0.68 * (5.6 + y - 24.0 * round(y / 24.0)));
    } else if (glyph < 0.5) {
        let left = v4_bar(vec2f(x + 26.0, y + 12.0), vec2f(5.5, 14.0));
        let right = v4_bar(vec2f(x - 26.0, y - 12.0), vec2f(5.5, 14.0));
        d = min(min(top, bottom), min(mid, min(left, right)));
        d = max(d, max(-x - y, x + y) - 56.0);
    } else if (glyph < 1.5) {
        let vertical = v4_bar(vec2f(x + 23.0, y), vec2f(5.8, 29.6));
        d = max(min(vertical, bottom), x + 0.68 * (y - 18.4) - width);
    } else {
        let legs = v4_bar(vec2f(abs(x) - 25.8, y - 12.0), vec2f(5.7, 17.6));
        d = min(max(top, abs(x) - width + tip), min(mid, legs));
    }
    let aa = clamp(pixel * 520.0, 0.35, 13.0);
    return (1.0 - smoothstep(-aa, aa, d)) * (1.0 - smoothstep(0.023, 0.045, pixel));
}
