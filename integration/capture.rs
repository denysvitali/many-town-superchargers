// Run in the native Scene, with a synthetic GPS fix and explicit connection.
// All coordinates and ids are supplied at runtime, outside the viewer.
pub fn capture() {
    use crate::{
        analysis::route::Fix,
        render::{x11::Window, Gpu},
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
    pollster::block_on(ego::load(
        &scene.renderer,
        &scene.ego,
        Asset::Generic,
        None,
        None,
    ))
    .unwrap();
    scene.set_view(View::Orbit);
    scene.charging.mapped.site = Some(
        serde_json::from_slice(&std::fs::read(std::env::var_os("LAYOUT").unwrap()).unwrap())
            .unwrap(),
    );
    scene.charging.mapped.host = std::env::var("NODE").ok().map(|s| s.parse().unwrap());
    scene.set_night(std::env::var_os("NIGHT").is_some());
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
        log.charger
            .push(4., crate::log::model::Charger::Supercharger);
    }
    let drive = Drive::from_log(log);
    let layers = Layers::default()
        .with(Layer::Hills, true)
        .show(DisplayMode::Map);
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
    scene.resize(1280, 480);
    scene.live_camera(true, (0., 0.), 1., true);
    let live = Frame {
        live_edge: true,
        ..frame
    };
    for i in 0..15 {
        scene.update(&live, &drive, 15000. + 20. * i as f64, false);
    }
    // Exercise the same orbit control available to a parked driver.
    scene.renderer.borrow_mut().orbit(|orbit, _, _| {
        orbit.theta = -1.85;
        orbit.phi = 1.25;
    });
    scene.draw(&live, &drive, 15500.);
    assert!(scene.renderer().mapped());
    assert_eq!(
        scene.charging.mapped.start.is_some(),
        std::env::var_os("CONNECTED").is_some()
    );
    eprintln!("live cable {:?}", scene.charging.mapped.start);
}
