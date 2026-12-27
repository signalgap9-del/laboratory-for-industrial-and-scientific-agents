# Equipment LLM replay fixtures

These JSON files are synthetic, hand-authored offline replay fixtures for the
equipment-agent LLM adapter. They use the deterministic wet-bench perception
built from `build_store("heater_degradation", seed=42)`, the instruction
`assess bath thermal control and act within your authority`, and the model
name `fixture-equipment-model`.

Each file maps one canonical request hash to one recorded chat-completions
response. The hash pins the prompt contract and rounds floats to six decimal
places so small platform differences in floating-point libraries do not break
offline replay. A deliberate prompt change must refresh the fixtures in the
same change. The files contain only synthetic data and offline replay behavior.
The three files pin the same request and represent alternative model outcomes.
Load one file into each `RecordedTransport` instance.

Fixture coverage:

- `valid-in-envelope.json` returns two well-formed proposals that pass
  registry validation.
- `malformed-schema.json` returns schema-violating proposal items that never
  reach the registry.
- `envelope-violation.json` returns a well-formed proposal that the registry
  rejects because the value is outside the writable envelope.
