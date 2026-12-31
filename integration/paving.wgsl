// The bay grid is a finish on the drivable surface. Two 45-degree
// openings per cell. The clay inserts occupy only the centre opening.
fn permeable(uv: vec2f, tint_rgb: vec3f, detail: f32, stain: f32, foot: f32) -> vec3f {
    let delta = abs(fract(uv) - 0.5);
    let d = delta.x + delta.y;
    let centre = d < 0.5;
    let cell = floor(uv + select(0.5, 0.0, centre));
    let seed = hash(cell * 2.0 + select(0.0, 1.0, centre));
    let groove = 0.342 - min(d, 1.0 - d) + 0.036 * detail;
    let aa = max(0.013, foot * 3.6);
    let edge = smoothstep(-aa, aa, groove);
    let fade = smoothstep(0.035, 0.19, foot);
    let inset = mix(edge, 0.468, fade);
    let divider = tint_rgb.r > tint_rgb.g * 1.5;
    let red = select(0.0, mix(select(0.0, 1.0, centre), 0.5, fade), divider);
    let clay = vec3f(0.445, 0.143, 0.094);
    let soil = mix(vec3f(0.077, 0.061, 0.036), vec3f(0.129, 0.153, 0.063), mix(seed, 0.5, fade));
    let fill = mix(soil, clay, red);
    let stone = vec3f(0.39, 0.37, 0.327) * (1.0 + 0.12 * (hash(floor(uv)) - 0.5) * (1.0 - fade));
    let rim = (1.0 - smoothstep(0.0, 0.025 + aa, abs(groove))) * (1.0 - fade);
    relief = 0.40 * detail - (0.16 * inset + 0.036 * rim) * (1.0 - fade);
    return mix(stone, fill, inset) * (1.0 - 0.29 * rim + 1.7 * detail + stain);
}
