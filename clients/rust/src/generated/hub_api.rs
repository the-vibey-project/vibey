//! Generated from docs/reference/hub-api.json by clients/rust/generator. Do not edit.

///`Abandonment`
#[derive(
    ::serde::Deserialize,
    ::serde::Serialize,
    Clone,
    Debug,
    Eq,
    Hash,
    Ord,
    PartialEq,
    PartialOrd
)]
pub struct Abandonment {
    pub account: ::std::string::String,
    pub already_abandoned: bool,
    pub by: ::std::string::String,
    pub cancelled_jobs: ::std::vec::Vec<AbandonmentCancelledJobsItem>,
    pub cycle: i64,
    pub dry_run: bool,
    pub from: ::std::string::String,
    pub name: ::std::string::String,
    pub project_id: ::std::string::String,
    pub reason: ::std::string::String,
    pub to: ::std::string::String,
    pub withdrawn_gates: ::std::vec::Vec<AbandonmentWithdrawnGatesItem>,
    pub written: bool,
}
///`AbandonmentCancelledJobsItem`
#[derive(
    ::serde::Deserialize,
    ::serde::Serialize,
    Clone,
    Debug,
    Eq,
    Hash,
    Ord,
    PartialEq,
    PartialOrd
)]
pub struct AbandonmentCancelledJobsItem {
    pub job_id: ::std::string::String,
    pub kind: ::std::string::String,
    pub state: ::std::string::String,
}
///`AbandonmentWithdrawnGatesItem`
#[derive(
    ::serde::Deserialize,
    ::serde::Serialize,
    Clone,
    Debug,
    Eq,
    Hash,
    Ord,
    PartialEq,
    PartialOrd
)]
pub struct AbandonmentWithdrawnGatesItem {
    pub gate_id: ::std::string::String,
    #[serde(deserialize_with = "::std::option::Option::deserialize")]
    pub job_id: ::std::option::Option<::std::string::String>,
    pub kind: ::std::string::String,
}
///`AcpEventList`
#[derive(::serde::Deserialize, ::serde::Serialize, Clone, Debug, Eq, PartialEq)]
pub struct AcpEventList {
    pub events: ::std::vec::Vec<AcpEventListEventsItem>,
    #[serde(deserialize_with = "::std::option::Option::deserialize")]
    pub last_seq: ::std::option::Option<i64>,
}
///`AcpEventListEventsItem`
#[derive(::serde::Deserialize, ::serde::Serialize, Clone, Debug, Eq, PartialEq)]
pub struct AcpEventListEventsItem {
    pub kind: ::std::string::String,
    pub payload: ::serde_json::Map<::std::string::String, ::serde_json::Value>,
    pub seq: i64,
}
///`AcpEventStored`
#[derive(
    ::serde::Deserialize,
    ::serde::Serialize,
    Clone,
    Copy,
    Debug,
    Eq,
    Hash,
    Ord,
    PartialEq,
    PartialOrd
)]
pub struct AcpEventStored {
    pub stored: bool,
}
///`AcpSession`
#[derive(::serde::Deserialize, ::serde::Serialize, Clone, Debug, Eq, PartialEq)]
pub struct AcpSession {
    #[serde(deserialize_with = "::std::option::Option::deserialize")]
    pub attach: ::std::option::Option<
        ::serde_json::Map<::std::string::String, ::serde_json::Value>,
    >,
    #[serde(deserialize_with = "::std::option::Option::deserialize")]
    pub mode: ::std::option::Option<
        ::serde_json::Map<::std::string::String, ::serde_json::Value>,
    >,
    #[serde(deserialize_with = "::std::option::Option::deserialize")]
    pub newest_seq: ::std::option::Option<i64>,
    pub session_id: ::std::string::String,
    #[serde(deserialize_with = "::std::option::Option::deserialize")]
    pub title: ::std::option::Option<
        ::serde_json::Map<::std::string::String, ::serde_json::Value>,
    >,
}
///The body of `POST /api/v1/acp/sessions`: a session `vibey acp` keeps.
#[derive(
    ::serde::Deserialize,
    ::serde::Serialize,
    Clone,
    Debug,
    Eq,
    Hash,
    Ord,
    PartialEq,
    PartialOrd
)]
#[serde(deny_unknown_fields)]
pub struct AcpSessionBody {
    ///The absolute folder the session was opened in; printable characters only.
    pub cwd: Cwd,
    ///The session's UUID.
    pub session_id: SessionId,
}
///`AcpSessionCreated`
#[derive(
    ::serde::Deserialize,
    ::serde::Serialize,
    Clone,
    Debug,
    Eq,
    Hash,
    Ord,
    PartialEq,
    PartialOrd
)]
pub struct AcpSessionCreated {
    pub session_id: ::std::string::String,
}
///The body of `POST /api/v1/acp/sessions/{session_id}/events`: one event of its log.
#[derive(::serde::Deserialize, ::serde::Serialize, Clone, Debug, Eq, PartialEq)]
#[serde(deny_unknown_fields)]
pub struct AcpSessionEventBody {
    ///What the event records.
    pub kind: SessionEventKind,
    ///What it records; kept as given.
    pub payload: ::serde_json::Map<::std::string::String, ::serde_json::Value>,
    ///The event's place in the session's log.
    pub seq: ::std::num::NonZeroU64,
}
///`AcpSessionList`
#[derive(
    ::serde::Deserialize,
    ::serde::Serialize,
    Clone,
    Debug,
    Eq,
    Hash,
    Ord,
    PartialEq,
    PartialOrd
)]
pub struct AcpSessionList {
    #[serde(deserialize_with = "::std::option::Option::deserialize")]
    pub next_cursor: ::std::option::Option<::std::string::String>,
    pub sessions: ::std::vec::Vec<AcpSessionListSessionsItem>,
}
///`AcpSessionListSessionsItem`
#[derive(
    ::serde::Deserialize,
    ::serde::Serialize,
    Clone,
    Debug,
    Eq,
    Hash,
    Ord,
    PartialEq,
    PartialOrd
)]
pub struct AcpSessionListSessionsItem {
    pub closed: bool,
    pub cwd: ::std::string::String,
    pub session_id: ::std::string::String,
    #[serde(deserialize_with = "::std::option::Option::deserialize")]
    pub title: ::std::option::Option<::std::string::String>,
    pub updated_at: ::std::string::String,
}
///`Budget`
#[derive(::serde::Deserialize, ::serde::Serialize, Clone, Debug, PartialEq, PartialOrd)]
pub struct Budget {
    pub caps: BudgetCaps,
    pub cycle: i64,
    pub exhausted: bool,
    pub history: ::std::vec::Vec<BudgetHistoryItem>,
    pub name: ::std::string::String,
    pub project_id: ::std::string::String,
    pub spend: BudgetSpend,
}
///`BudgetCaps`
#[derive(
    ::serde::Deserialize,
    ::serde::Serialize,
    Clone,
    Copy,
    Debug,
    PartialEq,
    PartialOrd
)]
pub struct BudgetCaps {
    #[serde(deserialize_with = "::std::option::Option::deserialize")]
    pub max_cycle_dollars: ::std::option::Option<f64>,
    #[serde(deserialize_with = "::std::option::Option::deserialize")]
    pub max_cycle_turns: ::std::option::Option<i64>,
}
///`BudgetHistoryItem`
#[derive(::serde::Deserialize, ::serde::Serialize, Clone, Debug, PartialEq, PartialOrd)]
pub struct BudgetHistoryItem {
    pub at: ::std::string::String,
    #[serde(deserialize_with = "::std::option::Option::deserialize")]
    pub by: ::std::option::Option<::std::string::String>,
    pub field: ::std::string::String,
    #[serde(deserialize_with = "::std::option::Option::deserialize")]
    pub new: ::std::option::Option<f64>,
    #[serde(deserialize_with = "::std::option::Option::deserialize")]
    pub old: ::std::option::Option<f64>,
}
///`BudgetSpend`
#[derive(
    ::serde::Deserialize,
    ::serde::Serialize,
    Clone,
    Copy,
    Debug,
    PartialEq,
    PartialOrd
)]
pub struct BudgetSpend {
    pub dollars: f64,
    pub turns: i64,
}
///`Bump`
#[derive(
    ::serde::Deserialize,
    ::serde::Serialize,
    Clone,
    Debug,
    Eq,
    Hash,
    Ord,
    PartialEq,
    PartialOrd
)]
pub struct Bump {
    pub action: ::std::string::String,
    pub by: ::std::string::String,
    pub changed: bool,
    pub kept: ::std::vec::Vec<::std::string::String>,
    pub moved: ::std::vec::Vec<BumpMovedItem>,
    pub named: bool,
    pub note: ::std::string::String,
    pub skipped: ::std::vec::Vec<::std::string::String>,
    pub swept: ::std::vec::Vec<BumpSweptItem>,
    pub target: ::std::string::String,
}
///`BumpMovedItem`
#[derive(
    ::serde::Deserialize,
    ::serde::Serialize,
    Clone,
    Debug,
    Eq,
    Hash,
    Ord,
    PartialEq,
    PartialOrd
)]
pub struct BumpMovedItem {
    #[serde(deserialize_with = "::std::option::Option::deserialize")]
    pub bump_seq: ::std::option::Option<i64>,
    pub job_id: ::std::string::String,
    #[serde(deserialize_with = "::std::option::Option::deserialize")]
    pub previous: ::std::option::Option<i64>,
}
///`BumpSweptItem`
#[derive(
    ::serde::Deserialize,
    ::serde::Serialize,
    Clone,
    Debug,
    Eq,
    Hash,
    Ord,
    PartialEq,
    PartialOrd
)]
pub struct BumpSweptItem {
    #[serde(deserialize_with = "::std::option::Option::deserialize")]
    pub bump_seq: ::std::option::Option<i64>,
    pub job_id: ::std::string::String,
    #[serde(deserialize_with = "::std::option::Option::deserialize")]
    pub previous: ::std::option::Option<i64>,
}
///The body of `POST /api/v1/chat/messages`: a chat turn or `/` command.
#[derive(
    ::serde::Deserialize,
    ::serde::Serialize,
    Clone,
    Debug,
    Eq,
    Hash,
    Ord,
    PartialEq,
    PartialOrd
)]
#[serde(deny_unknown_fields)]
pub struct ChatMessageBody {
    ///A `/` command (e.g. `/status`, `/gates`, `/new demo build a cli`) or a question.
    pub message: ::std::string::String,
    ///The active project UUID in the chat session, if one is selected.
    #[serde(skip_serializing_if = "::std::option::Option::is_none")]
    pub project_id: ::std::option::Option<::uuid::Uuid>,
    ///Optional idempotency key when answering a gate from chat.
    #[serde(skip_serializing_if = "::std::option::Option::is_none")]
    pub request_id: ::std::option::Option<::std::string::String>,
}
///`ChatReply`
#[derive(::serde::Deserialize, ::serde::Serialize, Clone, Debug, Eq, PartialEq)]
pub struct ChatReply {
    pub gates: ::std::vec::Vec<ChatReplyGatesItem>,
    #[serde(deserialize_with = "::std::option::Option::deserialize")]
    pub project_id: ::std::option::Option<::std::string::String>,
    pub reply: ::std::string::String,
    pub tool_calls: ::std::vec::Vec<ChatReplyToolCallsItem>,
}
///`ChatReplyGatesItem`
#[derive(::serde::Deserialize, ::serde::Serialize, Clone, Debug, Eq, Hash, PartialEq)]
pub struct ChatReplyGatesItem {
    pub default_answer: ::serde_json::Value,
    pub gate_id: ::std::string::String,
    #[serde(deserialize_with = "::std::option::Option::deserialize")]
    pub grant_key: ::std::option::Option<::std::string::String>,
    pub is_spend: bool,
    pub kind: ::std::string::String,
    pub options: ::std::vec::Vec<::std::string::String>,
    pub project_id: ::std::string::String,
    pub prompt: ::std::string::String,
    pub requires_scope: ::std::string::String,
}
///`ChatReplyToolCallsItem`
#[derive(::serde::Deserialize, ::serde::Serialize, Clone, Debug, Eq, PartialEq)]
pub struct ChatReplyToolCallsItem {
    pub arguments: ::serde_json::Map<::std::string::String, ::serde_json::Value>,
    pub name: ::std::string::String,
    #[serde(
        default,
        deserialize_with = "::json_serde::deserialize_some",
        skip_serializing_if = "::std::option::Option::is_none"
    )]
    pub result: ::std::option::Option<::serde_json::Value>,
}
///The body of `POST /api/v1/pairing/claim` (a device, before it holds a key).
#[derive(
    ::serde::Deserialize,
    ::serde::Serialize,
    Clone,
    Debug,
    Eq,
    Hash,
    Ord,
    PartialEq,
    PartialOrd
)]
#[serde(deny_unknown_fields)]
pub struct ClaimBody {
    ///The code the host shows.
    pub code: Code,
    ///What the device calls itself.
    pub name: Name,
}
///The code the host shows.
#[derive(::serde::Serialize, Clone, Debug, Eq, Hash, Ord, PartialEq, PartialOrd)]
#[serde(transparent)]
pub struct Code(::std::string::String);
impl ::std::ops::Deref for Code {
    type Target = ::std::string::String;
    fn deref(&self) -> &Self::Target {
        &self.0
    }
}
impl ::std::convert::From<Code> for ::std::string::String {
    fn from(value: Code) -> Self {
        value.0
    }
}
impl ::std::convert::TryFrom<&str> for Code {
    type Error = self::error::ConversionError;
    fn try_from(
        value: &str,
    ) -> ::std::result::Result<Self, self::error::ConversionError> {
        if value.chars().count() < 6usize {
            return Err("shorter than 6 characters".into());
        }
        if value.chars().count() > 6usize {
            return Err("longer than 6 characters".into());
        }
        Ok(Self(value.to_string()))
    }
}
impl ::std::convert::TryFrom<::std::string::String> for Code {
    type Error = self::error::ConversionError;
    fn try_from(
        value: ::std::string::String,
    ) -> ::std::result::Result<Self, self::error::ConversionError> {
        ::std::convert::TryFrom::try_from(value.as_str())
    }
}
impl ::std::fmt::Display for Code {
    fn fmt(&self, f: &mut ::std::fmt::Formatter<'_>) -> ::std::fmt::Result {
        self.0.fmt(f)
    }
}
impl ::std::str::FromStr for Code {
    type Err = self::error::ConversionError;
    fn from_str(
        value: &str,
    ) -> ::std::result::Result<Self, self::error::ConversionError> {
        ::std::convert::TryFrom::try_from(value)
    }
}
impl<'de> ::serde::Deserialize<'de> for Code {
    fn deserialize<D>(deserializer: D) -> ::std::result::Result<Self, D::Error>
    where
        D: ::serde::Deserializer<'de>,
    {
        ::std::convert::TryFrom::try_from(
                ::std::string::String::deserialize(deserializer)?,
            )
            .map_err(|e: self::error::ConversionError| {
                <D::Error as ::serde::de::Error>::custom(e.to_string())
            })
    }
}
///`CreatedProject`
#[derive(
    ::serde::Deserialize,
    ::serde::Serialize,
    Clone,
    Debug,
    Eq,
    Hash,
    Ord,
    PartialEq,
    PartialOrd
)]
pub struct CreatedProject {
    pub name: ::std::string::String,
    pub outcome: ::std::string::String,
    pub project_id: ::std::string::String,
}
///The absolute folder the session was opened in; printable characters only.
#[derive(::serde::Serialize, Clone, Debug, Eq, Hash, Ord, PartialEq, PartialOrd)]
#[serde(transparent)]
pub struct Cwd(::std::string::String);
impl ::std::ops::Deref for Cwd {
    type Target = ::std::string::String;
    fn deref(&self) -> &Self::Target {
        &self.0
    }
}
impl ::std::convert::From<Cwd> for ::std::string::String {
    fn from(value: Cwd) -> Self {
        value.0
    }
}
impl ::std::convert::TryFrom<&str> for Cwd {
    type Error = self::error::ConversionError;
    fn try_from(
        value: &str,
    ) -> ::std::result::Result<Self, self::error::ConversionError> {
        if value.chars().count() < 1usize {
            return Err("shorter than 1 characters".into());
        }
        if value.chars().count() > 4096usize {
            return Err("longer than 4096 characters".into());
        }
        static PATTERN: ::std::sync::LazyLock<::regress::Regex> = ::std::sync::LazyLock::new(||
        { ::regress::Regex::with_flags("^/", "u").unwrap() });
        if PATTERN.find(value).is_none() {
            return Err("doesn't match pattern \"^/\"".into());
        }
        Ok(Self(value.to_string()))
    }
}
impl ::std::convert::TryFrom<::std::string::String> for Cwd {
    type Error = self::error::ConversionError;
    fn try_from(
        value: ::std::string::String,
    ) -> ::std::result::Result<Self, self::error::ConversionError> {
        ::std::convert::TryFrom::try_from(value.as_str())
    }
}
impl ::std::fmt::Display for Cwd {
    fn fmt(&self, f: &mut ::std::fmt::Formatter<'_>) -> ::std::fmt::Result {
        self.0.fmt(f)
    }
}
impl ::std::str::FromStr for Cwd {
    type Err = self::error::ConversionError;
    fn from_str(
        value: &str,
    ) -> ::std::result::Result<Self, self::error::ConversionError> {
        ::std::convert::TryFrom::try_from(value)
    }
}
impl<'de> ::serde::Deserialize<'de> for Cwd {
    fn deserialize<D>(deserializer: D) -> ::std::result::Result<Self, D::Error>
    where
        D: ::serde::Deserializer<'de>,
    {
        ::std::convert::TryFrom::try_from(
                ::std::string::String::deserialize(deserializer)?,
            )
            .map_err(|e: self::error::ConversionError| {
                <D::Error as ::serde::de::Error>::custom(e.to_string())
            })
    }
}
///`DeviceList`
#[derive(
    ::serde::Deserialize,
    ::serde::Serialize,
    Clone,
    Debug,
    Default,
    PartialEq,
    PartialOrd
)]
#[serde(transparent)]
pub struct DeviceList(pub ::std::vec::Vec<DeviceListItem>);
impl ::std::ops::Deref for DeviceList {
    type Target = ::std::vec::Vec<DeviceListItem>;
    fn deref(&self) -> &Self::Target {
        &self.0
    }
}
impl ::std::convert::From<DeviceList> for ::std::vec::Vec<DeviceListItem> {
    fn from(value: DeviceList) -> Self {
        value.0
    }
}
impl ::std::convert::From<::std::vec::Vec<DeviceListItem>> for DeviceList {
    fn from(value: ::std::vec::Vec<DeviceListItem>) -> Self {
        Self(value)
    }
}
///`DeviceListItem`
#[derive(::serde::Deserialize, ::serde::Serialize, Clone, Debug, PartialEq, PartialOrd)]
pub struct DeviceListItem {
    pub device_id: ::std::string::String,
    pub name: ::std::string::String,
    pub paired_at: f64,
    pub scopes: ::std::vec::Vec<::std::string::String>,
}
///`Digest`
#[derive(::serde::Deserialize, ::serde::Serialize, Clone, Debug, Eq, PartialEq)]
pub struct Digest {
    pub gates: ::std::vec::Vec<DigestGatesItem>,
    pub open_gates: i64,
    #[serde(deserialize_with = "::std::option::Option::deserialize")]
    pub project: ::std::option::Option<DigestProject>,
    pub recent: ::std::vec::Vec<
        ::serde_json::Map<::std::string::String, ::serde_json::Value>,
    >,
    pub text: ::std::string::String,
    pub work: DigestWork,
}
///`DigestGatesItem`
#[derive(
    ::serde::Deserialize,
    ::serde::Serialize,
    Clone,
    Debug,
    Eq,
    Hash,
    Ord,
    PartialEq,
    PartialOrd
)]
pub struct DigestGatesItem {
    pub answerable_here: bool,
    pub gate_id: ::std::string::String,
    #[serde(deserialize_with = "::std::option::Option::deserialize")]
    pub host_command: ::std::option::Option<::std::string::String>,
    pub kind: ::std::string::String,
    pub options: ::std::vec::Vec<::std::string::String>,
    pub prompt: ::std::string::String,
}
///`DigestProject`
#[derive(
    ::serde::Deserialize,
    ::serde::Serialize,
    Clone,
    Debug,
    Default,
    Eq,
    Hash,
    Ord,
    PartialEq,
    PartialOrd
)]
pub struct DigestProject {
    #[serde(
        default,
        deserialize_with = "::json_serde::deserialize_some",
        skip_serializing_if = "::std::option::Option::is_none"
    )]
    pub cycle: ::std::option::Option<i64>,
    #[serde(
        default,
        deserialize_with = "::json_serde::deserialize_some",
        skip_serializing_if = "::std::option::Option::is_none"
    )]
    pub max_cycles: ::std::option::Option<i64>,
    #[serde(
        default,
        deserialize_with = "::json_serde::deserialize_some",
        skip_serializing_if = "::std::option::Option::is_none"
    )]
    pub name: ::std::option::Option<::std::string::String>,
    #[serde(
        default,
        deserialize_with = "::json_serde::deserialize_some",
        skip_serializing_if = "::std::option::Option::is_none"
    )]
    pub phase: ::std::option::Option<::std::string::String>,
    #[serde(
        default,
        deserialize_with = "::json_serde::deserialize_some",
        skip_serializing_if = "::std::option::Option::is_none"
    )]
    pub project_id: ::std::option::Option<::std::string::String>,
}
///`DigestWork`
#[derive(
    ::serde::Deserialize,
    ::serde::Serialize,
    Clone,
    Debug,
    Eq,
    Hash,
    Ord,
    PartialEq,
    PartialOrd
)]
pub struct DigestWork {
    pub queued: i64,
    pub running: i64,
    pub running_kinds: ::std::vec::Vec<::std::string::String>,
    pub waiting: i64,
}
///`DoctorReport`
#[derive(
    ::serde::Deserialize,
    ::serde::Serialize,
    Clone,
    Debug,
    Eq,
    Hash,
    Ord,
    PartialEq,
    PartialOrd
)]
pub struct DoctorReport {
    pub checks: ::std::vec::Vec<DoctorReportChecksItem>,
    pub scope: ::std::string::String,
}
///`DoctorReportChecksItem`
#[derive(
    ::serde::Deserialize,
    ::serde::Serialize,
    Clone,
    Debug,
    Eq,
    Hash,
    Ord,
    PartialEq,
    PartialOrd
)]
pub struct DoctorReportChecksItem {
    pub detail: ::std::string::String,
    pub mark: ::std::string::String,
    pub name: ::std::string::String,
}
///`GateAnswer`
#[derive(::serde::Deserialize, ::serde::Serialize, Clone, Debug, Eq, PartialEq)]
pub struct GateAnswer {
    #[serde(deserialize_with = "::std::option::Option::deserialize")]
    pub answer: ::std::option::Option<
        ::serde_json::Map<::std::string::String, ::serde_json::Value>,
    >,
    #[serde(deserialize_with = "::std::option::Option::deserialize")]
    pub answered_at: ::std::option::Option<::std::string::String>,
    #[serde(deserialize_with = "::std::option::Option::deserialize")]
    pub answered_by: ::std::option::Option<::std::string::String>,
    pub gate_id: ::std::string::String,
    pub kind: ::std::string::String,
    pub project_id: ::std::string::String,
    pub replayed: bool,
    #[serde(deserialize_with = "::std::option::Option::deserialize")]
    pub request_id: ::std::option::Option<::std::string::String>,
}
///The body of `POST /api/v1/gates/{gate_id}/answer`.
#[derive(::serde::Deserialize, ::serde::Serialize, Clone, Debug, Eq, PartialEq)]
#[serde(deny_unknown_fields)]
pub struct GateAnswerBody {
    ///The answer, as `vibey answer --raw` takes it, e.g. {"choice": "yes"}.
    pub answer: ::serde_json::Map<::std::string::String, ::serde_json::Value>,
    ///Names this request so a retry of the same answer is a no-op.
    #[serde(skip_serializing_if = "::std::option::Option::is_none")]
    pub request_id: ::std::option::Option<::std::string::String>,
}
///`GateList`
#[derive(::serde::Deserialize, ::serde::Serialize, Clone, Debug, Eq, Hash, PartialEq)]
pub struct GateList {
    pub gates: ::std::vec::Vec<GateListGatesItem>,
}
///`GateListGatesItem`
#[derive(::serde::Deserialize, ::serde::Serialize, Clone, Debug, Eq, Hash, PartialEq)]
pub struct GateListGatesItem {
    pub answer_with: ::std::string::String,
    pub default_answer: ::serde_json::Value,
    pub gate_id: ::std::string::String,
    #[serde(deserialize_with = "::std::option::Option::deserialize")]
    pub job_id: ::std::option::Option<::std::string::String>,
    pub kind: ::std::string::String,
    pub options: ::std::vec::Vec<::std::string::String>,
    pub project_id: ::std::string::String,
    pub project_name: ::std::string::String,
    pub prompt: ::std::string::String,
    pub raised_at: ::std::string::String,
    #[serde(deserialize_with = "::std::option::Option::deserialize")]
    pub timeout_at: ::std::option::Option<::std::string::String>,
}
///`Health`
#[derive(
    ::serde::Deserialize,
    ::serde::Serialize,
    Clone,
    Debug,
    Eq,
    Hash,
    Ord,
    PartialEq,
    PartialOrd
)]
pub struct Health {
    pub status: ::std::string::String,
}
///`HttpValidationError`
#[derive(::serde::Deserialize, ::serde::Serialize, Clone, Debug, Default, Eq, PartialEq)]
pub struct HttpValidationError {
    #[serde(default, skip_serializing_if = "::std::vec::Vec::is_empty")]
    pub detail: ::std::vec::Vec<ValidationError>,
}
///One kind of permission a paired device can hold. Stored by value.
#[derive(
    ::serde::Deserialize,
    ::serde::Serialize,
    Clone,
    Copy,
    Debug,
    Eq,
    Hash,
    Ord,
    PartialEq,
    PartialOrd
)]
pub enum HubScope {
    #[serde(rename = "view")]
    View,
    #[serde(rename = "answer")]
    Answer,
    #[serde(rename = "spend")]
    Spend,
    #[serde(rename = "run")]
    Run,
    #[serde(rename = "bump")]
    Bump,
    #[serde(rename = "workflows")]
    Workflows,
    #[serde(rename = "acp_sessions")]
    AcpSessions,
    #[serde(rename = "web")]
    Web,
}
impl ::std::convert::TryFrom<&str> for HubScope {
    type Error = self::error::ConversionError;
    fn try_from(
        value: &str,
    ) -> ::std::result::Result<Self, self::error::ConversionError> {
        value.parse()
    }
}
impl ::std::convert::TryFrom<::std::string::String> for HubScope {
    type Error = self::error::ConversionError;
    fn try_from(
        value: ::std::string::String,
    ) -> ::std::result::Result<Self, self::error::ConversionError> {
        value.parse()
    }
}
impl ::std::fmt::Display for HubScope {
    fn fmt(&self, f: &mut ::std::fmt::Formatter<'_>) -> ::std::fmt::Result {
        match *self {
            Self::View => f.write_str("view"),
            Self::Answer => f.write_str("answer"),
            Self::Spend => f.write_str("spend"),
            Self::Run => f.write_str("run"),
            Self::Bump => f.write_str("bump"),
            Self::Workflows => f.write_str("workflows"),
            Self::AcpSessions => f.write_str("acp_sessions"),
            Self::Web => f.write_str("web"),
        }
    }
}
impl ::std::str::FromStr for HubScope {
    type Err = self::error::ConversionError;
    fn from_str(
        value: &str,
    ) -> ::std::result::Result<Self, self::error::ConversionError> {
        match value {
            "view" => Ok(Self::View),
            "answer" => Ok(Self::Answer),
            "spend" => Ok(Self::Spend),
            "run" => Ok(Self::Run),
            "bump" => Ok(Self::Bump),
            "workflows" => Ok(Self::Workflows),
            "acp_sessions" => Ok(Self::AcpSessions),
            "web" => Ok(Self::Web),
            _ => Err("invalid value".into()),
        }
    }
}
///The body of `POST /api/v1/projects/{project_id}/inputs`: one pasted text and its name.
#[derive(
    ::serde::Deserialize,
    ::serde::Serialize,
    Clone,
    Debug,
    Eq,
    Hash,
    Ord,
    PartialEq,
    PartialOrd
)]
#[serde(deny_unknown_fields)]
pub struct InputBody {
    ///What a run sees it as: one path segment, `paste` when left out.
    #[serde(default = "defaults::input_body_name")]
    pub name: Name,
    ///The text every BUILD run of the project is given.
    pub text: Text,
}
///`LaneList`
#[derive(::serde::Deserialize, ::serde::Serialize, Clone, Debug, PartialEq, PartialOrd)]
pub struct LaneList {
    pub lanes: ::std::vec::Vec<LaneListLanesItem>,
}
///`LaneListLanesItem`
#[derive(::serde::Deserialize, ::serde::Serialize, Clone, Debug, PartialEq, PartialOrd)]
pub struct LaneListLanesItem {
    pub cwd: ::std::string::String,
    pub engine: ::std::string::String,
    pub events_path: ::std::string::String,
    pub id: ::std::string::String,
    pub label: ::std::string::String,
    pub last_event_at: f64,
    pub offset: i64,
    #[serde(deserialize_with = "::std::option::Option::deserialize")]
    pub outcome: ::std::option::Option<::std::string::String>,
    pub state: ::std::string::String,
}
///`LaneTail`
#[derive(
    ::serde::Deserialize,
    ::serde::Serialize,
    Clone,
    Debug,
    Eq,
    Hash,
    Ord,
    PartialEq,
    PartialOrd
)]
pub struct LaneTail {
    pub events_path: ::std::string::String,
    pub from: i64,
    pub lines: ::std::vec::Vec<::std::string::String>,
    pub offset: i64,
    pub truncated: bool,
}
///`LedgerPage`
#[derive(::serde::Deserialize, ::serde::Serialize, Clone, Debug, Eq, PartialEq)]
pub struct LedgerPage {
    pub events: ::std::vec::Vec<LedgerPageEventsItem>,
    #[serde(deserialize_with = "::std::option::Option::deserialize")]
    pub last_seq: ::std::option::Option<i64>,
    pub project_id: ::std::string::String,
}
///`LedgerPageEventsItem`
#[derive(::serde::Deserialize, ::serde::Serialize, Clone, Debug, Eq, PartialEq)]
pub struct LedgerPageEventsItem {
    #[serde(deserialize_with = "::std::option::Option::deserialize")]
    pub causation_id: ::std::option::Option<::std::string::String>,
    pub correlation_id: ::std::string::String,
    pub cycle: i64,
    pub digest: ::std::string::String,
    #[serde(deserialize_with = "::std::option::Option::deserialize")]
    pub engine_id: ::std::option::Option<::std::string::String>,
    pub event_id: ::std::string::String,
    #[serde(deserialize_with = "::std::option::Option::deserialize")]
    pub job_id: ::std::option::Option<::std::string::String>,
    pub kind: ::std::string::String,
    pub payload: ::serde_json::Map<::std::string::String, ::serde_json::Value>,
    pub phase: ::std::string::String,
    pub produced_at: ::std::string::String,
    pub project_id: ::std::string::String,
    pub provenance: ::std::string::String,
    pub seq: i64,
}
///`LedgerSearch`
#[derive(::serde::Deserialize, ::serde::Serialize, Clone, Debug, Eq, PartialEq)]
pub struct LedgerSearch {
    pub events: ::std::vec::Vec<LedgerSearchEventsItem>,
    #[serde(
        default,
        deserialize_with = "::json_serde::deserialize_some",
        skip_serializing_if = "::std::option::Option::is_none"
    )]
    pub project_id: ::std::option::Option<::std::string::String>,
    #[serde(
        default,
        deserialize_with = "::json_serde::deserialize_some",
        skip_serializing_if = "::std::option::Option::is_none"
    )]
    pub scope: ::std::option::Option<::std::string::String>,
    pub truncated: bool,
}
///`LedgerSearchEventsItem`
#[derive(::serde::Deserialize, ::serde::Serialize, Clone, Debug, Eq, PartialEq)]
pub struct LedgerSearchEventsItem {
    #[serde(deserialize_with = "::std::option::Option::deserialize")]
    pub causation_id: ::std::option::Option<::std::string::String>,
    pub correlation_id: ::std::string::String,
    pub cycle: i64,
    pub digest: ::std::string::String,
    #[serde(deserialize_with = "::std::option::Option::deserialize")]
    pub engine_id: ::std::option::Option<::std::string::String>,
    pub event_id: ::std::string::String,
    #[serde(deserialize_with = "::std::option::Option::deserialize")]
    pub job_id: ::std::option::Option<::std::string::String>,
    pub kind: ::std::string::String,
    pub payload: ::serde_json::Map<::std::string::String, ::serde_json::Value>,
    pub phase: ::std::string::String,
    pub produced_at: ::std::string::String,
    pub project_id: ::std::string::String,
    pub provenance: ::std::string::String,
    pub seq: i64,
}
///`LocationItem`
#[derive(
    ::serde::Deserialize,
    ::serde::Serialize,
    Clone,
    Debug,
    Eq,
    Hash,
    Ord,
    PartialEq,
    PartialOrd
)]
#[serde(untagged)]
pub enum LocationItem {
    String(::std::string::String),
    Integer(i64),
}
impl ::std::convert::From<i64> for LocationItem {
    fn from(value: i64) -> Self {
        Self::Integer(value)
    }
}
impl ::std::fmt::Display for LocationItem {
    fn fmt(&self, f: &mut ::std::fmt::Formatter<'_>) -> ::std::fmt::Result {
        match self {
            Self::String(x) => x.fmt(f),
            Self::Integer(x) => x.fmt(f),
        }
    }
}
///`Loops`
#[derive(::serde::Deserialize, ::serde::Serialize, Clone, Debug, Eq, PartialEq)]
pub struct Loops {
    pub default_loop: ::std::string::String,
    pub efforts: ::std::vec::Vec<::std::string::String>,
    pub ladder: LoopsLadder,
    pub loops: ::std::vec::Vec<LoopsLoopsItem>,
    pub paid_default: ::std::string::String,
    pub paid_default_engine: ::std::string::String,
}
///`LoopsLadder`
#[derive(::serde::Deserialize, ::serde::Serialize, Clone, Debug, Eq, PartialEq)]
pub struct LoopsLadder {
    pub build_attempts: ::std::vec::Vec<::std::string::String>,
    pub exhausted_after: i64,
    pub phase_base: ::serde_json::Map<::std::string::String, ::serde_json::Value>,
    pub rotates_when_effort_rises: bool,
}
///`LoopsLoopsItem`
#[derive(::serde::Deserialize, ::serde::Serialize, Clone, Debug, Eq, PartialEq)]
pub struct LoopsLoopsItem {
    pub by_effort: ::serde_json::Map<::std::string::String, ::serde_json::Value>,
    pub declared_only: bool,
    pub default: bool,
    pub engines: ::std::vec::Vec<
        ::serde_json::Map<::std::string::String, ::serde_json::Value>,
    >,
    #[serde(rename = "loop")]
    pub loop_: ::std::string::String,
    pub tier: ::std::string::String,
}
///`Message`
#[derive(
    ::serde::Deserialize,
    ::serde::Serialize,
    Clone,
    Debug,
    Eq,
    Hash,
    Ord,
    PartialEq,
    PartialOrd
)]
pub struct Message {
    pub message: ::std::string::String,
}
///`Metrics`
#[derive(::serde::Deserialize, ::serde::Serialize, Clone, Debug, Eq, PartialEq)]
pub struct Metrics {
    pub alert_counters: ::serde_json::Map<::std::string::String, ::serde_json::Value>,
    pub latency: ::serde_json::Map<::std::string::String, ::serde_json::Value>,
}
///What the device calls itself.
#[derive(::serde::Serialize, Clone, Debug, Eq, Hash, Ord, PartialEq, PartialOrd)]
#[serde(transparent)]
pub struct Name(::std::string::String);
impl ::std::ops::Deref for Name {
    type Target = ::std::string::String;
    fn deref(&self) -> &Self::Target {
        &self.0
    }
}
impl ::std::convert::From<Name> for ::std::string::String {
    fn from(value: Name) -> Self {
        value.0
    }
}
impl ::std::convert::TryFrom<&str> for Name {
    type Error = self::error::ConversionError;
    fn try_from(
        value: &str,
    ) -> ::std::result::Result<Self, self::error::ConversionError> {
        if value.chars().count() < 1usize {
            return Err("shorter than 1 characters".into());
        }
        if value.chars().count() > 64usize {
            return Err("longer than 64 characters".into());
        }
        Ok(Self(value.to_string()))
    }
}
impl ::std::convert::TryFrom<::std::string::String> for Name {
    type Error = self::error::ConversionError;
    fn try_from(
        value: ::std::string::String,
    ) -> ::std::result::Result<Self, self::error::ConversionError> {
        ::std::convert::TryFrom::try_from(value.as_str())
    }
}
impl ::std::fmt::Display for Name {
    fn fmt(&self, f: &mut ::std::fmt::Formatter<'_>) -> ::std::fmt::Result {
        self.0.fmt(f)
    }
}
impl ::std::str::FromStr for Name {
    type Err = self::error::ConversionError;
    fn from_str(
        value: &str,
    ) -> ::std::result::Result<Self, self::error::ConversionError> {
        ::std::convert::TryFrom::try_from(value)
    }
}
impl<'de> ::serde::Deserialize<'de> for Name {
    fn deserialize<D>(deserializer: D) -> ::std::result::Result<Self, D::Error>
    where
        D: ::serde::Deserializer<'de>,
    {
        ::std::convert::TryFrom::try_from(
                ::std::string::String::deserialize(deserializer)?,
            )
            .map_err(|e: self::error::ConversionError| {
                <D::Error as ::serde::de::Error>::custom(e.to_string())
            })
    }
}
///The body of `POST /api/v1/pairing/offers` (the host only).
#[derive(
    ::serde::Deserialize,
    ::serde::Serialize,
    Clone,
    Debug,
    Eq,
    Hash,
    Ord,
    PartialEq,
    PartialOrd
)]
#[serde(deny_unknown_fields)]
pub struct OfferBody {
    ///What a device claiming the code may do; never empty.
    pub scopes: ::std::vec::Vec<HubScope>,
}
///`PairingClaim`
#[derive(
    ::serde::Deserialize,
    ::serde::Serialize,
    Clone,
    Debug,
    Eq,
    Hash,
    Ord,
    PartialEq,
    PartialOrd
)]
pub struct PairingClaim {
    pub device_id: ::std::string::String,
    pub fingerprint: ::std::string::String,
    pub key: ::std::string::String,
    pub scopes: ::std::vec::Vec<::std::string::String>,
}
///`PairingOffer`
#[derive(::serde::Deserialize, ::serde::Serialize, Clone, Debug, PartialEq, PartialOrd)]
pub struct PairingOffer {
    pub code: ::std::string::String,
    pub expires_at: f64,
    pub fingerprint: ::std::string::String,
    pub scopes: ::std::vec::Vec<::std::string::String>,
    pub uri: ::std::string::String,
}
///The body of `POST /api/v1/projects/{project_id}/abandon`.
#[derive(
    ::serde::Deserialize,
    ::serde::Serialize,
    Clone,
    Debug,
    Eq,
    Hash,
    Ord,
    PartialEq,
    PartialOrd
)]
#[serde(deny_unknown_fields)]
pub struct ProjectAbandonBody {
    ///List what would be cancelled; write nothing.
    #[serde(default)]
    pub dry_run: bool,
    ///Why; recorded on the project's ledger with the move.
    pub reason: ::std::string::String,
}
///The body of `POST /api/v1/projects/{project_id}/build`: how to skip DESIGN.
#[derive(::serde::Deserialize, ::serde::Serialize, Clone, Debug, Default, Eq, PartialEq)]
#[serde(deny_unknown_fields)]
pub struct ProjectBuildBody {
    ///Commands that prove the work.
    #[serde(default, skip_serializing_if = "::std::vec::Vec::is_empty")]
    pub check: ::std::vec::Vec<::std::string::String>,
    ///Your own work plan; without it the intake and answers are built.
    #[serde(skip_serializing_if = "::std::option::Option::is_none")]
    pub plan: ::std::option::Option<
        ::serde_json::Map<::std::string::String, ::serde_json::Value>,
    >,
}
///`ProjectList`
#[derive(
    ::serde::Deserialize,
    ::serde::Serialize,
    Clone,
    Debug,
    Default,
    Eq,
    Hash,
    Ord,
    PartialEq,
    PartialOrd
)]
#[serde(transparent)]
pub struct ProjectList(pub ::std::vec::Vec<ProjectListItem>);
impl ::std::ops::Deref for ProjectList {
    type Target = ::std::vec::Vec<ProjectListItem>;
    fn deref(&self) -> &Self::Target {
        &self.0
    }
}
impl ::std::convert::From<ProjectList> for ::std::vec::Vec<ProjectListItem> {
    fn from(value: ProjectList) -> Self {
        value.0
    }
}
impl ::std::convert::From<::std::vec::Vec<ProjectListItem>> for ProjectList {
    fn from(value: ::std::vec::Vec<ProjectListItem>) -> Self {
        Self(value)
    }
}
///`ProjectListItem`
#[derive(
    ::serde::Deserialize,
    ::serde::Serialize,
    Clone,
    Debug,
    Eq,
    Hash,
    Ord,
    PartialEq,
    PartialOrd
)]
pub struct ProjectListItem {
    pub created_at: ::std::string::String,
    pub cycle: i64,
    pub max_cycles: i64,
    pub name: ::std::string::String,
    pub open_gates: i64,
    pub phase: ::std::string::String,
    pub project_id: ::std::string::String,
    pub repo_path: ::std::string::String,
}
///The body of `POST /api/v1/projects`: a name and what to build, and never a path.
#[derive(::serde::Deserialize, ::serde::Serialize, Clone, Debug, Eq, PartialEq)]
#[serde(deny_unknown_fields)]
pub struct ProjectStartBody {
    ///Skip DESIGN and build the intake as one item (ADR-0145).
    #[serde(default)]
    pub build: bool,
    ///With build: commands that prove the work.
    #[serde(default, skip_serializing_if = "::std::vec::Vec::is_empty")]
    pub check: ::std::vec::Vec<::std::string::String>,
    ///What the person wants built, in their own words.
    #[serde(default, skip_serializing_if = "::std::string::String::is_empty")]
    pub intake: ::std::string::String,
    ///The project's name; it becomes a folder name on the host.
    pub name: ::std::string::String,
    ///Finish locally after REVIEW without asking about deployment.
    #[serde(default)]
    pub no_deploy: bool,
    ///Your own work plan, built without DESIGN.
    #[serde(skip_serializing_if = "::std::option::Option::is_none")]
    pub plan: ::std::option::Option<
        ::serde_json::Map<::std::string::String, ::serde_json::Value>,
    >,
}
///`ProjectStatus`
#[derive(::serde::Deserialize, ::serde::Serialize, Clone, Debug, PartialEq)]
pub struct ProjectStatus {
    pub active_worktrees: ::std::vec::Vec<::std::string::String>,
    pub circuits: ::std::vec::Vec<ProjectStatusCircuitsItem>,
    pub cycle: i64,
    #[serde(deserialize_with = "::std::option::Option::deserialize")]
    pub deployment_decision: ::std::option::Option<::std::string::String>,
    pub integration_branch: ::std::string::String,
    pub max_cycles: i64,
    pub name: ::std::string::String,
    pub phase: ::std::string::String,
    pub project_id: ::std::string::String,
    pub queue_depth: ::std::collections::HashMap<::std::string::String, i64>,
    pub repo_path: ::std::string::String,
    #[serde(deserialize_with = "::std::option::Option::deserialize")]
    pub visual_decision: ::std::option::Option<::std::string::String>,
}
///`ProjectStatusCircuitsItem`
#[derive(::serde::Deserialize, ::serde::Serialize, Clone, Debug, PartialEq, PartialOrd)]
pub struct ProjectStatusCircuitsItem {
    #[serde(deserialize_with = "::std::option::Option::deserialize")]
    pub capacity_state: ::std::option::Option<::std::string::String>,
    pub circuit: ::std::string::String,
    pub conformance_ok: bool,
    pub consecutive_fail: i64,
    pub cost_usd_cycle: f64,
    pub engine_id: ::std::string::String,
    pub installed: bool,
    pub selected_count: i64,
    #[serde(deserialize_with = "::std::option::Option::deserialize")]
    pub version: ::std::option::Option<::std::string::String>,
}
///What to search the web for. It leaves this computer: never put a secret in it.
#[derive(::serde::Serialize, Clone, Debug, Eq, Hash, Ord, PartialEq, PartialOrd)]
#[serde(transparent)]
pub struct Query(::std::string::String);
impl ::std::ops::Deref for Query {
    type Target = ::std::string::String;
    fn deref(&self) -> &Self::Target {
        &self.0
    }
}
impl ::std::convert::From<Query> for ::std::string::String {
    fn from(value: Query) -> Self {
        value.0
    }
}
impl ::std::convert::TryFrom<&str> for Query {
    type Error = self::error::ConversionError;
    fn try_from(
        value: &str,
    ) -> ::std::result::Result<Self, self::error::ConversionError> {
        if value.chars().count() < 1usize {
            return Err("shorter than 1 characters".into());
        }
        if value.chars().count() > 512usize {
            return Err("longer than 512 characters".into());
        }
        Ok(Self(value.to_string()))
    }
}
impl ::std::convert::TryFrom<::std::string::String> for Query {
    type Error = self::error::ConversionError;
    fn try_from(
        value: ::std::string::String,
    ) -> ::std::result::Result<Self, self::error::ConversionError> {
        ::std::convert::TryFrom::try_from(value.as_str())
    }
}
impl ::std::fmt::Display for Query {
    fn fmt(&self, f: &mut ::std::fmt::Formatter<'_>) -> ::std::fmt::Result {
        self.0.fmt(f)
    }
}
impl ::std::str::FromStr for Query {
    type Err = self::error::ConversionError;
    fn from_str(
        value: &str,
    ) -> ::std::result::Result<Self, self::error::ConversionError> {
        ::std::convert::TryFrom::try_from(value)
    }
}
impl<'de> ::serde::Deserialize<'de> for Query {
    fn deserialize<D>(deserializer: D) -> ::std::result::Result<Self, D::Error>
    where
        D: ::serde::Deserializer<'de>,
    {
        ::std::convert::TryFrom::try_from(
                ::std::string::String::deserialize(deserializer)?,
            )
            .map_err(|e: self::error::ConversionError| {
                <D::Error as ::serde::de::Error>::custom(e.to_string())
            })
    }
}
///`Queue`
#[derive(
    ::serde::Deserialize,
    ::serde::Serialize,
    Clone,
    Debug,
    Eq,
    Hash,
    Ord,
    PartialEq,
    PartialOrd
)]
pub struct Queue {
    pub jobs: ::std::vec::Vec<QueueJobsItem>,
    pub project_id: ::std::string::String,
}
///`QueueJobsItem`
#[derive(
    ::serde::Deserialize,
    ::serde::Serialize,
    Clone,
    Debug,
    Eq,
    Hash,
    Ord,
    PartialEq,
    PartialOrd
)]
pub struct QueueJobsItem {
    pub bump_named: bool,
    #[serde(deserialize_with = "::std::option::Option::deserialize")]
    pub bump_seq: ::std::option::Option<i64>,
    pub claimable_here: bool,
    pub job_id: ::std::string::String,
    pub kind: ::std::string::String,
    pub phase: ::std::string::String,
    #[serde(deserialize_with = "::std::option::Option::deserialize")]
    pub position: ::std::option::Option<i64>,
    pub priority: i64,
    pub run_after: ::std::string::String,
    pub state: ::std::string::String,
    pub waiting_on: ::std::vec::Vec<::std::string::String>,
    #[serde(deserialize_with = "::std::option::Option::deserialize")]
    pub work_item_id: ::std::option::Option<::std::string::String>,
}
///`RevokedDevice`
#[derive(
    ::serde::Deserialize,
    ::serde::Serialize,
    Clone,
    Debug,
    Eq,
    Hash,
    Ord,
    PartialEq,
    PartialOrd
)]
pub struct RevokedDevice {
    pub revoked: ::std::string::String,
}
///`RunInput`
#[derive(
    ::serde::Deserialize,
    ::serde::Serialize,
    Clone,
    Debug,
    Eq,
    Hash,
    Ord,
    PartialEq,
    PartialOrd
)]
pub struct RunInput {
    pub digest: ::std::string::String,
    pub kind: ::std::string::String,
    pub name: ::std::string::String,
    pub size: i64,
}
///`RunInputList`
#[derive(::serde::Deserialize, ::serde::Serialize, Clone, Debug, Eq, Hash, PartialEq)]
pub struct RunInputList {
    pub inputs: ::std::vec::Vec<RunInputListInputsItem>,
    pub project_id: ::std::string::String,
    pub skipped: ::serde_json::Value,
}
///`RunInputListInputsItem`
#[derive(
    ::serde::Deserialize,
    ::serde::Serialize,
    Clone,
    Debug,
    Eq,
    Hash,
    Ord,
    PartialEq,
    PartialOrd
)]
pub struct RunInputListInputsItem {
    pub digest: ::std::string::String,
    pub kind: ::std::string::String,
    pub name: ::std::string::String,
    pub size: i64,
}
///What one row of a session's log records. The database holds the same closed set.
#[derive(
    ::serde::Deserialize,
    ::serde::Serialize,
    Clone,
    Copy,
    Debug,
    Eq,
    Hash,
    Ord,
    PartialEq,
    PartialOrd
)]
pub enum SessionEventKind {
    #[serde(rename = "user_message")]
    UserMessage,
    #[serde(rename = "agent_message")]
    AgentMessage,
    #[serde(rename = "tool_call")]
    ToolCall,
    #[serde(rename = "tool_call_update")]
    ToolCallUpdate,
    #[serde(rename = "plan")]
    Plan,
    #[serde(rename = "mode")]
    Mode,
    #[serde(rename = "attach")]
    Attach,
    #[serde(rename = "title")]
    Title,
    #[serde(rename = "closed")]
    Closed,
}
impl ::std::convert::TryFrom<&str> for SessionEventKind {
    type Error = self::error::ConversionError;
    fn try_from(
        value: &str,
    ) -> ::std::result::Result<Self, self::error::ConversionError> {
        value.parse()
    }
}
impl ::std::convert::TryFrom<::std::string::String> for SessionEventKind {
    type Error = self::error::ConversionError;
    fn try_from(
        value: ::std::string::String,
    ) -> ::std::result::Result<Self, self::error::ConversionError> {
        value.parse()
    }
}
impl ::std::fmt::Display for SessionEventKind {
    fn fmt(&self, f: &mut ::std::fmt::Formatter<'_>) -> ::std::fmt::Result {
        match *self {
            Self::UserMessage => f.write_str("user_message"),
            Self::AgentMessage => f.write_str("agent_message"),
            Self::ToolCall => f.write_str("tool_call"),
            Self::ToolCallUpdate => f.write_str("tool_call_update"),
            Self::Plan => f.write_str("plan"),
            Self::Mode => f.write_str("mode"),
            Self::Attach => f.write_str("attach"),
            Self::Title => f.write_str("title"),
            Self::Closed => f.write_str("closed"),
        }
    }
}
impl ::std::str::FromStr for SessionEventKind {
    type Err = self::error::ConversionError;
    fn from_str(
        value: &str,
    ) -> ::std::result::Result<Self, self::error::ConversionError> {
        match value {
            "user_message" => Ok(Self::UserMessage),
            "agent_message" => Ok(Self::AgentMessage),
            "tool_call" => Ok(Self::ToolCall),
            "tool_call_update" => Ok(Self::ToolCallUpdate),
            "plan" => Ok(Self::Plan),
            "mode" => Ok(Self::Mode),
            "attach" => Ok(Self::Attach),
            "title" => Ok(Self::Title),
            "closed" => Ok(Self::Closed),
            _ => Err("invalid value".into()),
        }
    }
}
///The session's UUID.
#[derive(::serde::Serialize, Clone, Debug, Eq, Hash, Ord, PartialEq, PartialOrd)]
#[serde(transparent)]
pub struct SessionId(::std::string::String);
impl ::std::ops::Deref for SessionId {
    type Target = ::std::string::String;
    fn deref(&self) -> &Self::Target {
        &self.0
    }
}
impl ::std::convert::From<SessionId> for ::std::string::String {
    fn from(value: SessionId) -> Self {
        value.0
    }
}
impl ::std::convert::TryFrom<&str> for SessionId {
    type Error = self::error::ConversionError;
    fn try_from(
        value: &str,
    ) -> ::std::result::Result<Self, self::error::ConversionError> {
        static PATTERN: ::std::sync::LazyLock<::regress::Regex> = ::std::sync::LazyLock::new(||
        {
            ::regress::Regex::with_flags(
                    "^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$",
                    "u",
                )
                .unwrap()
        });
        if PATTERN.find(value).is_none() {
            return Err(
                "doesn't match pattern \"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$\""
                    .into(),
            );
        }
        Ok(Self(value.to_string()))
    }
}
impl ::std::convert::TryFrom<::std::string::String> for SessionId {
    type Error = self::error::ConversionError;
    fn try_from(
        value: ::std::string::String,
    ) -> ::std::result::Result<Self, self::error::ConversionError> {
        ::std::convert::TryFrom::try_from(value.as_str())
    }
}
impl ::std::fmt::Display for SessionId {
    fn fmt(&self, f: &mut ::std::fmt::Formatter<'_>) -> ::std::fmt::Result {
        self.0.fmt(f)
    }
}
impl ::std::str::FromStr for SessionId {
    type Err = self::error::ConversionError;
    fn from_str(
        value: &str,
    ) -> ::std::result::Result<Self, self::error::ConversionError> {
        ::std::convert::TryFrom::try_from(value)
    }
}
impl<'de> ::serde::Deserialize<'de> for SessionId {
    fn deserialize<D>(deserializer: D) -> ::std::result::Result<Self, D::Error>
    where
        D: ::serde::Deserializer<'de>,
    {
        ::std::convert::TryFrom::try_from(
                ::std::string::String::deserialize(deserializer)?,
            )
            .map_err(|e: self::error::ConversionError| {
                <D::Error as ::serde::de::Error>::custom(e.to_string())
            })
    }
}
///The text every BUILD run of the project is given.
#[derive(::serde::Serialize, Clone, Debug, Eq, Hash, Ord, PartialEq, PartialOrd)]
#[serde(transparent)]
pub struct Text(::std::string::String);
impl ::std::ops::Deref for Text {
    type Target = ::std::string::String;
    fn deref(&self) -> &Self::Target {
        &self.0
    }
}
impl ::std::convert::From<Text> for ::std::string::String {
    fn from(value: Text) -> Self {
        value.0
    }
}
impl ::std::convert::TryFrom<&str> for Text {
    type Error = self::error::ConversionError;
    fn try_from(
        value: &str,
    ) -> ::std::result::Result<Self, self::error::ConversionError> {
        if value.chars().count() < 1usize {
            return Err("shorter than 1 characters".into());
        }
        if value.chars().count() > 60000usize {
            return Err("longer than 60000 characters".into());
        }
        Ok(Self(value.to_string()))
    }
}
impl ::std::convert::TryFrom<::std::string::String> for Text {
    type Error = self::error::ConversionError;
    fn try_from(
        value: ::std::string::String,
    ) -> ::std::result::Result<Self, self::error::ConversionError> {
        ::std::convert::TryFrom::try_from(value.as_str())
    }
}
impl ::std::fmt::Display for Text {
    fn fmt(&self, f: &mut ::std::fmt::Formatter<'_>) -> ::std::fmt::Result {
        self.0.fmt(f)
    }
}
impl ::std::str::FromStr for Text {
    type Err = self::error::ConversionError;
    fn from_str(
        value: &str,
    ) -> ::std::result::Result<Self, self::error::ConversionError> {
        ::std::convert::TryFrom::try_from(value)
    }
}
impl<'de> ::serde::Deserialize<'de> for Text {
    fn deserialize<D>(deserializer: D) -> ::std::result::Result<Self, D::Error>
    where
        D: ::serde::Deserializer<'de>,
    {
        ::std::convert::TryFrom::try_from(
                ::std::string::String::deserialize(deserializer)?,
            )
            .map_err(|e: self::error::ConversionError| {
                <D::Error as ::serde::de::Error>::custom(e.to_string())
            })
    }
}
///A public http(s) page. It leaves this computer: never put a secret in it.
#[derive(::serde::Serialize, Clone, Debug, Eq, Hash, Ord, PartialEq, PartialOrd)]
#[serde(transparent)]
pub struct Url(::std::string::String);
impl ::std::ops::Deref for Url {
    type Target = ::std::string::String;
    fn deref(&self) -> &Self::Target {
        &self.0
    }
}
impl ::std::convert::From<Url> for ::std::string::String {
    fn from(value: Url) -> Self {
        value.0
    }
}
impl ::std::convert::TryFrom<&str> for Url {
    type Error = self::error::ConversionError;
    fn try_from(
        value: &str,
    ) -> ::std::result::Result<Self, self::error::ConversionError> {
        if value.chars().count() < 1usize {
            return Err("shorter than 1 characters".into());
        }
        if value.chars().count() > 2048usize {
            return Err("longer than 2048 characters".into());
        }
        Ok(Self(value.to_string()))
    }
}
impl ::std::convert::TryFrom<::std::string::String> for Url {
    type Error = self::error::ConversionError;
    fn try_from(
        value: ::std::string::String,
    ) -> ::std::result::Result<Self, self::error::ConversionError> {
        ::std::convert::TryFrom::try_from(value.as_str())
    }
}
impl ::std::fmt::Display for Url {
    fn fmt(&self, f: &mut ::std::fmt::Formatter<'_>) -> ::std::fmt::Result {
        self.0.fmt(f)
    }
}
impl ::std::str::FromStr for Url {
    type Err = self::error::ConversionError;
    fn from_str(
        value: &str,
    ) -> ::std::result::Result<Self, self::error::ConversionError> {
        ::std::convert::TryFrom::try_from(value)
    }
}
impl<'de> ::serde::Deserialize<'de> for Url {
    fn deserialize<D>(deserializer: D) -> ::std::result::Result<Self, D::Error>
    where
        D: ::serde::Deserializer<'de>,
    {
        ::std::convert::TryFrom::try_from(
                ::std::string::String::deserialize(deserializer)?,
            )
            .map_err(|e: self::error::ConversionError| {
                <D::Error as ::serde::de::Error>::custom(e.to_string())
            })
    }
}
///`ValidationError`
#[derive(::serde::Deserialize, ::serde::Serialize, Clone, Debug, Eq, PartialEq)]
pub struct ValidationError {
    #[serde(default, skip_serializing_if = "::serde_json::Map::is_empty")]
    pub ctx: ::serde_json::Map<::std::string::String, ::serde_json::Value>,
    #[serde(
        default,
        deserialize_with = "::json_serde::deserialize_some",
        skip_serializing_if = "::std::option::Option::is_none"
    )]
    pub input: ::std::option::Option<::serde_json::Value>,
    pub loc: ::std::vec::Vec<LocationItem>,
    pub msg: ::std::string::String,
    #[serde(rename = "type")]
    pub type_: ::std::string::String,
}
/**The body of `POST /api/v1/web/fetch`: one URL. No method, header, cookie or body: the hub
sends a fixed GET of its own.*/
#[derive(
    ::serde::Deserialize,
    ::serde::Serialize,
    Clone,
    Debug,
    Eq,
    Hash,
    Ord,
    PartialEq,
    PartialOrd
)]
#[serde(deny_unknown_fields)]
pub struct WebFetchBody {
    ///Also record this fetch on this project's ledger; the latest project's always has it.
    #[serde(skip_serializing_if = "::std::option::Option::is_none")]
    pub project_id: ::std::option::Option<::uuid::Uuid>,
    ///A public http(s) page. It leaves this computer: never put a secret in it.
    pub url: Url,
}
///`WebPage`
#[derive(
    ::serde::Deserialize,
    ::serde::Serialize,
    Clone,
    Debug,
    Eq,
    Hash,
    Ord,
    PartialEq,
    PartialOrd
)]
pub struct WebPage {
    pub audited: bool,
    pub content_type: ::std::string::String,
    pub framing: ::std::string::String,
    pub hosts: ::std::vec::Vec<::std::string::String>,
    pub text: ::std::string::String,
    pub truncated: bool,
    pub untrusted: bool,
    pub url: ::std::string::String,
}
/**The body of `POST /api/v1/web/search`: the query, and nothing the caller could use to
send anything else (no header, no backend, no URL).*/
#[derive(
    ::serde::Deserialize,
    ::serde::Serialize,
    Clone,
    Debug,
    Eq,
    Hash,
    Ord,
    PartialEq,
    PartialOrd
)]
#[serde(deny_unknown_fields)]
pub struct WebSearchBody {
    ///The most results to return; the hub's VIBEY_SEARCH_RESULTS when left out.
    #[serde(skip_serializing_if = "::std::option::Option::is_none")]
    pub limit: ::std::option::Option<::std::num::NonZeroU64>,
    ///Also record this search on this project's ledger; the latest project's always has it.
    #[serde(skip_serializing_if = "::std::option::Option::is_none")]
    pub project_id: ::std::option::Option<::uuid::Uuid>,
    ///What to search the web for. It leaves this computer: never put a secret in it.
    pub query: Query,
}
///`WebSearchResults`
#[derive(
    ::serde::Deserialize,
    ::serde::Serialize,
    Clone,
    Debug,
    Eq,
    Hash,
    Ord,
    PartialEq,
    PartialOrd
)]
pub struct WebSearchResults {
    pub audited: bool,
    pub backend: ::std::string::String,
    pub framing: ::std::string::String,
    #[serde(deserialize_with = "::std::option::Option::deserialize")]
    pub notice: ::std::option::Option<::std::string::String>,
    pub results: ::std::vec::Vec<WebSearchResultsResultsItem>,
    pub untrusted: bool,
}
///`WebSearchResultsResultsItem`
#[derive(
    ::serde::Deserialize,
    ::serde::Serialize,
    Clone,
    Debug,
    Eq,
    Hash,
    Ord,
    PartialEq,
    PartialOrd
)]
pub struct WebSearchResultsResultsItem {
    pub snippet: ::std::string::String,
    pub title: ::std::string::String,
    pub url: ::std::string::String,
}
///`WorkflowRun`
#[derive(
    ::serde::Deserialize,
    ::serde::Serialize,
    Clone,
    Debug,
    Eq,
    Hash,
    Ord,
    PartialEq,
    PartialOrd
)]
pub struct WorkflowRun {
    pub detail: ::std::string::String,
    #[serde(deserialize_with = "::std::option::Option::deserialize")]
    pub exit_code: ::std::option::Option<i64>,
    pub request_id: ::std::string::String,
    pub state: ::std::string::String,
    pub stderr: ::std::string::String,
    pub stdout: ::std::string::String,
    pub url: ::std::string::String,
}
///A vibey command line to run on the repository's GitHub-hosted runners (ADR-0085).
#[derive(
    ::serde::Deserialize,
    ::serde::Serialize,
    Clone,
    Debug,
    Eq,
    Hash,
    Ord,
    PartialEq,
    PartialOrd
)]
pub struct WorkflowRunBody {
    ///The command line, without `vibey` or -w: for example ["status", "--json"].
    pub argv: ::std::vec::Vec<::std::string::String>,
}
/// Generation of default values for serde.
pub mod defaults {
    pub(super) fn input_body_name() -> super::Name {
        super::Name("paste".to_string())
    }
}
/// Error types.
pub mod error {
    /// Error from a `TryFrom` or `FromStr` implementation.
    pub struct ConversionError(::std::borrow::Cow<'static, str>);
    impl ::std::error::Error for ConversionError {}
    impl ::std::fmt::Display for ConversionError {
        fn fmt(
            &self,
            f: &mut ::std::fmt::Formatter<'_>,
        ) -> Result<(), ::std::fmt::Error> {
            ::std::fmt::Display::fmt(&self.0, f)
        }
    }
    impl ::std::fmt::Debug for ConversionError {
        fn fmt(
            &self,
            f: &mut ::std::fmt::Formatter<'_>,
        ) -> Result<(), ::std::fmt::Error> {
            ::std::fmt::Debug::fmt(&self.0, f)
        }
    }
    impl From<&'static str> for ConversionError {
        fn from(value: &'static str) -> Self {
            Self(value.into())
        }
    }
    impl From<String> for ConversionError {
        fn from(value: String) -> Self {
            Self(value.into())
        }
    }
}
