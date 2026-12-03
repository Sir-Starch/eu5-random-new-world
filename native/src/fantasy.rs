//! The passes of the fantasy land networks around their matrix products (`rnw.fantasy_land`,
//! [ADR 0014]): the neighbourhoods a convolution multiplies, and group normalisation.
//!
//! Unlike the rest of the module these work on floats. A mask is a picture the land editor lays
//! on its sheet and a world carries, so no world depends on their last bits; they equal the NumPy
//! reference (`tests/reference/fantasy.py`) to float rounding. The gathering and the scaling
//! write each value once, and the sums of the normalisation are taken over chunks of a fixed
//! size and added in their order, so nothing depends on the number of threads.
//!
//! [ADR 0014]: ../../docs/adr/0014-fantasy-lands.md

use rayon::prelude::*;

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
                        *value = if silu { y / (1.0 + (-y).exp()) } else { y };
                    }
                    offset += width;
                }
            }
        });
    out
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
}
