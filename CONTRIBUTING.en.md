# Contributing

[Deutsche Fassung](CONTRIBUTING.md)

## Licence and origin of contributions

The project is licensed under GPL-3.0-or-later. Every source file starts with

```
SPDX-License-Identifier: GPL-3.0-or-later
```

(as a comment in the respective language).

Contributions are accepted under the [Developer Certificate of Origin](https://developercertificate.org/): every commit
carries a line `Signed-off-by: Name <email>`, which `git commit -s` adds automatically. With it, the author confirms that
they may contribute the change under the project licence.

## Data

Add material and loudspeaker data only with a source for each entry. Only data from open sources (such as PTB,
pyroomacoustics) and our own measurements go into the repository.

Manufacturer data (loudspeakers, materials) is used in the software through import functions, but never checked in or
distributed. For development it may be kept locally in the folder `daten/hersteller/`, which is excluded by `.gitignore`.
Tests that need such data must skip themselves when it is missing.

GLL files are not used.

## How we work

- Every change goes through a branch and a pull request; CI must be green on all three systems.
- New calculations get a test with an analytically known result.
- The Python prototype and the C++ core are tested against the same reference values.
- **Documents in two languages:** German is the master. Anyone who changes a document that has an English version updates
  that version in the same change. A test compares structure and code examples.
