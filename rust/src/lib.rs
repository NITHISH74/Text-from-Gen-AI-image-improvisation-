// tagan/policy/color_validator.py and tagan/policy/utils.py
use pyo3::{exceptions::PyValueError, prelude::*};

#[pyfunction]
fn count_pixels(
    rgb: &[u8],
    palette: Vec<[u8; 3]>,
    cutoff: u32,
    skip_neutral: bool,
) -> PyResult<(usize, usize)> {
    if !rgb.len().is_multiple_of(3) || palette.is_empty() {
        return Err(PyValueError::new_err(
            "Expected RGB triples and a nonempty palette",
        ));
    }
    let mut considered = 0;
    let mut rejected = 0;
    for pixel in rgb.as_chunks::<3>().0 {
        let (r, g, b) = (pixel[0], pixel[1], pixel[2]);
        if skip_neutral && !(35..=225).contains(&r) && r.max(g).max(b) - r.min(g).min(b) < 18 {
            continue;
        }
        considered += 1;
        if palette.iter().all(|color| {
            let d = |a: u8, b: u8| u32::from(a.abs_diff(b)).pow(2);
            d(r, color[0]) + d(g, color[1]) + d(b, color[2]) >= cutoff
        }) {
            rejected += 1;
        }
    }
    Ok((considered, rejected))
}

// Pillow median-cut produces at most 16 colors. Preserve the first pixel
// order for ties exactly as Python Counter.most_common does.
#[pyfunction]
fn dominant_colors(rgb: &[u8]) -> PyResult<Vec<(u8, u8, u8)>> {
    if !rgb.len().is_multiple_of(3) {
        return Err(PyValueError::new_err("Expected RGB triples"));
    }
    let mut counts: Vec<([u8; 3], usize)> = Vec::with_capacity(16);
    for pixel in rgb.as_chunks::<3>().0 {
        if let Some((_, count)) = counts.iter_mut().find(|(color, _)| color == pixel) {
            *count += 1;
        } else if counts.len() < 16 {
            counts.push((*pixel, 1));
        } else {
            return Err(PyValueError::new_err("Expected a 16-color quantized image"));
        }
    }
    counts.sort_by_key(|(_, count)| std::cmp::Reverse(*count));
    let colors: Vec<_> = counts.into_iter().map(|([r, g, b], _)| (r, g, b)).collect();
    let mut kept: Vec<_> = colors
        .iter()
        .copied()
        .filter(|&(r, g, b)| (35..=225).contains(&r) || r.max(g).max(b) - r.min(g).min(b) >= 18)
        .collect();
    if kept.is_empty() {
        kept = colors;
    }
    kept.truncate(8);
    Ok(kept)
}

#[test]
fn stable_ties_and_neutrals() -> PyResult<()> {
    assert_eq!(
        dominant_colors(&[0, 0, 0, 255, 0, 0, 0, 255, 0])?,
        vec![(255, 0, 0), (0, 255, 0)]
    );
    assert_eq!(
        dominant_colors(&[255, 255, 255, 0, 0, 0])?,
        vec![(255, 255, 255), (0, 0, 0)]
    );
    Ok(())
}

#[pymodule]
fn _native(m: &Bound<'_, PyModule>) -> PyResult<()> {
    m.add_function(wrap_pyfunction!(dominant_colors, m)?)?;
    m.add_function(wrap_pyfunction!(count_pixels, m)?)
}

#[test]
fn boundary_cases() -> PyResult<()> {
    let pixels = [0, 0, 0, 35, 35, 35, 226, 226, 226, 255, 0, 0];
    assert_eq!(count_pixels(&pixels, vec![[35; 3]], 1, true)?, (2, 1));
    assert_eq!(count_pixels(&pixels, vec![[0; 3]], 195076, false)?, (4, 0));
    assert_eq!(count_pixels(&pixels, vec![[0; 3]], 0, false)?, (4, 4));
    Ok(())
}
