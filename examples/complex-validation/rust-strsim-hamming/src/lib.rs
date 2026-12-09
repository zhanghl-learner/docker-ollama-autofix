//! Minimal offline extraction of strsim's Hamming distance implementation.

#![forbid(unsafe_code)]

/// Errors returned by string similarity operations.
#[derive(Debug, PartialEq)]
pub enum StrSimError {
    /// Hamming distance is undefined for sequences of different lengths.
    DifferentLengthArgs,
}

/// Result type used by the upstream Hamming implementation.
pub type HammingResult = Result<usize, StrSimError>;

/// Count positions whose elements differ, rejecting unequal sequence lengths.
pub fn generic_hamming<Iter1, Iter2, Elem1, Elem2>(a: Iter1, b: Iter2) -> HammingResult
where
    Iter1: IntoIterator<Item = Elem1>,
    Iter2: IntoIterator<Item = Elem2>,
    Elem1: PartialEq<Elem2>,
{
    let (mut ita, mut itb) = (a.into_iter(), b.into_iter());
    let mut count = 0;
    loop {
        match (ita.next(), itb.next()) {
            (Some(x), Some(y)) => {
                if x != y {
                    count += 1;
                }
            }
            (None, None) => return Ok(count),
            _ => return Err(StrSimError::DifferentLengthArgs),
        }
    }
}

/// Calculate the character-wise Hamming distance between two UTF-8 strings.
pub fn hamming(a: &str, b: &str) -> HammingResult {
    // Intentional benchmark defect: upstream iterates Unicode scalar values.
    generic_hamming(a.bytes(), b.bytes())
}
