// Distances along one proposed paint stripe in metres. The bounding circles
// cover the rotated concrete pads plus half the width of the stripe.
export function visibleRuns(a,b,posts) {
    const length = a.distanceTo(b);
    if (length < .1) return [];
    const dir = b.clone().sub(a).divideScalar(length);
    const gaps = [];
    for (const {at,footing,slab} of posts) {
        const radius = footing ? Math.hypot(footing.width,footing.depth)/2 + .055 : slab ? .55 : .61;
        const offset = at.clone().sub(a);
        const along = offset.dot(dir);
        const side = offset.cross(dir);
        if (Math.abs(side) >= radius || along < -radius || along > length+radius) continue;
        const span = Math.sqrt(radius*radius-side*side);
        gaps.push([along-span,along+span]);
    }
    let start = 0;
    const runs = [];
    for (const [lo,hi] of gaps.sort((x,y)=>x[0]-y[0])) {
        if (lo-start >= .15) runs.push([start,lo]);
        start = Math.max(start,hi);
    }
    if (length-start >= .15) runs.push([start,length]);
    return runs;
}
