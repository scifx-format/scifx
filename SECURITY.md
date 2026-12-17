# Security

## Reporting a problem

Please report privately, in one of two ways:

- GitHub's **Report a vulnerability** button on this repository (Security tab);
- email to hello@scifx.com.

Do not open a public issue for a security problem.

Include the version of `scifx`, what you did, what you expected, and what happened.
A small file or command that shows it helps most.

Please reproduce the problem yourself before you report it and, where you can,
include a proposed fix. Unverified output from an automated or AI tool, sent without
reproducing it, may be closed without further action.

## What counts

- Problems in the checker: `scifx check` passing a record it should refuse, or
  crashing or hanging on a file.
- Problems in key handling: `scifx key` writing a key where others can read it,
  losing a key, or accepting a key event it should refuse.
- Problems in seal verification: a changed record that still passes its seal.
- Places where the spec is unclear enough that two careful readers would accept or
  refuse the same record differently.

## What happens next

We acknowledge a report within 3 working days. We aim to fix it, or give you a plan,
within 30 days.

## Supported versions

Only the latest release gets fixes.

## Disclosure

Please keep the problem private for 90 days or until a fix ships, whichever comes
first. We credit you in the release notes if you want.
