# Data acceptance worksheet — v0.2

**Status: blank planning checklist; no sources acquired or approved.** Keep filled examples, exact coordinates, parcel identifiers and joined records private. This worksheet complements the [research protocol](RESEARCH_PROTOCOL.md) and feeds the [confirmatory lock](CONFIRMATORY_LOCK.md).

## A. Source and licensing record

For each table/image catalog/geography vintage/embedding/model, record owner, access URL, release and retrieval timestamps, immutable identifier/checksum, license version and any other terms, allowed purpose and access scope, retention/storage safeguards, release eligibility and evidence, known coverage and source contact only if needed. Confirm rules for raw versions, address-linked imagery, embeddings, exact coordinates, derivative manifests and model outputs separately; public access is not blanket redistribution permission. For [DVF+](https://www.data.gouv.fr/datasets/dvf-open-data), verify [DGFiP restrictions](https://www.data.gouv.fr/datasets/demandes-de-valeurs-foncieres) on re-identification and external indexing; handle any legal uncertainty before acquisition, not with a Git exception. Default release candidates are vetted non-identifying aggregates, code and synthetic fixtures only. Record reviewer, version, date and go/hold/reject.

## B. Point-in-time feature ledger

| Column | Required meaning |
|---|---|
| Field / feature version | Definitions, source vintage and units; label/identifier/feature role. |
| Effective event time | When underlying event occurred; timezone and date precision. |
| Actual availability time | Documented source publication/API availability at the prediction decision, independent of event time. |
| Retrospective proxy | Explicit approximation with provenance, justified lag/sensitivity, and no operational availability claim for this input if unverifiable. |
| Decision stage | Available pre-acquisition, only after reading imagery, or prohibited. |
| Eligibility rule | Known by t0 and before cutoff as declared; explicit inclusive/exclusive boundaries and status. |
| Fit/access scope | Training-only, per-record deterministic, or excluded; identify leak via label/future outcome, target-area aggregation or fitted statistic. |
| Audit | Example tested without exposing addresses or labels, reviewer, failures and corrective action. |

Use immutable label vintage; later revised labels are a separate version, never silent substitutions. Define t0 = closing date − fixed lead for the retrospective observed-sale cohort; closing date is for alignment only, not a feature. For comparable sales, need separate event and public availability times plus permitted fit membership. Record candidate ordering and selection as geometry/t0/eligible metadata only. Never select views via label, realized error or availability after t0.

## C. Join, image and attrition record

- [ ] Declare geometry vintage/CRS, point source, parcel precision and single-house transaction cardinality; bundled deals, repeated parcels, contradictory areas and ambiguous locations have explicit dispositions.
- [ ] Audit 100 stratified cases across city/year/quality, including exclusions. Provisional require ≥95/100 consistent audit decisions and zero known wrong-sale joins retained; record uncertainty and counts, quarantine unresolved cases, and spot-check across price/date ranges without leaking final outcomes to model developers.
- [ ] Track start counts → typed rows → eligible unique sales → valid geometry → in-metro → before/after buffer → scene candidate → eligible scene → valid chip. Record each denominator, loss reason, metro/year and cohort. Preserve missing-image sales with a fallback. Separate unverified releases, no scene, invalid support, download/corruption and acceptable degraded quality.
- [ ] Confirm [Sentinel‑2 L2A processing baseline/offsets](https://documentation.dataspace.copernicus.eu/Data/Others/Sentinel2_L2A_baseline.html) and provider harmonization, band order, scale, native resolution, nodata and SCL categories; categorical resampling uses nearest neighbor. Inspect masks and footprints on stratified sample, validate projected linear units and UTM boundaries, record comparison CRS/footprint embargo.
- [ ] Record two-view matching rules (same ground support, pre-t0, tolerated gap and season, declared QA contrast, suspected land/sensor changes and unmatched-case counts). Keep exact source-to-chip lineage in private inventory.
- [ ] Seal disjoint development/calibration/final metro manifests before outcome-dependent choices; verify all views of an entity share a role, footprints/buffers pass, and test labels are access-isolated.
- [ ] Compare clean/missing and retained/excluded distributions using permitted aggregate summaries; judge selection bias, effective blocks, independent geographies and likely interval precision before scale.

## D. Disposition

Source versions and digest: **TBD**. Audit precision/attrition results: **not run**. Reviewer/date: **TBD**. Decision **hold until G0–G2 prerequisites are approved**. Record reasons, repaired version or narrowed cohort and whether a new seal is needed.
