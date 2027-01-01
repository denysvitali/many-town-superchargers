// Camera calculations in local scene metres. A bearing or station marker alone
// never contributes a point to frame.
import { Vector3 } from 'three';

const vertical = new Vector3(0,1,0);

// Push the camera back just far enough for every point, including nearby
// post tops. A plan-view bounding box alone clips these on small sites.
export function fitDistance(points, aim, back, {width,height}, minimum) {
    const right = new Vector3().crossVectors(vertical,back).normalize();
    const up = new Vector3().crossVectors(back,right);
    const delta = new Vector3();
    let distance = minimum;
    for (const point of points) {
        delta.subVectors(point,aim);
        distance = Math.max(distance,delta.dot(back) +
            Math.max(Math.abs(delta.dot(right))/width, Math.abs(delta.dot(up))/height));
    }
    return distance;
}

// Limit occlusion checks to the sightline segment. A tree projected behind
// a charger or below an elevated view does not obscure the charger.
export function obscured(ray, eye, target, crowns, obstacles) {
    const direction = ray.ray.direction.subVectors(target,eye);
    ray.far = direction.length();
    if (!ray.far) return false;
    direction.divideScalar(ray.far);
    ray.ray.origin.copy(eye);
    for (const sphere of crowns) {
        const {center:p, radius:r} = sphere;
        const x=p.x-eye.x, y=p.y-eye.y, z=p.z-eye.z;
        const t = Math.max(0,Math.min(ray.far,x*direction.x+y*direction.y+z*direction.z));
        if ((x-t*direction.x)**2+(y-t*direction.y)**2+(z-t*direction.z)**2 < r*r) return true;
    }
    return ray.intersectObjects(obstacles,false).length > 0;
}
