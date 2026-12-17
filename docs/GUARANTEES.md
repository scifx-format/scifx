# What `.scifx` guarantees, and what it will never do

**Status: proposed.** These are commitments we intend to make binding through tests.
Under each one, *Where it stands* is the current state. Read those lines before
quoting this page.

A format that carries the identity of a person's things is infrastructure. The
protections that matter are the ones written down before there is money on the table.

## The principle

**What the format cannot do is what makes it safe.** A format that cannot phone home
cannot be turned into a rent. Each guarantee below is a capability deliberately not
built.

## G1. Offline-complete

A record plus the files it references is fully usable with no network. No resolver, no
registry, no account. If every server we run disappears, every record already written
keeps working.

*Why:* the moment an identifier needs a service to resolve, whoever runs that service
holds a veto over every record.

*Would violate it:* a check that passes only online; a viewer that blanks without a
lookup; any verification step that calls out.

*Where it stands:* the `scifx` checker makes no network calls and ships its schemas
inside the package. There is no automated test that runs it with networking disabled.

## G2. Documents are referenced, never collected

The format points at documents by path and hash. It does not ingest them, copy them, or
require them to be uploaded anywhere.

*Why:* adopting the format must never create a honeypot. Nobody should have to trust an
operator with their deeds or insurance papers to benefit from it.

*Would violate it:* a hosted tier where documents must be uploaded to be indexed; any
field that requires a URL under our control.

*Where it stands:* true of the schemas (`path` plus a `sha256:` hash). `scifx verify`
opens each file from the record's own folder and compares it with its hash; it sends
nothing anywhere. That the schemas need no upload is not yet tested.

## G3. No authority baked into identity

An identifier names its issuer by the issuer's own key, not by an organisation, a
domain or a registry. A rebrand, a domain change or a bankruptcy cannot break it.
Internal references are relative.

*Why:* nobody's ability to name their own things should depend on our continued
existence.

*Would violate it:* any identifier whose meaning changes if we do; a registry that must
be consulted to know what an identifier refers to.

*Where it stands:* built. An authority is derived from the issuer's first public key
and kept through key changes by a key event log (SPEC section 5); the schemas accept no
other kind of authority. A domain may point at an authority with a signed alias
statement, but only the key form is ever stored, so a domain that lapses changes
nothing. Slot references, edges and grants accept authority-relative `scifx:/path`
ids. Tested: derivation, the log rules, and alias checks.

## G4. Access control is enforced, or it is removed

We will not ship a lock that is not a lock. Declared-but-unenforced access control
invites people to put sensitive material behind a label and believe it is protected.

*Would violate it:* a normative `permissions` member that nothing enforces.

*Where it stands:* **open.** The record schema has a `permissions` member and nothing
in this package enforces it. Signed grants (SPEC section 9) have a schema, which checks
their shape; enforcing a grant is the job of whatever honours it. The decision is owed: enforce it, or remove it and state that the
format does not do access control.

## G5. No permission required to participate

No membership, no certification fee, no CLA, no approval step. Anyone can implement the
format without asking us or telling us.

*Where it stands:* true by default. Untested, because no third party has implemented it
yet.

## The commercial line

**Never charged for:** issuing, holding or resolving identifiers; the schemas, the
checker and the right to implement them; reading, writing or validating a record;
anything a record's continued existence depends on.

**Fair game:** tools and integrations built on the format; hosted convenience where
self-hosting stays viable and documented; support; authored content.

**The test for a new idea:** if we stopped offering it tomorrow, would any existing
record stop working, or become harder to prove? If yes, it is on the wrong side.

## How each one gets verified

| | Test |
|---|---|
| G1 | The checker's tests pass with networking disabled. |
| G2 | No normative field may hold a URL under an authority we control. |
| G3 | An authority is derived from a key; a log that breaks any rule of SPEC section 5.2 is refused; an alias statement is checked against the domain it came from. (Tests exist.) |
| G4 | Either an enforcement test exists, or `permissions` is gone from the schema. |
| G5 | No implementation step requires contacting us. |

Until those tests exist, this page is intent. Say so when you cite it.
