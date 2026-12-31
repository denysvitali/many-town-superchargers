// Run in the native Scene, with a synthetic GPS fix and explicit connection.
// All coordinates and ids are supplied at runtime, outside the viewer.
pub fn capture() {
    use crate::{
        analysis::route::Fix,
        render::{Gpu, x11::Window},
        ui::layers::{DisplayMode, Layer},
    };
    let number = |s: &str| std::env::var(s).unwrap().parse::<f64>().unwrap();
    let window = Window {
        xid: 0,
        width: number("WIDTH") as u32,
        height: number("HEIGHT") as u32,
    };
    let gpu = Gpu::dummy(window.width, window.height);
    let mut scene = Scene::on(Renderer::with_gpu(window, gpu, Some(Quality::Full)));
    let photo = std::env::var("STATION_CAMERA").ok();
    let vehicle = std::env::var_os("STATION_GLB").is_some();
    let paint = photo.as_ref().map(|_| {
        let finish =
            Finish::parse(r#"{"color":4147030,"metallic":0.42,"roughness":0.33,"trim":"chrome"}"#)
                .unwrap();
        (finish, Vec::new())
    });
    pollster::block_on(ego::load(
        &scene.renderer,
        &scene.ego,
        if vehicle {
            Asset::Custom
        } else {
            Asset::Generic
        },
        None,
        paint,
    ))
    .unwrap();
    scene.set_view(View::Orbit);
    scene.charging.mapped.site = Some(
        serde_json::from_slice(&std::fs::read(std::env::var_os("LAYOUT").unwrap()).unwrap())
            .unwrap(),
    );
    scene.charging.mapped.host = std::env::var("NODE").ok().map(|s| s.parse().unwrap());
    // In native replay the display night flag is read only by the live
    // lighting path. Keep map detail at full quality for the stills.
    if std::env::var_os("NIGHT").is_some() {
        scene.set_live_detail(LiveDetail {
            lighting: crate::render::quality::LiveLighting::Full,
            scale: 1.,
            replay: true,
        });
        scene.set_night(true);
    }
    let mut log = Log {
        duration: 10.,
        records: 101,
        ..Default::default()
    };
    let fix = Fix {
        lat: number("LAT").to_radians(),
        lon: number("LON").to_radians(),
        heading: (90. - number("HEADING")).to_radians() as f32,
        ..Default::default()
    };
    for i in 0..=100 {
        let time = f64::from(i) * 0.1;
        // A registration baseline along the drive aisle followed by a
        // synthetic reverse manoeuvre. No locations are embedded in fsdviz.
        let (s, c) = f64::from(fix.heading).sin_cos();
        let along = (3. - time).max(0.) * 5.;
        let across = (4. - time).clamp(0., 1.) * 4.;
        let (lat, lon) = crate::analysis::route::geographic(
            (fix.lat, fix.lon),
            along * s + across * c,
            -along * c + across * s,
        );
        crate::analysis::route::add_fix(&mut log.route, time, lat, lon, fix.heading);
        log.speed.push(time, 0.);
    }
    log.gears.push(3., crate::log::ape::REVERSE);
    log.gears.push(4., crate::log::ape::PARK);
    if std::env::var_os("CONNECTED").is_some() {
        log.charger.push(
            4.,
            crate::log::model::Charger::SuperchargerRow { left: 3, right: 3 },
        );
    }
    let drive = Drive::from_log(log);
    let layers = Layers::default()
        .with(Layer::Hills, true)
        .show(DisplayMode::Map);
    let layers = if vehicle {
        layers.with(Layer::ParkAssist, false)
    } else {
        layers
    };
    let frame = Frame {
        layers,
        playing: false,
        moving: false,
        live_edge: false,
        ..Frame::live(&drive, 5.)
    };
    for i in 0..500 {
        scene.update(&frame, &drive, 20. * f64::from(i), false);
        let status = scene.status();
        if status.mapped && !status.loading_map && i > 20 {
            break;
        }
        std::thread::sleep(std::time::Duration::from_millis(10));
    }
    eprintln!(
        "map {:?}",
        scene.renderer().world.as_ref().map(|w| w.status())
    );
    assert!(scene.renderer().mapped(), "no detailed map");
    eprintln!("cable {:?}", scene.charging.mapped.start);

    if let Some(photo) = photo {
        let [x, y, z, yaw, pitch, fov]: [f32; 6] = serde_json::from_str(&photo).unwrap();
        let (s, c) = yaw.to_radians().sin_cos();
        let eye = glam::Vec3::new(x, y, z);
        let at = eye + glam::Vec3::new(c, pitch.to_radians().tan(), s);
        let anchor = scene.charging.mapped.anchor(&scene.renderer());
        eprintln!("anchor {anchor:?}");
        {
            let mut r = scene.renderer.borrow_mut();
            r.camera.station_lens(fov);
            r.camera
                .station_shot((anchor + eye).to_array(), (anchor + at).to_array());
        }
        scene.draw(&frame, &drive, 10100.);
        return;
    }

    // Optional high-resolution editorial frames. Use the same map, pose,
    // connection and camera path as the regression views.
    if std::env::var_os("STATION_FEATURE").is_some() {
        assert!(scene.charging.mapped.start.is_some());
        for (eye, target) in [
            ([-4.65, 1.18, -0.84], [-1.24, 1.04, 0.98]),
            ([-7.32, 1.34, -3.98], [-0.1, 0.89, -0.84]),
        ] {
            scene.renderer.borrow_mut().camera.station_shot(eye, target);
            scene.draw(&frame, &drive, 10100.);
        }
        return;
    }

    if vehicle {
        let defaults = if std::env::var_os("CONNECTED").is_some() {
            assert!(
                scene.charging.mapped.start.is_some(),
                "expected mapped lead"
            );
            [
                ([-1.34, 1.33, 0.21], [-0.915, 0.944, 0.625], 22.),
                ([-3.76, 1.39, -0.91], [-1.01, 0.96, 0.9], 34.),
                ([-6.4, 1.64, -4.5], [0., 0.84, -0.86], 30.),
            ]
        } else {
            [
                ([4.8, 1.14, -5.9], [0., 0.71, -1.54], 28.),
                ([-6.6, 1.10, -1.35], [0., 0.72, -1.35], 27.),
                ([5.45, 1.31, 1.84], [0., 0.71, -1.15], 29.),
            ]
        };
        // Camera fits are supplied by the external validation tool. This
        // keeps the replay and the live scene free of reference fixtures.
        #[derive(serde::Deserialize)]
        struct Shot([f32; 3], [f32; 3], f32, #[serde(default)] [f32; 3]);
        let cameras: Vec<Shot> = match std::env::var("STATION_VIEWS") {
            Ok(json) => serde_json::from_str(&json).expect("camera and optional calibration"),
            Err(_) => defaults
                .into_iter()
                .map(|(eye, aim, fov)| Shot(eye, aim, fov, [0.; 3]))
                .collect(),
        };
        assert!(!cameras.is_empty());
        for Shot(eye, target, lens, optics) in cameras {
            {
                let mut renderer = scene.renderer.borrow_mut();
                renderer.camera.station_lens(lens);
                renderer.camera.station_optics = optics;
                renderer.camera.station_shot(eye, target);
            }
            scene.draw(&frame, &drive, 10100.);
        }
        return;
    }

    let views = [
        ([-6.3, 2.35, -2.7], [-0.42, 0.77, -0.55]),
        ([-4.1, 1.35, -1.01], [-1.35, 1.02, 0.94]),
        ([-2.25, 1.02, 0.15], [-1.02, 0.77, 0.47]),
        ([-6.4, 1.8, -3.8], [0., 0.8, -0.64]),
        ([-6.3, 2.35, -2.7], [-0.42, 0.77, -0.55]),
    ];
    for (i, (eye, target)) in views.into_iter().enumerate() {
        scene.renderer.borrow_mut().camera.station_shot(eye, target);
        let time = if i == 4 { 7.0 } else { 5. };
        let shot = Frame { time, ..frame };
        scene.draw(&shot, &drive, 10100. + 500. * i as f64);
        eprintln!("frame {i} cable {:?}", scene.charging.mapped.start);
        assert_eq!(
            scene.charging.mapped.start.is_some(),
            i < 4 && std::env::var_os("CONNECTED").is_some()
        );
    }

    scene
        .renderer
        .borrow_mut()
        .camera
        .station_shot([-6.2, 4., 5.5], [0., 0.6, 0.]);
    scene.draw(
        &Frame {
            time: 3.65,
            ..frame
        },
        &drive,
        14000.,
    );
    assert!(scene.charging.mapped.start.is_none());
    // After disconnect the selected post must be released. An unknown
    // host ID suppresses the cable, and removing the hint should resolve
    // the unique geometric match without creating an illustrative row.
    if std::env::var_os("CONNECTED").is_some() {
        let host = scene.charging.mapped.host.replace(0);
        scene.update(&frame, &drive, 14200., false);
        assert!(scene.charging.mapped.start.is_none());
        assert!(scene.renderer().charging_bays.is_none());
        scene.charging.mapped.host = None;
        scene.update(&frame, &drive, 14400., false);
        assert!(scene.charging.mapped.start.is_some());
        scene.charging.mapped.host = host;
    }
    scene.resize(1280, 480);
    scene.live_camera(true, (0., 0.), 1., true);
    let live = Frame {
        live_edge: true,
        ..frame
    };
    for i in 0..15 {
        scene.update(&live, &drive, 15000. + 20. * i as f64, false);
    }
    scene.draw(&live, &drive, 15500.);
    assert!(scene.renderer().mapped());
    assert_eq!(
        scene.charging.mapped.start.is_some(),
        std::env::var_os("CONNECTED").is_some()
    );
    eprintln!("live cable {:?}", scene.charging.mapped.start);

    // Compare against fsdviz's original seven-stall fallback in Signals mode.
    scene.resize(number("WIDTH") as u32, number("HEIGHT") as u32);
    scene.set_view(View::Orbit);
    let (eye, target) = views[0];
    scene.renderer.borrow_mut().camera.station_shot(eye, target);
    let fallback = Frame {
        layers: layers.show(DisplayMode::Signals),
        ..frame
    };
    scene.draw(&fallback, &drive, 16000.);
    assert!(scene.charging.mapped.start.is_none());
    assert_eq!(
        scene.renderer().charging_bays.is_some(),
        std::env::var_os("CONNECTED").is_some()
    );
}
