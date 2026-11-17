# M3 Integration Status

## Local readiness

- Analytics contract validator: ready locally.
- RFM/Funnel fixture and boundary tests: green.
- Silver CSV readiness validator: ready locally.
- BigQuery route selected as GCS Parquet + Load API; local writer remains JSONL fallback until cloud validation.
- Serving contract: versioned schema/config drafted; I/O implementation pending P2.

## Required external handoffs

1. M1 accepts analytics-required Silver fields and supplies a completed Silver
   manifest.
2. Team selects and records the BigQuery load route.
3. M2 supplies a versioned one-row-per-user top-K/popularity fixture or real
   manifest for serving validation.
