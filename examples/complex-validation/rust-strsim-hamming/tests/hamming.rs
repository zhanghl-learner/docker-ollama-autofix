use autofix_strsim_hamming::{generic_hamming, hamming, StrSimError};

#[test]
fn hamming_empty() {
    assert_eq!(Ok(0), hamming("", ""));
}

#[test]
fn hamming_same() {
    assert_eq!(Ok(0), hamming("hamming", "hamming"));
}

#[test]
fn hamming_ascii_difference() {
    assert_eq!(Ok(3), hamming("hamming", "hammers"));
}

#[test]
fn hamming_diff_multibyte() {
    assert_eq!(Ok(2), hamming("hamming", "h香mmüng"));
}

#[test]
fn hamming_unequal_length() {
    assert_eq!(
        Err(StrSimError::DifferentLengthArgs),
        generic_hamming("ham".chars(), "hamming".chars()),
    );
}
