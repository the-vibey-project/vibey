use std::path::Path;
use std::time::Duration;

use serde::de::DeserializeOwned;
use url::{Host, Url};

use super::interfaces::token_file_interface::TokenFileInterface;
use super::interfaces::transport_interface::TransportInterface;
use super::operation::{CallOptions, Operation};
use super::token_file::TokenFile;
use crate::Error;

const LIMIT: usize = 32 * 1024 * 1024;

/// Calls the hub on this computer's loopback: no proxy, no redirect, its certificate alone.
pub struct Transport {
    base: Url,
    token: TokenFile,
    client: reqwest::Client,
}

impl Transport {
    pub fn new(url: &str, token: TokenFile, certificate: Option<&Path>, timeout: Duration) -> Result<Self, Error> {
        let off = || Error::Config("the hub is not on this computer's loopback; nothing was sent".into());
        let base = Url::parse(url).map_err(|_| off())?;
        let loopback = match base.host() {
            Some(Host::Ipv4(address)) => address.is_loopback(),
            Some(Host::Ipv6(address)) => address.is_loopback(),
            _ => false,
        };
        if !loopback || !matches!(base.scheme(), "http" | "https") {
            return Err(off());
        }
        let mut builder = reqwest::Client::builder()
            .no_proxy()
            .redirect(reqwest::redirect::Policy::none())
            .timeout(timeout);
        if let (Some(path), "https") = (certificate, base.scheme()) {
            let unusable = || Error::Config(format!("the hub's certificate is unusable: {}", path.display()));
            let pem = std::fs::read(path).map_err(|_| unusable())?;
            let certificate = reqwest::Certificate::from_pem(&pem).map_err(|_| unusable())?;
            builder = builder.tls_certs_only([certificate]);
        }
        let client = builder.build().map_err(|error| Error::Config(error.to_string()))?;
        Ok(Self { base, token, client })
    }

    fn url(&self, template: &str, options: &CallOptions<'_>) -> Result<Url, Error> {
        let mut url = self.base.clone();
        {
            let mut segments = url
                .path_segments_mut()
                .map_err(|()| Error::Config("the hub's address takes no path".into()))?;
            segments.clear();
            for part in template.split('/').skip(1) {
                let Some(name) = part.strip_prefix('{').and_then(|rest| rest.strip_suffix('}')) else {
                    segments.push(part);
                    continue;
                };
                // `.` and `..` would be resolved away and reach another operation.
                let value = options
                    .path
                    .iter()
                    .find(|(key, _)| *key == name)
                    .map(|(_, value)| *value);
                match value {
                    Some(value) if !matches!(value, "" | "." | "..") => segments.push(value),
                    _ => return Err(Error::Config(format!("{name} is missing or not usable"))),
                };
            }
        }
        for (name, value) in &options.query {
            url.query_pairs_mut().append_pair(name, value);
        }
        Ok(url)
    }

    async fn send(&self, method: &str, url: Url, body: Option<&serde_json::Value>) -> Result<(u16, Vec<u8>), Error> {
        // The error's own words, without the address and never a header.
        let lost = |error: reqwest::Error| Error::Unreachable(error.without_url().to_string());
        let method = if method == "GET" {
            reqwest::Method::GET
        } else {
            reqwest::Method::POST
        };
        let mut request = self.client.request(method, url).bearer_auth(self.token.read()?);
        if let Some(body) = body {
            request = request.json(body);
        }
        let mut response = request.send().await.map_err(lost)?;
        let status = response.status().as_u16();
        let mut answer = Vec::new();
        while let Some(chunk) = response.chunk().await.map_err(lost)? {
            if answer.len() + chunk.len() > LIMIT {
                return Err(Error::Refused {
                    status,
                    detail: "the answer is too large".into(),
                });
            }
            answer.extend_from_slice(&chunk);
        }
        Ok((status, answer))
    }
}

impl TransportInterface for Transport {
    async fn call<T: DeserializeOwned>(&self, operation: Operation, options: CallOptions<'_>) -> Result<T, Error> {
        let (_, method, template) = operation.describe();
        let url = self.url(template, &options)?;
        let attempts = if method == "GET" || options.repeatable { 3 } else { 1 };
        let mut attempt = 1;
        let (status, answer) = loop {
            match self.send(method, url.clone(), options.body.as_ref()).await {
                Err(Error::Unreachable(_)) if attempt < attempts => attempt += 1,
                other => break other?,
            }
        };
        if (200..300).contains(&status) {
            return serde_json::from_slice(&answer).map_err(|error| Error::Refused {
                status,
                detail: format!("unreadable answer: {error}"),
            });
        }
        let detail = serde_json::from_slice::<serde_json::Value>(&answer)
            .ok()
            .and_then(|document| document.get("detail")?.as_str().map(str::to_owned))
            .unwrap_or_else(|| "no readable answer".to_owned());
        Err(Error::Refused { status, detail })
    }
}
