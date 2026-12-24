# Test drawings

Both drawings come from [ACadSharp](https://github.com/DomCR/ACadSharp)
(MIT, see [LICENSE](LICENSE)), commit
`7a10fa3516e88af79794a40c11a3e02b3eb7f549`:

| File | Original | Content |
|---|---|---|
| `sample.dwg` | `samples/svg/export_sample.dwg` | text, dimensions, hatches and line types on nine layouts, R2018 |
| `blocks.dwg` | `samples/dynamic-blocks/BLOCKVISIBILITYPARAMETER.dwg` | dynamic blocks, R2018 |

`tests/fetch_corpus.py` downloads larger drawings from the same commit. Each of
them was also saved as DXF by AutoCAD, and `tests/test_corpus.py` compares this
tool's output with those files.
