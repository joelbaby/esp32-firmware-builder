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
subsequently passed fresh GitHub-input firmware compilation and verification. No hardware or cloud acceptance is implied.

The final catalog selects independently reviewed public Sounds source
`fff28916b04327599652d5f50e37ba2187359b7d`. Final private profile/lock generation passed a second paired data audit:
all ten locks match, public selections contain no private source, and the private
contract/installer bytes match the published Git objects. The final 24-test run
uses the actual published pins with no skips (38.243 seconds). All six fresh builds
and the two reused rows pass the privacy, selection, resource and partition checks.
See [acceptance](../phase2-acceptance.md) and the [reconciliation](../phase2-reconciliation.md).
