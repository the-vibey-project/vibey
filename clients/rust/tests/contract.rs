mod common;

use std::collections::BTreeSet;

use common::Repository;
use vibey_engine::engine::uv_release;
use vibey_engine::hub::operation::{EXCLUDED, Operation};

#[test]
fn every_hub_operation_is_covered_or_excluded_with_the_contracts_method_and_path() {
    let contract = Repository::json("docs/reference/hub-api.json");
    let mut seen = BTreeSet::new();
    for (path, methods) in contract["paths"].as_object().unwrap() {
        for (method, operation) in methods.as_object().unwrap() {
            let id = operation["operationId"].as_str().unwrap();
            seen.insert(id.to_owned());
            match Operation::ALL
                .iter()
                .map(|one| one.describe())
                .find(|(name, ..)| *name == id)
            {
                Some((_, mine, template)) => {
                    assert_eq!(
                        (mine, template),
                        (method.to_uppercase().as_str(), path.as_str()),
                        "{id}"
                    );
                }
                None => assert!(EXCLUDED.iter().any(|(name, _)| *name == id), "{id} is neither"),
            }
        }
    }
    let named = Operation::ALL
        .iter()
        .map(|one| one.describe().0)
        .chain(EXCLUDED.iter().map(|one| one.0));
    for name in named {
        assert!(seen.contains(name), "{name} is not in the contract");
    }
}

#[test]
fn the_pinned_uv_is_the_shared_one() {
    let text = Repository::text("clients/shared/uv.toml");
    assert!(text.contains(&format!("version = \"{}\"", uv_release::VERSION)));
    assert!(text.contains(&format!("url = \"{}\"", uv_release::URL)));
    let shared: BTreeSet<(&str, &str)> = text
        .lines()
        .filter_map(|line| line.split_once(" = "))
        .map(|(name, sum)| (name, sum.trim_matches('"')))
        .filter(|(_, sum)| sum.len() == 64)
        .collect();
    assert_eq!(uv_release::SHA256.iter().copied().collect::<BTreeSet<_>>(), shared);
}
