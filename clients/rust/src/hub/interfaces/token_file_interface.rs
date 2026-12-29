use crate::Error;

/// The agent token, read on every call and never kept or printed.
pub trait TokenFileInterface {
    fn read(&self) -> Result<String, Error>;
}
