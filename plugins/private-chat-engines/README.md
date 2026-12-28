# Private Chat Engines

Helps you understand private messengers, and design or run one. It covers the families every messenger falls into, then Signal, Telegram and Matrix one at a time, then the others worth knowing.

**Use it when** the question is about a specific messenger, or about designing or operating one. It is a reference to look things up in. It does not teach the subject from the start.

```text
/plugin install private-chat-engines@vibey
```

## The three families of private chat

Almost every design decision follows from which family a chat system belongs to. In an end-to-end encrypted system, only the people chatting can read the content.

- **Centralised and end-to-end encrypted** (Signal, WhatsApp, Wire, Threema, iMessage, Olvid). One company runs the only servers the app will talk to.
  - **There is no operator story.** You can be a user or an ecosystem developer, nothing else.
  - The privacy fight is over metadata (who talks to whom, and when), because content is already hidden from the server.
- **Centralised, server-encrypted cloud** (Telegram). Data is encrypted in transit and at rest, but the operator holds the keys.
  - That is what makes sync, huge groups, searchable history and channels possible.
  - The operator story is running communities and bots on someone else's infrastructure.
- **Federated or decentralised** (Matrix, XMPP, Session, SimpleX, Briar, Delta Chat, Nostr). **Running the infrastructure is the product.**
  - Costs shift to whoever runs servers.
  - Federation exposes more metadata to more parties. Every homeserver is its own legal and moderation jurisdiction.

One trade never goes away: **convenience requires someone to see more.** Sync, search, discovery, notifications, group management and abuse reporting each need one of two things. Somebody is trusted to see metadata or content, or an engineering trick avoids it.

## Skills

The dossier is split into 6 skills, so a task loads only the part it needs. **Read the orientation skill first.**

- **chat-orientation-threat-models-and-landscape** (§0–§5): the three families and what follows from each, the types of threat that decide everything else. Then a September 2026 comparison matrix, a timeline, and the five forces reshaping private chat.
- **chat-signal** (§1–§6):
  - The protocol stack that everyone else's cryptography is named after.
  - Minimizing trust as the actual product: sealed sender, enclave contact discovery, key transparency and post-quantum ratcheting.
  - The organization and what it costs, the legal posture, what to do with no server to run, and honest weaknesses.
- **chat-telegram** (§1–§7):
  - MTProto and the cloud-chat design, and why default chats are not end-to-end encrypted and what that buys.
  - The Durov prosecution and the turn to compliance, scale and economics, running communities, and the richest developer ecosystem, with a leash.
- **chat-matrix-and-element** (§1–§6): the federated protocol, Olm and Megolm, Matrix 2.0, the organizations, money and maintainers, a homeserver operator handbook no other entry can offer, and the developer surface.
- **chat-the-wider-field** (§1–§13):
  - MLS (RFC 9420) and Wire, WhatsApp, iMessage PQ3, Threema and Olvid.
  - SimpleX, Session and Briar and what each trades away, then Nostr, XMPP with OMEMO and Delta Chat.
  - The dead and the dormant, and a policy annex.
- **chat-builder-and-operator-playbooks** (§1–§12):
  - Choose the protocol shape before touching cryptography, then work through the cryptography stack as checklists.
  - The metadata budget every service must fill in, abuse handling under end-to-end encryption, and the unglamorous 80%.
  - Maintained libraries, operations and incident checklists, budget intuition, and the Signalgate lesson generalized.

## How to read it

- **Section numbers are per skill, not shared.** Each file is a self-contained dossier entry.
- **Claims come in three kinds, and the dossier says which is which.**
  - Stable fundamentals: how a protocol works. A double ratchet does not go stale.
  - Dated specifics: verified against live sources in September 2026, with links and dates inline.
  - Reported but thin: flagged as such, never presented as verified.

## Related plugins

- `communication-technologies` covers messaging as one part of all communication: email and SMTP, telephony and SS7, SMS/RCS, WebRTC, push and the Signal protocol. Reach for it when the question spans communication as a whole.
- `cryptography-and-encryption` covers the building blocks underneath: symmetric and authenticated encryption, public keys and signatures, key management, and implementation failures.
- `tor-and-onion-networks` covers anonymity networks, where the thing protected is who is talking, not what is said.
