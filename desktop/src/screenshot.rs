//! Screenshots: one per 10-minute block while the timer runs, a JPEG per monitor (Q102, Q189).
//!
//! Each system captures with what it has built in (Q168): grim on Linux, `screencapture` on macOS, GDI on Windows.

use image::codecs::jpeg::JpegEncoder;
use image::{DynamicImage, RgbImage};

use crate::activity::BLOCK;

/// Captures wider than this are scaled down to it, keeping their shape (Q189).
pub const WIDTH: u32 = 1920;

/// A moment in the tracked part of a block, from `random`: the block itself, or from the timer's start on.
pub fn moment(block_start: i64, started_at: i64, random: u64) -> i64 {
    let from = block_start.max(started_at);
    // At least 1 so a start after the block (clock set back) cannot divide by zero; that moment is never reached.
    let span = (block_start + BLOCK - from).max(1);
    from + (random % span as u64) as i64
}

/// Scales a captured image file (PPM, PNG or JPEG) to at most WIDTH pixels wide and encodes it as JPEG.
#[cfg_attr(not(any(target_os = "linux", test)), allow(dead_code))]
pub fn shrink(captured: &[u8]) -> Option<Vec<u8>> {
    finish(image::load_from_memory(captured).ok()?)
}

/// Scales an image to at most WIDTH pixels wide and encodes it as JPEG.
pub fn finish(mut image: DynamicImage) -> Option<Vec<u8>> {
    if image.width() > WIDTH {
        image = image.thumbnail(WIDTH, u32::MAX);
    }
    let mut jpeg = Vec::new();
    let encoder = JpegEncoder::new_with_quality(&mut jpeg, 70);
    image.into_rgb8().write_with_encoder(encoder).ok()?;
    Some(jpeg)
}

/// Pixels as Windows GDI writes them (blue, green, red, unused; top row first) as an RGB image.
#[cfg_attr(not(any(target_os = "windows", test)), allow(dead_code))]
pub fn bgra_to_rgb(width: u32, height: u32, bgra: &[u8]) -> Option<RgbImage> {
    let size = width as usize * height as usize * 4;
    if bgra.len() < size {
        return None;
    }
    let rgb = bgra[..size]
        .as_chunks::<4>()
        .0
        .iter()
        .flat_map(|pixel| [pixel[2], pixel[1], pixel[0]])
        .collect();
    RgbImage::from_raw(width, height, rgb)
}

/// Cuts each monitor (x, y, width, height) out of a capture of the whole desktop, whose top left is at `origin`.
#[cfg_attr(not(any(target_os = "windows", test)), allow(dead_code))]
pub fn cut(
    desktop: &RgbImage,
    origin: (i32, i32),
    monitors: &[(i32, i32, i32, i32)],
) -> Vec<RgbImage> {
    let inside = |&(x, y, width, height): &(i32, i32, i32, i32)| {
        let left = u32::try_from(x - origin.0).ok()?;
        let top = u32::try_from(y - origin.1).ok()?;
        let (width, height) = (u32::try_from(width).ok()?, u32::try_from(height).ok()?);
        let fits = left + width <= desktop.width() && top + height <= desktop.height();
        (fits && width > 0 && height > 0)
            .then(|| image::imageops::crop_imm(desktop, left, top, width, height).to_image())
    };
    monitors.iter().filter_map(inside).collect()
}

/// Captures every monitor as its own JPEG, left to right; None when nothing could be captured (Q103).
pub fn capture() -> Option<Vec<Vec<u8>>> {
    platform::capture().filter(|monitors| !monitors.is_empty())
}

/// Tells the user a screenshot was taken (Q103).
pub fn notify() {
    crate::notify::show("Screenshot taken");
}

#[cfg(target_os = "linux")]
mod platform {
    use std::process::Command;

    use wayland_client::protocol::{wl_output, wl_registry};
    use wayland_client::{Connection, Dispatch, QueueHandle};

    /// Names and left edges of the monitors, as the compositor tells them.
    #[derive(Default)]
    struct Outputs(Vec<(i32, String)>);

    impl Dispatch<wl_registry::WlRegistry, ()> for Outputs {
        fn event(
            state: &mut Self,
            registry: &wl_registry::WlRegistry,
            event: wl_registry::Event,
            _: &(),
            _: &Connection,
            qh: &QueueHandle<Self>,
        ) {
            // Version 4 brings the name that grim takes.
            if let wl_registry::Event::Global {
                name,
                interface,
                version: 4..,
            } = event
                && interface == "wl_output"
            {
                state.0.push((0, String::new()));
                registry.bind::<wl_output::WlOutput, _, _>(name, 4, qh, state.0.len() - 1);
            }
        }
    }

    impl Dispatch<wl_output::WlOutput, usize> for Outputs {
        fn event(
            state: &mut Self,
            _: &wl_output::WlOutput,
            event: wl_output::Event,
            index: &usize,
            _: &Connection,
            _: &QueueHandle<Self>,
        ) {
            match event {
                wl_output::Event::Geometry { x, .. } => state.0[*index].0 = x,
                wl_output::Event::Name { name } => state.0[*index].1 = name,
                _ => {}
            }
        }
    }

    /// The monitors left to right; None when the compositor does not name them.
    fn monitors() -> Option<Vec<String>> {
        let connection = Connection::connect_to_env().ok()?;
        let mut queue = connection.new_event_queue();
        connection.display().get_registry(&queue.handle(), ());
        let mut outputs = Outputs::default();
        // The first round trip finds the monitors, the second reads them.
        queue.roundtrip(&mut outputs).ok()?;
        queue.roundtrip(&mut outputs).ok()?;
        outputs.0.sort();
        let names: Vec<_> = outputs.0.into_iter().map(|(_, name)| name).collect();
        (!names.is_empty() && !names.contains(&String::new())).then_some(names)
    }

    /// One grim per monitor; a monitor unplugged in the meantime is left out.
    pub fn capture() -> Option<Vec<Vec<u8>>> {
        let Some(monitors) = monitors() else {
            // Without names grim still captures all of them in one image.
            return Some(vec![grim(&[])?]);
        };
        Some(
            monitors
                .iter()
                .filter_map(|name| grim(&["-o", name]))
                .collect(),
        )
    }

    fn grim(which: &[&str]) -> Option<Vec<u8>> {
        // PPM is raw pixels, so nothing is compressed twice.
        let output = Command::new("grim")
            .args(which)
            .args(["-t", "ppm", "-"])
            .output()
            .ok()?;
        if !output.status.success() {
            return None;
        }
        super::shrink(&output.stdout)
    }
}

#[cfg(target_os = "macos")]
mod platform {
    use std::fs;
    use std::process::Command;
    use std::sync::Once;

    /// More displays than anyone has; screencapture writes one file per display it finds.
    const MAX_DISPLAYS: usize = 8;

    #[link(name = "CoreGraphics", kind = "framework")]
    unsafe extern "C" {
        fn CGPreflightScreenCaptureAccess() -> bool;
        fn CGRequestScreenCaptureAccess() -> bool;
    }

    static ASKED: Once = Once::new();

    /// Whether macOS lets the app see other windows; asks the user once per run when it does not (Q169).
    fn allowed() -> bool {
        // SAFETY: both take no arguments and only read or request this app's own permission.
        if unsafe { CGPreflightScreenCaptureAccess() } {
            return true;
        }
        ASKED.call_once(|| {
            unsafe { CGRequestScreenCaptureAccess() };
            crate::notify::show(
                "Screenshots are off. Allow hivetime under Privacy & Security, Screen Recording, then open it again.",
            );
        });
        false
    }

    /// screencapture writes each display to its own file.
    ///
    /// Without Screen Recording permission there is no screenshot (Q169).
    pub fn capture() -> Option<Vec<Vec<u8>>> {
        if !allowed() {
            return None;
        }
        let dir = std::env::temp_dir().join(format!("hivetime-shot-{}", std::process::id()));
        let _ = fs::remove_dir_all(&dir);
        fs::create_dir_all(&dir).ok()?;
        let files: Vec<_> = (1..=MAX_DISPLAYS)
            .map(|n| dir.join(format!("{n}.png")))
            .collect();
        // -x: no shutter sound; -t png: lossless, so the JPEG is compressed once.
        let status = Command::new("screencapture")
            .args(["-x", "-t", "png"])
            .args(&files)
            .status();
        let monitors = files
            .iter()
            .filter_map(|file| image::open(file).ok())
            .filter_map(super::finish)
            .collect();
        let _ = fs::remove_dir_all(&dir);
        if !status.ok()?.success() {
            return None;
        }
        Some(monitors)
    }
}

#[cfg(target_os = "windows")]
mod platform {
    use std::ptr::null_mut;

    use windows_sys::Win32::Foundation::{BOOL, LPARAM, RECT};
    use windows_sys::Win32::Graphics::Gdi as gdi;
    use windows_sys::Win32::UI::WindowsAndMessaging as wm;

    /// Adds a monitor's rectangle to the list `data` points to.
    ///
    /// # Safety
    /// `rect` and `data` must be valid, as EnumDisplayMonitors passes them on.
    unsafe extern "system" fn add_monitor(
        _: gdi::HMONITOR,
        _: gdi::HDC,
        rect: *mut RECT,
        data: LPARAM,
    ) -> BOOL {
        // SAFETY: see above; the list outlives the enumeration.
        let (rect, monitors) = unsafe { (*rect, &mut *(data as *mut Vec<(i32, i32, i32, i32)>)) };
        monitors.push((
            rect.left,
            rect.top,
            rect.right - rect.left,
            rect.bottom - rect.top,
        ));
        1
    }

    /// Copies the virtual screen, which spans every monitor in their real layout, and cuts it per monitor.
    ///
    /// eframe makes the process DPI aware, so the sizes are real pixels on scaled monitors too.
    pub fn capture() -> Option<Vec<Vec<u8>>> {
        // SAFETY: every handle is checked before use and released on every path below;
        // the pixel buffer is exactly the size GetDIBits is told to fill.
        unsafe {
            let x = wm::GetSystemMetrics(wm::SM_XVIRTUALSCREEN);
            let y = wm::GetSystemMetrics(wm::SM_YVIRTUALSCREEN);
            let width = wm::GetSystemMetrics(wm::SM_CXVIRTUALSCREEN);
            let height = wm::GetSystemMetrics(wm::SM_CYVIRTUALSCREEN);
            if width <= 0 || height <= 0 {
                return None;
            }
            let screen = gdi::GetDC(null_mut());
            if screen.is_null() {
                return None;
            }
            let memory = gdi::CreateCompatibleDC(screen);
            let bitmap = gdi::CreateCompatibleBitmap(screen, width, height);
            let mut pixels = vec![0u8; width as usize * height as usize * 4];
            let mut lines = 0;
            let mut copied = false;
            if !memory.is_null() && !bitmap.is_null() {
                let old = gdi::SelectObject(memory, bitmap);
                // CAPTUREBLT includes layered windows, which many apps draw with.
                let rop = gdi::SRCCOPY | gdi::CAPTUREBLT;
                copied = gdi::BitBlt(memory, 0, 0, width, height, screen, x, y, rop) != 0;
                gdi::SelectObject(memory, old);
                let mut info: gdi::BITMAPINFO = std::mem::zeroed();
                info.bmiHeader.biSize = size_of::<gdi::BITMAPINFOHEADER>() as u32;
                info.bmiHeader.biWidth = width;
                // Negative height asks for the top row first.
                info.bmiHeader.biHeight = -height;
                info.bmiHeader.biPlanes = 1;
                info.bmiHeader.biBitCount = 32;
                info.bmiHeader.biCompression = gdi::BI_RGB;
                lines = gdi::GetDIBits(
                    memory,
                    bitmap,
                    0,
                    height as u32,
                    pixels.as_mut_ptr().cast(),
                    &mut info,
                    gdi::DIB_RGB_COLORS,
                );
            }
            if !bitmap.is_null() {
                gdi::DeleteObject(bitmap);
            }
            if !memory.is_null() {
                gdi::DeleteDC(memory);
            }
            gdi::ReleaseDC(null_mut(), screen);
            if !copied || lines != height {
                return None;
            }
            let desktop = super::bgra_to_rgb(width as u32, height as u32, &pixels)?;
            let mut monitors: Vec<(i32, i32, i32, i32)> = Vec::new();
            let list = &raw mut monitors as LPARAM;
            gdi::EnumDisplayMonitors(null_mut(), std::ptr::null(), Some(add_monitor), list);
            monitors.sort();
            let images = super::cut(&desktop, (x, y), &monitors);
            Some(
                images
                    .into_iter()
                    .filter_map(|image| super::finish(image.into()))
                    .collect(),
            )
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    /// A PPM image as `grim -t ppm` writes it, one flat colour.
    fn ppm(width: u32, height: u32) -> Vec<u8> {
        let mut bytes = format!("P6\n{width} {height}\n255\n").into_bytes();
        bytes.resize(bytes.len() + (width * height * 3) as usize, 0x80);
        bytes
    }

    #[test]
    fn the_moment_lies_in_the_tracked_part_of_the_block() {
        for random in [0, 1, 599, 600, 12_345, u64::MAX] {
            // Timer started mid-block: only 1000..1200 is tracked.
            let at = moment(600, 1_000, random);
            assert!((1_000..1_200).contains(&at), "{random}: {at}");
            // Timer ran since before the block: the whole block is tracked.
            let at = moment(1_200, 1_000, random);
            assert!((1_200..1_800).contains(&at), "{random}: {at}");
        }
    }

    #[test]
    fn the_moment_is_random_inside_the_block() {
        let moments: std::collections::HashSet<_> =
            (0..50u64).map(|n| moment(1_200, 0, n * 7_919)).collect();
        assert!(moments.len() > 10, "{moments:?}");
    }

    #[test]
    fn a_wide_capture_is_shrunk_to_a_1920_px_wide_jpeg() {
        let jpeg = shrink(&ppm(3_840, 720)).unwrap();
        assert_eq!(&jpeg[..3], b"\xff\xd8\xff");
        let image = image::load_from_memory(&jpeg).unwrap();
        assert_eq!((image.width(), image.height()), (WIDTH, 360));
    }

    #[test]
    fn a_narrow_capture_keeps_its_size() {
        let image = image::load_from_memory(&shrink(&ppm(800, 600)).unwrap()).unwrap();
        assert_eq!((image.width(), image.height()), (800, 600));
    }

    #[test]
    fn a_broken_capture_is_no_screenshot() {
        assert_eq!(shrink(b"not an image"), None);
    }

    #[test]
    fn windows_bgra_pixels_become_rgb() {
        // Two pixels as GDI writes them: blue-green-red-unused.
        let image = bgra_to_rgb(2, 1, &[1, 2, 3, 0, 10, 20, 30, 255]).unwrap();
        assert_eq!(image.as_raw(), &[3, 2, 1, 30, 20, 10]);
    }

    #[test]
    fn a_short_bgra_buffer_is_no_image() {
        assert_eq!(bgra_to_rgb(2, 2, &[0; 8]), None);
    }

    #[test]
    fn each_monitor_is_cut_out_of_the_whole_desktop() {
        // A 2 px wide monitor at x = -2 beside a taller 3 px one at 0.
        let mut desktop = RgbImage::from_pixel(5, 4, image::Rgb([2, 2, 2]));
        for (x, y) in [(0, 0), (1, 0), (0, 1), (1, 1)] {
            desktop.put_pixel(x, y, image::Rgb([1, 1, 1]));
        }
        let [left, right] = &cut(&desktop, (-2, 0), &[(-2, 0, 2, 2), (0, 0, 3, 4)])[..] else {
            panic!("not two monitors");
        };
        assert_eq!((left.width(), left.height()), (2, 2));
        assert!(left.pixels().all(|pixel| pixel.0 == [1, 1, 1]));
        assert_eq!((right.width(), right.height()), (3, 4));
        assert!(right.pixels().all(|pixel| pixel.0 == [2, 2, 2]));
    }

    #[test]
    fn a_monitor_outside_the_capture_is_left_out() {
        let desktop = RgbImage::new(4, 4);
        assert_eq!(cut(&desktop, (0, 0), &[(4, 0, 4, 4), (0, 0, 0, 4)]), []);
    }

    /// Takes one real screenshot of this machine and shows the notification.
    /// Run by hand: `cargo test real_capture -- --ignored --nocapture`.
    #[test]
    #[ignore]
    fn real_capture() {
        for jpeg in capture().expect("the capture tool captured nothing") {
            let image = image::load_from_memory(&jpeg).unwrap();
            println!(
                "JPEG {} bytes, {}x{}",
                jpeg.len(),
                image.width(),
                image.height()
            );
        }
        notify();
    }
}
