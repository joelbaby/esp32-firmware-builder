# Firmware builder language

**Firmware profile**: a named selection of board, conversation backend, conversation
mode, activation and independent add-ons.

**Conversation backend**: the system interpreting speech and producing replies and
device action requests. It does not select optional add-ons.

**Simplex conversation**: alternating listening and speaking without spoken barge-in.

**Independent add-on**: a separately maintained extension selected explicitly.

**Shared playback**: common coordination of local and conversational speaker audio,
distinct from public sound generators.

**Reference**: immutable known input revisions used to compare experimental builds.

**Experimental build**: isolated generated firmware using an explicitly selected
Fish revision or local override. Overrides record a tree digest and mark outputs
as development/non-release.

**Assembly**: disposable writable firmware sources produced from pinned inputs.
It is not a maintained module checkout.

**Software isolation**: Fish edits affect only selected experimental assembly and
never the pinned reference, native assembly or maintained working checkouts.
