# Markback Review

Markback supports human review of documents produced by AI conversations. Each document remains an independent review surface when several AI conversations are active at the same time.

## Language

**Review Document**:
A document produced by one AI conversation for human review. Multiple review documents may be open and edited concurrently without sharing review state.
_Avoid_: Local instance, page

**Document Identity**:
The identity belonging to exactly one review document. A save operation is successful only when the receiving document identity matches the document being reviewed.
_Avoid_: Filename, slug, port

**Review Round**:
One delivery from an AI conversation after it processes a set of human feedback. A review round contains the resulting document revisions and annotation replies as one reviewable unit.
_Avoid_: Save, update, version
