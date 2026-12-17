# Bewonersinitiatief

This repository holds the work of turning Dutch municipal regulations on citizen initiatives into short statements, and of counting how much room those initiatives get to act.

A citizen initiative is a group of residents that starts something in its own neighbourhood, or that takes on a task the municipality normally does. The documents are ordinances, guides, and subsidy rules from [lokaleregelgeving.overheid.nl](https://lokaleregelgeving.overheid.nl). 

## What we do with a document

1. Download the regulation. A Python script searches overheid.nl and saves each match as XML. XML is the full text with labels around it, so a program can see where an article, a paragraph, or a list starts. One file is one version. A later change is a second file. Guides that exist only as PDF are not in this download. They need their own conversion to text first.
2. Split the XML into statements with a Python script. The script writes a table, one row per action. A list of three duties becomes three rows. Each row keeps the municipality, the date, the place in the document, and the original words. When a list item only makes sense together with the sentence that introduces the list, that sentence is copied onto the row and marked as added. Notes, preambles, and annexes stay in the table and are marked as background, so they are not counted as rules.
3. Code a sample of the rows by hand. Two people label the same rows: who acts, whether they must or may, what they do, to what, and under which condition. This coding follows the Institutional Grammar. The labels are written in a fixed notation called IG Script. `A` is who acts, `D` is must or may, and `I` is the action.
4. Check the labels with the [IG Parser](https://ig-parser.newinstitutionalgrammar.org/). It checks that the brackets and the symbols are valid and writes them into the table. It does not read the XML, and it does not decide whether the actor is right.
5. Show part of the sample to a language model as examples. Keep the rest hidden. The model is not retrained. The message shows a few hand-coded examples and one new sentence, and the model returns the labels.
6. Compare the model's labels with the hidden hand coding. The score is accuracy per label: the share of hidden rows where, for example, the actor matches. Ordinances are scored separately from guides and subsidy rules.
7. Let the model label the remaining regulations only if that comparison is good enough. Its labels go through the IG Parser again, into the same table.
8. Count the table, per municipality and per year: how often an initiative is the one who acts, and how often it may decide rather than only be consulted. Background rows stay out of the count.

## Repository

A small sample is already in the repository, so a collaborator can read the texts without downloading them again. It is two regulations per search term: six XML files, about 380 KB in all. The full set is still only a few hundred regulations, so it can stay in the repository too.

- `data/raw/` holds the XML files and `manifest.csv` (title, municipality, date, and the source link).
- `data/statements/statements.csv` holds the 696 statement rows from those six files.
- `src/download_cvdr.py` downloads the XML into `data/raw/`.
- `src/split_statements.py` reads `data/raw/` and writes `data/statements/statements.csv`.
- `coding/` is for the hand-coded sample, once step 3 is done.

From the repository root:

```
python3 src/download_cvdr.py
python3 src/split_statements.py
```

## Example documents

- [Nota Overheidsparticipatie 2025](https://lokaleregelgeving.overheid.nl/CVDR740668)
- [Subsidy rule for resident initiatives, Ooststellingwerf](https://lokaleregelgeving.overheid.nl/CVDR748697/1)
- [Policy rule for resident initiatives, Roerdalen](https://lokaleregelgeving.overheid.nl/CVDR757366/1)
- [Participation guide, Buren](https://www.buren.nl/wp-content/uploads/2024/01/Handreiking-participatie.pdf)
- [Starter subsidy for energy initiatives, Amsterdam](https://lokaleregelgeving.overheid.nl/CVDR743503/1)
