#![allow(
    clippy::unwrap_used,
    clippy::expect_used,
    clippy::panic,
    clippy::indexing_slicing
)]

use langdemo::{parse_create_user, read_limited};
use serde_json::Value;

#[test]
fn shared_vectors() {
    let text = std::fs::read_to_string(concat!(
        env!("CARGO_MANIFEST_DIR"),
        "/../vectors/create-user.json"
    ))
    .unwrap();
    let vectors: Vec<Value> = serde_json::from_str(&text).unwrap();
    assert!(vectors.len() >= 26);
    for v in &vectors {
        let name = v["name"].as_str().unwrap();
        let result = parse_create_user(&v["input"]);
        if v["ok"].as_bool().unwrap() {
            let user = result.unwrap_or_else(|e| panic!("{name}: expected success, got {e:?}"));
            assert_eq!(user.email, v["value"]["email"].as_str().unwrap(), "{name}");
            assert_eq!(
                user.role.as_str(),
                v["value"]["role"].as_str().unwrap(),
                "{name}"
            );
            assert_eq!(
                user.display_name.as_deref(),
                v["value"]["displayName"].as_str(),
                "{name}"
            );
        } else {
            let errors = result.expect_err(name);
            let got: Vec<(String, String)> = errors
                .iter()
                .map(|e| (e.field.clone(), e.code.to_owned()))
                .collect();
            let want: Vec<(String, String)> = v["errors"]
                .as_array()
                .unwrap()
                .iter()
                .map(|e| {
                    (
                        e["field"].as_str().unwrap().to_owned(),
                        e["code"].as_str().unwrap().to_owned(),
                    )
                })
                .collect();
            assert_eq!(got, want, "{name}");
        }
    }
}

#[test]
fn length_is_counted_in_scalar_values_not_bytes() {
    let input = serde_json::json!({ "email": "a@b.co", "displayName": "é".repeat(80) });
    assert!(parse_create_user(&input).is_ok());
}

#[test]
fn bounded_read_accepts_exactly_the_limit_and_rejects_more() {
    assert_eq!(read_limited(&b"12345"[..], 5).unwrap(), b"12345");
    assert!(read_limited(&b"123456"[..], 5).is_err());
}

#[test]
fn bounded_read_stops_on_an_endless_stream() {
    // std::io::repeat special-cases read_to_end, so use a plain reader that never ends and counts what it served.
    struct Endless<'a>(&'a std::cell::Cell<usize>);
    impl std::io::Read for Endless<'_> {
        fn read(&mut self, buf: &mut [u8]) -> std::io::Result<usize> {
            buf.fill(b'x');
            self.0.set(self.0.get() + buf.len());
            Ok(buf.len())
        }
    }
    let served = std::cell::Cell::new(0);
    assert!(read_limited(Endless(&served), 4096).is_err());
    assert!(
        served.get() <= 4097,
        "read {} bytes past the limit",
        served.get()
    );
}
