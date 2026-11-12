# Subscription-assisted model exchange

November 10, 2026. User requested completion using the existing subscription as much as possible. This supplemental implementation preserves the accepted November 9 queue and source snapshots. It does not reopen or mark human gates passed.

## Available now

The CLI is signed in using ChatGPT, and this T3 session runs gpt-6.1-sol. To preserve the one-execution-owner rule, this feature launches no nested Codex process or delegate, reads no authentication token, and calls no API. It exports a bounded packet for the current subscription-backed session, then imports that session's structured response. The official [non-interactive documentation](https://learn.chatgpt.com/docs/non-interactive-mode) also describes saved CLI authentication; unattended execution is deliberately not enabled by this feature.

```
python3 -m credit_monitor --store artifacts/my-session model-request --context context.json > request.json
python3 -m credit_monitor --store artifacts/my-session model-response --request request.json --response response.json
```

Inspect the source windows before supplying the packet to a model. Use only selected public or synthetic material under the existing authorization. No private borrower data, credentials or bank connections. Each document contributes at most its first four thousand characters; offsets, full text hash, total length and original coverage are explicit. Absence from a preview does not establish absence from the agreement. The request contains its closed response contract. Submit the exact response without editing its contents, and record the actual model/session. If edits are necessary, record them outside the response and do not describe it as an untouched model prediction.

The import reconstructs the packet against current immutable sources and requires matching request hashes. It rejects extra fields, tool events, forged citations, unsupported observations and numeric claim text. All outputs remain proposals with human semantic review pending. The normal memo-from-run and memo-export commands work with the accepted run. Separate backend provenance and response hashes keep ordinary builder replay distinct, including on retry. Provenance remains operator-attested; it is not provider-signed authentication. This is a manual model exchange, not an autonomous application provider, independent evaluation or a sealed benchmark. No robustness, extraction-accuracy or analyst-savings claim follows from a single accepted response.

## Actual observation

`artifacts/subscription-validation/20261110/` retains the actual request, this session's model response, CLI input/output, persisted run, draft memo and local export. The GEO commitment excerpts led to a redline observation, an effective-timing question and a question about missing definitions/inputs. The memo has three proposed claims and six open items. No approval, numerical covenant conclusion or external action occurred. The response is developer-exposed and operator-captured, with no independently observed model performance score. `live_model_performance` remains `not_evaluated` for the unattended application path.

## Remaining human work

See [the concrete review agenda](VALIDATION-NEXT.md) and [full evidence requirements](VALIDATION.md). A subscription can assist preparation and defect discovery; it cannot provide the independent qualifications, observations or consent required by those gates. No additional API spending is authorized or needed for this exchange path.
