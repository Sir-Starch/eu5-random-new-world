//! The arithmetic of the fantasy land networks (`rnw.fantasy_land`, [ADR 0014]): the
//! neighbourhoods a convolution multiplies, the matrix products, group normalisation, SiLU and
//! softmax, the time features and the noise.
//!
//! Unlike the rest of the module these work on floats, and a world made with a fantasy land
//! depends on their every bit, so every bit is fixed here, on any processor, system and number of
//! threads. Each value is made by a fixed sequence of IEEE operations: a product's sum runs over
//! its depth in order, one fused multiply-add (exactly rounded, the same in a vector lane as
//! alone) a term, whatever the vector width and the blocking; a sum of the normalisation is taken
//! over chunks of a fixed size, added in their order; `exp`, `ln`, `sin` and `cos` are this
//! module's own, of additions, multiplications and bit operations, and never a system library's.
//! A processor without fused multiply-adds (none of the last decade) is refused, not served
//! differently. The results equal the NumPy reference (`tests/reference/fantasy.py`) to float
//! rounding.
//!
//! [ADR 0014]: ../../docs/adr/0014-fantasy-lands.md

use rayon::prelude::*;

use crate::hash::{GAMMA, mix64};

/// Pixels whose sums one task takes: fixed, so the sums are the same for any number of threads.
pub const CHUNK_PIXELS: usize = 4096;

/// The pixels of a convolution's taps (3 x 3), in the order of the weights' rows.
pub const TAPS: usize = 9;

/// A picture of `channels` floats a pixel, row by row.
#[derive(Clone, Copy)]
pub struct Picture<'a> {
    pub data: &'a [f32],
    pub height: usize,
    pub width: usize,
    pub channels: usize,
}

/// The output rows of a 3 px convolution with a zero border of 1 px, at `stride` 1 or 2, over the
/// picture or over the picture enlarged twice by repeating each pixel (`doubled`, the
/// nearest-neighbour enlargement before the convolution of an upsampling layer).
pub fn output_shape(source: &Picture, stride: usize, doubled: bool) -> (usize, usize) {
    let factor = if doubled { 2 } else { 1 };
    (
        source.height * factor / stride,
        source.width * factor / stride,
    )
}

/// The 3 x 3 neighbourhoods of the output rows from `top`, side by side: `out` holds a whole
/// number of output rows, each pixel's nine taps (row by row) of `channels` floats, zero outside
/// the picture. Each output row is one task.
pub fn gather(source: &Picture, stride: usize, doubled: bool, top: usize, out: &mut [f32]) {
    let channels = source.channels;
    let shift = usize::from(doubled);
    let (high, wide) = (source.height << shift, source.width << shift);
    let columns = wide / stride;
    let row_floats = columns * TAPS * channels;
    if row_floats == 0 {
        return;
    }
    out.par_chunks_mut(row_floats)
        .enumerate()
        .for_each(|(index, row)| {
            // coordinates of the picture with its border: the real pixel is one less
            let centre_row = (top + index) * stride;
            for (column, pixel) in row.chunks_mut(TAPS * channels).enumerate() {
                let centre_column = column * stride;
                for (tap, slot) in pixel.chunks_mut(channels).enumerate() {
                    let y = centre_row + tap / 3;
                    let x = centre_column + tap % 3;
                    if y == 0 || x == 0 || y > high || x > wide {
                        slot.fill(0.0);
                        continue;
                    }
                    let at = (((y - 1) >> shift) * source.width + ((x - 1) >> shift)) * channels;
                    slot.copy_from_slice(&source.data[at..at + channels]);
                }
            }
        });
}

/// A picture's floats and its channels: several side by side join their channels, as a
/// concatenation along the channels would join them.
pub type Part<'a> = (&'a [f32], usize);

fn parts_channels(parts: &[Part]) -> usize {
    parts.iter().map(|&(_, channels)| channels).sum()
}

/// Per-channel sums over the pixels of the joined pictures, of `value(channel, x)`, each chunk of
/// `CHUNK_PIXELS` summed by one task and the chunks added in their order.
fn channel_sums<F>(parts: &[Part], pixels: usize, value: F) -> Vec<f64>
where
    F: Fn(usize, f32) -> f64 + Sync,
{
    let channels = parts_channels(parts);
    let chunks = pixels.div_ceil(CHUNK_PIXELS);
    let partial: Vec<Vec<f64>> = (0..chunks)
        .into_par_iter()
        .map(|chunk| {
            let mut sums = vec![0.0_f64; channels];
            let (first, last) = (
                chunk * CHUNK_PIXELS,
                ((chunk + 1) * CHUNK_PIXELS).min(pixels),
            );
            let mut offset = 0;
            for &(data, width) in parts {
                let sums = &mut sums[offset..offset + width];
                for pixel in data[first * width..last * width].chunks_exact(width) {
                    for (channel, (sum, &x)) in sums.iter_mut().zip(pixel).enumerate() {
                        *sum += value(offset + channel, x);
                    }
                }
                offset += width;
            }
            sums
        })
        .collect();
    let mut total = vec![0.0_f64; channels];
    for sums in partial {
        for (sum, part) in total.iter_mut().zip(sums) {
            *sum += part;
        }
    }
    total
}

/// The mean and the (biased) variance of each of `groups` equal groups of the joined channels
/// over every pixel, as `torch.nn.GroupNorm` takes them: the mean first, then the squares of the
/// differences from it, in double precision.
pub fn moments(parts: &[Part], pixels: usize, groups: usize) -> (Vec<f64>, Vec<f64>) {
    let channels = parts_channels(parts);
    let each = channels / groups;
    let count = (pixels * each) as f64;
    let fold = |sums: Vec<f64>| -> Vec<f64> {
        sums.chunks_exact(each)
            .map(|group| group.iter().sum::<f64>() / count)
            .collect()
    };
    let mean = fold(channel_sums(parts, pixels, |_, x| f64::from(x)));
    let variance = fold(channel_sums(parts, pixels, |channel, x| {
        let difference = f64::from(x) - mean[channel / each];
        difference * difference
    }));
    (mean, variance)
}

/// `x * scale + shift` per channel of the joined pictures, then SiLU (`x / (1 + exp(-x))`) when
/// `silu`: a new picture of the joined channels.
pub fn affine(parts: &[Part], pixels: usize, scale: &[f32], shift: &[f32], silu: bool) -> Vec<f32> {
    let channels = parts_channels(parts);
    let mut out = vec![0.0_f32; pixels * channels];
    if channels == 0 {
        return out;
    }
    out.par_chunks_mut(CHUNK_PIXELS * channels)
        .enumerate()
        .for_each(|(chunk, block)| {
            let first = chunk * CHUNK_PIXELS;
            for (index, pixel) in block.chunks_exact_mut(channels).enumerate() {
                let mut offset = 0;
                for &(data, width) in parts {
                    let at = (first + index) * width;
                    let source = &data[at..at + width];
                    let target = &mut pixel[offset..offset + width];
                    let factors = scale[offset..offset + width].iter().zip(&shift[offset..]);
                    for ((value, &x), (&a, &b)) in target.iter_mut().zip(source).zip(factors) {
                        let y = x * a + b;
                        *value = if silu { y / (1.0 + exp(-y)) } else { y };
                    }
                    offset += width;
                }
            }
        });
    out
}

// ---------------------------------------------------------------------------------------------
// Elementary functions of fixed arithmetic

/// Below this `exp` is taken as 0 (it is under the smallest normal float).
const EXP_LOW: f32 = -87.0;
/// Above this `exp` is infinite.
const EXP_HIGH: f32 = 88.72;
const LOG2_E: f32 = std::f32::consts::LOG2_E;
// ln 2 in two parts: the first exact for any multiple below 2^15, the second the rest.
const LN2_HIGH: f32 = 0.693_359_4;
const LN2_LOW: f32 = -2.121_944_4e-4;

/// `e^x` in single precision, from Cody and Waite's reduction and a Taylor polynomial of degree 7
/// (within 2 units in the last place); 0 below `EXP_LOW`.
pub fn exp(x: f32) -> f32 {
    if x.is_nan() {
        return x;
    }
    if x > EXP_HIGH {
        return f32::INFINITY;
    }
    if x < EXP_LOW {
        return 0.0;
    }
    let k = (x * LOG2_E).round_ties_even();
    let r = (x - k * LN2_HIGH) - k * LN2_LOW;
    let mut p = 1.0 / 5040.0;
    for c in [
        1.0 / 720.0,
        1.0 / 120.0,
        1.0 / 24.0,
        1.0 / 6.0,
        0.5,
        1.0,
        1.0,
    ] {
        p = p * r + c;
    }
    // 2^k in two halves, each a normal float for every k this range gives (-126 to 128)
    let k = k as i32;
    let half = k / 2;
    p * power_of_two(half) * power_of_two(k - half)
}

fn power_of_two(k: i32) -> f32 {
    f32::from_bits(((k + 127) as u32) << 23)
}

const LN2_F64: f64 = std::f64::consts::LN_2;

/// `ln x` of a positive normal double: the exponent times ln 2 and the series of the area
/// hyperbolic tangent of the significand brought within a factor of the square root of 2 of 1.
pub fn ln(x: f64) -> f64 {
    let bits = x.to_bits();
    let mut exponent = ((bits >> 52) & 0x7ff) as i64 - 1023;
    let mut m = f64::from_bits((bits & 0x000f_ffff_ffff_ffff) | 0x3ff0_0000_0000_0000);
    if m > std::f64::consts::SQRT_2 {
        m *= 0.5;
        exponent += 1;
    }
    let s = (m - 1.0) / (m + 1.0);
    let s2 = s * s;
    // 2 (s + s^3/3 + ... + s^23/23), |s| <= 0.172: the next term is under 1e-19
    let mut sum = 1.0 / 23.0;
    for n in (1..=10).rev() {
        sum = sum * s2 + 1.0 / (2 * n + 1) as f64;
    }
    sum = sum * s2 + 1.0;
    exponent as f64 * LN2_F64 + 2.0 * s * sum
}

/// `e^x` in double precision for |x| < 700, as `exp` with a polynomial of degree 13.
pub fn exp_f64(x: f64) -> f64 {
    const LN2_HIGH_F64: f64 = 6.931_471_803_691_238e-1;
    const LN2_LOW_F64: f64 = 1.908_214_929_270_587_7e-10;
    let k = (x * std::f64::consts::LOG2_E).round_ties_even();
    let r = (x - k * LN2_HIGH_F64) - k * LN2_LOW_F64;
    let mut p = 1.0 / 6_227_020_800.0;
    for n in (1..=12).rev() {
        p = p * r + 1.0 / factorial(n);
    }
    p = p * r + 1.0;
    p * f64::from_bits(((k as i64 + 1023) as u64) << 52)
}

fn factorial(n: u32) -> f64 {
    (1..=n).map(f64::from).product()
}

/// `(sin x, cos x)` in double precision for |x| < 2^19: a reduction by multiples of pi/2 in three
/// parts (Cody and Waite, the parts of fdlibm) and Taylor polynomials on the quarter turn.
pub fn sin_cos(x: f64) -> (f64, f64) {
    const PIO2_1: f64 = 1.570_796_326_734_125_6;
    const PIO2_2: f64 = 6.077_100_506_303_966e-11;
    const PIO2_3: f64 = 2.022_266_248_711_166_5e-21;
    let n = (x * std::f64::consts::FRAC_2_PI).round_ties_even();
    let r = ((x - n * PIO2_1) - n * PIO2_2) - n * PIO2_3;
    let r2 = r * r;
    // sin r = r (1 - r^2/3! + ... - r^18/19!), cos r = 1 - r^2/2! + ... + r^20/20!
    let mut sine = 0.0;
    for k in (0..=9).rev() {
        let term = 1.0 / factorial(2 * k + 1);
        sine = sine * r2 + if k % 2 == 0 { term } else { -term };
    }
    let sine = sine * r;
    let mut cosine = 0.0;
    for k in (0..=10).rev() {
        let term = 1.0 / factorial(2 * k);
        cosine = cosine * r2 + if k % 2 == 0 { term } else { -term };
    }
    match (n as i64).rem_euclid(4) {
        0 => (sine, cosine),
        1 => (cosine, -sine),
        2 => (-sine, -cosine),
        _ => (-cosine, sine),
    }
}

/// The sines then the cosines of `scale * value * f_i` for the `half` frequencies
/// `f_i = period^(-i / half)` (`net.Embedding`): a time's or a noise level's features.
pub fn features(value: f64, half: usize, period: f64, scale: f64) -> Vec<f32> {
    let step = -ln(period) / half as f64;
    let angles: Vec<f64> = (0..half)
        .map(|i| scale * value * exp_f64(step * i as f64))
        .collect();
    let (sines, cosines): (Vec<f32>, Vec<f32>) = angles
        .iter()
        .map(|&angle| {
            let (sine, cosine) = sin_cos(angle);
            (sine as f32, cosine as f32)
        })
        .unzip();
    [sines, cosines].concat()
}

/// `count` independent standard normal values of the stream `key`: the `i`-th pair by Box and
/// Muller from two uniforms of the SplitMix64 hash of the key and `i`.
pub fn noise(key: u64, count: usize) -> Vec<f32> {
    const TAU: f64 = std::f64::consts::TAU;
    const UNIT: f64 = 1.0 / (1u64 << 53) as f64;
    let mut out = vec![0.0_f32; count];
    out.par_chunks_mut(2 * CHUNK_PIXELS)
        .enumerate()
        .for_each(|(chunk, block)| {
            for (index, pair) in block.chunks_mut(2).enumerate() {
                let i = (chunk * CHUNK_PIXELS + index) as u64;
                let state = key.wrapping_add(i.wrapping_add(1).wrapping_mul(GAMMA));
                let first = mix64(state);
                let second = mix64(first ^ GAMMA);
                // a uniform in (0, 1] and one in [0, 1)
                let u = ((first >> 11) + 1) as f64 * UNIT;
                let v = (second >> 11) as f64 * UNIT;
                let radius = (-2.0 * ln(u)).sqrt();
                let (sine, cosine) = sin_cos(TAU * v);
                pair[0] = (radius * cosine) as f32;
                if pair.len() > 1 {
                    pair[1] = (radius * sine) as f32;
                }
            }
        });
    out
}

/// Softmax of each row of `width` values after scaling them by `scale`: the row's largest value
/// taken away, `exp`, and each divided by the row's sum, taken in order in double precision.
pub fn softmax_rows(values: &mut [f32], width: usize, scale: f32) {
    if width == 0 {
        return;
    }
    values.par_chunks_mut(width).for_each(|row| {
        let mut largest = f32::NEG_INFINITY;
        for value in row.iter_mut() {
            *value *= scale;
            largest = largest.max(*value);
        }
        let mut total = 0.0_f64;
        for value in row.iter_mut() {
            *value = exp(*value - largest);
            total += f64::from(*value);
        }
        for value in row.iter_mut() {
            *value = (f64::from(*value) / total) as f32;
        }
    });
}

// ---------------------------------------------------------------------------------------------
// Matrix products

/// Rows of the product's tile and floats of its columns (12 vector sums of 8).
pub const ROWS: usize = 6;
pub const COLUMNS: usize = 16;
/// Rows one task multiplies, and the depth multiplied before the tile goes back to memory (the
/// rows' share of the left factor stays in the cache, the right factor's panel in the first level).
const TASK_ROWS: usize = 72;
const DEPTH: usize = 256;

/// Whether this processor makes fused multiply-adds (and the vectors the products use).
pub fn fused() -> bool {
    #[cfg(target_arch = "x86_64")]
    {
        std::arch::is_x86_feature_detected!("avx2") && std::arch::is_x86_feature_detected!("fma")
    }
    #[cfg(not(target_arch = "x86_64"))]
    {
        true
    }
}

/// The right factor of a product (`depth` rows of `columns`) in panels of `COLUMNS` columns, each
/// depth after depth; the last panel padded with zeros.
pub fn pack(b: &[f32], depth: usize, columns: usize) -> Vec<f32> {
    let panels = columns.div_ceil(COLUMNS);
    let mut packed = vec![0.0_f32; panels * depth * COLUMNS];
    for (panel, block) in packed.chunks_exact_mut(depth * COLUMNS).enumerate() {
        let first = panel * COLUMNS;
        let last = (first + COLUMNS).min(columns);
        for (row, slot) in block.as_chunks_mut::<COLUMNS>().0.iter_mut().enumerate() {
            slot[..last - first].copy_from_slice(&b[row * columns + first..row * columns + last]);
        }
    }
    packed
}

/// `out = a b`, or `out += a b` when `accumulate`: `a` holds rows of `depth`, `packed` is `b` as
/// `pack` lays it, `out` rows of `columns`. Each value is its start (0, or `out`'s) followed by
/// one fused multiply-add for each step of the depth, in order. The caller checks `fused()`.
pub fn matmul(
    a: &[f32],
    depth: usize,
    packed: &[f32],
    columns: usize,
    out: &mut [f32],
    accumulate: bool,
) {
    if columns == 0 || depth == 0 {
        if !accumulate {
            out.fill(0.0);
        }
        return;
    }
    out.par_chunks_mut(TASK_ROWS * columns)
        .enumerate()
        .for_each(|(task, block)| {
            let rows = block.len() / columns;
            let first = task * TASK_ROWS;
            let left = &a[first * depth..(first + rows) * depth];
            product_block(left, rows, depth, packed, columns, block, accumulate);
        });
}

fn product_block(
    a: &[f32],
    rows: usize,
    depth: usize,
    packed: &[f32],
    columns: usize,
    out: &mut [f32],
    accumulate: bool,
) {
    let panels = columns.div_ceil(COLUMNS);
    let mut tile = [0.0_f32; ROWS * COLUMNS];
    let mut spare = vec![0.0_f32; ROWS * DEPTH];
    for start in (0..depth).step_by(DEPTH) {
        let steps = DEPTH.min(depth - start);
        let fresh = start == 0 && !accumulate;
        for panel in 0..panels {
            let b = &packed
                [(panel * depth + start) * COLUMNS..(panel * depth + start + steps) * COLUMNS];
            let first_column = panel * COLUMNS;
            let width = COLUMNS.min(columns - first_column);
            for top in (0..rows).step_by(ROWS) {
                let height = ROWS.min(rows - top);
                for r in 0..ROWS {
                    for j in 0..COLUMNS {
                        tile[r * COLUMNS + j] = if r < height && j < width && !fresh {
                            out[(top + r) * columns + first_column + j]
                        } else {
                            0.0
                        };
                    }
                }
                if height == ROWS {
                    tile_product(&a[top * depth + start..], depth, b, steps, &mut tile);
                } else {
                    // the last rows of the block, beside rows of zeros
                    spare.fill(0.0);
                    for r in 0..height {
                        let row = &a[(top + r) * depth + start..(top + r) * depth + start + steps];
                        spare[r * steps..(r + 1) * steps].copy_from_slice(row);
                    }
                    tile_product(&spare, steps, b, steps, &mut tile);
                }
                for r in 0..height {
                    let at = (top + r) * columns + first_column;
                    out[at..at + width].copy_from_slice(&tile[r * COLUMNS..r * COLUMNS + width]);
                }
            }
        }
    }
}

/// `tile += a b` over `steps` of the depth: `a` holds `ROWS` rows `stride` apart, `b` a panel.
fn tile_product(
    a: &[f32],
    stride: usize,
    b: &[f32],
    steps: usize,
    tile: &mut [f32; ROWS * COLUMNS],
) {
    assert!(a.len() >= (ROWS - 1) * stride + steps && b.len() >= steps * COLUMNS);
    #[cfg(target_arch = "x86_64")]
    {
        assert!(
            fused(),
            "the fantasy land products need fused multiply-adds"
        );
        // SAFETY: the processor has AVX2 and FMA (checked above), and the slices hold every
        // element read (asserted above).
        unsafe { tile_fused(a.as_ptr(), stride, b.as_ptr(), steps, tile) }
    }
    #[cfg(not(target_arch = "x86_64"))]
    tile_scalar(a, stride, b, steps, tile);
}

/// `tile_product` one value at a time: the same fused multiply-adds in the same order.
pub fn tile_scalar(
    a: &[f32],
    stride: usize,
    b: &[f32],
    steps: usize,
    tile: &mut [f32; ROWS * COLUMNS],
) {
    for k in 0..steps {
        for r in 0..ROWS {
            let x = a[r * stride + k];
            for j in 0..COLUMNS {
                tile[r * COLUMNS + j] = x.mul_add(b[k * COLUMNS + j], tile[r * COLUMNS + j]);
            }
        }
    }
}

#[cfg(target_arch = "x86_64")]
#[target_feature(enable = "avx2,fma")]
unsafe fn tile_fused(
    a: *const f32,
    stride: usize,
    b: *const f32,
    steps: usize,
    tile: &mut [f32; ROWS * COLUMNS],
) {
    use std::arch::x86_64::{
        _mm256_broadcast_ss, _mm256_fmadd_ps, _mm256_loadu_ps, _mm256_storeu_ps,
    };
    let t = tile.as_mut_ptr();
    // SAFETY: the caller guarantees AVX2 and FMA and that `a` and `b` hold what is read; `t`
    // points at the tile's 96 floats.
    unsafe {
        let mut c = [[_mm256_loadu_ps(t); 2]; ROWS];
        for (r, sums) in c.iter_mut().enumerate() {
            sums[0] = _mm256_loadu_ps(t.add(r * COLUMNS));
            sums[1] = _mm256_loadu_ps(t.add(r * COLUMNS + 8));
        }
        for k in 0..steps {
            let b0 = _mm256_loadu_ps(b.add(k * COLUMNS));
            let b1 = _mm256_loadu_ps(b.add(k * COLUMNS + 8));
            for (r, sums) in c.iter_mut().enumerate() {
                let x = _mm256_broadcast_ss(&*a.add(r * stride + k));
                sums[0] = _mm256_fmadd_ps(x, b0, sums[0]);
                sums[1] = _mm256_fmadd_ps(x, b1, sums[1]);
            }
        }
        for (r, sums) in c.iter().enumerate() {
            _mm256_storeu_ps(t.add(r * COLUMNS), sums[0]);
            _mm256_storeu_ps(t.add(r * COLUMNS + 8), sums[1]);
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn picture(data: &[f32], height: usize, width: usize, channels: usize) -> Picture<'_> {
        Picture {
            data,
            height,
            width,
            channels,
        }
    }

    #[test]
    fn neighbourhoods_have_a_zero_border() {
        // 2 x 2 pixels of one channel: 1 2 / 3 4
        let data = [1.0, 2.0, 3.0, 4.0];
        let source = picture(&data, 2, 2, 1);
        let mut out = vec![-1.0; 2 * 2 * TAPS];
        gather(&source, 1, false, 0, &mut out);
        // the first pixel sees the border above and left of it
        assert_eq!(&out[..TAPS], &[0.0, 0.0, 0.0, 0.0, 1.0, 2.0, 0.0, 3.0, 4.0]);
        // the last pixel sees the border below and right of it
        assert_eq!(
            &out[3 * TAPS..],
            &[1.0, 2.0, 0.0, 3.0, 4.0, 0.0, 0.0, 0.0, 0.0]
        );
    }

    #[test]
    fn a_stride_of_two_takes_every_other_centre() {
        let data: Vec<f32> = (1..=16).map(|v| v as f32).collect();
        let source = picture(&data, 4, 4, 1);
        assert_eq!(output_shape(&source, 2, false), (2, 2));
        let mut out = vec![-1.0; 2 * TAPS];
        gather(&source, 2, false, 1, &mut out);
        // the centre of the output pixel (1, 1) is the pixel (2, 2) = 11
        assert_eq!(
            &out[TAPS..],
            &[6.0, 7.0, 8.0, 10.0, 11.0, 12.0, 14.0, 15.0, 16.0]
        );
    }

    #[test]
    fn a_doubled_picture_repeats_each_pixel() {
        let data = [1.0, 10.0, 2.0, 20.0];
        let source = picture(&data, 1, 2, 2); // one row of two pixels of two channels
        assert_eq!(output_shape(&source, 1, true), (2, 4));
        let mut out = vec![-1.0; 4 * TAPS * 2];
        gather(&source, 1, true, 1, &mut out);
        // output pixel (1, 1): rows 0..3 (the last outside), columns 0..3, all of the first pixel
        // but column 2, which is the second
        let pixel = &out[TAPS * 2..2 * TAPS * 2];
        let expected = [
            1.0, 10.0, 1.0, 10.0, 2.0, 20.0, 1.0, 10.0, 1.0, 10.0, 2.0, 20.0, 0.0, 0.0, 0.0, 0.0,
            0.0, 0.0,
        ];
        assert_eq!(pixel, &expected);
    }

    #[test]
    fn moments_join_the_parts_and_do_not_depend_on_threads() {
        let pixels = 3 * CHUNK_PIXELS + 17;
        let first: Vec<f32> = (0..pixels * 2)
            .map(|i| ((i * 37) % 101) as f32 / 7.0)
            .collect();
        let second: Vec<f32> = (0..pixels).map(|i| ((i * 53) % 89) as f32 - 40.0).collect();
        let parts = [(&first[..], 2), (&second[..], 1)];
        let (mean, variance) = moments(&parts, pixels, 1);
        let all: Vec<f64> = (0..pixels)
            .flat_map(|p| [first[2 * p], first[2 * p + 1], second[p]])
            .map(f64::from)
            .collect();
        let expected = all.iter().sum::<f64>() / all.len() as f64;
        assert!((mean[0] - expected).abs() < 1e-9);
        let spread = all.iter().map(|x| (x - expected).powi(2)).sum::<f64>() / all.len() as f64;
        assert!((variance[0] - spread).abs() < 1e-9 * spread.max(1.0));
        let single = rayon::ThreadPoolBuilder::new()
            .num_threads(1)
            .build()
            .unwrap()
            .install(|| moments(&parts, pixels, 1));
        assert_eq!(single, (mean, variance));
    }

    #[test]
    fn affine_scales_each_channel_then_silu() {
        let first = [1.0, -2.0, 0.5, 4.0];
        let second = [3.0, -1.0];
        let parts = [(&first[..], 2), (&second[..], 1)];
        let out = affine(&parts, 2, &[2.0, 1.0, -1.0], &[0.0, 1.0, 0.5], false);
        assert_eq!(out, vec![2.0, -1.0, -2.5, 1.0, 5.0, 1.5]);
        let silu = affine(&parts, 2, &[1.0, 1.0, 1.0], &[0.0, 0.0, 0.0], true);
        assert!((silu[0] - 1.0 / (1.0 + (-1.0_f32).exp())).abs() < 1e-7);
        assert!((silu[1] + 2.0 / (1.0 + 2.0_f32.exp())).abs() < 1e-7);
    }

    fn ulps(a: f32, b: f32) -> u32 {
        (a.to_bits() as i64 - b.to_bits() as i64).unsigned_abs() as u32
    }

    #[test]
    fn own_exp_is_within_two_units_of_the_last_place() {
        for i in -86_000..88_000 {
            let x = i as f32 / 1000.0;
            assert!(
                ulps(exp(x), x.exp()) <= 2,
                "exp({x}) = {} not {}",
                exp(x),
                x.exp()
            );
        }
        assert_eq!(exp(0.0), 1.0);
        assert_eq!(exp(-100.0), 0.0);
        assert_eq!(exp(100.0), f32::INFINITY);
    }

    #[test]
    fn own_ln_sin_cos_and_exp_f64_are_close_to_the_library() {
        for i in 1..20_000 {
            let x = i as f64 / 997.0;
            assert!((ln(x) - x.ln()).abs() <= 1e-15 * x.ln().abs().max(1.0));
            let y = -x * 3.0;
            assert!((exp_f64(y) - y.exp()).abs() <= 1e-15 * y.exp());
            let angle = x * 50.0;
            let (sine, cosine) = sin_cos(angle);
            assert!((sine - angle.sin()).abs() < 1e-13 && (cosine - angle.cos()).abs() < 1e-13);
        }
    }

    #[test]
    fn noise_is_standard_normal_and_the_same_for_any_threads() {
        let values = noise(7, 1 << 20);
        let n = values.len() as f64;
        let mean = values.iter().map(|&v| f64::from(v)).sum::<f64>() / n;
        let variance = values
            .iter()
            .map(|&v| (f64::from(v) - mean).powi(2))
            .sum::<f64>()
            / n;
        assert!(mean.abs() < 0.005 && (variance - 1.0).abs() < 0.01);
        let beyond = values.iter().filter(|v| v.abs() > 3.0).count() as f64 / n;
        assert!((beyond - 0.0027).abs() < 0.0005);
        let single = rayon::ThreadPoolBuilder::new()
            .num_threads(1)
            .build()
            .unwrap()
            .install(|| noise(7, 1 << 20));
        assert_eq!(single, values);
        assert_ne!(noise(8, 16), noise(7, 16));
    }

    #[test]
    fn products_are_each_sum_in_order_for_any_threads() {
        // rows, depth and columns off the tile, the task and the depth block
        let (rows, depth, columns) = (151, 2 * DEPTH + 37, 2 * COLUMNS + 5);
        let a: Vec<f32> = (0..rows * depth)
            .map(|i| ((i * 7919) % 211) as f32 / 97.0 - 1.0)
            .collect();
        let b: Vec<f32> = (0..depth * columns)
            .map(|i| ((i * 104_729) % 307) as f32 / 151.0 - 1.0)
            .collect();
        let start: Vec<f32> = (0..rows * columns).map(|i| (i % 13) as f32 - 6.0).collect();
        let packed = pack(&b, depth, columns);
        for accumulate in [false, true] {
            let mut out = start.clone();
            matmul(&a, depth, &packed, columns, &mut out, accumulate);
            for i in 0..rows {
                for j in 0..columns {
                    let mut sum = if accumulate {
                        start[i * columns + j]
                    } else {
                        0.0
                    };
                    for k in 0..depth {
                        sum = a[i * depth + k].mul_add(b[k * columns + j], sum);
                    }
                    assert_eq!(out[i * columns + j].to_bits(), sum.to_bits());
                }
            }
            let mut single = start.clone();
            rayon::ThreadPoolBuilder::new()
                .num_threads(1)
                .build()
                .unwrap()
                .install(|| matmul(&a, depth, &packed, columns, &mut single, accumulate));
            assert_eq!(single, out);
        }
    }

    #[test]
    fn softmax_rows_sum_to_one() {
        let mut values = vec![1.0, 2.0, 3.0, -1000.0, 0.0, 0.0];
        softmax_rows(&mut values, 3, 0.5);
        assert!((values[..3].iter().sum::<f32>() - 1.0).abs() < 1e-6);
        assert!(values[2] > values[1] && values[1] > values[0]);
        assert_eq!(values[3], 0.0);
        assert_eq!(values[4], 0.5);
    }
}
