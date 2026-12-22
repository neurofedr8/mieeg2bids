# mieeg2bids

Convert minimally structured raw EEG, MEG and iEEG recordings to a [BIDS](https://bids.neuroimaging.io)
dataset with [MNE-BIDS](https://mne.tools/mne-bids), including Cerca Magnetics OPM-MEG (`.cMEG`).

You describe how source files map to BIDS entities in a YAML file; the tool plans the output,
reports problems before writing anything, and never modifies the source data.

## Install

```bash
uv venv && uv pip install -e ".[dev]"
```

## Usage

No configuration file is needed. One `--regex` says which recordings to convert and how their
path (relative to `SOURCE`) maps to BIDS entities through named groups: `subject` and `task`
are required, `session` and `run` optional.

```bash
mieeg2bids convert SOURCE OUTPUT --regex '^S(?P<subject>\d+)_(?P<task>[a-z]+)_raw\.fif$'
```

Always single-quote the regex so the shell leaves backslashes and `(?P<...>)` alone. The output
path is built from the extracted entities, e.g. `S01_rest_raw.fif` becomes
`sub-01/eeg/sub-01_task-rest_eeg.*`. Without `--regex` (and without `--config`), `sub-`, `ses-`,
`task-` and `run-` tokens in the filenames are used instead, e.g. `sub-01_task-rest_run-2.fif`.

```bash
# Preview: prints the planned source -> BIDS paths and any problems, writes nothing
mieeg2bids convert SOURCE OUTPUT --regex '...' --dry-run

# Re-runs skip recordings whose source is unchanged; --overwrite replaces existing outputs
mieeg2bids convert SOURCE OUTPUT --regex '...' --overwrite

# Run the BIDS validator afterwards (needs a `bids-validator` executable on PATH)
mieeg2bids convert SOURCE OUTPUT --regex '...' --validate

# Optional YAML config for what does not fit on a command line (see below)
mieeg2bids convert SOURCE OUTPUT --config examples/config.yaml
```

The exit status is non-zero if any recording failed to convert or was ambiguous, invalid,
conflicting or colliding. Files matching no rule are reported as `unmapped` but do not fail the
run.

### Datatype

The datatype (`eeg`, `meg` or `ieeg`) is inferred from each recording's channel types, the same
way MNE-BIDS does: MEG channels give `meg`, otherwise `seeg`/`ecog`/`dbs` channels give `ieeg`,
otherwise `eeg`. A recording with both MEG and intracranial channels, or none of these, is
reported as `invalid`. `--datatype eeg|meg|ieeg` overrides the inference for every recording. A
recording that also has MEG channels is always stored as `meg`, and the plan says so.
Intracranial recordings often come with channels typed `eeg` (e.g. EDF): convert them with
`--datatype ieeg --ieeg-type seeg|ecog|dbs`, which retypes those channels.

Inference opens each recording's header while planning (cheap for FIF; Cerca `.cMEG` files are
known to be `meg` without opening).

### Dataset files and placeholders

There are no flags for dataset metadata. Every conversion makes sure the output has
`dataset_description.json`, `README`, `CHANGES`, `participants.tsv` and `participants.json`, and
fills what it cannot know with values starting with `TODO` (name, authors, license, README text,
the release note, descriptions of extra participant columns). The report ends with the list of
files that still contain placeholders. Edit them in place: files that already exist are never
overwritten by later runs (new subjects are still appended to `participants.tsv`). Values given
in a config file (`dataset:` section) replace the placeholders. No dates or times are written.

## Anonymization

`--anonymize DAYSBACK` applies MNE-BIDS anonymization: recording dates are moved `DAYSBACK` days
into the past and subject and experimenter information in the headers is removed. Without it,
dates and header information are kept.

```bash
mieeg2bids convert SOURCE OUTPUT --regex '...' --anonymize 40000
```

- Choose one `DAYSBACK` per dataset and keep it private: it reveals the real dates. It is not
  stored in the output, so pass the same value on every run. BIDS recommends dates before 1925.
- Some formats are converted (to FIF or BrainVision) because they cannot be anonymized as copies.
- A recording already in the output that was not anonymized by this tool is reported as
  `conflict`; `--overwrite` rewrites it.

**Not covered**, so check before sharing: subject, session and task labels taken from file names,
`participants` values from the config, values already in `participants.tsv` (they are kept),
annotation texts, free-text comments in copied files, and files written by other tools.

## Configuration

The configuration file is optional. `--regex` replaces its `rules` (the other sections still
apply), and `--datatype` overrides every rule's `datatype`. Each rule in `rules` has a `name`, an
optional `datatype` (`eeg`, `meg` or `ieeg`; inferred when omitted), an optional `ieeg_type`
(`seeg`, `ecog` or `dbs`) and, normally, a `regex`. **The regex is the single place where file names are mapped to BIDS entities.** It is
searched (`re.search`) in the file's path relative to the source directory, so it both selects
the files of the rule and, through its named capture groups, extracts the entities:

| Group | Entity | Required |
| --- | --- | --- |
| `subject` | `sub-` | yes |
| `task` | `task-` | yes |
| `session` | `ses-` | no |
| `run` | `run-` | no |

```yaml
rules:
  - name: scalp-eeg
    datatype: eeg
    regex: '^eeg/S(?P<subject>\d+)_(?P<session>\d+)_(?P<task>[a-z]+)_(?P<run>\d+)\.edf$'
    examples:                       # checked when the configuration loads
      - {file: eeg/S12_02_rest_1.edf, entities: {subject: '12', session: '02', task: rest, run: '1'}}
```

An optional group that does not take part in a match (e.g. `(?:_(?P<session>\d+))?`) simply
leaves that entity out of the BIDS name. Anchoring the regex (`^...$`) is recommended.

**Key-label default.** A rule *without* `regex` reads `sub-`, `ses-`, `task-` and `run-` tokens
from the filename (`sub-01_ses-02_task-rest_run-3_raw.fif`, in any order; other tokens and the
extension, including `.fif.gz`, are ignored; parent folders are never consulted). Such a rule
selects every recording, so it is meant for sources holding one datatype; see
[`examples/config-key-labels.yaml`](examples/config-key-labels.yaml).

**Header values.** When a reader can provide entities stored in the file header, those take
precedence and the regex fills in the rest. If header and filename disagree for an entity the
file is reported as `conflict` and not converted. No built-in reader exposes header entities yet.

**Validation.** Before anything is converted the configuration is checked: the regex must
compile, use only the groups above, and contain `subject` and `task`; examples must yield their
expected entities (the error shows expected and actual). Labels must be alphanumeric and `run`
digits only (zero padding is kept). Per file, the plan reports `unmapped` (no rule matches),
`ambiguous` (several rules match, or conflicting `sub-01`/`sub-02` tokens), `invalid` (missing or
bad label), `conflict` (header vs filename) and `collision` (two files map to one BIDS path);
none of those files is written, and `--dry-run` shows all of them.

See [`examples/config.yaml`](examples/config.yaml) for a complete example covering EEG, iEEG,
MEG and Cerca OPM-MEG. Other keys:

- **`participants`**: optional attributes written to `participants.tsv`.
- **`event_names`**: optional mapping from annotation names to event codes.
- **`dataset`**: name, authors, license and BIDS version for `dataset_description.json`.
- **`reader` / `reader_options`**: select a specific reader and pass it options.

## Cerca OPM-MEG

A recording is a `.cMEG` file plus companion files sharing its base name (the file name without
`_meg.cMEG`):

| File | Needed | Provides |
| --- | --- | --- |
| `<name>_meg.cMEG` | yes | channel data (big-endian blocks) |
| `<name>_meg.json` | yes | `SamplingFrequency` |
| `<name>_channels.tsv` | yes | channel names, types, units, optional `V_nT` calibration |
| `<name>_HelmConfig.tsv` | no | sensor positions and orientations |

Output is a FIF file in the BIDS `meg` folder with `Manufacturer: Cerca Magnetics`. The
internal timestamp row is dropped, trigger channels become events, and the coordinate system is
declared as `Other` (the Cerca helmet frame) because it is not registered to the head.

**Status:** the reader follows the layout used by FieldTrip's `cerca_cmeg.m` and has only been
tested on synthetic recordings. The interpretation of `V_nT` (volts per nT, so data are scaled
to tesla) is unconfirmed until a real recording is tested.

## Development

```bash
pytest
ruff check .
```
