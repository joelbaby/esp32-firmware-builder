# 01: Pinned reference and native build path

Status: ready-for-agent
Resolution: completed; final delivery is the maintained-branch merge of PR #1
Blocked by: None

## What to build

The minimum profile CLI that selects the preserved reference or representative
native S3 recipe and runs in isolated source/build directories. Reuse historical
recipes and evidence; build only what the Fish isolation outcome requires.

## Acceptance criteria

- [x] Local planning performs no fetch, credential read or installer execution.
- [x] Exact locks and SDK checks reject missing/stale/unsupported inputs.
- [x] Native acquisition and assembly exclude Fish and private dependencies.
- [x] A reference recipe remains pinned to unchanged product inputs in private configuration.
- [x] Existing compatible SDK/tools/component caches are reused without installation.
- [x] CLI boundary tests pass; source/artifact identity and native build evidence are recorded.
- [x] CLI/docs allow the next slice to select the separately owned Fish module.

## Comments

User accepted the three slices and CLI/installer/build-output seams. Slice 1 must
remain minimal and reuse completed work; generic scaffolding is not the milestone.

Five CLI tests pass with `python3 -m unittest discover -s tests -v`. Two fresh
assemblies of each profile gave identical source digests within each profile.
The native source is a clean checkout of the selected Xiaozhi commit, with the
stock component lock and no Fish protocol, LiveKit component or private add-ons.
Verification rejected a modified assembly. A fresh private reference assembly
used the unchanged pinned product recipe and retained the stock partition table.

Retained native firmware evidence is historical. A fresh compile needs the
exact `cube32esp/xpowerslib` 0.3.3 component cache entry for the pinned lock.
The SDK source and submodule revisions were verified from existing local
objects. Public delivery and independent review are tracked in ticket 03.


Final acceptance: fresh GitHub native, pinned Fish and explicit Fish-override
builds and CLI verification passed; reference assembly and preserved-baseline
checks passed. All 17 builder checks and the Fish installer/policy checks pass.
Independent Standards and Spec reviews have no unresolved findings. Dependency
locks, working Ted and installed tools are preserved. Fish remains private by the
user's latest decision. See `docs/validation/phase1.md` and the final GitHub PR.
