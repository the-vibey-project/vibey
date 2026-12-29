//! Writes `../include/vibey/vibey.h` from the crate's exported functions.
//! `--check` fails instead when the committed file differs.

use std::error::Error;
use std::path::PathBuf;

struct Generator {
    source: PathBuf,
    output: PathBuf,
}

impl Generator {
    fn render(&self) -> Result<String, Box<dyn Error>> {
        let mut config = cbindgen::Config {
            language: cbindgen::Language::C,
            include_guard: Some("VIBEY_H".into()),
            header: Some(
                "/* Generated from clients/c/src by clients/c/generator. Do not edit.\n *\n * Text is UTF-8 and data is \
                 the hub's own JSON, described in docs/reference/hub-api.json.\n * An `error` argument may be NULL. */"
                    .into(),
            ),
            cpp_compat: true,
            documentation_style: cbindgen::DocumentationStyle::C99,
            style: cbindgen::Style::Both,
            usize_is_size_t: true,
            ..Default::default()
        };
        for (from, to) in [
            ("Client", "vibey_client"),
            ("Events", "vibey_events"),
            ("Failure", "vibey_error"),
        ] {
            config.export.rename.insert(from.into(), to.into());
        }
        let bindings = cbindgen::Builder::new()
            .with_crate(&self.source)
            .with_config(config)
            .generate()?;
        let mut text = Vec::new();
        bindings.write(&mut text);
        Ok(String::from_utf8(text)?)
    }

    fn run(&self, check: bool) -> Result<(), Box<dyn Error>> {
        let text = self.render()?;
        if !check {
            std::fs::write(&self.output, text)?;
        } else if std::fs::read_to_string(&self.output)? != text {
            return Err("the committed header is stale: run the generator".into());
        }
        Ok(())
    }
}

fn main() -> Result<(), Box<dyn Error>> {
    let source = PathBuf::from(env!("CARGO_MANIFEST_DIR")).join("..");
    let output = source.join("include/vibey/vibey.h");
    Generator { source, output }.run(std::env::args().any(|argument| argument == "--check"))
}
