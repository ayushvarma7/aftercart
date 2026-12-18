# Static store example

A plain-HTML store (no framework, no build step) that gets Cart Boost, Pay Perk and
confirmation offers from the engine through `sdk/tme.js`.

```bash
make serve                                     # API on :8000, serves /sdk/tme.js
python3 -m http.server 8090 --directory examples/static-store
# open http://localhost:8090
```

The page uses retailer `threadline`. If the API is slow, down or blocked, the SDK renders
nothing and the checkout still completes (see `web/tests/sdk.test.ts` and
`web/e2e/sdk.spec.ts`).
