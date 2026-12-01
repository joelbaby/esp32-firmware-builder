# Native composition review — 1 December 2026

Independent Standards and Specification reviews passed the corrected builder
source tree `900b965ebf0bb59ab9706c33de3f2665763b62ea`, before updating the
reviewed public Sounds pin and this documentation. A separate paired review
passed the owning Shared Playback and private consumer changes.

Review corrections prevent deleting the module map to evade private classification,
verify acquired module files and inventory against pinned Git objects, enforce
the exact four private native profile mappings, and isolate public Git fetches
from credential-home/netrc discovery while retaining the installed build and
cache environment. These changes preserve the accepted Phase 1 Base, experimental
Fish and Fish override build verification. Private Fish lock updates change only
the builder identity; source and dependency pins remain unchanged.

All 24 builder tests passed with retained source and authenticated component
fixtures, exercising eight native assemblies. Four real public profile assemblies
also passed; Base and Faces exactly match retained firmware input trees and their
compilation can be reused. Six changed or previously unvalidated combinations
require fresh firmware acceptance. No hardware or cloud acceptance is implied.

The final catalog selects independently reviewed public Sounds source
`fff28916b04327599652d5f50e37ba2187359b7d`. Final private profile/lock generation,
remote acquisition and firmware evidence remain delivery gates. See the
[reconciliation](../phase2-reconciliation.md) for the agreed acceptance boundary.
