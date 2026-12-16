# Offline Registry search probe

This opt-in probe runs the site's existing Fuse configuration and final result renderer for the same query in the highlighted and full indexes. It does not execute skills, query a model, send telemetry, or change the website. It uses the actual Node VM-backed application search path, with an inert DOM and local index reads. It is not a browser performance test or a reproduction of SkillRouter's learned models.

## Replay the pilot

1. Save the tracked search manifest, category taxonomy, and all listed search shards (plain JSON, or unzip the .gz files) from [published mirror commit 8672ab4](https://github.com/majiayu000/claude-skill-registry/tree/8672ab4fbb023570032692bf8a66457a730cb9de/docs) into a local directory, preserving search-shards paths. Save that commit's [merge-source.json](https://github.com/majiayu000/claude-skill-registry/blob/8672ab4fbb023570032692bf8a66457a730cb9de/provenance/merge-source.json) at the directory root. Use the corresponding Core checkout for the site JS.
2. Save the highlighted search-index-lite.json from the matching Pages build and Fuse 7.0.0 fuse.min.js from the [exact distribution used by the site](https://cdn.jsdelivr.net/npm/fuse.js@7.0.0/dist/fuse.min.js) in the same directory. The lightweight index is a Pages artifact, not a file in the Git mirror. Keep a local copy when taking a measurement: once the moving Pages URL updates, the old lite snapshot must come from an existing capture. The probe fails on different array shapes or checksums instead of falling back to current data.
3. From the checkout root run:

```sh
node scripts/registry_search_eval/evaluate.cjs . /path/to/snapshot scripts/registry_search_eval/case.json
```

The case records the mirror, Core, data, and SkillRouter-label revisions. Only identifiers, path metadata, and an independent one-word query are included; no third-party task prose or skill body is vendored. The five requirements follow the [public HVAC labels](https://huggingface.co/datasets/pipizhao/SkillRouter-Eval-Core/blob/20a03920e7f08d76b67af367350d25ef4468198e/relevance.json), using the benchmark's core labels. Four explicitly allowed mirrors were checked against Registry archive fingerprints and the original Markdown bodies; this is not proof that scripts or licenses match. The mirrors remain metadata-only/restricted.

The report includes the loaded site JavaScript hashes separately from the index's source revisions, so a candidate checkout can be compared without implying it produced the input data. It distinguishes a source absent or unresolved on the pinned snapshot, a verified record present only in full, and an indexed record absent from the final top ten. An entry is matched by original repository, exact case-sensitive path and branch (or one explicitly verified equivalent); names and canonical representative IDs do not establish equivalence. Metrics use all labels, including unresolved ones. The initial full-search name preview is not scored.

The first pilot checks one query on one snapshot, not general catalog recall. Four verified mirrors were present only in the full index; the fifth exact path was unresolved. None appeared in either final top ten. The highlighted search already had results, so it did not automatically request the full index.
