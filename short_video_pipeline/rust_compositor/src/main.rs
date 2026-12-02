use std::env;
use std::fs;
use std::io::{self, BufReader, BufWriter, Read, Write};
use std::thread;

const W: usize = 1080;
const H: usize = 1920;
const FRAME_BYTES: usize = W * H * 3;

#[inline(always)]
fn blend_px(dst: &mut [u8], r: u8, g: u8, b: u8, a: u8) {
    if a == 0 {
        return;
    }
    if a == 255 {
        dst[0] = r;
        dst[1] = g;
        dst[2] = b;
        return;
    }
    let a32 = a as u32;
    let inv = 255 - a32;
    dst[0] = ((dst[0] as u32 * inv + r as u32 * a32) / 255) as u8;
    dst[1] = ((dst[1] as u32 * inv + g as u32 * a32) / 255) as u8;
    dst[2] = ((dst[2] as u32 * inv + b as u32 * a32) / 255) as u8;
}

fn draw_filled_circle(buf: &mut [u8], cx: f32, cy: f32, rad: f32, col: [u8; 3], alpha: u8) {
    let r2 = rad * rad;
    let min_x = ((cx - rad).floor() as i32).max(0) as usize;
    let max_x = ((cx + rad).ceil() as i32).min((W - 1) as i32) as usize;
    let min_y = ((cy - rad).floor() as i32).max(0) as usize;
    let max_y = ((cy + rad).ceil() as i32).min((H - 1) as i32) as usize;
    for y in min_y..=max_y {
        let dy = y as f32 - cy;
        let dy2 = dy * dy;
        let row_off = y * W * 3;
        for x in min_x..=max_x {
            let dx = x as f32 - cx;
            let d2 = dx * dx + dy2;
            if d2 <= r2 {
                let off = row_off + x * 3;
                blend_px(&mut buf[off..off + 3], col[0], col[1], col[2], alpha);
            }
        }
    }
}

fn draw_ring(buf: &mut [u8], cx: f32, cy: f32, rad: f32, thick: f32, col: [u8; 3], alpha: u8) {
    let r_in = (rad - thick * 0.5).max(0.0);
    let r_out = rad + thick * 0.5;
    let r_in2 = r_in * r_in;
    let r_out2 = r_out * r_out;
    let min_x = ((cx - r_out - 1.0).floor() as i32).max(0) as usize;
    let max_x = ((cx + r_out + 1.0).ceil() as i32).min((W - 1) as i32) as usize;
    let min_y = ((cy - r_out - 1.0).floor() as i32).max(0) as usize;
    let max_y = ((cy + r_out + 1.0).ceil() as i32).min((H - 1) as i32) as usize;
    for y in min_y..=max_y {
        let dy = y as f32 - cy;
        let dy2 = dy * dy;
        let row_off = y * W * 3;
        for x in min_x..=max_x {
            let dx = x as f32 - cx;
            let d2 = dx * dx + dy2;
            if d2 >= r_in2 && d2 <= r_out2 {
                let off = row_off + x * 3;
                blend_px(&mut buf[off..off + 3], col[0], col[1], col[2], alpha);
            }
        }
    }
}

fn draw_thick_line(buf: &mut [u8], x0: f32, y0: f32, x1: f32, y1: f32, half_w: f32, col: [u8; 3], alpha: u8) {
    let min_x = ((x0.min(x1) - half_w - 1.0).floor() as i32).max(0) as usize;
    let max_x = ((x0.max(x1) + half_w + 1.0).ceil() as i32).min((W - 1) as i32) as usize;
    let min_y = ((y0.min(y1) - half_w - 1.0).floor() as i32).max(0) as usize;
    let max_y = ((y0.max(y1) + half_w + 1.0).ceil() as i32).min((H - 1) as i32) as usize;
    let vx = x1 - x0;
    let vy = y1 - y0;
    let len2 = vx * vx + vy * vy;
    let hw2 = half_w * half_w;
    if len2 < 1e-4 {
        return;
    }
    for y in min_y..=max_y {
        let py = y as f32 - y0;
        let row_off = y * W * 3;
        for x in min_x..=max_x {
            let px = x as f32 - x0;
            let proj = ((px * vx + py * vy) / len2).clamp(0.0, 1.0);
            let dx = px - proj * vx;
            let dy = py - proj * vy;
            if dx * dx + dy * dy <= hw2 {
                let off = row_off + x * 3;
                blend_px(&mut buf[off..off + 3], col[0], col[1], col[2], alpha);
            }
        }
    }
}

fn fill_rect(buf: &mut [u8], x0: usize, y0: usize, x1: usize, y1: usize, col: [u8; 3], alpha: u8) {
    let x_end = x1.min(W);
    let y_end = y1.min(H);
    for y in y0.min(H)..y_end {
        let row_off = y * W * 3;
        for x in x0.min(W)..x_end {
            let off = row_off + x * 3;
            blend_px(&mut buf[off..off + 3], col[0], col[1], col[2], alpha);
        }
    }
}

fn draw_rect_outline(buf: &mut [u8], x0: usize, y0: usize, x1: usize, y1: usize, thick: usize, col: [u8; 3], alpha: u8) {
    fill_rect(buf, x0, y0, x1, y0 + thick, col, alpha);
    fill_rect(buf, x0, y1.saturating_sub(thick), x1, y1, col, alpha);
    fill_rect(buf, x0, y0, x0 + thick, y1, col, alpha);
    fill_rect(buf, x1.saturating_sub(thick), y0, x1, y1, col, alpha);
}

fn composite_overlay_parallel(frame_buf: &mut [u8], ov: &[u8], threads: usize) {
    let rows_per_chunk = (H + threads - 1) / threads;
    let chunk_bytes = rows_per_chunk * W * 3;
    thread::scope(|s| {
        for (tid, chunk) in frame_buf.chunks_mut(chunk_bytes).enumerate() {
            let y_start = tid * rows_per_chunk;
            let y_count = chunk.len() / (W * 3);
            s.spawn(move || {
                for ry in 0..y_count {
                    let y = y_start + ry;
                    let ov_row = y * W * 4;
                    let dst_row = ry * W * 3;
                    for x in 0..W {
                        let o = ov_row + x * 4;
                        let a = ov[o + 3];
                        if a != 0 {
                            let d = dst_row + x * 3;
                            blend_px(&mut chunk[d..d + 3], ov[o], ov[o + 1], ov[o + 2], a);
                        }
                    }
                }
            });
        }
    });
}

fn run_photo(args: &[String]) -> io::Result<()> {
    if args.len() < 9 {
        return Err(io::Error::new(io::ErrorKind::InvalidInput, "photo args missing"));
    }
    let bg_path = &args[0];
    let bg_w: usize = args[1].parse().unwrap();
    let bg_h: usize = args[2].parse().unwrap();
    let ov_path = &args[3];
    let frames: usize = args[4].parse().unwrap();
    let z0: f64 = args[5].parse().unwrap();
    let z1: f64 = args[6].parse().unwrap();
    let pan_x: f64 = args[7].parse().unwrap();
    let pan_y: f64 = args[8].parse().unwrap();
    let out_w: usize = if args.len() >= 11 { args[9].parse().unwrap_or(W) } else { W };
    let out_h: usize = if args.len() >= 11 { args[10].parse().unwrap_or(H) } else { H };
    let frame_bytes = out_w * out_h * 3;

    let bg = fs::read(bg_path)?;
    let ov = fs::read(ov_path)?;
    assert_eq!(bg.len(), bg_w * bg_h * 3);
    assert_eq!(ov.len(), out_w * out_h * 4);

    let threads = thread::available_parallelism().map(|n| n.get()).unwrap_or(4).min(12);
    let rows_per_chunk = (out_h + threads - 1) / threads;
    let chunk_bytes = rows_per_chunk * out_w * 3;

    let mut frame_buf = vec![0u8; frame_bytes];
    let mut x_idx = vec![0usize; out_w];
    let mut x_fx = vec![0u32; out_w];

    let stdout = io::stdout();
    let mut out = BufWriter::with_capacity(frame_bytes, stdout.lock());

    for f in 0..frames {
        let t = if frames <= 1 { 0.0 } else { f as f64 / (frames - 1) as f64 };
        // Smooth ease-in-out slightly blended with linear motion
        let zoom = z0 + (z1 - z0) * t;
        let view_w = (bg_w as f64) / zoom;
        let view_h = (bg_h as f64) / zoom;
        let max_ox = (bg_w as f64 - view_w).max(0.0);
        let max_oy = (bg_h as f64 - view_h).max(0.0);
        let ox = max_ox * (0.5 + pan_x * (t - 0.5));
        let oy = max_oy * (0.5 + pan_y * (t - 0.5));
        let scale_x = view_w / (out_w as f64);
        let scale_y = view_h / (out_h as f64);

        for x in 0..out_w {
            let sx = (ox + (x as f64) * scale_x).clamp(0.0, (bg_w - 2) as f64);
            let xi = sx.floor() as usize;
            x_idx[x] = xi;
            x_fx[x] = ((sx - xi as f64) * 256.0) as u32;
        }

        let x_idx_ref = &x_idx;
        let x_fx_ref = &x_fx;
        let bg_ref = &bg;
        let ov_ref = &ov;

        thread::scope(|s| {
            for (tid, chunk) in frame_buf.chunks_mut(chunk_bytes).enumerate() {
                let y_start = tid * rows_per_chunk;
                let y_count = chunk.len() / (out_w * 3);
                s.spawn(move || {
                    for ry in 0..y_count {
                        let y = y_start + ry;
                        let sy = (oy + (y as f64) * scale_y).clamp(0.0, (bg_h - 2) as f64);
                        let yi = sy.floor() as usize;
                        let fy = ((sy - yi as f64) * 256.0) as u32;
                        let ify = 256 - fy;
                        let row0 = yi * bg_w * 3;
                        let row1 = (yi + 1) * bg_w * 3;
                        let ov_row = y * out_w * 4;
                        let dst_row = ry * out_w * 3;

                        for x in 0..out_w {
                            let xi = x_idx_ref[x];
                            let fx = x_fx_ref[x];
                            let ifx = 256 - fx;
                            let w00 = ifx * ify;
                            let w10 = fx * ify;
                            let w01 = ifx * fy;
                            let w11 = fx * fy;

                            let p00 = row0 + xi * 3;
                            let p10 = p00 + 3;
                            let p01 = row1 + xi * 3;
                            let p11 = p01 + 3;

                            let mut r = ((bg_ref[p00] as u32 * w00
                                + bg_ref[p10] as u32 * w10
                                + bg_ref[p01] as u32 * w01
                                + bg_ref[p11] as u32 * w11)
                                >> 16) as u8;
                            let mut g = ((bg_ref[p00 + 1] as u32 * w00
                                + bg_ref[p10 + 1] as u32 * w10
                                + bg_ref[p01 + 1] as u32 * w01
                                + bg_ref[p11 + 1] as u32 * w11)
                                >> 16) as u8;
                            let mut b = ((bg_ref[p00 + 2] as u32 * w00
                                + bg_ref[p10 + 2] as u32 * w10
                                + bg_ref[p01 + 2] as u32 * w01
                                + bg_ref[p11 + 2] as u32 * w11)
                                >> 16) as u8;

                            let o = ov_row + x * 4;
                            let a = ov_ref[o + 3];
                            if a != 0 {
                                if a == 255 {
                                    r = ov_ref[o];
                                    g = ov_ref[o + 1];
                                    b = ov_ref[o + 2];
                                } else {
                                    let a32 = a as u32;
                                    let inv = 255 - a32;
                                    r = ((r as u32 * inv + ov_ref[o] as u32 * a32) / 255) as u8;
                                    g = ((g as u32 * inv + ov_ref[o + 1] as u32 * a32) / 255) as u8;
                                    b = ((b as u32 * inv + ov_ref[o + 2] as u32 * a32) / 255) as u8;
                                }
                            }
                            let d = dst_row + x * 3;
                            chunk[d] = r;
                            chunk[d + 1] = g;
                            chunk[d + 2] = b;
                        }
                    }
                });
            }
        });

        out.write_all(&frame_buf)?;
    }
    out.flush()?;
    Ok(())
}

#[inline(always)]
fn fast_blend(bg: u8, fg: u8, a: u32, inv: u32) -> u8 {
    let sum = (bg as u32) * inv + (fg as u32) * a;
    ((sum + 1 + (sum >> 8)) >> 8) as u8
}

#[inline(always)]
fn rgb_to_y(r: u8, g: u8, b: u8) -> u8 {
    let y = ((66 * (r as i32) + 129 * (g as i32) + 25 * (b as i32) + 128) >> 8) + 16;
    y.clamp(16, 235) as u8
}

#[inline(always)]
fn rgb_to_u(r: u32, g: u32, b: u32) -> u8 {
    let r4 = (r >> 2) as i32;
    let g4 = (g >> 2) as i32;
    let b4 = (b >> 2) as i32;
    let u = ((-38 * r4 - 74 * g4 + 112 * b4 + 128) >> 8) + 128;
    u.clamp(16, 240) as u8
}

#[inline(always)]
fn rgb_to_v(r: u32, g: u32, b: u32) -> u8 {
    let r4 = (r >> 2) as i32;
    let g4 = (g >> 2) as i32;
    let b4 = (b >> 2) as i32;
    let v = ((112 * r4 - 94 * g4 - 18 * b4 + 128) >> 8) + 128;
    v.clamp(16, 240) as u8
}

fn run_photo_i420(args: &[String]) -> io::Result<()> {
    if args.len() < 9 {
        return Err(io::Error::new(io::ErrorKind::InvalidInput, "photo_i420 args missing"));
    }
    let bg_path = &args[0];
    let bg_w: usize = args[1].parse().unwrap();
    let bg_h: usize = args[2].parse().unwrap();
    let ov_path = &args[3];
    let frames: usize = args[4].parse().unwrap();
    let z0: f64 = args[5].parse().unwrap();
    let z1: f64 = args[6].parse().unwrap();
    let pan_x: f64 = args[7].parse().unwrap();
    let pan_y: f64 = args[8].parse().unwrap();
    let out_w: usize = if args.len() >= 11 { args[9].parse().unwrap_or(W) } else { W };
    let out_h: usize = if args.len() >= 11 { args[10].parse().unwrap_or(H) } else { H };
    let req_threads: usize = if args.len() >= 12 { args[11].parse().unwrap_or(3) } else { 3 };
    let threads = req_threads.max(1).min(12);
    let fx_mode: usize = if args.len() >= 13 { args[12].parse().unwrap_or(0) } else { 0 };
    let grade_mode: usize = if args.len() >= 14 { args[13].parse().unwrap_or(0) } else { 0 };
    let prog0: f64 = if args.len() >= 15 { args[14].parse().unwrap_or(-1.0) } else { -1.0 };
    let prog1: f64 = if args.len() >= 16 { args[15].parse().unwrap_or(-1.0) } else { -1.0 };

    let bg = fs::read(bg_path)?;
    let ov = fs::read(ov_path)?;
    assert_eq!(bg.len(), bg_w * bg_h * 3);
    assert_eq!(ov.len(), out_w * out_h * 4);

    // Precompute active RGBA x-bounds per row so ~80% transparent rows skip overlay loads
    let mut ov_bounds = vec![(out_w, 0usize); out_h];
    for y in 0..out_h {
        let row_o = y * out_w * 4;
        let mut min_x = out_w;
        let mut max_x = 0usize;
        for x in 0..out_w {
            if ov[row_o + x * 4 + 3] != 0 {
                if x < min_x {
                    min_x = x;
                }
                max_x = x + 1;
            }
        }
        ov_bounds[y] = (min_x, max_x);
    }

    let y_len = out_w * out_h;
    let cw = out_w / 2;
    let ch = out_h / 2;
    let uv_len = cw * ch;
    let total_i420 = y_len + uv_len * 2;

    let mut y_buf = vec![0u8; y_len];
    let mut u_buf = vec![0u8; uv_len];
    let mut v_buf = vec![0u8; uv_len];
    let mut x_idx = vec![0usize; out_w];
    let mut x_fx = vec![0u32; out_w];

    // Chunk strictly along even row boundaries so every 2x2 chroma cell stays cleanly inside one thread
    let pair_rows = ch;
    let pairs_per_chunk = (pair_rows + threads - 1) / threads;
    let y_chunk_bytes = pairs_per_chunk * 2 * out_w;
    let uv_chunk_bytes = pairs_per_chunk * cw;

    let stdout = io::stdout();
    let mut out = BufWriter::with_capacity(total_i420, stdout.lock());

    for f in 0..frames {
        let t = if frames <= 1 { 0.0 } else { f as f64 / (frames - 1) as f64 };
        // Smooth ease-in-out curve for cinematic inertia instead of robotic linear motion
        let ease = 0.5 * (t + t * t * (3.0 - 2.0 * t));
        let shake_amp = if fx_mode == 1 && t < 0.35 { (-9.0 * t).exp() * 24.0 } else { 0.0 };
        let z_punch = if fx_mode == 1 && f < 6 { 0.025 * (1.0 - (f as f64) / 6.0) } else { 0.0 };
        let zoom = z0 + (z1 - z0) * ease + z_punch;
        let view_w = (bg_w as f64) / zoom;
        let view_h = (bg_h as f64) / zoom;
        let max_ox = (bg_w as f64 - view_w).max(0.0);
        let max_oy = (bg_h as f64 - view_h).max(0.0);
        let ox = (max_ox * (0.5 + pan_x * (ease - 0.5)) + shake_amp * (f as f64 * 1.4).sin()).clamp(0.0, max_ox);
        let oy = (max_oy * (0.5 + pan_y * (ease - 0.5)) + shake_amp * (f as f64 * 1.9).cos()).clamp(0.0, max_oy);
        let scale_x = view_w / (out_w as f64);
        let scale_y = view_h / (out_h as f64);

        for x in 0..out_w {
            let sx = (ox + (x as f64) * scale_x).clamp(0.0, (bg_w - 2) as f64);
            let xi = sx.floor() as usize;
            x_idx[x] = xi;
            x_fx[x] = ((sx - xi as f64) * 256.0) as u32;
        }

        let x_idx_ref = &x_idx;
        let x_fx_ref = &x_fx;
        let bg_ref = &bg;
        let ov_ref = &ov;
        let bounds_ref = &ov_bounds;

        thread::scope(|s| {
            let y_chunks = y_buf.chunks_mut(y_chunk_bytes);
            let u_chunks = u_buf.chunks_mut(uv_chunk_bytes);
            let v_chunks = v_buf.chunks_mut(uv_chunk_bytes);

            for (tid, ((yc, uc), vc)) in y_chunks.zip(u_chunks).zip(v_chunks).enumerate() {
                let py_start = tid * pairs_per_chunk;
                let pair_cnt = uc.len() / cw;
                s.spawn(move || {
                    for pr in 0..pair_cnt {
                        let y_even = (py_start + pr) * 2;
                        let y_odd = y_even + 1;

                        let sy0 = (oy + (y_even as f64) * scale_y).clamp(0.0, (bg_h - 2) as f64);
                        let yi0 = sy0.floor() as usize;
                        let fy0 = ((sy0 - yi0 as f64) * 256.0) as u32;
                        let ify0 = 256 - fy0;
                        let row0_a = yi0 * bg_w * 3;
                        let row1_a = (yi0 + 1) * bg_w * 3;

                        let sy1 = (oy + (y_odd as f64) * scale_y).clamp(0.0, (bg_h - 2) as f64);
                        let yi1 = sy1.floor() as usize;
                        let fy1 = ((sy1 - yi1 as f64) * 256.0) as u32;
                        let ify1 = 256 - fy1;
                        let row0_b = yi1 * bg_w * 3;
                        let row1_b = (yi1 + 1) * bg_w * 3;

                        let ydst0 = pr * 2 * out_w;
                        let ydst1 = ydst0 + out_w;
                        let uvdst = pr * cw;

                        let (ov0_min, ov0_max) = bounds_ref[y_even];
                        let (ov1_min, ov1_max) = bounds_ref[y_odd];
                        let ov_row0 = y_even * out_w * 4;
                        let ov_row1 = y_odd * out_w * 4;

                        for cx in 0..cw {
                            let x0 = cx * 2;
                            let x1 = x0 + 1;

                            // Pixel (x0, y_even)
                            let (mut r00, mut g00, mut b00) = {
                                let xi = x_idx_ref[x0];
                                let fx = x_fx_ref[x0];
                                let ifx = 256 - fx;
                                let (w00, w10, w01, w11) = (ifx * ify0, fx * ify0, ifx * fy0, fx * fy0);
                                let p00 = row0_a + xi * 3;
                                let p10 = p00 + 3;
                                let p01 = row1_a + xi * 3;
                                let p11 = p01 + 3;
                                (
                                    ((bg_ref[p00] as u32 * w00 + bg_ref[p10] as u32 * w10 + bg_ref[p01] as u32 * w01 + bg_ref[p11] as u32 * w11) >> 16) as u8,
                                    ((bg_ref[p00 + 1] as u32 * w00 + bg_ref[p10 + 1] as u32 * w10 + bg_ref[p01 + 1] as u32 * w01 + bg_ref[p11 + 1] as u32 * w11) >> 16) as u8,
                                    ((bg_ref[p00 + 2] as u32 * w00 + bg_ref[p10 + 2] as u32 * w10 + bg_ref[p01 + 2] as u32 * w01 + bg_ref[p11 + 2] as u32 * w11) >> 16) as u8,
                                )
                            };
                            // Pixel (x1, y_even)
                            let (mut r10, mut g10, mut b10) = {
                                let xi = x_idx_ref[x1];
                                let fx = x_fx_ref[x1];
                                let ifx = 256 - fx;
                                let (w00, w10, w01, w11) = (ifx * ify0, fx * ify0, ifx * fy0, fx * fy0);
                                let p00 = row0_a + xi * 3;
                                let p10 = p00 + 3;
                                let p01 = row1_a + xi * 3;
                                let p11 = p01 + 3;
                                (
                                    ((bg_ref[p00] as u32 * w00 + bg_ref[p10] as u32 * w10 + bg_ref[p01] as u32 * w01 + bg_ref[p11] as u32 * w11) >> 16) as u8,
                                    ((bg_ref[p00 + 1] as u32 * w00 + bg_ref[p10 + 1] as u32 * w10 + bg_ref[p01 + 1] as u32 * w01 + bg_ref[p11 + 1] as u32 * w11) >> 16) as u8,
                                    ((bg_ref[p00 + 2] as u32 * w00 + bg_ref[p10 + 2] as u32 * w10 + bg_ref[p01 + 2] as u32 * w01 + bg_ref[p11 + 2] as u32 * w11) >> 16) as u8,
                                )
                            };
                            // Pixel (x0, y_odd)
                            let (mut r01, mut g01, mut b01) = {
                                let xi = x_idx_ref[x0];
                                let fx = x_fx_ref[x0];
                                let ifx = 256 - fx;
                                let (w00, w10, w01, w11) = (ifx * ify1, fx * ify1, ifx * fy1, fx * fy1);
                                let p00 = row0_b + xi * 3;
                                let p10 = p00 + 3;
                                let p01 = row1_b + xi * 3;
                                let p11 = p01 + 3;
                                (
                                    ((bg_ref[p00] as u32 * w00 + bg_ref[p10] as u32 * w10 + bg_ref[p01] as u32 * w01 + bg_ref[p11] as u32 * w11) >> 16) as u8,
                                    ((bg_ref[p00 + 1] as u32 * w00 + bg_ref[p10 + 1] as u32 * w10 + bg_ref[p01 + 1] as u32 * w01 + bg_ref[p11 + 1] as u32 * w11) >> 16) as u8,
                                    ((bg_ref[p00 + 2] as u32 * w00 + bg_ref[p10 + 2] as u32 * w10 + bg_ref[p01 + 2] as u32 * w01 + bg_ref[p11 + 2] as u32 * w11) >> 16) as u8,
                                )
                            };
                            // Pixel (x1, y_odd)
                            let (mut r11, mut g11, mut b11) = {
                                let xi = x_idx_ref[x1];
                                let fx = x_fx_ref[x1];
                                let ifx = 256 - fx;
                                let (w00, w10, w01, w11) = (ifx * ify1, fx * ify1, ifx * fy1, fx * fy1);
                                let p00 = row0_b + xi * 3;
                                let p10 = p00 + 3;
                                let p01 = row1_b + xi * 3;
                                let p11 = p01 + 3;
                                (
                                    ((bg_ref[p00] as u32 * w00 + bg_ref[p10] as u32 * w10 + bg_ref[p01] as u32 * w01 + bg_ref[p11] as u32 * w11) >> 16) as u8,
                                    ((bg_ref[p00 + 1] as u32 * w00 + bg_ref[p10 + 1] as u32 * w10 + bg_ref[p01 + 1] as u32 * w01 + bg_ref[p11 + 1] as u32 * w11) >> 16) as u8,
                                    ((bg_ref[p00 + 2] as u32 * w00 + bg_ref[p10 + 2] as u32 * w10 + bg_ref[p01 + 2] as u32 * w01 + bg_ref[p11 + 2] as u32 * w11) >> 16) as u8,
                                )
                            };

                            if x1 >= ov0_min && x0 < ov0_max {
                                let o0 = ov_row0 + x0 * 4;
                                let a0 = ov_ref[o0 + 3];
                                if a0 == 255 {
                                    r00 = ov_ref[o0]; g00 = ov_ref[o0 + 1]; b00 = ov_ref[o0 + 2];
                                } else if a0 != 0 {
                                    let inv = 255 - a0 as u32;
                                    r00 = fast_blend(r00, ov_ref[o0], a0 as u32, inv);
                                    g00 = fast_blend(g00, ov_ref[o0 + 1], a0 as u32, inv);
                                    b00 = fast_blend(b00, ov_ref[o0 + 2], a0 as u32, inv);
                                }
                                let o1 = o0 + 4;
                                let a1 = ov_ref[o1 + 3];
                                if a1 == 255 {
                                    r10 = ov_ref[o1]; g10 = ov_ref[o1 + 1]; b10 = ov_ref[o1 + 2];
                                } else if a1 != 0 {
                                    let inv = 255 - a1 as u32;
                                    r10 = fast_blend(r10, ov_ref[o1], a1 as u32, inv);
                                    g10 = fast_blend(g10, ov_ref[o1 + 1], a1 as u32, inv);
                                    b10 = fast_blend(b10, ov_ref[o1 + 2], a1 as u32, inv);
                                }
                            }
                            if x1 >= ov1_min && x0 < ov1_max {
                                let o0 = ov_row1 + x0 * 4;
                                let a0 = ov_ref[o0 + 3];
                                if a0 == 255 {
                                    r01 = ov_ref[o0]; g01 = ov_ref[o0 + 1]; b01 = ov_ref[o0 + 2];
                                } else if a0 != 0 {
                                    let inv = 255 - a0 as u32;
                                    r01 = fast_blend(r01, ov_ref[o0], a0 as u32, inv);
                                    g01 = fast_blend(g01, ov_ref[o0 + 1], a0 as u32, inv);
                                    b01 = fast_blend(b01, ov_ref[o0 + 2], a0 as u32, inv);
                                }
                                let o1 = o0 + 4;
                                let a1 = ov_ref[o1 + 3];
                                if a1 == 255 {
                                    r11 = ov_ref[o1]; g11 = ov_ref[o1 + 1]; b11 = ov_ref[o1 + 2];
                                } else if a1 != 0 {
                                    let inv = 255 - a1 as u32;
                                    r11 = fast_blend(r11, ov_ref[o1], a1 as u32, inv);
                                    g11 = fast_blend(g11, ov_ref[o1 + 1], a1 as u32, inv);
                                    b11 = fast_blend(b11, ov_ref[o1 + 2], a1 as u32, inv);
                                }
                            }

                            yc[ydst0 + x0] = rgb_to_y(r00, g00, b00);
                            yc[ydst0 + x1] = rgb_to_y(r10, g10, b10);
                            yc[ydst1 + x0] = rgb_to_y(r01, g01, b01);
                            yc[ydst1 + x1] = rgb_to_y(r11, g11, b11);

                            let rs = r00 as u32 + r10 as u32 + r01 as u32 + r11 as u32;
                            let gs = g00 as u32 + g10 as u32 + g01 as u32 + g11 as u32;
                            let bs = b00 as u32 + b10 as u32 + b01 as u32 + b11 as u32;
                            uc[uvdst + cx] = rgb_to_u(rs, gs, bs);
                            vc[uvdst + cx] = rgb_to_v(rs, gs, bs);
                        }
                    }
                });
            }
        });

        // Scene-specific emotional color grade directly on chroma/luma planes (0ms CPU overhead)
        if grade_mode != 0 {
            let (du, dv): (i16, i16) = match grade_mode {
                1 => (-6, 12),  // Crisis crimson / amber urgency
                2 => (10, -8),  // Cold 3 deg C steel survival blue
                _ => (-8, 6),   // Golden sunrise recovery warmth
            };
            for idx_uv in 0..uv_len {
                u_buf[idx_uv] = (u_buf[idx_uv] as i16 + du).clamp(16, 240) as u8;
                v_buf[idx_uv] = (v_buf[idx_uv] as i16 + dv).clamp(16, 240) as u8;
            }
        }
        // Subtle 4-frame impact exposure pulse on crisis cut arrival
        if fx_mode == 1 && f < 4 {
            let boost = (4 - f) as i16 * 12;
            for y_row in 280..out_h.saturating_sub(420) {
                let row_off = y_row * out_w;
                for x in 0..out_w {
                    y_buf[row_off + x] = (y_buf[row_off + x] as i16 + boost).min(235) as u8;
                }
            }
        }
        // Moving vertical telemetry radar sweep across diagram/archive zone (fx_mode 2 or 3)
        if fx_mode == 2 || fx_mode == 3 {
            let scan_y = ((640.0 + (t * 1600.0)) as usize).min(out_h - 460);
            for dy in 0..6usize {
                let y = scan_y + dy;
                let row_off = y * out_w;
                let boost = if dy == 2 || dy == 3 { 48 } else { 22 };
                for x in 140..out_w.saturating_sub(140) {
                    y_buf[row_off + x] = y_buf[row_off + x].saturating_add(boost).min(235);
                }
            }
        }
        // Smooth documentary timeline progress bar cleanly inside safe zone (x=140..1856, y=2854..2862)
        if prog0 >= 0.0 && prog1 >= prog0 {
            let p_cur = (prog0 + (prog1 - prog0) * t).clamp(0.0, 1.0);
            let bar_x0 = 140usize;
            let bar_x1 = 1856usize.min(out_w.saturating_sub(140));
            let active_x1 = bar_x0 + (((bar_x1 - bar_x0) as f64) * p_cur) as usize;
            let bar_y0 = (out_h * 2854) / 3840;
            let bar_y1 = (bar_y0 + 8).min(out_h);
            for y in bar_y0..bar_y1 {
                let r_off = y * out_w;
                for x in bar_x0..bar_x1 {
                    y_buf[r_off + x] = if x <= active_x1 { 215 } else { 42 };
                }
                if (y & 1) == 0 {
                    let cy = y >> 1;
                    let c_off = cy * cw;
                    for x in (bar_x0..active_x1).step_by(2) {
                        let cx = x >> 1;
                        u_buf[c_off + cx] = 175; // crisp telemetry cyan U
                        v_buf[c_off + cx] = 86;  // crisp telemetry cyan V
                    }
                }
            }
        }

        out.write_all(&y_buf)?;
        out.write_all(&u_buf)?;
        out.write_all(&v_buf)?;
    }
    out.flush()?;
    Ok(())
}

fn run_graphic(args: &[String]) -> io::Result<()> {
    if args.len() < 4 {
        return Err(io::Error::new(io::ErrorKind::InvalidInput, "graphic args missing"));
    }
    let base_path = &args[0];
    let ov_path = &args[1];
    let mode: usize = args[2].parse().unwrap();
    let frames: usize = args[3].parse().unwrap();

    let base_rgb = fs::read(base_path)?;
    let ov = fs::read(ov_path)?;
    assert_eq!(base_rgb.len(), FRAME_BYTES);
    assert_eq!(ov.len(), W * H * 4);

    let threads = thread::available_parallelism().map(|n| n.get()).unwrap_or(4).min(12);
    let mut frame_buf = vec![0u8; FRAME_BYTES];

    let stdout = io::stdout();
    let mut out = BufWriter::with_capacity(FRAME_BYTES, stdout.lock());

    let cyan = [56u8, 189u8, 248u8];
    let amber = [245u8, 158u8, 11u8];
    let white = [245u8, 248u8, 255u8];

    for f in 0..frames {
        let t = if frames <= 1 { 0.0f32 } else { f as f32 / (frames - 1) as f32 };
        frame_buf.copy_from_slice(&base_rgb);

        match mode % 5 {
            0 => {
                // Hydrological Drift Route animation
                let pts = [(210.0f32, 460.0f32), (410.0, 620.0), (630.0, 780.0), (820.0, 960.0)];
                let seg_t = t * 3.0;
                for i in 0..3 {
                    if seg_t >= i as f32 {
                        let frac = (seg_t - i as f32).min(1.0);
                        let x2 = pts[i].0 + (pts[i + 1].0 - pts[i].0) * frac;
                        let y2 = pts[i].1 + (pts[i + 1].1 - pts[i].1) * frac;
                        draw_thick_line(&mut frame_buf, pts[i].0, pts[i].1, x2, y2, 7.0, cyan, 110);
                        draw_thick_line(&mut frame_buf, pts[i].0, pts[i].1, x2, y2, 4.0, cyan, 255);
                        if frac < 1.0 || i == 2 {
                            draw_filled_circle(&mut frame_buf, x2, y2, 11.0, white, 240);
                        }
                    }
                }
                for (idx, &(nx, ny)) in pts.iter().enumerate() {
                    if seg_t >= idx as f32 - 0.1 {
                        let col = if idx == 3 { amber } else { cyan };
                        draw_filled_circle(&mut frame_buf, nx, ny, 16.0, col, 255);
                        draw_ring(&mut frame_buf, nx, ny, 16.0, 3.0, white, 255);
                        let pulse_r = 22.0 + ((t * 6.0 + idx as f32).sin() * 0.5 + 0.5) * 14.0;
                        draw_ring(&mut frame_buf, nx, ny, pulse_r, 2.5, col, 160);
                    }
                }
            }
            1 => {
                // Digital Evidence Log (CDR + CCTV) progressive highlight
                for i in 0..4 {
                    let y0 = 420 + i * 165;
                    if t >= (i as f32) * 0.22 {
                        draw_rect_outline(&mut frame_buf, 80, y0, 980, y0 + 125, 4, cyan, 240);
                        fill_rect(&mut frame_buf, 84, y0 + 4, 96, y0 + 121, cyan, 210);
                    }
                }
                // Subtle scanning sweep line across cards
                let sy = (410.0 + t * 650.0) as usize;
                fill_rect(&mut frame_buf, 80, sy, 980, (sy + 4).min(1090), cyan, 120);
            }
            2 => {
                // Investigative & Legal Standard animated bar & beacon
                let fill_w = (910.0 * t) as usize;
                fill_rect(&mut frame_buf, 85, 760, 85 + fill_w, 780, cyan, 255);
                draw_filled_circle(&mut frame_buf, (85 + fill_w) as f32, 770.0, 14.0, white, 230);
                let pulse = (140.0 + ((t * 10.0).sin() * 0.5 + 0.5) * 115.0) as u8;
                draw_rect_outline(&mut frame_buf, 85, 420, 995, 680, 4, amber, pulse);
            }
            3 => {
                // 7-Month Forensic Lab DNA Timeline animation
                let tip_y = 430.0 + 590.0 * t;
                draw_thick_line(&mut frame_buf, 180.0, 430.0, 180.0, tip_y, 5.0, cyan, 110);
                draw_thick_line(&mut frame_buf, 180.0, 430.0, 180.0, tip_y, 3.0, cyan, 255);
                let ys = [450.0f32, 700.0, 950.0];
                for (idx, &my) in ys.iter().enumerate() {
                    if t >= (idx as f32) * 0.30 {
                        let col = if idx == 2 { amber } else { cyan };
                        draw_filled_circle(&mut frame_buf, 180.0, my, 18.0, col, 255);
                        draw_ring(&mut frame_buf, 180.0, my, 18.0, 3.0, white, 255);
                        let pulse_r = 24.0 + ((t * 7.0).sin() * 0.5 + 0.5) * 12.0;
                        draw_ring(&mut frame_buf, 180.0, my, pulse_r, 2.5, col, 170);
                    }
                }
            }
            _ => {
                // Nexpo / LEMMiNO style Simulated UI & Biometric Wedding-Photo Reverse Search
                let red = [239u8, 68u8, 68u8];
                let locked = t >= 0.48;
                let frame_col = if locked { red } else { cyan };
                let sy = 410 + ((t * 420.0) as usize % 420);
                fill_rect(&mut frame_buf, 110, sy, 970, (sy + 5).min(850), frame_col, 200);
                draw_rect_outline(&mut frame_buf, 105, 405, 975, 855, 3, frame_col, 220);
                if locked {
                    let pulse = (160.0 + ((t * 14.0).sin() * 0.5 + 0.5) * 95.0) as u8;
                    draw_rect_outline(&mut frame_buf, 270, 455, 810, 795, 5, red, pulse);
                    draw_ring(&mut frame_buf, 540.0, 625.0, 75.0 + ((t * 12.0).sin() * 10.0), 3.0, red, 210);
                }
                // Animated similarity progress bar at y=910
                fill_rect(&mut frame_buf, 110, 910, 970, 932, [28, 40, 58], 255);
                let fill = (860.0 * t.min(0.985)) as usize;
                fill_rect(&mut frame_buf, 110, 910, 110 + fill, 932, frame_col, 255);
            }
        }

        // Crisp safe-zone beat progress bar
        fill_rect(&mut frame_buf, 75, 1178, 955, 1184, [35, 48, 68], 200);
        fill_rect(&mut frame_buf, 75, 1178, 75 + (880.0 * t) as usize, 1184, cyan, 255);

        composite_overlay_parallel(&mut frame_buf, &ov, threads);
        out.write_all(&frame_buf)?;
    }
    out.flush()?;
    Ok(())
}

fn run_clip(args: &[String]) -> io::Result<()> {
    if args.len() < 3 {
        return Err(io::Error::new(io::ErrorKind::InvalidInput, "clip args missing"));
    }
    let ov_path = &args[0];
    let emotion = args[1].as_str();
    let frames: usize = args[2].parse().unwrap();

    let ov = fs::read(ov_path)?;
    assert_eq!(ov.len(), W * H * 4);

    let threads = thread::available_parallelism().map(|n| n.get()).unwrap_or(4).min(12);
    let rows_per_chunk = (H + threads - 1) / threads;
    let chunk_bytes = rows_per_chunk * W * 3;
    let mut frame_buf = vec![0u8; FRAME_BYTES];

    let stdin = io::stdin();
    let mut inp = BufReader::with_capacity(FRAME_BYTES, stdin.lock());
    let stdout = io::stdout();
    let mut out = BufWriter::with_capacity(FRAME_BYTES, stdout.lock());

    for f in 0..frames {
        match inp.read_exact(&mut frame_buf) {
            Ok(_) => {}
            Err(e) if e.kind() == io::ErrorKind::UnexpectedEof => break,
            Err(e) => return Err(e),
        }
        let t = if frames <= 1 { 0.0f32 } else { f as f32 / (frames - 1) as f32 };
        let ov_ref = &ov;

        // Per-frame emotion color grading + top/bottom dark scrims (parallel over rows)
        thread::scope(|s| {
            for (tid, chunk) in frame_buf.chunks_mut(chunk_bytes).enumerate() {
                let y_start = tid * rows_per_chunk;
                let y_count = chunk.len() / (W * 3);
                s.spawn(move || {
                    for ry in 0..y_count {
                        let y = y_start + ry;
                        let yf = (y as f32) / (H as f32);
                        // Safe-zone darkening for top HUD (y < 18%) and bottom caption card (y > 58%)
                        let scrim = if yf > 0.58 {
                            ((yf - 0.58) / 0.34).min(1.0) * 0.78
                        } else if yf < 0.17 {
                            ((0.17 - yf) / 0.17).min(1.0) * 0.55
                        } else {
                            0.0
                        };
                        let row_off = ry * W * 3;
                        let ov_row = y * W * 4;

                        for x in 0..W {
                            let d = row_off + x * 3;
                            let mut r = chunk[d] as f32;
                            let mut g = chunk[d + 1] as f32;
                            let mut b = chunk[d + 2] as f32;

                            match emotion {
                                "celebration_to_danger" => {
                                    if t < 0.55 {
                                        // Warm lively shadi celebration tint
                                        r = (r * 1.08 + 8.0).min(255.0);
                                        g = (g * 1.02 + 3.0).min(255.0);
                                        b = (b * 0.92).min(255.0);
                                    } else {
                                        // Sudden shift to danger! Desaturate + pulsing red danger glow
                                        let dt = (t - 0.55) / 0.45;
                                        let luma = 0.30 * r + 0.59 * g + 0.11 * b;
                                        let pulse = ((dt * 12.0).sin() * 0.5 + 0.5) * 0.45 + 0.35;
                                        let xf = (x as f32) / (W as f32);
                                        let edge = ((xf - 0.5).abs() * 1.5).max((yf - 0.45).abs() * 1.3).min(1.0);
                                        let red_glow = edge * pulse;
                                        r = luma * 0.72 + r * 0.28 + 115.0 * red_glow;
                                        g = luma * 0.52 + g * 0.20;
                                        b = luma * 0.52 + b * 0.20;
                                    }
                                }
                                "danger_siren" => {
                                    // Subtle red/blue police siren alternation along edges + moody contrast
                                    let luma = 0.3 * r + 0.59 * g + 0.11 * b;
                                    let phase = (t * 9.0).sin();
                                    let xf = (x as f32) / (W as f32);
                                    let edge = ((xf - 0.5).abs() * 1.6).max((yf - 0.45).abs() * 1.2).min(1.0);
                                    r = (luma * 0.45 + r * 0.55) + if phase > 0.0 { 85.0 * phase * edge } else { 0.0 };
                                    g = luma * 0.45 + g * 0.50;
                                    b = (luma * 0.45 + b * 0.55) + if phase < 0.0 { 95.0 * (-phase) * edge } else { 0.0 };
                                }
                                "tech_scan" => {
                                    // Cool cyan forensic intelligence tint + scanning beam
                                    r *= 0.80;
                                    g = (g * 0.98 + 8.0).min(255.0);
                                    b = (b * 1.15 + 16.0).min(255.0);
                                    let scan_y = (t * 0.65 + 0.15) * (H as f32);
                                    let dist_s = ((y as f32) - scan_y).abs();
                                    if dist_s < 5.0 {
                                        let glow = 1.0 - dist_s / 5.0;
                                        r += 40.0 * glow;
                                        g += 150.0 * glow;
                                        b += 210.0 * glow;
                                    }
                                }
                                "noir_crt" => {
                                    // Nexpo/JCS analog surveillance CRT texture + desaturated cold blue
                                    let luma = 0.29 * r + 0.59 * g + 0.12 * b;
                                    let crt = if y % 4 == 0 { 0.84 } else { 1.0 };
                                    r = (luma * 0.65 + r * 0.25) * crt;
                                    g = (luma * 0.72 + g * 0.28) * crt;
                                    b = (luma * 0.85 + b * 0.35 + 12.0) * crt;
                                }
                                _ => {}
                            }

                            // Darken slate top/bottom safe zones
                            if scrim > 0.0 {
                                r = r * (1.0 - scrim) + 11.0 * scrim;
                                g = g * (1.0 - scrim) + 19.0 * scrim;
                                b = b * (1.0 - scrim) + 30.0 * scrim;
                            }

                            let mut ru = r.clamp(0.0, 255.0) as u8;
                            let mut gu = g.clamp(0.0, 255.0) as u8;
                            let mut bu = b.clamp(0.0, 255.0) as u8;

                            let o = ov_row + x * 4;
                            let a = ov_ref[o + 3];
                            if a != 0 {
                                if a == 255 {
                                    ru = ov_ref[o];
                                    gu = ov_ref[o + 1];
                                    bu = ov_ref[o + 2];
                                } else {
                                    let a32 = a as u32;
                                    let inv = 255 - a32;
                                    ru = ((ru as u32 * inv + ov_ref[o] as u32 * a32) / 255) as u8;
                                    gu = ((gu as u32 * inv + ov_ref[o + 1] as u32 * a32) / 255) as u8;
                                    bu = ((bu as u32 * inv + ov_ref[o + 2] as u32 * a32) / 255) as u8;
                                }
                            }
                            chunk[d] = ru;
                            chunk[d + 1] = gu;
                            chunk[d + 2] = bu;
                        }
                    }
                });
            }
        });

        // Draw crisp AI target-lock & danger alert bracket during the second half of celebration_to_danger
        if emotion == "celebration_to_danger" && t >= 0.55 {
            let red = [239u8, 68u8, 68u8];
            let alpha = 235u8;
            draw_rect_outline(&mut frame_buf, 290, 380, 790, 920, 5, red, alpha);
            draw_ring(&mut frame_buf, 540.0, 650.0, 95.0 + ((t * 14.0).sin() * 12.0), 4.0, red, 210);
        }

        // Subtle safe-zone progress bar
        fill_rect(&mut frame_buf, 75, 1178, 955, 1184, [35, 48, 68], 200);
        let bar_col = if emotion == "celebration_to_danger" && t >= 0.55 {
            [239u8, 68u8, 68u8]
        } else {
            [56u8, 189u8, 248u8]
        };
        fill_rect(&mut frame_buf, 75, 1178, 75 + (880.0 * t) as usize, 1184, bar_col, 255);

        out.write_all(&frame_buf)?;
    }
    out.flush()?;
    Ok(())
}

fn main() {
    let args: Vec<String> = env::args().collect();
    if args.len() < 2 {
        eprintln!("Usage: rust_compositor <photo|graphic|clip> ...");
        std::process::exit(1);
    }
    let res = match args[1].as_str() {
        "photo" => run_photo(&args[2..]),
        "photo_i420" => run_photo_i420(&args[2..]),
        "graphic" => run_graphic(&args[2..]),
        "clip" => run_clip(&args[2..]),
        _ => {
            eprintln!("Unknown mode: {}", args[1]);
            std::process::exit(1);
        }
    };
    if let Err(e) = res {
        // BrokenPipe is benign if ffmpeg closed early after exact frame count
        if e.kind() != io::ErrorKind::BrokenPipe {
            eprintln!("rust_compositor error: {e}");
            std::process::exit(1);
        }
    }
}
