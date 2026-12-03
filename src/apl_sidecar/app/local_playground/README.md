# Playground

```bash
apl playground
# then open http://127.0.0.1:8791/app/local_playground/
```

- `apl playground` serves on loopback only (127.0.0.1). The same files are
  also published as a static site; see `docs/web-demo.md` in the repository.
- The page calls no model and no third-party origin. It requests only its own
  files, the scenario fixtures, and the public verification keys from the
  server that delivered it.
- Three bundled fictional scenarios. Two columns show the original task next
  to what each provider receives; three steps unlock in order (analyze
  disclosure, confirm what leaves, run the task).
- The Verify buttons run REAL verification in your browser: canonical-JSON
  hash recomputation + Ed25519 via WebCrypto, against the public key in
  `spec/` named by the receipt. The tampered receipt must fail.
- If your browser lacks WebCrypto Ed25519, both buttons show a third
  "not supported" card instead of a pass or a fail, and point you to
  `apl verify`.
- URL parameters: `lang=zh`, `scenario=<scenario id>`, `from=site`.
