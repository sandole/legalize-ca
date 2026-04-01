# legalize-ca

**Canadian Federal Legislation as a Git Repository**

Every consolidated Act and Regulation of Canada, stored as Markdown files with full Git history. Each amendment is a Git commit dated to its real enactment date, letting you use standard Git tools to track how Canadian law evolves over time.

Inspired by [legalize-kr](https://github.com/9bow/legalize-kr) (Korean laws in Git) and [legalize](https://github.com/legalize-dev/legalize) (Spanish laws in Git).

## Corpus

- **956 Acts** of Parliament
- **4,844 Regulations** (including Orders, Rules, and Statutory Instruments)
- **5,800 documents total**, committed chronologically across **1,231 commits** on the `law-history` branch
- French titles (`title_fr`) included in frontmatter when available (~79% coverage)

## Directory Structure

```
ca/
  acts/
    C-46/act.md          # Criminal Code
    A-1/act.md            # Access to Information Act
    L-2/act.md            # Canada Labour Code
    ...
  regulations/
    SOR-2000-1/regulation.md
    C.R.C.,_c._100/regulation.md
    ...
```

Each Markdown file has YAML frontmatter with metadata (title, French title, citation, dates, status) followed by the full text of the law.

## Usage Examples

**Read a law:**
```bash
cat ca/acts/C-46/act.md
```

**View amendment history for a law:**
```bash
git log -- ca/acts/C-46/
```

**See what changed in a specific amendment:**
```bash
git log -p -- ca/acts/C-46/act.md
```

**Search across all laws:**
```bash
grep -r 'privacy' ca/
grep -r 'Indigenous' ca/acts/
```

**Find all Acts mentioning a term:**
```bash
git grep 'reasonable expectation' -- 'ca/acts/'
```

## Building from Source

### Prerequisites

- Python 3.10+
- Git
- ~2 GB disk space for the source XML

### Steps

```bash
# Install dependencies
pip install -r requirements.txt

# 1. Fetch the official XML from Justice Canada
python scripts/fetch_xml.py

# 2. Convert XML to Markdown
python scripts/convert.py

# 3. Build Git history (creates 'law-history' branch)
python scripts/build_history.py

# Or run all steps:
make all
```

## Bilingual Note

Canadian federal laws are enacted in both English and French, with both versions being equally authoritative. The source XML repository contains both language versions. Currently, this project converts the English text and includes French titles in the YAML frontmatter (`title_fr` field) when available from the `fra/` source data.

## Data Source

All legislative text is sourced from the [Department of Justice Canada](https://github.com/justicecanada/laws-lois-xml), which publishes consolidated Acts and Regulations as XML under the [Open Government Licence - Canada](https://open.canada.ca/en/open-government-licence-canada).

## License

- **Repository structure and tools**: [MIT License](LICENSE)
- **Legislative text**: Crown copyright, reproduced under the [Open Government Licence - Canada](https://open.canada.ca/en/open-government-licence-canada)
