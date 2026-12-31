// Optional still camera. Alpha in the intermediate colour buffer contains
// the circle of confusion, measured relative to the aperture at infinity.
// Only gather distant samples into the background to preserve silhouettes.
fn still(uv: vec2f) -> vec3f {
    let centre = tap(uv);
    if (centre.a < 0.045) { return centre.rgb; }
    let size = vec2f(textureDimensions(source));
    let radius = vec2f(0.012 * size.y / size.x, 0.012) * centre.a;
    let seed = fract(52.9829189 * fract(dot(uv * size, vec2f(0.06711056, 0.00583715))));
    var v = vec2f(cos(seed * 6.283), sin(seed * 6.283));
    var sum = centre.rgb * centre.rgb;
    var weight = 1.0;
    for (var i = 0; i < 64; i++) {
        v = mat2x2f(-0.737369, 0.67549, -0.67549, -0.737369) * v;
        let s = tap(uv + radius * v * sqrt((f32(i) + 0.5) / 64.));
        let w = smoothstep(0.0, centre.a * 0.85, s.a);
        sum += w * s.rgb * s.rgb;
        weight += w;
    }
    return sqrt(sum / weight);
}
