## 1. Config and validation

- [x] 1.1 Extend the rule schema with `regex` and optional `examples`; verify load tests for valid rules
- [x] 1.2 Validate compile errors, missing `subject`/`task`, and unknown group names, naming the rule; verify tests for each failure and that nothing converts
- [x] 1.3 Verify examples at load time with expected-versus-actual error output; verify with a passing and a failing example

## 2. Extraction and precedence

- [x] 2.1 Implement the key-label default parser (any order, multi-extension such as `.fif.gz`, other tokens ignored); verify unit tests for full, reordered and partial filenames
- [x] 2.2 Apply the regex to the file name and map groups to entities, including optional groups that do not participate; verify tests for full, minimal and non-participating-optional cases
- [x] 2.3 Implement the shared label validator (alphanumeric; numeric `run` with zero-padding preserved) and required/optional enforcement; verify tests for invalid characters, `run-first`, and missing `subject`/`task`
- [x] 2.4 Detect conflicting duplicate key-label tokens and no-match files; verify a `sub-01`/`sub-02` filename and a non-matching name are reported and not converted
- [x] 2.5 Add the optional `header_entities` to the reader contract and implement precedence (header, then regex or key-label); verify tests for header-only, regex-only and mixed
- [x] 2.6 Report header/regex conflicts and skip the file; verify with a test where subject differs
- [x] 2.7 Verify the parent directory name is ignored with a test for a mismatched `sub-99/` folder
- [x] 2.8 Surface errors in dry-run and the conversion report; verify an end-to-end dry-run on fixtures

## 3. Documentation

- [x] 3.1 Document filename conventions and the regex config with examples in the README; verify the example config runs on the fixtures
