# Frozen aerial encoder sensitivity

The first color and texture pilot found no macro improvement and a stronger
matched image shuffle. Before observing any encoder scores, fix one
prespecified exploratory representation check on the same 48 audited
sales with exact whole-footprint flight coverage. This is a post-pilot
sensitivity, not an independent replication or a confirmatory test.

- Use the frozen DINOv2-small checkpoint from the published Meta/Hugging
  Face distribution at revision `ed25f3a31f01632728cabb09d1542f84ab7b0056`.
  Accept only the official safetensors file by SHA-256
  `ae1e99fcefd534ed978cdeb8326f08030c96e28b7a81ffcbc98a857c84d14be1`.
  Instantiate the standard model locally and run it in inference mode.
  Replace invalid pixel fractions with the fixed ImageNet RGB means,
  resize the entire chip to 224 × 224 bicubically without cropping out
  any of its footprint, apply the fixed normalization and use the final
  CLS token. All chips and embeddings remain on the local machine.
- Leave out one commune at a time. Fit an eight-component PCA on the
  source-fold embeddings only and apply the same projection to every
  held-out real and shuffled observation. Keep the 120-tree CatBoost
  anchor and fusion parameters fixed. Use the exact same matched
  nonoverlapping within-city image assignment as the RGB pilot for the
  main placebo. The source permutation retains its original multiset.
- Report equally weighted commune log MAE, each commune, and the count
  of improved or degraded predictions versus the common anchor.
  Separate the best-per-row oracle diagnostic from deployable scores.
  Require a macro improvement over both the tabular anchor and image
  shuffle before scaling this housing representation or training a
  router. Treat any gain as exploratory until reproduced on an
  independent geographically separated cohort.
