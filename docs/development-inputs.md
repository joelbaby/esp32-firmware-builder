# Explicit development dependency inputs

A private composed native or Fish profile can opt into exact public dependency
pins without changing the public catalog or any issued profile:

```toml
[development.public_sources.sounds]
url = "https://github.com/joelbaby/esp32-local-sounds.git"
revision = "4de88467a38571e3fd9bf00bdeb860b6664d49b9"
```

This example identifies an audited draft Shared Playback snapshot. Use the owning
module's generator and reviewed compatible owner commits. `lock`, `assemble --locked` and `verify` retain their
existing protocol. `development_inputs` participates in the catalog fingerprint;
assembly provenance sets `development_only = true`, independently of local Fish
overrides. Chosen source commits remain exact and fetchable. The receipt validator
rejects a disagreement between those commits and the declared development pins.

Only selected public dependencies can be overridden; their catalog owner URL must
remain identical. Unknown keys, unselected owners, non-HTTPS URLs, non-exact refs,
reference/experimental recipes and ordinary public profiles refuse this field.
A profile never probes an omitted private input. A local Fish override remains a
separate explicit mechanism and cannot change another module or an ordinary
native/reference recipe.

Current native owner declarations may include the recognized
`development_delivery` record and distinguish `shared_playback` from the complete
`sounds` maintenance pin. The installer still receives the usual `sounds` source
alias. A shared-only selection must match the standalone pin; a generator selection
must match the complete maintenance pin. Annotation keys are validated explicitly
and cannot silently change source selection, supported profiles or SDK settings.

Default catalog source selection is unchanged. Issued locks include the builder
implementation fingerprint: use their originally issued builder to reproduce them.
Changed builder tooling intentionally fails their strict stale-lock check. Generate
new development locks in a separate owner directory; do not refresh issued locks
or release catalogs merely to test a development builder. Release-tool tests issue
current-tooling locks only inside disposable fixtures.

Before publishing dependent consumer commits, publish their reviewed builder input
and then record its exact Git identity. A working-tree package fingerprint is
honest provisional evidence, not a fetchable builder commit. Firmware evidence may
be reused only after complete installed-input/receipt and configuration-input
comparison. Development source delivery does not grant runtime promotion or rights
to distribute optional fixture material.

## Independent Fish selections

New composed Fish development profiles can declare `device_tools = true` or
`false` alongside `activation` and `addons`. Tools require the corresponding
`recipes/composed-tools.sh` or `recipes/composed.sh` entry point. Profile names
are labels. Stock Hi ESP and Ted dual activation support every S3 add-on subset;
Ted selects only the product input and its wake dependencies. Required private
sources are still exact: Fish/recipe, Willow only when selected, and product only
for Ted. Unknown selections and mismatched entry points fail before acquisition.

An empty `[development.public_sources]` table explicitly marks development inputs
when no public add-on is selected. Nonempty entries still require selected
catalog owners and exact commits. Old profiles without `device_tools` retain
their issued tool/activation defaults; use their issued Builder and lock rather
than refreshing historical data. Receipt validation uses the same capability
selection as resolution and rejects omitted/extra dispatch source files.
