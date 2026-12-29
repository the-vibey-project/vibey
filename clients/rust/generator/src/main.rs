//! Writes `../src/generated/hub_api.rs` from the component schemas of the hub contract.
//! `--check` fails instead when the committed file differs.

use std::error::Error;
use std::path::PathBuf;

use schemars::schema::Schema;
use typify::{TypeSpace, TypeSpaceSettings};

struct Generator {
    contract: PathBuf,
    output: PathBuf,
}

impl Generator {
    fn render(&self) -> Result<String, Box<dyn Error>> {
        let document: serde_json::Value = serde_json::from_str(&std::fs::read_to_string(&self.contract)?)?;
        let text = document["components"]["schemas"]
            .to_string()
            .replace("#/components/schemas/", "#/definitions/");
        let schemas: std::collections::BTreeMap<String, Schema> = serde_json::from_str(&text)?;
        let mut types = TypeSpace::new(&TypeSpaceSettings::default());
        types.add_ref_types(schemas)?;
        let body = prettyplease::unparse(&syn::parse2(types.to_stream()?)?);
        Ok(format!(
            "//! Generated from docs/reference/hub-api.json by clients/rust/generator. Do not edit.\n\n{body}"
        ))
    }

    fn run(&self, check: bool) -> Result<(), Box<dyn Error>> {
        let text = self.render()?;
        if !check {
            std::fs::write(&self.output, text)?;
        } else if std::fs::read_to_string(&self.output)? != text {
            return Err("the committed types are stale: run the generator".into());
        }
        Ok(())
    }
}

fn main() -> Result<(), Box<dyn Error>> {
    let root = PathBuf::from(env!("CARGO_MANIFEST_DIR"));
    let generator = Generator {
        contract: root.join("../../../docs/reference/hub-api.json"),
        output: root.join("../src/generated/hub_api.rs"),
    };
    generator.run(std::env::args().any(|argument| argument == "--check"))
}
