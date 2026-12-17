# Contributing to scifx

Thank you for helping. This page says where each kind of contribution goes, and what
we ask of it.

## Where things go

- **Something is wrong** (a bug in the checker, a mistake in the docs, an example that
  does not do what it says): open an [Issue](https://github.com/scifx-format/scifx/issues).
  Include the version of `scifx`, what you did, what you expected, and what happened.
- **A question**: ask in [Discussions](https://github.com/scifx-format/scifx/discussions),
  under **Q&A**.
- **An idea or a proposal**: start a thread in Discussions, under **Ideas**.
- **A security problem**: do not open a public issue. Follow [SECURITY.md](SECURITY.md)
  and report it privately.

Please read the [Code of Conduct](CODE_OF_CONDUCT.md) before you take part.

## Two kinds of change

### 1. Small fixes: tooling, docs, examples

A bug fix in the checker, a clearer sentence, a typo, a better example: send a pull
request. Before you do, run both of these from the root of the repository:

```
python -m pytest
python -m scifx check examples/
```

`pytest` must pass. `scifx check examples/` must give the same result as before your
change: four files clean, and `05-broken-on-purpose.scifx` failing on purpose, unless
your change is to the examples themselves and says so.

If your change alters what a command does, update the docs that describe it in the same
pull request.

### 2. Changes to the rules of the format

A change to what a record may or must contain, to what the schemas accept, or to how a
tool must behave is a change to the format itself. Those go more slowly, on purpose:

1. **Write it up.** Start a thread in Discussions, under **Ideas**. Say what problem it
   solves, what would change, and what it means for records and tools that already
   exist.
2. **Draft it.** Once the idea has been discussed, open a draft pull request against
   [docs/SPEC.md](docs/SPEC.md) (and the schemas, if they change), linking the
   proposal.
3. **Decision.** The maintainers decide whether, and in which version, it goes in. We
   say why either way.

Two rules from the spec shape every proposal:

- **Keep what you don't understand** ([SPEC section 6](docs/SPEC.md#6-keep-what-you-dont-understand)).
  A tool keeps every member it does not understand and passes it on unchanged. A
  proposal must not require tools to drop or rewrite what they do not know. If you need
  a field now, you can use an extension (`x-yourorg:field`) without asking anyone.
- **Versioning** ([SPEC section 12](docs/SPEC.md#12-versioning)). The format is at 0.x,
  and 0.x may still change. A change to what a schema accepts gets a new format version
  and new schema files, never an edit in place. Every change is listed in
  [CHANGELOG.md](CHANGELOG.md).

A written governance document is planned for format 0.2. Until then, the maintainers at
SciFX Corp. make the decisions described above.

## Licences and sign-off

- Code and schemas are licensed under Apache-2.0 ([LICENSE](LICENSE)).
- Documentation is licensed under Creative Commons Attribution 4.0 International
  (CC BY 4.0) ([LICENSE-docs](LICENSE-docs)).

Contributions are accepted under the same licence as the part of the repository they
change (inbound = outbound): code under Apache-2.0, documentation under CC BY 4.0.

Every commit must carry a Developer Certificate of Origin sign-off. It is a short
statement that you wrote the change, or otherwise have the right to submit it under
the project's licence; read it at https://developercertificate.org/. To sign off, commit
with `-s`:

```
git commit -s -m "Explain what changed"
```

This adds a line like `Signed-off-by: Your Name <you@example.org>` to the commit. Pull
requests with unsigned commits cannot be merged. If you forgot, `git commit --amend -s`
fixes the last commit, and `git rebase --signoff main` fixes several.

## Contributions made with AI tools

You may use AI tools to help you write code, docs or reports. You are still the author,
and we ask the same of you as of anyone:

- **Understand what you send.** You must be able to explain every line of your change
  and answer questions about it.
- **Test it.** Run the checks above yourself, on your own machine, and say what you ran.
- **Say so.** If an AI tool helped with a pull request, say so in its description (the
  template asks).
- **No bulk or unverified submissions.** Do not send pull requests, issues or reports in
  bulk, or ones you have not checked yourself. We close them without review.
- **Security reports must be reproduced.** Run the problem yourself before you report
  it. Unverified output from a scanner or an AI tool is not a report.
