# Cost from billing: which meters actually charge

Load this when estimating the cost of a telemetry pipeline (stream, hub,
workspace ingestion) that already has some footprint to measure.

## Why

A cost model built from retail price lists had three structural errors, each
of which only the customer's own billing data exposed:

- It priced consumer egress per GB. The service billed only capacity units
  and ingress events; no egress line existed.
- It assumed a free allowance per subscription. The allowance was shared
  across the whole enrolment.
- It flagged a listed protocol-endpoint meter as a possible charge. That
  meter never billed.

Contract prices were also well below retail. One of these errors drove the
headline figure and the "cheapest design" argument.

## Query the billed meters for a resource

Cost Management's query API is a POST, but it only reads. It returns actual
cost in the billing currency at the customer's effective price, grouped by
meter. Lower-case the resource ID in the filter.

```bash
q=$(mktemp -t cost-query.XXXXXX)
cat > "$q" <<'EOF'
{"type":"ActualCost","timeframe":"Custom",
 "timePeriod":{"from":"<yyyy-mm-01>","to":"<yyyy-mm-dd>"},
 "dataset":{"granularity":"None",
  "aggregation":{"cost":{"name":"Cost","function":"Sum"},
                 "qty":{"name":"UsageQuantity","function":"Sum"}},
  "grouping":[{"type":"Dimension","name":"Meter"},
              {"type":"Dimension","name":"MeterSubcategory"}],
  "filter":{"dimensions":{"name":"ResourceId","operator":"In",
            "values":["<resource-id-lowercase>"]}}}}
EOF
az rest --method post \
  --url "https://management.azure.com/subscriptions/<sub-id>/providers/Microsoft.CostManagement/query?api-version=2023-11-01" \
  --body "@$q" \
  --query "properties.rows" -o json
```

Each row is `[cost, quantity, meter, subcategory, currency]`. Read off:

1. **Which meters bill.** Anything absent from the rows doesn't charge for
   this usage pattern, whatever the price list says.
2. **Effective unit price.** Cost divided by quantity, per meter. Compare
   with the list price to get the contract discount.
3. **Free allowances.** If a meter shows usage but no cost, find out at
   which scope the allowance applies (subscription, enrolment, billing
   account) before assuming the next resource gets it too.

Group by `ResourceGroup`, `ServiceName` or `ResourceType` instead of filtering
on one resource when the footprint spans several. Valid grouping dimensions
are listed in the API's error message if you pick a wrong one.

`az consumption usage list` is not a substitute: it is a preview command and
can return product names with quantity and cost as `None`.

## Then model

- Scale the billed meters by the measured volume change (daily totals over 7+
  days, see the main skill).
- Price meters with no usage history from the list price, and label those
  figures "list-price estimate".
- State the period the billing data covers.
