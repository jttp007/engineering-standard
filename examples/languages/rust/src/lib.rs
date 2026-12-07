//! Boundary validation and bounded reads in Rust.
//!
//! The library denies `unsafe`, `unwrap`, `expect`, `panic!`, and indexing (see `Cargo.toml`), so
//! malformed input must be reported as a value rather than crashing the process.

use serde_json::Value;

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct FieldError {
    pub field: String,
    pub code: &'static str,
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum Role {
    Member,
    Viewer,
}

impl Role {
    pub fn as_str(self) -> &'static str {
        match self {
            Role::Member => "member",
            Role::Viewer => "viewer",
        }
    }
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct CreateUser {
    pub email: String,
    pub role: Role,
    pub display_name: Option<String>,
}

fn err(field: &str, code: &'static str) -> FieldError {
    FieldError {
        field: field.to_owned(),
        code,
    }
}

fn parse_email(raw: Option<&Value>) -> Result<String, FieldError> {
    let Some(raw) = raw else {
        return Err(err("email", "required"));
    };
    let Some(text) = raw.as_str() else {
        return Err(err("email", "invalid_email"));
    };
    let email = text.trim();
    let chars = email.chars().count();
    let valid = (3..=254).contains(&chars)
        && email.find('@').is_some_and(|at| {
            at > 0
                && email.rfind('@') == Some(at)
                && at + 1 < email.len()
                && email
                    .get(at + 1..)
                    .is_some_and(|domain| domain.contains('.'))
        })
        && !email.chars().any(|c| c.is_whitespace() || c.is_control())
        && !email.ends_with('.');
    if valid {
        Ok(email.to_owned())
    } else {
        Err(err("email", "invalid_email"))
    }
}

fn parse_display_name(raw: Option<&Value>) -> Result<Option<String>, FieldError> {
    let Some(raw) = raw else { return Ok(None) };
    let Some(text) = raw.as_str() else {
        return Err(err("displayName", "invalid_type"));
    };
    let name = text.trim();
    if name.is_empty() {
        return Err(err("displayName", "required"));
    }
    if name.chars().any(char::is_control) {
        return Err(err("displayName", "invalid_characters"));
    }
    // `str::len` is bytes; count scalar values instead.
    if name.chars().count() > 80 {
        return Err(err("displayName", "too_long"));
    }
    Ok(Some(name.to_owned()))
}

/// Validate untrusted decoded JSON. Returns the value, or all errors in a fixed order.
pub fn parse_create_user(input: &Value) -> Result<CreateUser, Vec<FieldError>> {
    let Some(object) = input.as_object() else {
        return Err(vec![err("$", "not_object")]);
    };
    let mut errors = Vec::new();

    let email = parse_email(object.get("email"));
    if let Err(e) = &email {
        errors.push(e.clone());
    }

    let role = match object.get("role") {
        None => Role::Member,
        Some(Value::String(s)) if s == "member" => Role::Member,
        Some(Value::String(s)) if s == "viewer" => Role::Viewer,
        Some(_) => {
            errors.push(err("role", "invalid_role"));
            Role::Member
        }
    };

    let display_name = parse_display_name(object.get("displayName"));
    if let Err(e) = &display_name {
        errors.push(e.clone());
    }

    let mut unknown: Vec<&String> = object
        .keys()
        .filter(|k| !matches!(k.as_str(), "email" | "role" | "displayName"))
        .collect();
    unknown.sort();
    errors.extend(unknown.into_iter().map(|k| err(k, "unknown_field")));

    match (email, display_name) {
        (Ok(email), Ok(display_name)) if errors.is_empty() => Ok(CreateUser {
            email,
            role,
            display_name,
        }),
        _ => Err(errors),
    }
}

/// Read at most `max` bytes. Fails instead of buffering an unbounded body.
pub fn read_limited(mut reader: impl std::io::Read, max: u64) -> std::io::Result<Vec<u8>> {
    use std::io::Read;
    let mut buf = Vec::new();
    // Take one byte more than the limit so "exactly max" and "too large" can be told apart.
    (&mut reader)
        .take(max.saturating_add(1))
        .read_to_end(&mut buf)?;
    if u64::try_from(buf.len()).is_ok_and(|n| n > max) {
        return Err(std::io::Error::new(
            std::io::ErrorKind::InvalidData,
            "input too large",
        ));
    }
    Ok(buf)
}
