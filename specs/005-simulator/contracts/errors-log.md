# Interface Contract: `errors.log`

Written by the simulator, read by `check-run` and `analyze` (feature 006). Defined in D20.

```csv
request_id,time_s,reason
R17,312.400,timeout: no response within 5 s
R18,315.020,invalid response: unknown elevator 'E9' (contract §13 rule 8)
```

- UTF-8, `,` separator, header exactly as shown, one row per failed request, in time order.
- `time_s` is the request time with 3 decimals (D18).
- `reason` is free text. It is quoted by the CSV writer if it contains commas.
- A file with only the header means no request failed.
